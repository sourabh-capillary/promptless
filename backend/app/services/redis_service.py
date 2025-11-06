"""
Redis service for vector search and duplicate detection using HASH storage.
Based on Redis documentation: https://redis.readthedocs.io/en/stable/examples/search_vector_similarity_examples.html
"""
import json
import logging
import os
from typing import List, Dict, Any, Optional
import redis
from redis.sentinel import Sentinel
from redis.commands.search.field import TagField, VectorField, TextField, NumericField
from redis.commands.search.indexDefinition import IndexDefinition, IndexType
from redis.commands.search.query import Query
from openai import OpenAI
import numpy as np
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class RedisVectorService:
    def __init__(self, redis_url: str = "redis://localhost:6379", use_sentinel: bool = True, 
                 sentinel_host: str = None, sentinel_port: int = 26379, 
                 sentinel_name: str = None, redis_password: str = None):
        """
        Initialize Redis connection and OpenAI client.
        
        Args:
            redis_url: Redis URL for standalone connection
            use_sentinel: Whether to use Redis Sentinel
            sentinel_host: Sentinel host
            sentinel_port: Sentinel port
            sentinel_name: Sentinel master name
            redis_password: Redis password
        """
        self.client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        self.index_name = "docs_semantic_search"
        self.doc_index_name = "docs_index"
        self.vector_dim = 1536  # Dimension for OpenAI text-embedding-3-small
        
        # Initialize Redis connection
        self.redis_client = self._create_redis_connection(
            redis_url, use_sentinel, sentinel_host, sentinel_port, 
            sentinel_name, redis_password
        )
        
        # Initialize the vector indexes only if Redis is available
        if self.redis_client is not None:
            self._create_vector_index()
            self._create_document_index()
    
    def _create_redis_connection(self, redis_url: str, use_sentinel: bool, 
                                sentinel_host: str, sentinel_port: int, 
                                sentinel_name: str, redis_password: str):
        """
        Create Redis connection based on configuration.
        
        Returns:
            Redis client instance
        """
        try:
            if True and sentinel_host and sentinel_name:
                logger.info(f"Connecting to Redis via Sentinel: {sentinel_host}:{sentinel_port}, master: {sentinel_name}")
                
                # Create Sentinel connection with password (both local and production now use passwords)
                sentinel = Sentinel(
                    [(sentinel_host, sentinel_port)],
                    sentinel_kwargs={"password": redis_password}
                )
                master = sentinel.master_for(
                    sentinel_name, decode_responses=False, password=redis_password
                )
                
                # Test the connection
                master.ping()
                logger.info("Successfully connected to Redis via Sentinel")
                return master
                
            else:
                logger.info(f"Connecting to standalone Redis: {redis_url}")
                client = redis.from_url(redis_url, decode_responses=False)  # Keep as bytes for vector storage
                
                # Test the connection
                client.ping()
                logger.info("Successfully connected to standalone Redis")
                return client
                
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {str(e)}")
            logger.warning("Continuing without Redis - some features may not work")
            return None
    
    @classmethod
    def from_environment(cls):
        """
        Create RedisVectorService instance based on environment variables.
        
        Environment Variables:
            ENVIRONMENT: 'development' or 'production'
            REDIS_URL: Redis URL for standalone connection
            SENTINEL_HOST: Sentinel host (required for production)
            SENTINEL_PORT: Sentinel port (default: 26379)
            SENTINEL_NAME: Sentinel master name (required for production)
            REDIS_PASSWORD: Redis password (optional)
        """
        environment = os.getenv('ENVIRONMENT', 'development')
        
        if environment.lower() == 'production':
            # Use Sentinel for production
            sentinel_host = os.getenv('SENTINEL_HOST')
            sentinel_port = int(os.getenv('SENTINEL_PORT', 26379))
            sentinel_name = os.getenv('SENTINEL_NAME')
            redis_password = os.getenv('REDIS_PASSWORD')
            
            if not sentinel_host or not sentinel_name:
                raise ValueError("SENTINEL_HOST and SENTINEL_NAME are required for production environment")
            
            return cls(
                redis_url="",  # Not used for Sentinel
                use_sentinel=True,
                sentinel_host=sentinel_host,
                sentinel_port=sentinel_port,
                sentinel_name=sentinel_name,
                redis_password=redis_password
            )
        else:
            # Use standalone Redis for development
            redis_url = os.getenv('REDIS_URL', 'redis://localhost:6379')
            return cls(redis_url=redis_url, use_sentinel=False)
    
    def _create_vector_index(self):
        """Create Redis vector index for ticket embeddings using HASH storage."""
        try:
            # Check if index already exists
            try:
                self.redis_client.ft(self.index_name).info()
                logger.info(f"Vector index '{self.index_name}' already exists")
                return
            except redis.exceptions.ResponseError:
                pass
            
            # Define simplified schema - only ticket_id and ai_summary_vector
            schema = (
                TagField("ticket_id"),
                VectorField("ai_summary_vector",
                    "HNSW", {
                        "TYPE": "FLOAT32",
                        "DIM": self.vector_dim,
                        "DISTANCE_METRIC": "COSINE",
                        "INITIAL_CAP": 1000,
                    }
                ),
            )
            
            # Create index definition
            definition = IndexDefinition(prefix=["ticket:"], index_type=IndexType.HASH)
            
            # Create the index
            self.redis_client.ft(self.index_name).create_index(fields=schema, definition=definition)
            logger.info(f"Created simplified vector index '{self.index_name}' with HASH storage")
            
        except Exception as e:
            logger.error(f"Error creating vector index: {str(e)}")
            raise
    
    def _create_document_index(self):
        """Create Redis vector index for document chunks using HASH storage."""
        try:
            # Check if index already exists
            try:
                self.redis_client.ft(self.doc_index_name).info()
                logger.info(f"Document index '{self.doc_index_name}' already exists")
                return
            except redis.exceptions.ResponseError:
                pass
            
            # Define schema for document chunks: file_path, chunk_vector, start_line, end_line, doc_id
            # Note: chunk_text is NOT stored - retrieved from file using line numbers
            schema = (
                TagField("doc_id"),
                TextField("file_path"),
                NumericField("start_line"),
                NumericField("end_line"),
                VectorField("chunk_vector", "HNSW", {
                    "TYPE": "FLOAT32",
                    "DIM": self.vector_dim,
                    "DISTANCE_METRIC": "COSINE",
                    "INITIAL_CAP": 1000,
                })
            )
            
            # Create index definition
            definition = IndexDefinition(prefix=["doc_chunk:"], index_type=IndexType.HASH)
            
            # Create the index
            self.redis_client.ft(self.doc_index_name).create_index(fields=schema, definition=definition)
            logger.info(f"Created document index '{self.doc_index_name}' with HASH storage")
            
        except Exception as e:
            logger.error(f"Error creating document index: {str(e)}")
            raise
    
    def get_client(self):
        """Get Redis client instance"""
        return self.redis_client
    
    def _is_redis_available(self) -> bool:
        """Check if Redis client is available and connected"""
        if self.redis_client is None:
            return False
        try:
            self.redis_client.ping()
            return True
        except Exception as e:
            logger.error(f"Redis connection check failed: {str(e)}")
            return False

    def health_check(self) -> bool:
        """Check Redis connection health"""
        return self._is_redis_available()
    
    def get_index_info(self, index_name: str) -> dict:
        """Get information about a Redis index"""
        if not self._is_redis_available():
            logger.warning("Redis not available - cannot get index info")
            return {}
        try:
            info = self.redis_client.ft(index_name).info()
            return info
        except Exception as e:
            logger.error(f"Error getting index info for {index_name}: {str(e)}")
            return {}
    
    def delete_index(self, index_name: str) -> bool:
        """Delete a Redis index"""
        try:
            self.redis_client.ft(index_name).dropindex()
            logger.info(f"Deleted index: {index_name}")
            return True
        except Exception as e:
            logger.error(f"Error deleting index {index_name}: {str(e)}")
            return False
    
    def get_document_count(self) -> int:
        """Get count of documents in the index"""
        try:
            result = self.redis_client.ft(self.doc_index_name).search(Query("*"))
            return result.total
        except Exception as e:
            logger.error(f"Error getting document count: {str(e)}")
            return 0
    
    def get_ticket_count(self) -> int:
        """Get count of tickets in the index"""
        try:
            result = self.redis_client.ft(self.index_name).search(Query("*"))
            return result.total
        except Exception as e:
            logger.error(f"Error getting ticket count: {str(e)}")
            return 0

# Global Redis service instance
redis_service = RedisVectorService.from_environment()

import os
import asyncio
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime
import hashlib

# Optional imports for enhanced functionality
try:
    import aiofiles
except ImportError:
    aiofiles = None

try:
    import markdown
except ImportError:
    markdown = None

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

from app.models.doc_models import (
    Document, DocumentSource, DocumentType, IngestionJob
)
from app.services.doc_intelligence_service import DocumentIntelligenceService

logger = logging.getLogger(__name__)

class DocumentIngestionService:
    """Service for ingesting documents from various sources"""
    
    def __init__(self, doc_intelligence_service: DocumentIntelligenceService):
        self.doc_service = doc_intelligence_service
        self.supported_extensions = {'.md', '.markdown', '.txt', '.html', '.htm'}
    
    async def ingest_from_directory(self, directory_path: str, source_type: str = "local") -> IngestionJob:
        """Ingest all documents from a directory"""
        job_id = hashlib.md5(f"{source_type}:{directory_path}:{datetime.now()}".encode()).hexdigest()
        
        job = IngestionJob(
            job_id=job_id,
            source_type=source_type,
            source_path=directory_path,
            status="processing"
        )
        
        try:
            # Find all supported files
            files = self._find_document_files(directory_path)
            job.total_files = len(files)
            
            logger.info(f"Starting ingestion job {job_id} for {len(files)} files")
            
            processed_count = 0
            failed_count = 0
            
            for file_path in files:
                try:
                    await self._process_single_file(file_path, source_type)
                    processed_count += 1
                    job.processed_files = processed_count
                    
                except Exception as e:
                    logger.error(f"Failed to process {file_path}: {str(e)}")
                    failed_count += 1
                    job.failed_files = failed_count
            
            job.status = "completed"
            job.completed_at = datetime.now()
            
            logger.info(f"Completed ingestion job {job_id}: {processed_count} processed, {failed_count} failed")
            
        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            logger.error(f"Ingestion job {job_id} failed: {str(e)}")
        
        return job
    
    async def ingest_from_github(self, repo_url: str, branch: str = "main", 
                                doc_paths: List[str] = None) -> IngestionJob:
        """Ingest documents from a GitHub repository"""
        job_id = hashlib.md5(f"github:{repo_url}:{branch}:{datetime.now()}".encode()).hexdigest()
        
        job = IngestionJob(
            job_id=job_id,
            source_type="github",
            source_path=repo_url,
            status="processing",
            metadata={"branch": branch, "doc_paths": doc_paths or []}
        )
        
        try:
            # TODO: Implement GitHub integration
            # This would involve:
            # 1. Cloning the repository
            # 2. Finding documentation files
            # 3. Processing each file
            # 4. Storing in Redis
            
            logger.info(f"GitHub ingestion not yet implemented for {repo_url}")
            job.status = "failed"
            job.error_message = "GitHub ingestion not yet implemented"
            
        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            logger.error(f"GitHub ingestion job {job_id} failed: {str(e)}")
        
        return job
    
    async def ingest_from_confluence(self, space_key: str, page_ids: List[str] = None) -> IngestionJob:
        """Ingest documents from Confluence"""
        job_id = hashlib.md5(f"confluence:{space_key}:{datetime.now()}".encode()).hexdigest()
        
        job = IngestionJob(
            job_id=job_id,
            source_type="confluence",
            source_path=space_key,
            status="processing",
            metadata={"page_ids": page_ids or []}
        )
        
        try:
            # TODO: Implement Confluence integration
            # This would involve:
            # 1. Connecting to Confluence API
            # 2. Fetching pages
            # 3. Converting to markdown/text
            # 4. Processing and storing
            
            logger.info(f"Confluence ingestion not yet implemented for space {space_key}")
            job.status = "failed"
            job.error_message = "Confluence ingestion not yet implemented"
            
        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            logger.error(f"Confluence ingestion job {job_id} failed: {str(e)}")
        
        return job
    
    def _find_document_files(self, directory_path: str) -> List[str]:
        """Find all supported document files in directory"""
        files = []
        directory = Path(directory_path)
        
        if not directory.exists():
            raise FileNotFoundError(f"Directory {directory_path} does not exist")
        
        for file_path in directory.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in self.supported_extensions:
                files.append(str(file_path))
        
        return files
    
    async def _process_single_file(self, file_path: str, source_type: str):
        """Process a single document file"""
        try:
            # Read file content
            content = await self._read_file_content(file_path)
            
            # Create document source
            source = DocumentSource(
                source_type=source_type,
                file_path=file_path,
                last_modified=datetime.fromtimestamp(Path(file_path).stat().st_mtime)
            )
            
            # Process document
            document = await self.doc_service.process_document(file_path, content, source)
            
            # Store document
            success = await self.doc_service.store_document(document)
            
            if not success:
                raise Exception(f"Failed to store document {file_path}")
            
            logger.info(f"Successfully processed document: {file_path}")
            
        except Exception as e:
            logger.error(f"Error processing file {file_path}: {str(e)}")
            raise
    
    async def _read_file_content(self, file_path: str) -> str:
        """Read and process file content based on file type"""
        file_path_obj = Path(file_path)
        extension = file_path_obj.suffix.lower()
        
        try:
            if aiofiles:
                async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
                    content = await f.read()
            else:
                # Fallback to synchronous file reading
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            
            # Process content based on file type
            if extension in ['.md', '.markdown']:
                # Markdown files - keep as is for now
                return content
            elif extension in ['.html', '.htm']:
                # HTML files - convert to text
                return self._html_to_text(content)
            else:
                # Plain text files
                return content
                
        except Exception as e:
            logger.error(f"Error reading file {file_path}: {str(e)}")
            raise
    
    def _html_to_text(self, html_content: str) -> str:
        """Convert HTML content to plain text"""
        try:
            if BeautifulSoup:
                soup = BeautifulSoup(html_content, 'html.parser')
                
                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()
                
                # Get text and clean up
                text = soup.get_text()
                
                # Clean up whitespace
                lines = (line.strip() for line in text.splitlines())
                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                text = ' '.join(chunk for chunk in chunks if chunk)
                
                return text
            else:
                # Fallback: simple regex-based HTML tag removal
                import re
                # Remove HTML tags
                text = re.sub(r'<[^>]+>', '', html_content)
                # Clean up whitespace
                text = re.sub(r'\s+', ' ', text).strip()
                return text
            
        except Exception as e:
            logger.error(f"Error converting HTML to text: {str(e)}")
            return html_content  # Return original if conversion fails
    
    async def reingest_changed_files(self, directory_path: str, since_timestamp: datetime) -> IngestionJob:
        """Re-ingest only files that have changed since a timestamp"""
        job_id = hashlib.md5(f"reingest:{directory_path}:{since_timestamp}:{datetime.now()}".encode()).hexdigest()
        
        job = IngestionJob(
            job_id=job_id,
            source_type="reingest",
            source_path=directory_path,
            status="processing",
            metadata={"since_timestamp": since_timestamp.isoformat()}
        )
        
        try:
            # Find changed files
            changed_files = self._find_changed_files(directory_path, since_timestamp)
            job.total_files = len(changed_files)
            
            logger.info(f"Re-ingesting {len(changed_files)} changed files")
            
            processed_count = 0
            failed_count = 0
            
            for file_path in changed_files:
                try:
                    await self._process_single_file(file_path, "local")
                    processed_count += 1
                    job.processed_files = processed_count
                    
                except Exception as e:
                    logger.error(f"Failed to re-process {file_path}: {str(e)}")
                    failed_count += 1
                    job.failed_files = failed_count
            
            job.status = "completed"
            job.completed_at = datetime.now()
            
            logger.info(f"Completed re-ingestion job {job_id}: {processed_count} processed, {failed_count} failed")
            
        except Exception as e:
            job.status = "failed"
            job.error_message = str(e)
            logger.error(f"Re-ingestion job {job_id} failed: {str(e)}")
        
        return job
    
    def _find_changed_files(self, directory_path: str, since_timestamp: datetime) -> List[str]:
        """Find files that have been modified since the given timestamp"""
        changed_files = []
        directory = Path(directory_path)
        
        for file_path in directory.rglob("*"):
            if (file_path.is_file() and 
                file_path.suffix.lower() in self.supported_extensions and
                datetime.fromtimestamp(file_path.stat().st_mtime) > since_timestamp):
                changed_files.append(str(file_path))
        
        return changed_files

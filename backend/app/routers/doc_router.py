from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Request
from fastapi.responses import JSONResponse
from typing import Optional, List
from datetime import datetime
import logging
import os
import asyncio

from app.models.doc_models import (
    DocSearchResponse,
    ChangeAnalysis,
    IngestionJob,
    DocIntelligenceConfig,
    DirectoryIngestionRequest,
    GitHubIngestionRequest,
    ConfluenceIngestionRequest,
    DocumentChangeRequest,
    DocumentChangeResponse,
)
from app.services.doc_intelligence_service import DocumentIntelligenceService
from app.services.doc_ingestion_service import DocumentIngestionService
from app.services.redis_service import redis_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/docs", tags=["document-intelligence"])


def get_doc_intelligence_service() -> DocumentIntelligenceService:
    config = DocIntelligenceConfig()
    return DocumentIntelligenceService(redis_service, config)


def get_doc_ingestion_service() -> DocumentIngestionService:
    doc_service = get_doc_intelligence_service()
    return DocumentIngestionService(doc_service)


@router.post("/search", response_model=DocSearchResponse)
async def search_documents(
    request: Request,
    limit: Optional[int] = 10,
    doc_service: DocumentIntelligenceService = Depends(get_doc_intelligence_service),
):
    try:
        body = await request.json()
        query = body.get("query")
        if not query or not query.strip():
            raise HTTPException(status_code=400, detail="Query cannot be empty")

        if limit and limit > 50:
            limit = 50

        result = await doc_service.search_documents(query, limit)
        logger.info(
            f"Document search completed: {len(result.results)} results for query: {query}"
        )
        return result
    except Exception as e:
        logger.error(f"Error searching documents: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error searching documents: {str(e)}")


@router.post("/analyze-change", response_model=ChangeAnalysis)
async def analyze_change_impact(
    change_summary: str,
    source: str = "manual",
    doc_service: DocumentIntelligenceService = Depends(get_doc_intelligence_service),
):
    try:
        if not change_summary.strip():
            raise HTTPException(status_code=400, detail="Change summary cannot be empty")
        analysis = await doc_service.analyze_change_impact(change_summary, source)
        logger.info(
            f"Change analysis completed: {len(analysis.affected_docs)} affected docs"
        )
        return analysis
    except Exception as e:
        logger.error(f"Error analyzing change impact: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error analyzing change impact: {str(e)}")


@router.post("/ingest/directory", response_model=IngestionJob)
async def ingest_from_directory(
    request: DirectoryIngestionRequest,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    ingestion_service: DocumentIngestionService = Depends(get_doc_ingestion_service),
):
    try:
        if not os.path.exists(request.directory_path):
            raise HTTPException(
                status_code=400,
                detail=f"Directory {request.directory_path} does not exist",
            )

        job = await ingestion_service.ingest_from_directory(
            request.directory_path, request.source_type
        )
        logger.info(
            f"Started ingestion job {job.job_id} for directory {request.directory_path}"
        )
        return job
    except Exception as e:
        logger.error(f"Error starting directory ingestion: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error starting directory ingestion: {str(e)}")


@router.post("/ingest/github", response_model=IngestionJob)
async def ingest_from_github(
    request: GitHubIngestionRequest,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    ingestion_service: DocumentIngestionService = Depends(get_doc_ingestion_service),
):
    try:
        if not request.repo_url.strip():
            raise HTTPException(status_code=400, detail="Repository URL cannot be empty")
        job = await ingestion_service.ingest_from_github(
            request.repo_url, request.branch, request.doc_paths
        )
        logger.info(f"Started GitHub ingestion job {job.job_id} for {request.repo_url}")
        return job
    except Exception as e:
        logger.error(f"Error starting GitHub ingestion: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error starting GitHub ingestion: {str(e)}")


@router.post("/ingest/confluence", response_model=IngestionJob)
async def ingest_from_confluence(
    request: ConfluenceIngestionRequest,
    background_tasks: BackgroundTasks = BackgroundTasks(),
    ingestion_service: DocumentIngestionService = Depends(get_doc_ingestion_service),
):
    try:
        if not request.space_key.strip():
            raise HTTPException(status_code=400, detail="Space key cannot be empty")
        job = await ingestion_service.ingest_from_confluence(
            request.space_key, request.page_ids
        )
        logger.info(
            f"Started Confluence ingestion job {job.job_id} for space {request.space_key}"
        )
        return job
    except Exception as e:
        logger.error(f"Error starting Confluence ingestion: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error starting Confluence ingestion: {str(e)}")


@router.get("/jobs/{job_id}", response_model=IngestionJob)
async def get_ingestion_job_status(job_id: str):
    try:
        return IngestionJob(
            job_id=job_id,
            source_type="unknown",
            source_path="unknown",
            status="completed",
            message="Job status retrieval not yet implemented" if False else None,
        )
    except Exception as e:
        logger.error(f"Error getting job status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting job status: {str(e)}")


@router.get("/stats")
async def get_document_stats():
    try:
        doc_count = redis_service.get_document_count()
        ticket_count = redis_service.get_ticket_count()
        stats = {
            "total_documents": doc_count,
            "total_tickets": ticket_count,
            "redis_health": redis_service.health_check(),
            "index_info": {
                "doc_index": redis_service.get_index_info("doc_index"),
                "ticket_index": redis_service.get_index_info("ticket_index"),
            },
        }
        return stats
    except Exception as e:
        logger.error(f"Error getting document stats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error getting document stats: {str(e)}")


@router.post("/suggest-updates")
async def generate_update_suggestions(
    request: Request,
    doc_service: DocumentIntelligenceService = Depends(get_doc_intelligence_service),
):
    try:
        body = await request.json()
        chunk_ids = body.get("chunk_ids", [])
        change_summary = body.get("change_summary", "")
        
        if not chunk_ids or not isinstance(chunk_ids, list):
            raise HTTPException(
                status_code=400, detail="chunk_ids must be a non-empty array"
            )
        
        if not change_summary.strip():
            raise HTTPException(
                status_code=400, detail="change_summary is required"
            )
        
        # Validate and parse chunk_ids (format: doc_chunk:{doc_id}:{chunk_index})
        chunk_specs = []  # List of {doc_id, chunk_index}
        for chunk_id in chunk_ids:
            if not chunk_id or not isinstance(chunk_id, str):
                continue
            chunk_id = chunk_id.strip()
            if not chunk_id.startswith("doc_chunk:"):
                continue
            
            # Parse: doc_chunk:{doc_id}:{chunk_index}
            parts = chunk_id.split(":")
            if len(parts) >= 3:
                try:
                    doc_id = parts[1]
                    chunk_index = int(parts[2])
                    chunk_specs.append({"doc_id": doc_id, "chunk_index": chunk_index})
                except (ValueError, IndexError):
                    logger.warning(f"Invalid chunk_id format: {chunk_id}")
                    continue
        
        if not chunk_specs:
            raise HTTPException(
                status_code=400, detail="At least one valid chunk_id is required (format: doc_chunk:{doc_id}:{chunk_index})"
            )
        
        # Generate changed texts grouped by file (one LLM call per file)
        results = await doc_service.generate_changed_texts_for_chunk_ids(
            chunk_specs, change_summary
        )
        
        # Calculate stats
        total_files = len(results)
        total_chunks = sum(
            file_data.get("total_chunks", 0)
            for file_data in results.values()
            if isinstance(file_data, dict) and "total_chunks" in file_data
        )
        files_with_changes = sum(
            1 for file_data in results.values()
            if isinstance(file_data, dict) and file_data.get("chunks") and 
            any(chunk.get("changed_text", "") for chunk in file_data.get("chunks", []))
        )
        
        return {
            "change_summary": change_summary,
            "total_files": total_files,
            "total_chunks": total_chunks,
            "files_with_changes": files_with_changes,
            "results": results,  # Grouped by file_path
            "generated_at": datetime.now().isoformat(),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating update suggestions: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error generating update suggestions: {str(e)}")


@router.delete("/index")
async def clear_document_index():
    try:
        success = redis_service.delete_index("doc_index")
        if success:
            redis_service.setup_document_index()
            return {"message": "Document index cleared and recreated successfully"}
        raise HTTPException(status_code=500, detail="Failed to clear document index")
    except Exception as e:
        logger.error(f"Error clearing document index: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error clearing document index: {str(e)}")


@router.post("/get-exact-changes", response_model=DocumentChangeResponse)
async def get_exact_changes(
    request: DocumentChangeRequest,
    doc_service: DocumentIntelligenceService = Depends(get_doc_intelligence_service),
):
    """Get exact changes (add, remove, replace) for a document chunk based on suggestions."""
    try:
        if not request.doc_id or not request.doc_id.strip():
            raise HTTPException(status_code=400, detail="doc_id is required")
        
        if request.chunk_index < 0:
            raise HTTPException(status_code=400, detail="chunk_index must be non-negative")
        
        if not request.suggestions or not isinstance(request.suggestions, list) or len(request.suggestions) == 0:
            raise HTTPException(
                status_code=400, detail="suggestions must be a non-empty list"
            )
        
        result = await doc_service.generate_exact_changes(
            request.doc_id, request.chunk_index, request.suggestions
        )
        
        logger.info(
            f"Generated {len(result.changes)} changes for doc {request.doc_id}, chunk {request.chunk_index}"
        )
        
        return result
    except ValueError as e:
        logger.error(f"Error getting exact changes: {str(e)}")
        raise HTTPException(status_code=404, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting exact changes: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Error getting exact changes: {str(e)}"
        )


@router.get("/health")
async def health_check():
    try:
        redis_healthy = redis_service.health_check()
        return {
            "status": "healthy" if redis_healthy else "unhealthy",
            "redis_connected": redis_healthy,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "redis_connected": False,
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }



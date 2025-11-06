from enum import Enum
from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    MARKDOWN = "markdown"
    HTML = "html"
    TEXT = "text"
    PDF = "pdf"


class DocumentChunk(BaseModel):
    doc_id: str
    chunk_index: int
    file_path: str
    doc_title: str
    section_header: Optional[str] = None
    chunk_text: str  # Used during processing, not stored in Redis
    chunk_vector: Optional[List[float]] = None
    start_line: int  # Line number where chunk starts (1-indexed)
    end_line: int  # Line number where chunk ends (1-indexed, inclusive)
    last_updated: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DocumentSource(BaseModel):
    source_type: str
    file_path: str
    last_modified: datetime


class Document(BaseModel):
    doc_id: str
    title: str
    doc_type: DocumentType
    source: DocumentSource
    chunks: List[DocumentChunk] = []
    total_chunks: int = 0
    created_at: datetime = Field(default_factory=datetime.now)
    last_updated: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DocSearchResult(BaseModel):
    doc_id: str
    file_path: str
    doc_title: str
    chunk_index: int
    chunk_text: str
    section_header: Optional[str] = None
    similarity_score: float


class DocSearchResponse(BaseModel):
    query: str
    results: List[DocSearchResult]
    total_results: int
    search_time_ms: float
    suggestions: List[str] = []


class ChangeAnalysis(BaseModel):
    change_id: str
    source: str
    event_type: str
    title: str
    description: Optional[str] = None
    changes_summary: str
    affected_docs: List[DocSearchResult] = []
    priority: str = "medium"
    created_at: datetime = Field(default_factory=datetime.now)


class DocIntelligenceConfig(BaseModel):
    chunk_size: int = 150
    chunk_overlap: int = 0
    embedding_model: str = "text-embedding-3-small"
    max_search_results: int = 10
    similarity_threshold: float = 0.4
    auto_suggest_updates: bool = True
    notification_enabled: bool = True


class IngestionJob(BaseModel):
    job_id: str
    source_type: str
    source_path: str
    status: str
    total_files: int = 0
    processed_files: int = 0
    failed_files: int = 0
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DirectoryIngestionRequest(BaseModel):
    directory_path: str
    source_type: str = "local"


class GitHubIngestionRequest(BaseModel):
    repo_url: str
    branch: str = "main"
    doc_paths: Optional[List[str]] = None


class ConfluenceIngestionRequest(BaseModel):
    space_key: str
    page_ids: Optional[List[str]] = None


class TextChangeOperation(BaseModel):
    """Represents a single text change operation."""
    operation: str  # "add", "remove", or "replace"
    start_index: int  # Character index where the operation starts
    end_index: Optional[int] = None  # Character index where the operation ends (for remove/replace)
    new_text: Optional[str] = None  # Text to add or replace with
    old_text: Optional[str] = None  # Text being removed/replaced (for context)


class DocumentChangeRequest(BaseModel):
    """Request model for getting exact changes to a document chunk."""
    doc_id: str
    chunk_index: int
    suggestions: List[str]


class DocumentChangeResponse(BaseModel):
    """Response model containing exact changes to apply to a document chunk."""
    doc_id: str
    chunk_index: int
    file_path: str
    original_text: str
    changes: List[TextChangeOperation]
    updated_text: Optional[str] = None  # The final text after applying all changes
    generated_at: datetime = Field(default_factory=datetime.now)



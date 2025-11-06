import os
import asyncio
import hashlib
import logging
from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime

import numpy as np
import tiktoken

from redis.commands.search.query import Query

from app.models.doc_models import (
    Document,
    DocumentChunk,
    DocumentSource,
    DocumentType,
    DocSearchResult,
    DocSearchResponse,
    ChangeAnalysis,
    DocIntelligenceConfig,
    TextChangeOperation,
    DocumentChangeResponse,
)

logger = logging.getLogger(__name__)


class DocumentIntelligenceService:
    """Core service for document intelligence operations (restored)."""

    def __init__(self, redis_service, config: DocIntelligenceConfig = None):
        self.redis_service = redis_service
        self.redis = redis_service.get_client()
        self.config = config or DocIntelligenceConfig()
        self.embedding_model = self.config.embedding_model
        self.tokenizer = tiktoken.get_encoding("cl100k_base")

    async def create_embedding(self, text: str) -> List[float]:
        """Create embedding for text using OpenAI with token limit validation."""
        try:
            tokens = self.tokenizer.encode(text)
            if len(tokens) > 8000:
                raise ValueError(
                    f"Text exceeds token limit: {len(tokens)} tokens (max: 8000)."
                )

            import openai

            client = openai.AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            response = await client.embeddings.create(
                model=self.embedding_model,
                input=text,
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error creating embedding: {str(e)}")
            raise

    def chunk_text(self, text: str, max_words: int = None) -> List[Tuple[str, int, int]]:
        """Split text into chunks of exactly max_words with no overlap.
        
        Returns list of tuples: (chunk_text, start_line, end_line)
        Simple sequential chunking: 150+150+150+remaining words
        """
        max_words = max_words or self.config.chunk_size
        
        # Split text into lines to track line numbers
        lines = text.split('\n')
        
        # Build word-to-line mapping
        word_to_line = {}
        word_idx = 0
        for line_num, line in enumerate(lines, start=1):
            line_words = line.split()
            for _ in line_words:
                word_to_line[word_idx] = line_num
                word_idx += 1
        
        # Split text into words
        words = text.split()
        
        # If text is smaller than chunk size, return as single chunk
        if len(words) <= max_words:
            return [(" ".join(words) if words else text, 1, len(lines))]
        
        # Create chunks sequentially with line tracking
        chunks = []
        for i in range(0, len(words), max_words):
            chunk_words = words[i:i + max_words]
            chunk_text = " ".join(chunk_words)
            
            # Calculate start and end lines
            start_word_idx = i
            end_word_idx = min(i + len(chunk_words) - 1, len(words) - 1)
            
            start_line = word_to_line.get(start_word_idx, 1)
            end_line = word_to_line.get(end_word_idx, len(lines))
            
            chunks.append((chunk_text, start_line, end_line))
        
        return chunks if chunks else [(text, 1, len(lines))]

    def extract_section_headers(self, text: str) -> List[Tuple[str, int]]:
        """Extract section headers from markdown text (simple)."""
        headers: List[Tuple[str, int]] = []
        for idx, line in enumerate(text.split("\n")):
            if line.lstrip().startswith("#"):
                headers.append((line.strip(), idx))
        return headers

    def _extract_title(self, content: str, file_path: str) -> str:
        for line in content.split("\n"):
            if line.startswith("# "):
                return line[2:].strip()
        return os.path.basename(file_path)

    def _determine_doc_type(self, file_path: str) -> DocumentType:
        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".md", ".markdown"]:
            return DocumentType.MARKDOWN
        if ext in [".html", ".htm"]:
            return DocumentType.HTML
        if ext in [".pdf"]:
            return DocumentType.PDF
        return DocumentType.TEXT

    async def process_document(
        self, file_path: str, content: str, source: DocumentSource
    ) -> Document:
        doc_id = hashlib.md5(f"{file_path}:{datetime.now()}".encode()).hexdigest()
        title = self._extract_title(content, file_path)
        doc_type = self._determine_doc_type(file_path)

        chunks_with_lines = self.chunk_text(content)

        chunks: List[DocumentChunk] = []
        for i, (chunk_text, start_line, end_line) in enumerate(chunks_with_lines):
            embedding = await self.create_embedding(chunk_text)

            chunk = DocumentChunk(
                doc_id=doc_id,
                chunk_index=i,
                file_path=file_path,
                doc_title=title,
                section_header=None,  # No section header detection
                chunk_text=chunk_text,  # Used for embedding, not stored in Redis
                chunk_vector=embedding,
                start_line=start_line,
                end_line=end_line,
                metadata={"source_type": source.source_type, "file_path": file_path},
            )
            chunks.append(chunk)

        document = Document(
            doc_id=doc_id,
            title=title,
            doc_type=doc_type,
            source=source,
            chunks=chunks,
            total_chunks=len(chunks),
            metadata={"file_path": file_path},
        )
        return document

    def _get_chunk_text_from_file(self, file_path: str, start_line: int, end_line: int) -> str:
        """Retrieve chunk text from file using line numbers.
        
        Args:
            file_path: Path to the file
            start_line: Starting line number (1-indexed)
            end_line: Ending line number (1-indexed, inclusive)
        
        Returns:
            Text content from the specified lines
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                # Convert to 0-indexed and extract lines
                start_idx = max(0, start_line - 1)
                end_idx = min(len(lines), end_line)
                chunk_lines = lines[start_idx:end_idx]
                return ''.join(chunk_lines).strip()
        except Exception as e:
            logger.error(f"Error reading chunk text from {file_path}: {str(e)}")
            return ""
    
    async def store_document(self, document: Document) -> bool:
        """Store fields in Redis index: doc_id, file_path, chunk_vector, start_line, end_line.
        
        Note: chunk_text is NOT stored - it will be retrieved from file using line numbers.
        """
        try:
            for chunk in document.chunks:
                chunk_data = {
                    "doc_id": chunk.doc_id,
                    "file_path": chunk.file_path,
                    "start_line": str(chunk.start_line),
                    "end_line": str(chunk.end_line),
                    "chunk_vector": np.array(chunk.chunk_vector, dtype=np.float32).tobytes(),
                }
                key = f"doc_chunk:{chunk.doc_id}:{chunk.chunk_index}"
                self.redis.hset(key, mapping=chunk_data)
            logger.info(
                f"Stored document {document.doc_id} with {len(document.chunks)} chunks"
            )
            return True
        except Exception as e:
            logger.error(f"Error storing document {document.doc_id}: {str(e)}")
            return False

    async def search_documents(self, query: str, limit: int = None) -> DocSearchResponse:
        """Search for relevant document chunks via Redis KNN on chunk_vector."""
        try:
            limit = limit or self.config.max_search_results
            query_embedding = await self.create_embedding(query)

            search_query = (
                Query(f"*=>[KNN {limit} @chunk_vector $vec as score]")
                .sort_by("score")
                .return_fields("file_path", "start_line", "end_line", "doc_id", "score")
                .dialect(2)
            )
            params = {"vec": np.array(query_embedding, dtype=np.float32).tobytes()}
            results = self.redis.ft("docs_index").search(search_query, params)

            search_results: List[DocSearchResult] = []
            for doc in results.docs:
                similarity_score = 1 - float(doc.score)
                if similarity_score >= self.config.similarity_threshold:
                    file_path = getattr(doc, "file_path", "")
                    start_line = int(getattr(doc, "start_line", "1"))
                    end_line = int(getattr(doc, "end_line", "1"))
                    doc_id = getattr(doc, "doc_id", "")
                    
                    # Extract chunk_index from Redis key if available
                    chunk_index = 0
                    if hasattr(doc, 'id'):
                        # Key format: doc_chunk:{doc_id}:{chunk_index}
                        key_parts = doc.id.split(':')
                        if len(key_parts) >= 3:
                            try:
                                chunk_index = int(key_parts[2])
                            except ValueError:
                                pass
                    
                    # Retrieve chunk text from file
                    chunk_text = self._get_chunk_text_from_file(file_path, start_line, end_line)
                    
                    search_results.append(
                        DocSearchResult(
                            doc_id=doc_id,
                            file_path=file_path,
                            doc_title="",
                            chunk_index=chunk_index,
                            chunk_text=chunk_text,
                            section_header=None,
                            similarity_score=similarity_score,
                        )
                    )

            suggestions = self._generate_search_suggestions(query, search_results)
            return DocSearchResponse(
                query=query,
                results=search_results,
                total_results=len(search_results),
                search_time_ms=0.0,
                suggestions=suggestions,
            )
        except Exception as e:
            logger.error(f"Error searching documents: {str(e)}")
            raise

    def _generate_search_suggestions(
        self, query: str, results: List[DocSearchResult]
    ) -> List[str]:
        suggestions: List[str] = []
        if not results:
            return ["Try different keywords or check if documents are indexed"]
        # Group by file and provide simple relevance suggestion
        grouped: Dict[str, List[DocSearchResult]] = {}
        for r in results:
            grouped.setdefault(r.file_path, []).append(r)
        for file_path, group in list(grouped.items())[:3]:
            avg = sum(g.similarity_score for g in group) / len(group)
            suggestions.append(f"Review {file_path} (relevance: {avg:.2f})")
        return suggestions

    async def analyze_change_impact(
        self, change_summary: str, source: str = "manual"
    ) -> ChangeAnalysis:
        try:
            search_response = await self.search_documents(change_summary)
            change_id = hashlib.md5(
                f"{source}:{change_summary}:{datetime.now()}".encode()
            ).hexdigest()
            analysis = ChangeAnalysis(
                change_id=change_id,
                source=source,
                event_type="change_analysis",
                title=f"Change Analysis: {change_summary[:50]}...",
                description=change_summary,
                changes_summary=change_summary,
                affected_docs=search_response.results,
                priority=self._determine_priority(search_response.results),
            )
            if self.config.auto_suggest_updates:
                analysis.suggested_updates = await self._generate_update_suggestions(
                    change_summary, search_response.results
                )
            return analysis
        except Exception as e:
            logger.error(f"Error analyzing change impact: {str(e)}")
            raise

    def _determine_priority(self, results: List[DocSearchResult]) -> str:
        if not results:
            return "low"
        avg = sum(r.similarity_score for r in results) / len(results)
        if avg >= 0.9:
            return "high"
        if avg >= 0.7:
            return "medium"
        return "low"

    async def _generate_update_suggestions(
        self, change_summary: str, results: List[DocSearchResult]
    ) -> List[str]:
        suggestions: List[str] = []
        for r in results[:3]:
            suggestions.append(
                f"Update {r.file_path} - Section: {r.section_header or 'General'}"
            )
        return suggestions

    async def get_document_chunks(self, doc_id: str) -> List[DocumentChunk]:
        """Fetch all chunks for a document from Redis by doc_id."""
        try:
            chunks: List[DocumentChunk] = []
            # Scan for all keys matching the doc_id pattern
            pattern = f"doc_chunk:{doc_id}:*"
            cursor = 0
            while True:
                cursor, keys = self.redis.scan(cursor, match=pattern, count=100)
                for key in keys:
                    chunk_data = self.redis.hgetall(key)
                    if chunk_data:
                        file_path = chunk_data.get(b"file_path", b"").decode("utf-8")
                        start_line = int(chunk_data.get(b"start_line", b"1").decode("utf-8"))
                        end_line = int(chunk_data.get(b"end_line", b"1").decode("utf-8"))
                        
                        # Extract chunk_index from key (format: doc_chunk:{doc_id}:{chunk_index})
                        chunk_index_str = key.decode("utf-8").split(":")[-1]
                        chunk_index = int(chunk_index_str) if chunk_index_str.isdigit() else 0
                        
                        # Retrieve chunk text from file using line numbers
                        chunk_text = self._get_chunk_text_from_file(file_path, start_line, end_line)
                        
                        chunks.append(
                            DocumentChunk(
                                doc_id=doc_id,
                                chunk_index=chunk_index,
                                file_path=file_path,
                                doc_title="",  # We might need to store this separately
                                section_header=None,
                                chunk_text=chunk_text,
                                chunk_vector=None,  # Not needed for suggestions
                                start_line=start_line,
                                end_line=end_line,
                            )
                        )
                if cursor == 0:
                    break
            
            # Sort by chunk_index
            chunks.sort(key=lambda x: x.chunk_index)
            return chunks
        except Exception as e:
            logger.error(f"Error fetching chunks for doc_id {doc_id}: {str(e)}")
            return []

    async def generate_suggestions_for_chunk(
        self, chunk_text: str, change_summary: str
    ) -> List[str]:
        """Generate LLM-based suggestions for a document chunk given a change summary."""
        try:
            import openai

            client = openai.AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            
            prompt = f"""You are a technical documentation assistant. Given a change summary and a document chunk, suggest specific updates needed for this chunk.

Change Summary:
{change_summary}

Document Chunk:
{chunk_text[:3000]}

Provide 3-5 specific, actionable suggestions for updating this chunk based on the change summary. Focus on:
1. What content needs to be updated
2. What information might be outdated
3. What new information should be added
4. Any code examples or API references that need updating

IMPORTANT: 
- ONLY return suggestions if you are sure that the change summary is strongly related to the chunk otherwise return an empty list.

Format your response as a bulleted list of specific suggestions."""

            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a helpful assistant that provides specific, actionable suggestions for updating technical documentation.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=500,
            )

            suggestions_text = response.choices[0].message.content.strip()
            # Parse suggestions (split by bullet points or new lines)
            suggestions = [
                s.strip()
                for s in suggestions_text.split("\n")
                if s.strip() and (s.strip().startswith("-") or s.strip().startswith("*") or s.strip()[0].isupper())
            ]
            
            # If parsing failed, return the raw text as a single suggestion
            if not suggestions:
                suggestions = [suggestions_text]
            
            return suggestions[:5]  # Limit to 5 suggestions
        except Exception as e:
            logger.error(f"Error generating LLM suggestions: {str(e)}")
            return [
                f"Error generating suggestions: {str(e)}. Review section related to: {change_summary[:50]}..."
            ]

    async def filter_and_prioritize_suggestions_across_docs(
        self, change_summary: str, all_doc_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Use LLM to filter and prioritize suggestions across ALL documents based on relevance."""
        try:
            import openai

            # Build context with all suggestions from all documents
            all_suggestions_with_context = []
            for doc_result in all_doc_results:
                if "error" in doc_result or not doc_result.get("chunk_details"):
                    continue
                
                doc_id = doc_result.get("doc_id", "unknown")
                file_path = doc_result.get("file_path", "unknown")
                
                for chunk_detail in doc_result.get("chunk_details", []):
                    chunk_idx = chunk_detail.get("chunk_index", 0)
                    chunk_preview = chunk_detail.get("chunk_preview", "")
                    for suggestion in chunk_detail.get("suggestions", []):
                        all_suggestions_with_context.append({
                            "doc_id": doc_id,
                            "file_path": file_path,
                            "chunk_index": chunk_idx,
                            "chunk_preview": chunk_preview,
                            "suggestion": suggestion,
                        })

            if not all_suggestions_with_context:
                return []

            # Check token count to handle context window limits
            # Use tokenizer to estimate token count
            suggestions_text = "\n".join(
                [
                    f"[Doc: {item['file_path']} | Chunk {item['chunk_index']}] {item['suggestion']}"
                    for item in all_suggestions_with_context
                ]
            )
            
            prompt_base = f"""You are reviewing documentation update suggestions across multiple documents. Given a change summary and suggestions from multiple documents, identify which documents and suggestions are:
1. MOST CRITICAL - Absolutely necessary based on the change summary
2. LOGICALLY SOUND - Make logical sense in the context of the change
3. ACTIONABLE - Specific and implementable

Change Summary:
{change_summary}

All Suggestions from All Documents:
{suggestions_text}

Your task:
- Review ALL suggestions across ALL documents
- Determine which documents actually need changes (not all documents may need updates)
- Filter out suggestions that:
  * Are not directly related to the change summary
  * Are overly generic or vague
  * Don't logically follow from the change
  * Are redundant or duplicate other suggestions
- Prioritize suggestions that:
  * Directly address the change described in the summary
  * Are specific and actionable
  * Would cause incorrect information if not implemented
- Focus on documents where changes are MOST needed - not every document may need updates

Return ONLY the suggestions (numbered) that pass the filter, in order of priority. 
Format: Return a numbered list of the suggestions exactly as they appear above (including the [Doc: ... | Chunk X] prefix), one per line.
If no suggestions are truly needed across any documents, return "NONE"."""

            # Estimate tokens
            prompt_tokens = len(self.tokenizer.encode(prompt_base))
            MAX_TOKENS = 8000  # Leave room for response
            
            # If prompt is too long, use summary approach
            if prompt_tokens > MAX_TOKENS:
                # Create summaries per document
                doc_summaries = []
                for doc_result in all_doc_results:
                    if "error" in doc_result or not doc_result.get("chunk_details"):
                        continue
                    doc_id = doc_result.get("doc_id", "unknown")
                    file_path = doc_result.get("file_path", "unknown")
                    suggestions_count = sum(
                        len(chunk.get("suggestions", []))
                        for chunk in doc_result.get("chunk_details", [])
                    )
                    # Create a summary of suggestions
                    suggestion_summary = "; ".join(
                        [
                            f"{chunk.get('chunk_index', 0)}: {', '.join(chunk.get('suggestions', [])[:2])}"
                            for chunk in doc_result.get("chunk_details", [])[:3]
                        ]
                    )
                    doc_summaries.append(
                        f"[Doc: {file_path}] {suggestions_count} suggestions: {suggestion_summary[:300]}..."
                    )
                
                # First pass: LLM selects which documents need changes
                summary_prompt = f"""Given a change summary and document summaries, identify which documents actually need updates.

Change Summary:
{change_summary}

Document Summaries:
{chr(10).join(doc_summaries)}

Return the file paths of documents that need changes (one per line). If none, return "NONE"."""
                
                client = openai.AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
                summary_response = await client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[
                        {
                            "role": "system",
                            "content": "You are a technical documentation reviewer that identifies which documents need updates based on change summaries.",
                        },
                        {"role": "user", "content": summary_prompt},
                    ],
                    temperature=0.2,
                    max_tokens=500,
                )
                
                selected_files = summary_response.choices[0].message.content.strip()
                if selected_files.upper() == "NONE" or not selected_files:
                    return []
                
                # Filter to only selected documents
                selected_file_paths = [
                    line.strip() for line in selected_files.split("\n") if line.strip()
                ]
                filtered_docs = [
                    doc for doc in all_doc_results
                    if doc.get("file_path") in selected_file_paths
                ]
                
                # Now do detailed filtering on selected docs
                if not filtered_docs:
                    return []
                
                # Rebuild suggestions text for selected docs only
                suggestions_text = "\n".join(
                    [
                        f"[Doc: {item['file_path']} | Chunk {item['chunk_index']}] {item['suggestion']}"
                        for doc_result in filtered_docs
                        for chunk_detail in doc_result.get("chunk_details", [])
                        for item in [
                            {
                                "file_path": doc_result.get("file_path", "unknown"),
                                "chunk_index": chunk_detail.get("chunk_index", 0),
                                "suggestion": suggestion,
                            }
                            for suggestion in chunk_detail.get("suggestions", [])
                        ]
                    ]
                )
                
                prompt = f"""You are reviewing documentation update suggestions. Given a change summary and suggestions from selected documents, identify which suggestions are most critical.

Change Summary:
{change_summary}

Suggestions from Selected Documents:
{suggestions_text}

Return ONLY the suggestions (numbered) that pass the filter, in order of priority. 
Format: Return a numbered list of the suggestions exactly as they appear above (including the [Doc: ... | Chunk X] prefix), one per line.
If no suggestions are truly needed, return "NONE"."""
            else:
                prompt = prompt_base

            client = openai.AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a technical documentation reviewer that filters and prioritizes update suggestions across multiple documents based on relevance and logical necessity.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=2000,
            )

            filtered_text = response.choices[0].message.content.strip()

            if filtered_text.upper() == "NONE" or not filtered_text:
                return []

            # Parse filtered suggestions and map them back to documents
            filtered_suggestions = [
                line.strip()
                for line in filtered_text.split("\n")
                if line.strip() and (
                    line.strip()[0].isdigit() or 
                    line.strip().startswith("[Doc:") or
                    "| Chunk" in line
                )
            ]

            # Extract suggestions and map them back to doc/chunk details
            filtered_doc_results: Dict[str, Dict[int, List[str]]] = {}
            for line in filtered_suggestions:
                # Parse format: [Doc: file_path | Chunk X] suggestion text
                if "[Doc:" in line and "| Chunk" in line:
                    try:
                        # Extract file path
                        file_path = line.split("[Doc: ")[1].split(" | Chunk")[0].strip()
                        # Extract chunk index
                        chunk_part = line.split("| Chunk ")[1].split("]")[0].strip()
                        chunk_idx = int(chunk_part) if chunk_part.isdigit() else 0
                        # Extract suggestion text
                        suggestion_text = "] ".join(line.split("] ")[1:]).strip()
                        
                        if file_path not in filtered_doc_results:
                            filtered_doc_results[file_path] = {}
                        if chunk_idx not in filtered_doc_results[file_path]:
                            filtered_doc_results[file_path][chunk_idx] = []
                        filtered_doc_results[file_path][chunk_idx].append(suggestion_text)
                    except (ValueError, IndexError) as e:
                        # If parsing fails, try to match by suggestion text
                        for item in all_suggestions_with_context:
                            if item["suggestion"] in line:
                                file_path = item["file_path"]
                                chunk_idx = item["chunk_index"]
                                if file_path not in filtered_doc_results:
                                    filtered_doc_results[file_path] = {}
                                if chunk_idx not in filtered_doc_results[file_path]:
                                    filtered_doc_results[file_path][chunk_idx] = []
                                filtered_doc_results[file_path][chunk_idx].append(item["suggestion"])

            # Build filtered results
            filtered_results = []
            for doc_result in all_doc_results:
                file_path = doc_result.get("file_path", "")
                if file_path in filtered_doc_results:
                    # Filter chunk_details for this doc
                    filtered_chunk_details = []
                    for chunk_detail in doc_result.get("chunk_details", []):
                        chunk_idx = chunk_detail.get("chunk_index", 0)
                        if chunk_idx in filtered_doc_results[file_path]:
                            filtered_chunk_details.append({
                                **chunk_detail,
                                "suggestions": filtered_doc_results[file_path][chunk_idx],
                            })
                    
                    if filtered_chunk_details:
                        filtered_results.append({
                            **doc_result,
                            "chunk_details": filtered_chunk_details,
                            "suggestions": [
                                s for chunk in filtered_chunk_details
                                for s in chunk.get("suggestions", [])
                            ],
                        })

            return filtered_results

        except Exception as e:
            logger.error(f"Error filtering suggestions across docs: {str(e)}")
            # Return original if filtering fails
            return all_doc_results

    async def generate_changed_texts_for_chunk_ids(
        self, chunk_specs: List[Dict[str, Any]], change_summary: str
    ) -> Dict[str, Any]:
        """Generate changed texts for chunks specified by doc_id and chunk_index.
        
        Args:
            chunk_specs: List of dicts with 'doc_id' and 'chunk_index' keys
            change_summary: Summary of the change that needs to be applied
        
        Returns:
            Dict with file_path as key and list of changed chunks as value
        """
        # Fetch all chunks in parallel
        chunk_results = await asyncio.gather(
            *[
                self.get_chunk_by_index(spec["doc_id"], spec["chunk_index"])
                for spec in chunk_specs
            ],
            return_exceptions=True,
        )
        
        # Filter out None and exceptions
        chunks = []
        for i, chunk_result in enumerate(chunk_results):
            if isinstance(chunk_result, Exception):
                logger.error(
                    f"Error fetching chunk {chunk_specs[i]}: {str(chunk_result)}"
                )
                continue
            if chunk_result:
                chunks.append(chunk_result)
        
        if not chunks:
            return {"error": "No chunks found for the specified chunk IDs"}
        
        # Group by file and generate changed texts
        return await self.generate_changed_texts_for_chunks(chunks, change_summary)
    
    async def generate_changed_texts_for_chunks(
        self, chunks: List[DocumentChunk], change_summary: str
    ) -> Dict[str, Any]:
        """Generate changed chunk texts by grouping chunks by file and making one LLM call per file.
        
        Args:
            chunks: List of DocumentChunk objects from potentially different files
            change_summary: Summary of the change that needs to be applied
        
        Returns:
            Dict with file_path as key and list of changed texts (one per chunk) as value
        """
        if not chunks:
            return {}
        
        # Group chunks by file_path
        chunks_by_file: Dict[str, List[DocumentChunk]] = {}
        for chunk in chunks:
            file_path = chunk.file_path
            if file_path not in chunks_by_file:
                chunks_by_file[file_path] = []
            chunks_by_file[file_path].append(chunk)
        
        # Sort chunks by chunk_index within each file
        for file_path in chunks_by_file:
            chunks_by_file[file_path].sort(key=lambda x: x.chunk_index)
        
        # Process each file's chunks together
        results: Dict[str, Any] = {}
        
        for file_path, file_chunks in chunks_by_file.items():
            try:
                changed_texts = await self._generate_changed_texts_for_file_chunks(
                    file_chunks, change_summary
                )
                results[file_path] = {
                    "chunks": [
                        {
                            "chunk_index": chunk.chunk_index,
                            "start_line": chunk.start_line,
                            "end_line": chunk.end_line,
                            "original_text": chunk.chunk_text,
                            "changed_text": changed_texts[i] if i < len(changed_texts) else "",
                        }
                        for i, chunk in enumerate(file_chunks)
                    ],
                    "total_chunks": len(file_chunks),
                }
            except Exception as e:
                logger.error(f"Error generating changed texts for file {file_path}: {str(e)}")
                results[file_path] = {
                    "error": str(e),
                    "chunks": [],
                }
        
        return results
    
    async def _generate_changed_texts_for_file_chunks(
        self, chunks: List[DocumentChunk], change_summary: str
    ) -> List[str]:
        """Generate changed texts for all chunks of a single file in one LLM call.
        
        Returns a list of changed texts (one per chunk), empty string if no change needed.
        """
        try:
            import openai
            import json
            
            client = openai.AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            
            # Prepare chunks data for LLM
            chunks_data = []
            for i, chunk in enumerate(chunks):
                chunks_data.append({
                    "chunk_index": chunk.chunk_index,
                    "text": chunk.chunk_text,
                })
            
            prompt = f"""You are a technical documentation assistant. Your task is to update documentation chunks based on a given change summary.

Change Summary:
{change_summary}

Document Chunks (JSON array):
{json.dumps(chunks_data, indent=2)}

CRITICAL INSTRUCTIONS FOR PLACEMENT OF CHANGES:
1. **Section-Aware Updates**: Analyze the change summary and identify what type of information needs to be added/updated. Then place changes in the APPROPRIATE sections that match the content type:
   - **Rate limits, quotas, or throttling** → Update sections about "Rate limit", "Resource information", or similar tables/sections
   - **Error codes or error responses** → Update sections titled "Error codes", "Error code", "Error responses", or error code tables
   - **Configuration settings or parameters** → Update sections about configuration, prerequisites, setup, or parameters (ONLY if the change summary explicitly requires adding to those sections)
   - **API behavior, functionality, or features** → Update sections describing API functionality, request/response, behavior, or feature descriptions
   - **Request/response parameters** → Update sections about request body, response body, parameters, or schema definitions
   - **Authentication or security** → Update sections about authentication, authorization, security, or credentials
   - **Examples or use cases** → Update sections with examples, use cases, or sample code

2. **Match Existing Structure**: 
   - Identify the semantic meaning of the change summary and find the corresponding section in the documentation
   - If a chunk contains a table row or section that matches the change topic → update that specific row/section
   - If a chunk contains a section header that matches the change topic → add/update content within that section
   - Maintain consistency with existing documentation patterns and formatting
   - Do NOT add information to unrelated sections (e.g., don't add configuration details to prerequisites unless explicitly required)

3. **Update Rules**:
   - Return a JSON array with exactly {len(chunks)} elements — one for each chunk, in the same order.
   - For each chunk:
     * If it needs updates based on the change summary → return the **updated text** for that chunk.
     * If no update is needed → return an **empty string ""**.
   - Only modify chunks that are **directly relevant** to the change summary.
   - **Preserve all formatting, markdown, and structure** of the original text unless an update is required.
   - Make the **minimum possible changes** - only add/modify what's necessary to address the change summary.
   - When adding new content, match the existing style, format, and tone of the documentation.

4. **Context Understanding**:
   - Read the change summary carefully to understand what needs to be documented
   - Identify all relevant sections that need updates (there may be multiple sections)
   - Ensure changes are placed logically and consistently with the document structure
   - If the change mentions specific error codes, configuration names, or technical terms, ensure they are added to the appropriate technical sections

5. Return **only** the JSON object with the updated_chunks array, with no explanations or extra text.

Example response:
{{
  "updated_chunks": ["updated text for chunk 0", "", "updated text for chunk 2"]
}}
"""

            response = await client.chat.completions.create(
                model="gpt-4o-mini-2024-07-18",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a technical documentation expert that updates API documentation. You understand documentation structure and intelligently place changes in the appropriate sections based on content type and semantic meaning. You analyze change summaries and match them to relevant sections (e.g., error information goes to error sections, configuration details go to configuration sections). You return only valid JSON arrays with updated chunks.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "chunk_updates",
                        "schema": {
                            "type": "object",
                            "properties": {
                                "updated_chunks": {
                                    "type": "array",
                                    "items": {
                                        "type": "string"
                                    },
                                    "minItems": len(chunks),
                                    "maxItems": len(chunks)
                                }
                            },
                            "required": ["updated_chunks"],
                            "additionalProperties": False
                        },
                        "strict": True
                    }
                },
                temperature=0.3,
            )
            
            # Parse the response
            response_text = response.choices[0].message.content.strip()
            
            # Parse JSON object and extract the array
            response_json = json.loads(response_text)
            changed_texts = response_json.get("updated_chunks", [])
            
            # Ensure we have the right number of elements
            if len(changed_texts) != len(chunks):
                logger.warning(
                    f"Expected {len(chunks)} changed texts, got {len(changed_texts)}. Padding with empty strings."
                )
                # Pad with empty strings if needed
                while len(changed_texts) < len(chunks):
                    changed_texts.append("")
                # Truncate if too many
                changed_texts = changed_texts[:len(chunks)]
            
            return changed_texts
            
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing LLM response as JSON: {str(e)}")
            logger.error(f"Response was: {response_text[:500]}")
            # Return all empty strings on parse error
            return [""] * len(chunks)
        except Exception as e:
            logger.error(f"Error generating changed texts for file chunks: {str(e)}")
            # Return all empty strings on error
            return [""] * len(chunks)

    async def generate_suggestions_for_doc(
        self, doc_id: str, change_summary: str
    ) -> Dict[str, Any]:
        """Generate suggestions for all chunks of a document (without filtering)."""
        try:
            chunks = await self.get_document_chunks(doc_id)
            if not chunks:
                return {
                    "doc_id": doc_id,
                    "error": f"No chunks found for document {doc_id}",
                    "suggestions": [],
                    "chunk_details": [],
                }

            # Generate suggestions for all chunks asynchronously
            chunk_suggestions = await asyncio.gather(
                *[
                    self.generate_suggestions_for_chunk(chunk.chunk_text, change_summary)
                    for chunk in chunks
                ],
                return_exceptions=True,
            )

            # Combine suggestions from all chunks
            all_suggestions: List[str] = []
            chunk_details: List[Dict[str, Any]] = []
            
            for i, (chunk, suggestions) in enumerate(zip(chunks, chunk_suggestions)):
                if isinstance(suggestions, Exception):
                    logger.error(
                        f"Error generating suggestions for chunk {i} of doc {doc_id}: {str(suggestions)}"
                    )
                    continue
                
                # Only add chunks that have suggestions
                if suggestions:
                    chunk_details.append(
                        {
                            "chunk_index": chunk.chunk_index,
                            "file_path": chunk.file_path,
                            "suggestions": suggestions,
                            "chunk_preview": chunk.chunk_text[:200] + "..." if len(chunk.chunk_text) > 200 else chunk.chunk_text,
                        }
                    )
                    all_suggestions.extend(suggestions)

            return {
                "doc_id": doc_id,
                "file_path": chunks[0].file_path if chunks else "",
                "total_chunks": len(chunks),
                "suggestions": all_suggestions,
                "chunk_details": chunk_details,
                "generated_at": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error(f"Error generating suggestions for doc {doc_id}: {str(e)}")
            return {
                "doc_id": doc_id,
                "error": str(e),
                "suggestions": [],
                "chunk_details": [],
            }

    async def get_chunk_by_index(self, doc_id: str, chunk_index: int) -> Optional[DocumentChunk]:
        """Fetch a specific chunk from Redis by doc_id and chunk_index."""
        try:
            key = f"doc_chunk:{doc_id}:{chunk_index}"
            chunk_data = self.redis.hgetall(key)
            
            if not chunk_data:
                return None
            
            file_path = chunk_data.get(b"file_path", b"").decode("utf-8")
            start_line = int(chunk_data.get(b"start_line", b"1").decode("utf-8"))
            end_line = int(chunk_data.get(b"end_line", b"1").decode("utf-8"))
            
            # Retrieve chunk text from file using line numbers
            chunk_text = self._get_chunk_text_from_file(file_path, start_line, end_line)
            
            return DocumentChunk(
                doc_id=doc_id,
                chunk_index=chunk_index,
                file_path=file_path,
                doc_title="",  # Not stored in chunk
                section_header=None,  # Not stored in chunk
                chunk_text=chunk_text,
                chunk_vector=None,  # Not needed
                start_line=start_line,
                end_line=end_line,
            )
        except Exception as e:
            logger.error(f"Error fetching chunk {chunk_index} for doc {doc_id}: {str(e)}")
            return None

    async def generate_exact_changes(
        self, doc_id: str, chunk_index: int, suggestions: List[str]
    ) -> DocumentChangeResponse:
        """Use LLM to generate exact changes (add, remove, replace) based on suggestions."""
        try:
            # Fetch the chunk from Redis
            chunk = await self.get_chunk_by_index(doc_id, chunk_index)
            if not chunk:
                raise ValueError(f"Chunk {chunk_index} not found for document {doc_id}")
            
            original_text = chunk.chunk_text
            
            # Use LLM to determine exact changes
            import openai
            import json
            
            client = openai.AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            
            suggestions_text = "\n".join([f"- {s}" for s in suggestions])
            
            prompt = f"""You are a technical documentation editor. Given a document chunk and a list of suggestions, determine the EXACT changes needed to implement those suggestions.

Document Chunk:
{original_text}

Suggestions:
{suggestions_text}

Your task is to identify specific text changes that need to be made. For each change, you need to specify:
1. The operation type: "add", "remove", or "replace"
2. The exact character indices (start_index and end_index) where the change should occur
3. The new text (for "add" or "replace" operations)
4. The old text being removed/replaced (for context)

IMPORTANT RULES:
- Use character indices (0-based) from the original text
- For "add": specify start_index where to insert, and new_text to insert
- For "remove": specify start_index and end_index of text to remove, and old_text for context
- For "replace": specify start_index and end_index of text to replace, old_text, and new_text
- Be precise with indices - they must match the exact text in the document
- Apply changes in order from end to start (to preserve indices), or provide the final updated text
- If no changes are needed, return an empty list

Return your response as a JSON object with this exact structure:
{{
  "changes": [
    {{
      "operation": "add|remove|replace",
      "start_index": <integer>,
      "end_index": <integer or null>,
      "new_text": "<string or null>",
      "old_text": "<string or null>"
    }}
  ],
  "updated_text": "<the complete updated text after applying all changes>"
}}

Only return the JSON object, no other text."""

            response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a precise technical documentation editor that provides exact character-level changes in JSON format.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=2000,
                response_format={"type": "json_object"},
            )
            
            response_text = response.choices[0].message.content.strip()
            
            # Parse JSON response
            try:
                result = json.loads(response_text)
            except json.JSONDecodeError:
                # Try to extract JSON from markdown code blocks if present
                if "```json" in response_text:
                    json_start = response_text.find("```json") + 7
                    json_end = response_text.find("```", json_start)
                    response_text = response_text[json_start:json_end].strip()
                elif "```" in response_text:
                    json_start = response_text.find("```") + 3
                    json_end = response_text.find("```", json_start)
                    response_text = response_text[json_start:json_end].strip()
                
                result = json.loads(response_text)
            
            # Convert to TextChangeOperation objects
            changes = [
                TextChangeOperation(
                    operation=change.get("operation", ""),
                    start_index=change.get("start_index", 0),
                    end_index=change.get("end_index"),
                    new_text=change.get("new_text"),
                    old_text=change.get("old_text"),
                )
                for change in result.get("changes", [])
            ]
            
            updated_text = result.get("updated_text")
            
            return DocumentChangeResponse(
                doc_id=doc_id,
                chunk_index=chunk_index,
                file_path=chunk.file_path,
                original_text=original_text,
                changes=changes,
                updated_text=updated_text,
            )
            
        except Exception as e:
            logger.error(f"Error generating exact changes: {str(e)}")
            raise



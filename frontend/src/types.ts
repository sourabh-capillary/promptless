// Type definitions for the Document Intelligence API

export interface SearchResult {
  doc_id: string;
  file_path: string;
  doc_title: string;
  chunk_index: number;
  chunk_text: string;
  section_header: string | null;
  similarity_score: number;
}

export interface SearchResponse {
  query: string;
  results: SearchResult[];
  total_results: number;
  search_time_ms: number;
  suggestions: string[];
}

export interface ChunkChange {
  chunk_index: number;
  start_line: number;
  end_line: number;
  original_text: string;
  changed_text: string;
}

export interface FileChanges {
  chunks: ChunkChange[];
  total_chunks: number;
}

export interface SuggestUpdatesResponse {
  change_summary: string;
  total_files: number;
  total_chunks: number;
  files_with_changes: number;
  results: Record<string, FileChanges>;
  generated_at: string;
}


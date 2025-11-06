import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { SearchResult } from '../types';
import './ChangeSummaryPage.css';

const API_BASE_URL = 'http://localhost:8000';

function ChangeSummaryPage() {
  const navigate = useNavigate();
  const [changeSummary, setChangeSummary] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [selectedChunks, setSelectedChunks] = useState<Set<string>>(new Set());

  const handleSearch = async () => {
    if (!changeSummary.trim()) {
      setError('Please enter a change summary');
      return;
    }

    setLoading(true);
    setError('');
    
    try {
      const response = await fetch(`${API_BASE_URL}/docs/search`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ query: changeSummary }),
      });

      if (!response.ok) {
        throw new Error('Failed to search documents');
      }

      const data = await response.json();
      setSearchResults(data.results || []);
      
      // Auto-select all chunks with similarity > 0.7
      const autoSelected = new Set<string>();
      data.results.forEach((result: SearchResult) => {
        if (result.similarity_score >= 0.7) {
          autoSelected.add(`doc_chunk:${result.doc_id}:${result.chunk_index}`);
        }
      });
      setSelectedChunks(autoSelected);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  const toggleChunk = (docId: string, chunkIndex: number) => {
    const chunkId = `doc_chunk:${docId}:${chunkIndex}`;
    const newSelected = new Set(selectedChunks);
    if (newSelected.has(chunkId)) {
      newSelected.delete(chunkId);
    } else {
      newSelected.add(chunkId);
    }
    setSelectedChunks(newSelected);
  };

  const handleGenerateUpdates = async () => {
    if (selectedChunks.size === 0) {
      setError('Please select at least one document chunk');
      return;
    }

    setLoading(true);
    setError('');

    try {
      const response = await fetch(`${API_BASE_URL}/docs/suggest-updates`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          chunk_ids: Array.from(selectedChunks),
          change_summary: changeSummary,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to generate updates');
      }

      const data = await response.json();
      
      // Navigate to review page with the data
      navigate('/review', { state: { changeSummary, updatesData: data } });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  const getSimilarityColor = (score: number) => {
    if (score >= 0.8) return '#10b981';
    if (score >= 0.6) return '#f59e0b';
    return '#6b7280';
  };

  return (
    <div className="change-summary-page">
      <div className="container">
        <header className="page-header">
          <h1>📝 Document Change Intelligence</h1>
          <p className="subtitle">Analyze change impact across your documentation</p>
        </header>

        <div className="search-section">
          <div className="input-group">
            <label htmlFor="changeSummary">Change Summary</label>
            <textarea
              id="changeSummary"
              className="change-input"
              placeholder="Describe the changes you've made (e.g., 'Updated OTP validation API to require email verification')"
              value={changeSummary}
              onChange={(e) => setChangeSummary(e.target.value)}
              rows={4}
              disabled={loading}
            />
          </div>

          <button 
            className="search-button" 
            onClick={handleSearch}
            disabled={loading || !changeSummary.trim()}
          >
            {loading && !searchResults.length ? (
              <>
                <span className="spinner"></span>
                Searching...
              </>
            ) : (
              <>
                🔍 Search Similar Documents
              </>
            )}
          </button>

          {error && (
            <div className="error-message">
              ⚠️ {error}
            </div>
          )}
        </div>

        {searchResults.length > 0 && (
          <div className="results-section">
            <div className="results-header">
              <h2>Found {searchResults.length} Similar Documents</h2>
              <p className="help-text">Select chunks to generate update suggestions</p>
            </div>

            <div className="results-list">
              {searchResults.map((result, index) => {
                const chunkId = `doc_chunk:${result.doc_id}:${result.chunk_index}`;
                const isSelected = selectedChunks.has(chunkId);
                
                return (
                  <div 
                    key={`${result.doc_id}-${result.chunk_index}`}
                    className={`result-card ${isSelected ? 'selected' : ''}`}
                    onClick={() => toggleChunk(result.doc_id, result.chunk_index)}
                  >
                    <div className="result-header">
                      <div className="checkbox-container">
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => {}}
                          className="chunk-checkbox"
                        />
                      </div>
                      <div className="result-info">
                        <div className="file-path">
                          📄 {result.file_path}
                        </div>
                        <div className="chunk-meta">
                          <span className="chunk-index">Chunk #{result.chunk_index}</span>
                          <span 
                            className="similarity-badge"
                            style={{ 
                              backgroundColor: `${getSimilarityColor(result.similarity_score)}20`,
                              color: getSimilarityColor(result.similarity_score),
                              border: `1px solid ${getSimilarityColor(result.similarity_score)}40`
                            }}
                          >
                            {(result.similarity_score * 100).toFixed(1)}% match
                          </span>
                        </div>
                      </div>
                    </div>
                    
                    <div className="chunk-preview">
                      {result.chunk_text.substring(0, 200)}
                      {result.chunk_text.length > 200 && '...'}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="actions-footer">
              <div className="selected-count">
                {selectedChunks.size} chunk{selectedChunks.size !== 1 ? 's' : ''} selected
              </div>
              <button 
                className="generate-button"
                onClick={handleGenerateUpdates}
                disabled={loading || selectedChunks.size === 0}
              >
                {loading && searchResults.length > 0 ? (
                  <>
                    <span className="spinner"></span>
                    Generating Updates...
                  </>
                ) : (
                  <>
                    ✨ Generate Update Suggestions
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default ChangeSummaryPage;


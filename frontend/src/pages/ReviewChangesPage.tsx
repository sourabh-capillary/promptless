import { useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import type { SuggestUpdatesResponse, ChunkChange } from '../types';
import './ReviewChangesPage.css';

interface LocationState {
  changeSummary: string;
  updatesData: SuggestUpdatesResponse;
}

function ReviewChangesPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const state = location.state as LocationState;

  const [activeTab, setActiveTab] = useState<'review' | 'triggers' | 'history'>('review');
  const [expandedFiles, setExpandedFiles] = useState<Set<string>>(new Set());

  if (!state || !state.updatesData) {
    return (
      <div className="review-page">
        <div className="container">
          <div className="error-state">
            <h2>No data available</h2>
            <p>Please start from the search page</p>
            <button className="back-button" onClick={() => navigate('/')}>
              Go Back
            </button>
          </div>
        </div>
      </div>
    );
  }

  const { changeSummary, updatesData } = state;
  const { results } = updatesData;

  const toggleFile = (filePath: string) => {
    const newExpanded = new Set(expandedFiles);
    if (newExpanded.has(filePath)) {
      newExpanded.delete(filePath);
    } else {
      newExpanded.add(filePath);
    }
    setExpandedFiles(newExpanded);
  };

  const renderDiff = (original: string, changed: string) => {
    if (!changed || changed === original) {
      return (
        <div className="no-changes">
          <span className="no-changes-icon">ℹ️</span>
          No changes suggested for this chunk
        </div>
      );
    }

    // Simple line-by-line diff
    const originalLines = original.split('\n');
    const changedLines = changed.split('\n');
    
    return (
      <div className="diff-view">
        <div className="diff-section removed">
          <div className="diff-header">Original</div>
          <pre className="diff-content">
            {originalLines.map((line, idx) => (
              <div key={`orig-${idx}`} className="diff-line">
                <span className="line-number">{idx + 1}</span>
                <span className="line-content">{line || ' '}</span>
              </div>
            ))}
          </pre>
        </div>
        <div className="diff-section added">
          <div className="diff-header">Suggested Change</div>
          <pre className="diff-content">
            {changedLines.map((line, idx) => (
              <div key={`changed-${idx}`} className="diff-line">
                <span className="line-number">{idx + 1}</span>
                <span className="line-content">{line || ' '}</span>
              </div>
            ))}
          </pre>
        </div>
      </div>
    );
  };

  const filesWithChanges = Object.entries(results).filter(([_, fileData]) => 
    fileData.chunks && fileData.chunks.some(chunk => chunk.changed_text)
  );

  return (
    <div className="review-page">
      <div className="container">
        <div className="review-header">
          <button className="back-link" onClick={() => navigate('/')}>
            ← Back to Search
          </button>
          
          <div className="header-content">
            <div className="title-section">
              <h1 className="review-title">{changeSummary}</h1>
              <span className="status-badge">Ready for Review</span>
            </div>
            
            <p className="review-description">
              Review suggested documentation updates based on your change summary. 
              The system has analyzed {updatesData.total_chunks} chunks across {updatesData.total_files} files 
              and found changes needed in {updatesData.files_with_changes} file(s).
            </p>
          </div>

          <div className="tabs">
            <button 
              className={`tab ${activeTab === 'review' ? 'active' : ''}`}
              onClick={() => setActiveTab('review')}
            >
              Review Suggestion
              <span className="tab-count">{filesWithChanges.length} files</span>
            </button>
            <button 
              className={`tab ${activeTab === 'triggers' ? 'active' : ''}`}
              onClick={() => setActiveTab('triggers')}
            >
              Triggers & Analysis
            </button>
            <button 
              className={`tab ${activeTab === 'history' ? 'active' : ''}`}
              onClick={() => setActiveTab('history')}
            >
              History & Collaboration
            </button>
          </div>

          <div className="action-buttons">
            <button className="btn btn-success">Open PR</button>
            <button className="btn btn-secondary">Request Changes ▾</button>
            <button className="btn btn-danger">Reject All</button>
          </div>
        </div>

        {activeTab === 'review' && (
          <div className="review-content">
            {filesWithChanges.length === 0 ? (
              <div className="no-changes-message">
                <div className="no-changes-icon-large">✅</div>
                <h2>No Changes Suggested</h2>
                <p>The AI analyzed all selected chunks and found no updates needed.</p>
              </div>
            ) : (
              <div className="files-list">
                {filesWithChanges.map(([filePath, fileData]) => {
                  const isExpanded = expandedFiles.has(filePath);
                  const chunksWithChanges = fileData.chunks.filter(chunk => chunk.changed_text);
                  
                  return (
                    <div key={filePath} className="file-card">
                      <div className="file-header" onClick={() => toggleFile(filePath)}>
                        <div className="file-info">
                          <span className="expand-icon">{isExpanded ? '▼' : '▶'}</span>
                          <span className="file-path">{filePath}</span>
                          <span className="changes-count">
                            {chunksWithChanges.length} chunk{chunksWithChanges.length !== 1 ? 's' : ''} with changes
                          </span>
                        </div>
                        <div className="file-actions">
                          <button className="btn-small btn-approve" onClick={(e) => e.stopPropagation()}>
                            Approve
                          </button>
                          <button className="btn-small btn-edit" onClick={(e) => e.stopPropagation()}>
                            Edit
                          </button>
                          <button className="btn-small btn-reject" onClick={(e) => e.stopPropagation()}>
                            Reject
                          </button>
                        </div>
                      </div>

                      {isExpanded && (
                        <div className="file-content">
                          {fileData.chunks.map((chunk: ChunkChange) => (
                            <div key={chunk.chunk_index} className="chunk-section">
                              <div className="chunk-header">
                                <h3>Chunk #{chunk.chunk_index}</h3>
                                <span className="line-range">
                                  Lines {chunk.start_line}-{chunk.end_line}
                                </span>
                                <div className="tags">
                                  {chunk.changed_text && (
                                    <span className="tag tag-suggestion">Promptless suggestions</span>
                                  )}
                                </div>
                              </div>
                              
                              {renderDiff(chunk.original_text, chunk.changed_text)}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {activeTab === 'triggers' && (
          <div className="tab-content">
            <div className="info-section">
              <h3>Change Analysis</h3>
              <div className="stats-grid">
                <div className="stat-card">
                  <div className="stat-value">{updatesData.total_files}</div>
                  <div className="stat-label">Total Files Analyzed</div>
                </div>
                <div className="stat-card">
                  <div className="stat-value">{updatesData.total_chunks}</div>
                  <div className="stat-label">Total Chunks Processed</div>
                </div>
                <div className="stat-card">
                  <div className="stat-value">{updatesData.files_with_changes}</div>
                  <div className="stat-label">Files with Changes</div>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'history' && (
          <div className="tab-content">
            <div className="info-section">
              <h3>Generation History</h3>
              <p>Generated at: {new Date(updatesData.generated_at).toLocaleString()}</p>
              <p className="change-summary-display">
                <strong>Change Summary:</strong> {changeSummary}
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default ReviewChangesPage;


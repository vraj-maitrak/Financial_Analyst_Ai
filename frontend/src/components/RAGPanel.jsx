import React, { useState, useEffect, useRef } from 'react';
import { ragQuery, ragStatus } from '../api';

/**
 * RAGPanel — Semantic Document Search UI
 * Shows a search bar, retrieved passages with source badges,
 * and an LLM-composed answer with confidence display.
 */

function SourceBadge({ source, type, relevance }) {
    const typeColor = {
        'text': '#7c3aed',
        'kpis': '#16a34a',
        'dataframe_summary': '#2563eb',
        'aggregation': '#ea580c',
    }[type] || '#6b7280';

    const pct = Math.round((relevance || 0) * 100);

    return (
        <div className="rag-source-badge">
            <span className="rag-source-icon">📄</span>
            <span className="rag-source-name" title={source}>{source}</span>
            <span className="rag-source-type" style={{ background: typeColor + '18', color: typeColor }}>
                {type?.replace('_', ' ') || 'text'}
            </span>
            <span className="rag-source-relevance">
                <span className="rag-relevance-bar" style={{ width: `${pct}%` }} />
                <span className="rag-relevance-label">{pct}%</span>
            </span>
        </div>
    );
}

function RAGPanel({ sessionId }) {
    const [query, setQuery] = useState('');
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState(null);
    const [status, setStatus] = useState(null);
    const [showSources, setShowSources] = useState(false);
    const [history, setHistory] = useState([]);
    const inputRef = useRef(null);

    const SAMPLE_QUERIES = [
        'What was the total revenue reported?',
        'What were the key findings in the Q3 report?',
        'What risks or opportunities were identified?',
        'What is the profit margin?',
        'What recommendations were made?',
        'What are the top product categories by sales?',
    ];

    // Fetch RAG status on mount / session change
    useEffect(() => {
        if (!sessionId) return;
        ragStatus(sessionId).then(s => setStatus(s));
    }, [sessionId]);

    const handleSearch = async (queryText) => {
        const q = queryText || query.trim();
        if (!q || loading) return;
        if (!sessionId) {
            setError('Please analyze data first to enable document search.');
            return;
        }
        setLoading(true);
        setError(null);
        setResult(null);
        setShowSources(false);

        try {
            const data = await ragQuery(q, sessionId, 5);
            if (data.status === 'success') {
                setResult(data);
                setHistory(prev => [{ query: q, answer: data.answer, ts: new Date() }, ...prev.slice(0, 9)]);
            } else {
                setError(data.message || 'No results found.');
            }
        } catch (err) {
            setError(err.message || 'Search failed');
        } finally {
            setLoading(false);
        }
    };

    const handleKeyPress = (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSearch();
        }
    };

    return (
        <div className="rag-panel" id="rag-panel">
            {/* Header */}
            <div className="rag-header">
                <div className="rag-header-left">
                    <span className="rag-header-icon">🔍</span>
                    <div>
                        <div className="rag-header-title">Document Search (RAG)</div>
                        <div className="rag-header-sub">
                            Semantic search across all uploaded documents
                        </div>
                    </div>
                </div>
                {status && (
                    <div className={`rag-status-pill ${status.ready ? 'rag-status-pill--ready' : 'rag-status-pill--empty'}`}>
                        <span className="rag-status-dot" />
                        {status.ready
                            ? `${status.chunks} chunks indexed`
                            : 'Not indexed'}
                    </div>
                )}
            </div>

            {/* Search Input */}
            <div className="rag-search-row">
                <div className="rag-input-wrap">
                    <span className="rag-input-icon">🔎</span>
                    <input
                        ref={inputRef}
                        type="text"
                        className="rag-input"
                        placeholder="Search across your documents… e.g. 'What were Q3 revenues?'"
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        onKeyPress={handleKeyPress}
                        disabled={loading}
                        id="rag-search-input"
                    />
                    {query && (
                        <button className="rag-clear-btn" onClick={() => setQuery('')}>✕</button>
                    )}
                </div>
                <button
                    className="rag-search-btn"
                    onClick={() => handleSearch()}
                    disabled={loading || !query.trim()}
                    id="rag-search-btn"
                >
                    {loading ? (
                        <span className="rag-spinner" />
                    ) : 'Search'}
                </button>
            </div>

            {/* Sample Queries */}
            {!result && !loading && (
                <div className="rag-sample-wrap">
                    <div className="rag-sample-label">💡 Try:</div>
                    <div className="rag-sample-pills">
                        {SAMPLE_QUERIES.map((q, i) => (
                            <button
                                key={i}
                                className="rag-sample-pill"
                                onClick={() => { setQuery(q); handleSearch(q); }}
                            >
                                {q}
                            </button>
                        ))}
                    </div>
                </div>
            )}

            {/* Loading skeleton */}
            {loading && (
                <div className="rag-loading">
                    <div className="rag-loading-bar" />
                    <div className="rag-loading-bar rag-loading-bar--short" />
                    <div className="rag-loading-text">Searching {status?.chunks || '?'} document chunks…</div>
                </div>
            )}

            {/* Error */}
            {error && !loading && (
                <div className="rag-error">
                    <span>⚠️</span> {error}
                </div>
            )}

            {/* Result */}
            {result && !loading && (
                <div className="rag-result">
                    {/* Answer */}
                    <div className="rag-answer-wrap">
                        <div className="rag-answer-label">
                            <span>🤖</span> AI Answer
                        </div>
                        <div className="rag-answer-text">
                            {result.answer}
                        </div>
                        <div className="rag-answer-meta">
                            Based on {result.sources?.length || 0} document excerpt{result.sources?.length !== 1 ? 's' : ''}
                            {result.chunks_indexed > 0 && ` · ${result.chunks_indexed} total chunks indexed`}
                        </div>
                    </div>

                    {/* Sources Toggle */}
                    {result.sources && result.sources.length > 0 && (
                        <>
                            <button
                                className="rag-sources-toggle"
                                onClick={() => setShowSources(s => !s)}
                            >
                                {showSources ? '▲ Hide' : '▼ Show'} source excerpts ({result.sources.length})
                            </button>

                            {showSources && (
                                <div className="rag-sources-list">
                                    {result.sources.map((src, i) => (
                                        <div key={i} className="rag-source-card">
                                            <SourceBadge
                                                source={src.source}
                                                type={src.type}
                                                relevance={src.relevance}
                                            />
                                            <div className="rag-excerpt">
                                                {src.excerpt}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </>
                    )}

                    {/* New search */}
                    <button
                        className="rag-new-search-btn"
                        onClick={() => { setResult(null); setQuery(''); inputRef.current?.focus(); }}
                    >
                        ＋ New Search
                    </button>
                </div>
            )}

            {/* History */}
            {history.length > 0 && !result && !loading && (
                <div className="rag-history">
                    <div className="rag-history-label">Recent Searches</div>
                    {history.map((h, i) => (
                        <div
                            key={i}
                            className="rag-history-item"
                            onClick={() => { setQuery(h.query); handleSearch(h.query); }}
                        >
                            <span className="rag-history-q">🔍 {h.query}</span>
                            <span className="rag-history-a">{h.answer?.slice(0, 80)}…</span>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}

export default RAGPanel;

import React, { useState } from 'react';
import FileUpload from './components/FileUpload';
import DashboardNavbar from './components/DashboardNavbar';
import GuidedDashboard from './components/GuidedDashboard';
import Chatbot from './components/Chatbot';
import DataPreview from './components/DataPreview';
import RAGPanel from './components/RAGPanel';
import { analyzeFiles, previewFiles, exportPDF } from './api';
import './dashboard-navbar.css';
import './rag-pdf.css';

/* ── Loading Skeleton Dashboard ── */
function SkeletonDashboard() {
    return (
        <div className="skeleton-dashboard">
            {/* KPI section */}
            <div>
                <div className="skeleton skeleton-section-title" />
                <div className="skeleton-kpi-grid">
                    {[...Array(4)].map((_, i) => (
                        <div key={i} className="skeleton skeleton-kpi-card" style={{ animationDelay: `${i * 0.1}s` }} />
                    ))}
                </div>
            </div>

            {/* Alerts section */}
            <div>
                <div className="skeleton skeleton-section-title" style={{ width: 160 }} />
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {[...Array(3)].map((_, i) => (
                        <div key={i} className="skeleton skeleton-alert" style={{ animationDelay: `${i * 0.12}s` }} />
                    ))}
                </div>
            </div>

            {/* Charts section */}
            <div>
                <div className="skeleton skeleton-section-title" style={{ width: 180 }} />
                <div className="skeleton-charts-row">
                    <div className="skeleton skeleton-chart" />
                    <div className="skeleton skeleton-chart" style={{ animationDelay: '0.15s' }} />
                </div>
            </div>

            {/* Executive Summary */}
            <div>
                <div className="skeleton skeleton-section-title" style={{ width: 220 }} />
                <div className="skeleton skeleton-text skeleton-text--wide" />
                <div className="skeleton skeleton-text skeleton-text--mid" style={{ animationDelay: '0.08s' }} />
                <div className="skeleton skeleton-text skeleton-text--short" style={{ animationDelay: '0.16s' }} />
            </div>
        </div>
    );
}

function App() {
    const [files, setFiles] = useState([]);
    const [loading, setLoading] = useState(false);
    const [previewing, setPreviewing] = useState(false);
    const [previewData, setPreviewData] = useState(null);
    const [results, setResults] = useState(null);
    const [error, setError] = useState(null);
    const [pdfExporting, setPdfExporting] = useState(false);
    const [pdfError, setPdfError] = useState(null);
    const [sidebarCollapsed, setSidebarCollapsed] = useState(
        () => localStorage.getItem('sidebarCollapsed') === 'true'
    );

    const handleFilesSelected = (selectedFiles) => {
        setFiles(selectedFiles);
        setResults(null);
        setPreviewData(null);
        setError(null);
    };

    // Step 1: Preview files before analysis
    const handlePreview = async () => {
        if (files.length === 0) { setError('Please select at least one file'); return; }
        setPreviewing(true);
        setError(null);
        try {
            const data = await previewFiles(files);
            setPreviewData(data);
        } catch (err) {
            setError(err.message || 'Preview failed');
        } finally {
            setPreviewing(false);
        }
    };

    // Step 2: Confirm preview → run full analysis
    const handleAnalyze = async () => {
        setLoading(true);
        setError(null);
        setPdfError(null);
        try {
            const data = await analyzeFiles(files);
            console.log('APP: RAW DATA FROM API:', data);
            if (!data.dashboard) console.warn('WARNING: data.dashboard is missing!');
            setResults(data);
            setPreviewData(null);
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    };

    const handleExportPDF = async () => {
        if (!results?.session_id) return;
        setPdfExporting(true);
        setPdfError(null);
        try {
            await exportPDF(results.session_id);
        } catch (err) {
            setPdfError(err.message || 'PDF export failed. Make sure reportlab is installed.');
        } finally {
            setPdfExporting(false);
        }
    };

    // Cancel preview → back to upload screen
    const handleCancelPreview = () => { setPreviewData(null); };

    return (
        <div className="app">
            <DashboardNavbar onCollapse={setSidebarCollapsed} hasData={!!results} />
            <main className={[
                'main-content',
                'main-content--has-nav',
                sidebarCollapsed ? 'main-content--sidebar-collapsed' : ''
            ].filter(Boolean).join(' ')}>
                <div className="container">
                    {/* Show upload section only when not loading and no results yet */}
                    {!loading && (
                        <>
                            <FileUpload onFilesSelected={handleFilesSelected} files={files} />
                            <div className="action-section">
                                <button
                                    className="analyze-btn analyze-btn--preview"
                                    onClick={handlePreview}
                                    disabled={previewing || loading || files.length === 0}
                                    title="Preview file schema before full analysis"
                                >
                                    {previewing ? (
                                        <><span className="spinner" />Parsing files...</>
                                    ) : '🔍 Preview Data'}
                                </button>
                                <button
                                    className="analyze-btn"
                                    onClick={handleAnalyze}
                                    disabled={loading || previewing || files.length === 0}
                                >
                                    {loading ? (
                                        <><span className="spinner" />Analyzing Data...</>
                                    ) : '⚡ Perform Auto-Analysis'}
                                </button>
                            </div>
                        </>
                    )}

                    {error && (
                        <div className="error-message">
                            <strong>Error:</strong> {error}
                        </div>
                    )}

                    {/* Skeleton shown while analysis is running */}
                    {loading && (
                        <div style={{ marginTop: 24 }}>
                            <div style={{
                                textAlign: 'center', marginBottom: 20,
                                color: 'var(--brand-600)', fontWeight: 600, fontSize: '1rem'
                            }}>
                                <span style={{ marginRight: 8 }}>✨</span>
                                Analysing your data — building dashboard...
                            </div>
                            <SkeletonDashboard />
                        </div>
                    )}

                    {results && !loading && (
                        <>
                            <GuidedDashboard data={results} />

                            {/* Post-analysis action bar */}
                            <div className="post-analysis-bar">
                                <button
                                    className="export-pdf-btn"
                                    onClick={handleExportPDF}
                                    disabled={pdfExporting}
                                    title="Download a PDF executive report of this analysis"
                                    id="export-pdf-btn"
                                >
                                    {pdfExporting ? (
                                        <><span className="spinner" /> Generating PDF…</>
                                    ) : '📄 Export PDF Report'}
                                </button>
                                {pdfError && (
                                    <div className="pdf-error-msg">{pdfError}</div>
                                )}
                            </div>

                            {/* RAG Document Search */}
                            <RAGPanel sessionId={results?.session_id} />
                        </>
                    )}

                    <Chatbot analysisData={results} sessionId={results?.session_id} />
                </div>
            </main>

            <footer className="footer">
                <p>Powered by Rev Groups</p>
            </footer>

            {/* Data Preview Modal */}
            {previewData && (
                <DataPreview
                    previewData={previewData}
                    onConfirm={handleAnalyze}
                    onCancel={handleCancelPreview}
                    loading={loading}
                />
            )}
        </div>
    );
}

export default App;

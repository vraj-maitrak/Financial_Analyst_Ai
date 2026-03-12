import React, { useState } from 'react';

/**
 * DataPreview — Schema Viewer & Data Quality Inspector
 * Shows column types, null counts, sample rows, quality score
 * before the user clicks "Perform Auto-Analysis".
 */

const TYPE_ICONS = { numeric: '🔢', text: '🔤', datetime: '📅' };
const TYPE_COLORS = { numeric: '#7c3aed', text: '#0d9488', datetime: '#ea580c' };

const QUALITY_COLORS = {
    Excellent: { bg: 'rgba(22,163,74,0.08)', border: 'rgba(22,163,74,0.2)', text: '#16a34a' },
    Good:      { bg: 'rgba(13,148,136,0.08)', border: 'rgba(13,148,136,0.2)', text: '#0d9488' },
    Fair:      { bg: 'rgba(234,179,8,0.08)',  border: 'rgba(234,179,8,0.2)',  text: '#ca8a04' },
    Poor:      { bg: 'rgba(220,38,38,0.08)',  border: 'rgba(220,38,38,0.2)',  text: '#dc2626' },
};

function QualityBadge({ label, score }) {
    const c = QUALITY_COLORS[label] || QUALITY_COLORS.Fair;
    return (
        <span style={{
            padding: '3px 12px', borderRadius: 20, fontSize: '0.75rem',
            fontWeight: 700, background: c.bg, border: `1px solid ${c.border}`,
            color: c.text, letterSpacing: '0.3px'
        }}>
            {label} · {score}%
        </span>
    );
}

function ColumnRow({ col, isSelected, onClick }) {
    const typeColor = TYPE_COLORS[col.type] || '#64748b';
    const nullBad = col.null_pct > 20;
    return (
        <div
            className={`dp-col-row${isSelected ? ' dp-col-row--selected' : ''}`}
            onClick={onClick}
            title="Click to see details"
        >
            <span className="dp-col-type-badge" style={{ background: typeColor + '18', color: typeColor }}>
                {TYPE_ICONS[col.type]} {col.type}
            </span>
            <span className="dp-col-name">{col.name}</span>
            <span className="dp-col-unique">{col.unique_count} unique</span>
            <span className="dp-col-null" style={{ color: nullBad ? '#dc2626' : '#94a3b8' }}>
                {nullBad ? '⚠️ ' : ''}{col.null_pct}% null
            </span>
            <span className="dp-col-sample">
                {col.sample_values?.slice(0, 2).join(', ')}
                {col.sample_values?.length > 2 ? '…' : ''}
            </span>
        </div>
    );
}

function ColumnDetail({ col }) {
    if (!col) return null;
    const typeColor = TYPE_COLORS[col.type] || '#64748b';
    return (
        <div className="dp-col-detail">
            <div className="dp-col-detail-header">
                <span className="dp-col-type-badge" style={{ background: typeColor + '18', color: typeColor }}>
                    {TYPE_ICONS[col.type]} {col.type}
                </span>
                <strong>{col.name}</strong>
                <code style={{ fontSize: '0.7rem', color: '#94a3b8', marginLeft: 'auto' }}>{col.dtype}</code>
            </div>
            <div className="dp-col-detail-grid">
                <div className="dp-stat"><span>Nulls</span><b style={{ color: col.null_pct > 20 ? '#dc2626' : '#16a34a' }}>{col.null_count} ({col.null_pct}%)</b></div>
                <div className="dp-stat"><span>Unique</span><b>{col.unique_count}</b></div>
                {col.min !== undefined && <div className="dp-stat"><span>Min</span><b>{col.min?.toLocaleString()}</b></div>}
                {col.max !== undefined && <div className="dp-stat"><span>Max</span><b>{col.max?.toLocaleString()}</b></div>}
                {col.mean !== undefined && <div className="dp-stat"><span>Mean</span><b>{col.mean?.toLocaleString()}</b></div>}
            </div>
            {col.top_values && col.top_values.length > 0 && (
                <div className="dp-top-values">
                    <div className="dp-sub-label">Top values</div>
                    {col.top_values.map((tv, i) => {
                        const maxCount = col.top_values[0].count;
                        return (
                            <div key={i} className="dp-tv-row">
                                <span className="dp-tv-label">{tv.value}</span>
                                <div className="dp-tv-track">
                                    <div className="dp-tv-fill" style={{ width: `${(tv.count / maxCount * 100).toFixed(0)}%`, background: typeColor }} />
                                </div>
                                <span className="dp-tv-count">{tv.count}</span>
                            </div>
                        );
                    })}
                </div>
            )}
            {col.sample_values && col.sample_values.length > 0 && (
                <div className="dp-samples">
                    <div className="dp-sub-label">Sample values</div>
                    <div className="dp-chips">
                        {col.sample_values.map((v, i) => (
                            <span key={i} className="dp-chip">{v}</span>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}

function SampleTable({ columns, rows }) {
    if (!rows || rows.length === 0) return null;
    return (
        <div className="dp-sample-table-wrap">
            <table className="dp-sample-table">
                <thead>
                    <tr>
                        {columns.map((c, i) => (
                            <th key={i} title={c.type}>
                                <span style={{ color: TYPE_COLORS[c.type], marginRight: 4 }}>{TYPE_ICONS[c.type]}</span>
                                {c.name}
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {rows.map((row, ri) => (
                        <tr key={ri}>
                            {columns.map((c, ci) => (
                                <td key={ci} style={{ color: row[c.name] === null || row[c.name] === '' ? '#94a3b8' : undefined }}>
                                    {row[c.name] === null ? '—' : String(row[c.name])}
                                </td>
                            ))}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}

function FilePreviewCard({ filename, info }) {
    const [selectedCol, setSelectedCol] = useState(null);
    const [tab, setTab] = useState('schema'); // 'schema' | 'sample'

    if (info.type === 'text') {
        return (
            <div className="dp-file-card">
                <div className="dp-file-header">
                    <span className="dp-file-icon">📄</span>
                    <div>
                        <div className="dp-file-name">{filename}</div>
                        <div className="dp-file-meta">{info.detected_type} · {info.word_count?.toLocaleString()} words</div>
                    </div>
                    <span className="dp-detected-badge">{info.detected_type}</span>
                </div>
                {info.extracted_kpis?.length > 0 && (
                    <div className="dp-kpi-chips">
                        <div className="dp-sub-label">Extracted KPIs</div>
                        <div className="dp-chips">
                            {info.extracted_kpis.map((k, i) => <span key={i} className="dp-chip dp-chip--kpi">{k}</span>)}
                        </div>
                    </div>
                )}
            </div>
        );
    }

    const { columns = [], sample_rows = [], total_rows, total_cols,
            detected_type, quality_label, quality_score, completeness_pct,
            duplicate_rows, date_range } = info;

    return (
        <div className="dp-file-card">
            {/* File Header */}
            <div className="dp-file-header">
                <span className="dp-file-icon">📊</span>
                <div style={{ flex: 1 }}>
                    <div className="dp-file-name">{filename}</div>
                    <div className="dp-file-meta">
                        {total_rows?.toLocaleString()} rows · {total_cols} columns
                        {date_range && ` · ${date_range.from} → ${date_range.to}`}
                    </div>
                </div>
                <span className="dp-detected-badge">{detected_type}</span>
            </div>

            {/* Quality Bar */}
            <div className="dp-quality-bar">
                <div className="dp-quality-left">
                    <QualityBadge label={quality_label} score={quality_score} />
                    <span className="dp-quality-stat">Completeness: <b>{completeness_pct}%</b></span>
                    {duplicate_rows > 0 && (
                        <span className="dp-quality-stat dp-quality-warn">⚠️ {duplicate_rows} duplicate rows</span>
                    )}
                </div>
                <div className="dp-quality-track">
                    <div className="dp-quality-fill" style={{
                        width: `${quality_score}%`,
                        background: quality_score >= 90 ? '#16a34a' : quality_score >= 75 ? '#0d9488' : quality_score >= 60 ? '#ca8a04' : '#dc2626'
                    }} />
                </div>
            </div>

            {/* Tab switcher */}
            <div className="dp-tabs">
                <button className={`dp-tab${tab === 'schema' ? ' dp-tab--active' : ''}`} onClick={() => setTab('schema')}>
                    🧱 Schema ({columns.length} cols)
                </button>
                <button className={`dp-tab${tab === 'sample' ? ' dp-tab--active' : ''}`} onClick={() => setTab('sample')}>
                    👁️ Sample Rows
                </button>
            </div>

            {/* Schema Tab */}
            {tab === 'schema' && (
                <div className="dp-schema-body">
                    <div className="dp-col-list">
                        <div className="dp-col-list-header">
                            <span>Type</span><span>Column</span><span>Unique</span><span>Nulls</span><span>Sample</span>
                        </div>
                        {columns.map((col, i) => (
                            <ColumnRow
                                key={i} col={col}
                                isSelected={selectedCol?.name === col.name}
                                onClick={() => setSelectedCol(selectedCol?.name === col.name ? null : col)}
                            />
                        ))}
                    </div>
                    {selectedCol && <ColumnDetail col={selectedCol} />}
                </div>
            )}

            {/* Sample Tab */}
            {tab === 'sample' && (
                <SampleTable columns={columns} rows={sample_rows} />
            )}
        </div>
    );
}

function DataPreview({ previewData, onConfirm, onCancel, loading }) {
    if (!previewData) return null;
    const entries = Object.entries(previewData.preview || {});

    return (
        <div className="dp-overlay">
            <div className="dp-modal">
                {/* Modal Header */}
                <div className="dp-modal-header">
                    <div>
                        <h2 className="dp-modal-title">📋 Data Preview</h2>
                        <p className="dp-modal-subtitle">
                            {previewData.file_count} file{previewData.file_count !== 1 ? 's' : ''} parsed — review before analysis
                        </p>
                    </div>
                    <button className="dp-close-btn" onClick={onCancel}>✕</button>
                </div>

                {/* File Cards */}
                <div className="dp-modal-body">
                    {entries.map(([fname, info]) => (
                        <FilePreviewCard key={fname} filename={fname} info={info} />
                    ))}
                </div>

                {/* Footer Actions */}
                <div className="dp-modal-footer">
                    <button className="dp-btn-cancel" onClick={onCancel}>← Go Back</button>
                    <button className="dp-btn-confirm" onClick={onConfirm} disabled={loading}>
                        {loading ? (
                            <><span className="dp-spinner" /> Analyzing...</>
                        ) : (
                            '🚀 Looks Good — Analyze Now'
                        )}
                    </button>
                </div>
            </div>
        </div>
    );
}

export default DataPreview;

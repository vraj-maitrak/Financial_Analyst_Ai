import React, { useState, useEffect, useRef } from 'react';
import { queryNLChart, getNLChartSuggestions } from '../api';

const CHART_COLORS = [
    '#7c3aed', '#2563eb', '#16a34a', '#ea580c', '#dc2626',
    '#8b5cf6', '#0891b2', '#ca8a04', '#be185d', '#4f46e5',
    '#059669', '#e11d48', '#7c2d12', '#1d4ed8', '#9333ea'
];

/* ─── Bar Chart (Horizontal) ─── */
function NLBarChart({ data, title, colors }) {
    const [hoveredIdx, setHoveredIdx] = useState(null);
    if (!data || !data.items || data.items.length === 0) return null;
    const C = colors || CHART_COLORS;
    const items = data.items;
    const maxVal = Math.max(...items.map(i => i.value));

    return (
        <div className="nlc-chart-box">
            <h4 className="nlc-chart-heading">{title}</h4>
            <div className="nlc-bar-list">
                {items.map((item, i) => {
                    const pct = maxVal > 0 ? (item.value / maxVal) * 100 : 0;
                    const isHovered = hoveredIdx === i;
                    return (
                        <div key={i} className="nlc-bar-row"
                            onMouseEnter={() => setHoveredIdx(i)}
                            onMouseLeave={() => setHoveredIdx(null)}>
                            <div className="nlc-bar-label" style={{ fontWeight: isHovered ? 700 : 500 }}>
                                {item.label}
                            </div>
                            <div className="nlc-bar-track">
                                <div className="nlc-bar-fill"
                                    style={{
                                        width: `${pct}%`,
                                        background: C[i % C.length],
                                        opacity: isHovered ? 1 : 0.82,
                                        transition: 'width 0.8s cubic-bezier(0.34, 1.56, 0.64, 1), opacity 0.2s'
                                    }} />
                            </div>
                            <div className="nlc-bar-value" style={{ fontWeight: isHovered ? 700 : 500 }}>
                                {item.formatted}
                                <span className="nlc-bar-pct">({item.percentage}%)</span>
                            </div>
                        </div>
                    );
                })}
            </div>
            <div className="nlc-chart-total">Total: {data.total_formatted}</div>
        </div>
    );
}

/* ─── Line Chart (Trend) ─── */
function NLLineChart({ data, title, colors }) {
    const [hoveredIdx, setHoveredIdx] = useState(null);
    if (!data || !data.items || data.items.length < 2) return null;
    const color = (colors || CHART_COLORS)[0];
    const items = data.items;
    const values = items.map(i => i.value);
    const labels = items.map(i => i.label);

    const W = 580, H = 240, PAD = 56;
    const plotW = W - PAD * 2;
    const plotH = H - PAD * 2;

    const minV = Math.min(...values) * 0.92;
    const maxV = Math.max(...values) * 1.08;
    const range = maxV - minV || 1;

    const points = values.map((v, i) => ({
        x: PAD + (i / Math.max(values.length - 1, 1)) * plotW,
        y: PAD + plotH - ((v - minV) / range) * plotH,
    }));

    const lineD = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x},${p.y}`).join(' ');
    const areaD = lineD + ` L${points[points.length - 1].x},${PAD + plotH} L${points[0].x},${PAD + plotH} Z`;
    const gradId = `nlc-grad-${title.replace(/\s/g, '')}`;

    return (
        <div className="nlc-chart-box">
            <h4 className="nlc-chart-heading">{title}</h4>
            <svg viewBox={`0 0 ${W} ${H}`} className="nlc-svg-line">
                <defs>
                    <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={color} stopOpacity="0.18" />
                        <stop offset="100%" stopColor={color} stopOpacity="0.01" />
                    </linearGradient>
                </defs>
                <path d={areaD} fill={`url(#${gradId})`}>
                    <animate attributeName="opacity" from="0" to="1" dur="0.7s" fill="freeze" />
                </path>
                <path d={lineD} fill="none" stroke={color} strokeWidth="2.5"
                    strokeLinecap="round" strokeLinejoin="round" opacity="0.9" />
                {hoveredIdx !== null && (
                    <line x1={points[hoveredIdx].x} y1={PAD}
                        x2={points[hoveredIdx].x} y2={PAD + plotH}
                        stroke={color} strokeWidth="1" strokeDasharray="4" opacity="0.3" />
                )}
                {points.map((p, i) => (
                    <g key={i}
                        onMouseEnter={() => setHoveredIdx(i)}
                        onMouseLeave={() => setHoveredIdx(null)}
                        style={{ cursor: 'pointer' }}>
                        <circle cx={p.x} cy={p.y} r="16" fill="transparent" />
                        {hoveredIdx === i && (
                            <circle cx={p.x} cy={p.y} r="12" fill={color} opacity="0.1" />
                        )}
                        <circle cx={p.x} cy={p.y}
                            r={hoveredIdx === i ? 6 : 4}
                            fill="white" stroke={color} strokeWidth="2.5"
                            style={{ transition: 'r 0.2s ease' }} />
                        <text x={p.x} y={PAD + plotH + 18} textAnchor="middle"
                            className="nlc-axis-label"
                            style={{ fontWeight: hoveredIdx === i ? 700 : 400 }}>
                            {labels[i]}
                        </text>
                        <text x={p.x} y={p.y - 14} textAnchor="middle"
                            className="nlc-dot-label"
                            style={{
                                opacity: hoveredIdx === i ? 1 : 0.5,
                                fontWeight: hoveredIdx === i ? 700 : 500,
                                fontSize: hoveredIdx === i ? '10px' : '8px',
                                transition: 'all 0.2s ease'
                            }}>
                            {items[i].formatted}
                        </text>
                    </g>
                ))}
            </svg>
        </div>
    );
}

/* ─── Pie Chart ─── */
function NLPieChart({ data, title, colors }) {
    const [hoveredIdx, setHoveredIdx] = useState(null);
    if (!data || !data.items || data.items.length === 0) return null;
    const C = colors || CHART_COLORS;
    const items = data.items;
    const total = items.reduce((s, i) => s + i.value, 0);
    const cx = 110, cy = 110, r = 85;
    let cumAngle = -90;

    const slices = items.map((item, i) => {
        const angle = (item.value / total) * 360;
        const startAngle = cumAngle;
        cumAngle += angle;
        const endAngle = cumAngle;
        const startRad = (startAngle * Math.PI) / 180;
        const endRad = (endAngle * Math.PI) / 180;
        const x1 = cx + r * Math.cos(startRad);
        const y1 = cy + r * Math.sin(startRad);
        const x2 = cx + r * Math.cos(endRad);
        const y2 = cy + r * Math.sin(endRad);
        const largeArc = angle > 180 ? 1 : 0;
        const d = `M ${cx} ${cy} L ${x1} ${y1} A ${r} ${r} 0 ${largeArc} 1 ${x2} ${y2} Z`;
        return { d, color: C[i % C.length], item, i };
    });

    return (
        <div className="nlc-chart-box">
            <h4 className="nlc-chart-heading">{title}</h4>
            <div className="nlc-pie-wrapper">
                <svg viewBox="0 0 220 220" width="180" height="180">
                    {slices.map(({ d, color, i }) => (
                        <path key={i} d={d} fill={color}
                            opacity={hoveredIdx === null || hoveredIdx === i ? 0.92 : 0.4}
                            onMouseEnter={() => setHoveredIdx(i)}
                            onMouseLeave={() => setHoveredIdx(null)}
                            style={{
                                transform: hoveredIdx === i ? 'scale(1.05)' : 'scale(1)',
                                transformOrigin: `${cx}px ${cy}px`,
                                transition: 'all 0.25s ease',
                                cursor: 'pointer',
                                filter: hoveredIdx === i ? 'drop-shadow(0 2px 8px rgba(0,0,0,0.2))' : 'none'
                            }}>
                            <title>{items[i].label}: {items[i].formatted} ({items[i].percentage}%)</title>
                        </path>
                    ))}
                </svg>
                <div className="nlc-pie-legend">
                    {items.map((item, i) => (
                        <div key={i} className="nlc-legend-row"
                            onMouseEnter={() => setHoveredIdx(i)}
                            onMouseLeave={() => setHoveredIdx(null)}
                            style={{
                                opacity: hoveredIdx === null || hoveredIdx === i ? 1 : 0.5,
                                transition: 'opacity 0.2s',
                                cursor: 'pointer',
                                fontWeight: hoveredIdx === i ? 600 : 400
                            }}>
                            <span className="nlc-legend-dot"
                                style={{ background: C[i % C.length] }} />
                            <span className="nlc-legend-label">{item.label}</span>
                            <span className="nlc-legend-val">{item.formatted} ({item.percentage}%)</span>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}

/* ─── Main Component ─── */
function NLChartExplorer({ sessionId, chartTheme }) {
    const [query, setQuery] = useState('');
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [errorMsg, setErrorMsg] = useState(null);
    const [suggestions, setSuggestions] = useState([]);
    const [history, setHistory] = useState([]);
    const inputRef = useRef(null);

    // Theme colors mapping
    const THEME_COLORS = {
        violet: CHART_COLORS,
        ocean:  ['#0d9488','#2563eb','#0891b2','#06b6d4','#1d4ed8','#0f766e'],
        sunset: ['#ea580c','#dc2626','#d97706','#b45309','#9f1239','#c2410c'],
        mono:   ['#374151','#6b7280','#9ca3af','#1f2937','#4b5563','#d1d5db'],
    };
    const activeColors = THEME_COLORS[chartTheme] || CHART_COLORS;

    // Fetch suggestions on mount
    useEffect(() => {
        if (sessionId) {
            getNLChartSuggestions(sessionId).then(data => {
                setSuggestions(data.suggestions || []);
            }).catch(() => {});
        }
    }, [sessionId]);

    const handleSubmit = async (q) => {
        const queryText = q || query;
        if (!queryText.trim() || !sessionId) return;

        setLoading(true);
        setResult(null);
        setErrorMsg(null);

        try {
            const res = await queryNLChart(queryText.trim(), sessionId);
            if (res.status === 'chart_not_possible') {
                // Show as inline toast, don't block
                setErrorMsg(res.reason || 'Unable to generate this chart from available data.');
                // Auto-clear after 4s
                setTimeout(() => setErrorMsg(null), 4000);
            } else {
                setResult(res);
            }
            setHistory(prev => [queryText.trim(), ...prev.filter(h => h !== queryText.trim())].slice(0, 8));
        } catch (err) {
            setErrorMsg(err.message || 'Something went wrong.');
            setTimeout(() => setErrorMsg(null), 4000);
        } finally {
            setLoading(false);
            setQuery('');
        }
    };

    const handleKeyDown = (e) => {
        if (e.key === 'Enter') handleSubmit();
    };

    const handleSuggestionClick = (s) => {
        setQuery(s);
        handleSubmit(s);
    };

    const renderChart = () => {
        if (!result || result.status !== 'success') return null;
        const { chart_data, chart_type, chart_title } = result;
        switch (chart_type) {
            case 'bar':  return <NLBarChart  data={chart_data} title={chart_title} colors={activeColors} />;
            case 'line': return <NLLineChart data={chart_data} title={chart_title} colors={activeColors} />;
            case 'pie':  return <NLPieChart  data={chart_data} title={chart_title} colors={activeColors} />;
            default:     return <NLBarChart  data={chart_data} title={chart_title} colors={activeColors} />;
        }
    };

    if (!sessionId) return null;

    return (
        <>
            {/* Input Area */}
            <div className="nlc-input-area">
                <div className="nlc-input-wrapper">
                    <span className="nlc-input-icon">📊</span>
                    <input
                        ref={inputRef}
                        type="text"
                        className="nlc-input"
                        placeholder="e.g. Show revenue by category, Show monthly trend..."
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        onKeyDown={handleKeyDown}
                        disabled={loading}
                        id="nl-chart-query-input"
                    />
                    <button
                        className="nlc-submit-btn"
                        onClick={() => handleSubmit()}
                        disabled={loading || !query.trim()}
                        id="nl-chart-submit-btn"
                    >
                        {loading ? <span className="nlc-spinner" /> : '→'}
                    </button>
                </div>
            </div>

            {/* Inline toast error — does NOT block anything */}
            {errorMsg && (
                <div className="nlc-toast-error">
                    <span>⚠️</span>
                    <span>{errorMsg}</span>
                    <button onClick={() => setErrorMsg(null)} className="nlc-toast-close">✕</button>
                </div>
            )}

            {/* Suggestion + History Chips — ALWAYS shown (even after chart) */}
            {suggestions.length > 0 && (
                <div className="nlc-suggestions">
                    <span className="nlc-suggestions-label">{result ? 'Try another:' : 'Try:'}</span>
                    {suggestions.map((s, i) => (
                        <button key={i} className="nlc-chip"
                            onClick={() => handleSuggestionClick(s)}>
                            {s}
                        </button>
                    ))}
                </div>
            )}

            {history.length > 0 && (
                <div className="nlc-history">
                    <span className="nlc-suggestions-label">Recent:</span>
                    {history.slice(0, 4).map((h, i) => (
                        <button key={i} className="nlc-chip nlc-chip-history"
                            onClick={() => handleSuggestionClick(h)}>
                            {h}
                        </button>
                    ))}
                </div>
            )}

            {/* Loading State */}
            {loading && (
                <div className="nlc-loading">
                    <div className="nlc-loading-bar" />
                    <span>Generating chart...</span>
                </div>
            )}

            {/* Success — Chart + Insight */}
            {result && result.status === 'success' && (
                <div className="nlc-result">
                    {renderChart()}

                    {result.insight_summary && (
                        <div className="nlc-insight">
                            <span className="nlc-insight-icon">💡</span>
                            <span className="nlc-insight-text">{result.insight_summary}</span>
                        </div>
                    )}

                    <div className="nlc-meta">
                        <span className="nlc-meta-tag">
                            {result.chart_type?.toUpperCase()} chart
                        </span>
                        <span className="nlc-meta-tag">
                            Metric: {result.metric}
                        </span>
                        <span className="nlc-meta-tag">
                            Dimension: {result.dimension}
                        </span>
                        {result.limit && (
                            <span className="nlc-meta-tag">Top {result.limit}</span>
                        )}
                    </div>
                </div>
            )}
        </>
    );
}

export default NLChartExplorer;

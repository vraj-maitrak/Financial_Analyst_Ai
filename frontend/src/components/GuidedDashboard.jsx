import React, { useState, useEffect, useRef, useCallback } from 'react';
import NLChartExplorer from './NLChartExplorer';

/**
 * GuidedDashboard — Premium Interactive Financial Dashboard
 * Interactive SVG Charts • Count-up KPIs • Hover Tooltips • Light Theme
 */

/* ─── Count-Up Hook ─── */
function useCountUp(target, duration = 1200, enabled = true) {
    const [value, setValue] = useState(0);
    const [done, setDone] = useState(false);
    const ref = useRef(null);

    useEffect(() => {
        if (!enabled || !target) { setDone(true); return; }
        const num = parseFloat(String(target).replace(/[^0-9.\-]/g, ''));
        if (isNaN(num)) { setDone(true); return; }

        setDone(false);
        let start = 0;
        const startTime = performance.now();

        const animate = (now) => {
            const elapsed = now - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            const current = start + (num - start) * eased;
            setValue(current);
            if (progress < 1) {
                ref.current = requestAnimationFrame(animate);
            } else {
                setDone(true);
            }
        };

        ref.current = requestAnimationFrame(animate);
        return () => ref.current && cancelAnimationFrame(ref.current);
    }, [target, duration, enabled]);

    return { value, done };
}

/* ─── Currency Formatters (only for mid-animation display) ─── */
function formatCurrencyShort(value) {
    const abs = Math.abs(value);
    const sign = value < 0 ? '-' : '';
    if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(1)}M`;
    if (abs >= 1e3) return `${sign}$${(abs / 1e3).toFixed(0)}K`;
    return `${sign}$${abs.toFixed(0)}`;
}

function formatAnimatedValue(value, formatted) {
    if (!formatted) return formatCurrencyShort(value);
    if (formatted.includes('%')) return `${value.toFixed(1)}%`;
    return formatCurrencyShort(value);
}

/* ─── Collapsible Section Hook ─── */
function useCollapse(sections) {
    const [collapsed, setCollapsed] = React.useState(() =>
        Object.fromEntries(sections.map(s => [s, true]))
    );
    const toggle = (id) => setCollapsed(prev => ({ ...prev, [id]: !prev[id] }));
    return [collapsed, toggle];
}

/* ─── Collapsible Section Wrapper ─── */
function Section({ id, icon, title, children, collapsed, onToggle, extra }) {
    return (
        <section className={`fd-section ${collapsed ? 'fd-section--collapsed' : ''}`} id={id}>
            <h3 className="fd-section-title" onClick={() => onToggle(id)}>
                <span className="fd-icon">{icon}</span>
                {title}
                {extra && <span onClick={e => e.stopPropagation()}>{extra}</span>}
                <button className="fd-collapse-btn" onClick={e => { e.stopPropagation(); onToggle(id); }} title={collapsed ? 'Expand section' : 'Collapse section'}>
                    <span className="fd-collapse-arrow">▾</span>
                </button>
            </h3>
            {!collapsed && <div className="fd-section-body">{children}</div>}
        </section>
    );
}

/* ─── Chart Theme Switcher ─── */
const CHART_THEMES = [
    { id: 'violet', colors: ['#7c3aed','#2563eb','#16a34a','#ea580c','#dc2626','#0d9488'] },
    { id: 'ocean',  colors: ['#0d9488','#2563eb','#0891b2','#06b6d4','#1d4ed8','#0f766e'] },
    { id: 'sunset', colors: ['#ea580c','#dc2626','#d97706','#b45309','#9f1239','#c2410c'] },
    { id: 'mono',   colors: ['#374151','#6b7280','#9ca3af','#1f2937','#4b5563','#d1d5db'] },
];
const THEME_LABELS = { violet: '🟣 Violet', ocean: '💙 Ocean', sunset: '🧡 Sunset', mono: '■□ Mono' };

function ChartThemeSwitcher({ theme, onTheme }) {
    return (
        <div className="chart-theme-switcher" title="Change chart colour palette">
            {CHART_THEMES.map(t => (
                <button
                    key={t.id}
                    className={`chart-theme-btn ${theme === t.id ? 'chart-theme-btn--active' : ''}`}
                    data-theme-id={t.id}
                    title={THEME_LABELS[t.id]}
                    onClick={e => { e.stopPropagation(); onTheme(t.id); }}
                />
            ))}
        </div>
    );
}

/* --- KPI Explainer Modal --- */
function KPIExplainerModal({ card, onClose }) {
    if (!card) return null;
    const explanations = {
        'total revenue':    { formula: 'SUM(Revenue / Amount / Sales column)', how: 'Added all revenue rows. Negative values excluded.' },
        'net profit':       { formula: 'Revenue - Total Cost (COGS + OpEx)', how: 'Revenue minus all cost columns detected.' },
        'profit margin':    { formula: '(Net Profit / Total Revenue) x 100', how: 'What % of each rupee becomes profit.' },
        'total cost':       { formula: 'COGS + Operating Expenses + Other', how: 'Sum of all cost/expense columns.' },
        'gross margin':     { formula: '(Revenue - COGS) / Revenue x 100', how: 'Profitability before operating expenses.' },
        'average transaction value': { formula: 'Total Revenue / Number of Transactions', how: 'Mean value per sale event.' },
    };
    const labelLower = (card.label || '').toLowerCase();
    const extra = Object.entries(explanations).find(([k]) => labelLower.includes(k))?.[1];
    return (
        <div className="why-modal-overlay" onClick={onClose}>
            <div className="why-modal" onClick={e => e.stopPropagation()}>
                <div className="why-modal-handle" />
                <div className="why-modal-icon">{card.icon || '📊'}</div>
                <div className="why-modal-title">{card.label}</div>
                <div className="why-modal-value">{card.value}</div>
                {extra?.formula && <div className="why-modal-formula">📌 Formula: {extra.formula}</div>}
                {extra?.how && (
                    <div className="why-modal-section">
                        <div className="why-modal-section-label">How it&#x2019;s calculated</div>
                        <div className="why-modal-section-value">{extra.how}</div>
                    </div>
                )}
                {card.source && (
                    <div className="why-modal-section">
                        <div className="why-modal-section-label">Data Source</div>
                        <div className="why-modal-section-value">{card.source}</div>
                    </div>
                )}
                {card.sublabel && (
                    <div className="why-modal-section">
                        <div className="why-modal-section-label">Status</div>
                        <div className="why-modal-section-value">{card.sublabel}</div>
                    </div>
                )}
                <button className="why-modal-close" onClick={onClose}>&#x2715; Close</button>
            </div>
        </div>
    );
}

/* ─── Animated KPI Card ─── */

function AnimatedKPICard({ card, index }) {
    const rawNum = parseFloat(String(card.value).replace(/[^0-9.\-]/g, ''));
    const { value: animatedVal, done } = useCountUp(rawNum, 1400 + index * 200, true);

    // Once animation completes, show the EXACT backend-formatted value
    const displayValue = done ? card.value : formatAnimatedValue(animatedVal, card.value);

    return (
        <div className="fd-kpi-tooltip-wrap">
            <div className={`fd-metric-card ${card.highlight || ''}`} style={{ animationDelay: `${index * 80}ms` }}>
                <div className="fd-metric-icon">{card.icon}</div>
                <div className="fd-metric-body">
                    <div className="fd-metric-label">{card.label}</div>
                    <div className="fd-metric-value fd-countup">{displayValue}</div>
                    <div className="fd-metric-source">{card.source}</div>
                    {card.sublabel && <div className="fd-metric-sub">{card.sublabel}</div>}
                </div>
            </div>
            {/* Tooltip */}
            <div className="fd-kpi-tooltip">
                <div className="fd-tt-label">{card.label}</div>
                <div className="fd-tt-value">{card.value}</div>
                {card.source && <div className="fd-tt-formula">{card.source}</div>}
                {card.sublabel && <div className="fd-tt-source">{card.sublabel}</div>}
            </div>
        </div>
    );
}

/* ─── Interactive Trend Line Chart ─── */
function TrendLineChart({ data, title, color, chartTheme = 'violet' }) {
    const themeColors = (CHART_THEMES.find(t => t.id === chartTheme) || CHART_THEMES[0]).colors;
    const resolvedColor = color || themeColors[0];

    const [hoveredIdx, setHoveredIdx] = useState(null);
    const containerRef = useRef(null);

    if (!data || !data.periods || data.periods.length === 0) return null;

    const values = data.values;
    const labels = data.periods;
    const formatted = data.formatted_values;

    const W = 560, H = 220, PAD = 52;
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

    const yTicks = 4;
    const yTickValues = Array.from({ length: yTicks + 1 }, (_, i) => minV + (range / yTicks) * i);

    const gradId = `grad-${resolvedColor.replace('#', '')}-${title.replace(/\s/g, '')}`;

    return (
        <div className="fd-chart-container" ref={containerRef}>
            <h4 className="fd-chart-title">{title}</h4>
            <svg viewBox={`0 0 ${W} ${H}`} className="fd-svg-chart">
                <defs>
                    <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor={resolvedColor} stopOpacity="0.20" />
                        <stop offset="100%" stopColor={resolvedColor} stopOpacity="0.01" />
                    </linearGradient>
                </defs>

                {/* Grid lines */}
                {yTickValues.map((val, i) => {
                    const y = PAD + plotH - ((val - minV) / range) * plotH;
                    return (
                        <g key={i}>
                            <line x1={PAD} y1={y} x2={W - PAD} y2={y}
                                stroke="rgba(0,0,0,0.05)" strokeDasharray="4" />
                            <text x={PAD - 8} y={y + 4} textAnchor="end" className="fd-axis-label">
                                {formatCurrencyShort(val)}
                            </text>
                        </g>
                    );
                })}

                {/* Area */}
                <path d={areaD} fill={`url(#${gradId})`}>
                    <animate attributeName="opacity" from="0" to="1" dur="0.8s" fill="freeze" />
                </path>

                {/* Line */}
                <path d={lineD} fill="none" stroke={resolvedColor} strokeWidth="2.5"
                    strokeLinecap="round" strokeLinejoin="round" opacity="0.9">
                    <animate attributeName="stroke-dashoffset" from="2000" to="0" dur="1.2s" fill="freeze" />
                </path>

                {/* Hover vertical guide */}
                {hoveredIdx !== null && (
                    <line x1={points[hoveredIdx].x} y1={PAD}
                        x2={points[hoveredIdx].x} y2={PAD + plotH}
                        stroke={resolvedColor} strokeWidth="1" strokeDasharray="4" opacity="0.3" />
                )}

                {/* Data points */}
                {points.map((p, i) => (
                    <g key={i}
                        onMouseEnter={() => setHoveredIdx(i)}
                        onMouseLeave={() => setHoveredIdx(null)}
                        style={{ cursor: 'pointer' }}>
                        {/* Larger invisible hit area */}
                        <circle cx={p.x} cy={p.y} r="16" fill="transparent" />

                        {/* Glow on hover */}
                        {hoveredIdx === i && (
                            <circle cx={p.x} cy={p.y} r="12"
                                fill={resolvedColor} opacity="0.1" />
                        )}

                        {/* Dot */}
                        <circle cx={p.x} cy={p.y}
                            r={hoveredIdx === i ? 6 : 4}
                            fill="white" stroke={resolvedColor} strokeWidth="2.5"
                            style={{ transition: 'r 0.2s ease' }} />

                        {/* X axis labels */}
                        <text x={p.x} y={PAD + plotH + 18} textAnchor="middle"
                            className="fd-axis-label"
                            style={{ fontWeight: hoveredIdx === i ? 700 : 400 }}>
                            {labels[i]}
                        </text>

                        {/* Value tooltip above dot */}
                        <text x={p.x} y={p.y - 14} textAnchor="middle"
                            className="fd-dot-label"
                            style={{
                                opacity: hoveredIdx === i ? 1 : 0.6,
                                fontWeight: hoveredIdx === i ? 700 : 500,
                                fontSize: hoveredIdx === i ? '10px' : '8.5px',
                                transition: 'all 0.2s ease'
                            }}>
                            {formatted[i]}
                        </text>
                    </g>
                ))}
            </svg>

            {data.trend && (
                <div className={`fd-trend-badge fd-trend-${data.trend.toLowerCase()}`}>
                    {data.trend === 'INCREASING' && '↗ Increasing'}
                    {data.trend === 'DECREASING' && '↘ Decreasing'}
                    {data.trend === 'STABLE' && '→ Stable'}
                    {data.change_pct != null && ` (${data.change_pct > 0 ? '+' : ''}${data.change_pct.toFixed(1)}%)`}
                </div>
            )}
        </div>
    );
}

/* ─── Interactive Pie Chart ─── */
function ExpensePieChart({ data, chartTheme = 'violet' }) {
    const themeColors = (CHART_THEMES.find(t => t.id === chartTheme) || CHART_THEMES[0]).colors;
    const [hoveredSlice, setHoveredSlice] = useState(null);

    if (!data || !data.breakdown) return null;

    const entries = Object.entries(data.breakdown);
    const total = entries.reduce((s, [, v]) => s + v.value, 0);

    let cumAngle = 0;
    const slices = entries.map(([cat, info], i) => {
        const pct = info.value / total;
        const startAngle = cumAngle;
        cumAngle += pct * 360;
        const endAngle = cumAngle;

        const startRad = ((startAngle - 90) * Math.PI) / 180;
        const endRad = ((endAngle - 90) * Math.PI) / 180;

        const r = 80;
        const cx = 130, cy = 110;

        const x1 = cx + r * Math.cos(startRad);
        const y1 = cy + r * Math.sin(startRad);
        const x2 = cx + r * Math.cos(endRad);
        const y2 = cy + r * Math.sin(endRad);
        const largeArc = pct > 0.5 ? 1 : 0;
        const d = `M${cx},${cy} L${x1},${y1} A${r},${r} 0 ${largeArc},1 ${x2},${y2} Z`;

        return { cat, info, pct, d, color: themeColors[i % themeColors.length] };
    });

    return (
        <div className="fd-chart-container">
            <h4 className="fd-chart-title">Expense Breakdown</h4>
            <div className="fd-pie-wrapper">
                <svg viewBox="0 0 260 220" className="fd-svg-pie">
                    {slices.map((s, i) => (
                        <path key={i} d={s.d}
                            fill={s.color}
                            stroke="white" strokeWidth="2"
                            className="fd-pie-slice"
                            opacity={hoveredSlice === null || hoveredSlice === i ? 0.92 : 0.45}
                            onMouseEnter={() => setHoveredSlice(i)}
                            onMouseLeave={() => setHoveredSlice(null)}
                            style={{
                                transform: hoveredSlice === i ? 'scale(1.06)' : 'scale(1)',
                                transformOrigin: '130px 110px',
                                transition: 'all 0.25s ease',
                                filter: hoveredSlice === i ? 'drop-shadow(0 2px 8px rgba(0,0,0,0.2))' : 'none'
                            }}>
                            <title>{s.cat}: {s.info.formatted} ({s.info.percentage.toFixed(1)}%)</title>
                        </path>
                    ))}
                </svg>
                <div className="fd-pie-legend">
                    {slices.map((s, i) => (
                        <div key={i} className="fd-legend-item"
                            onMouseEnter={() => setHoveredSlice(i)}
                            onMouseLeave={() => setHoveredSlice(null)}
                            style={{
                                opacity: hoveredSlice === null || hoveredSlice === i ? 1 : 0.5,
                                transition: 'opacity 0.2s',
                                cursor: 'pointer',
                                fontWeight: hoveredSlice === i ? 600 : 400
                            }}>
                            <span className="fd-legend-dot" style={{ background: s.color }}></span>
                            <span className="fd-legend-label">{s.cat}</span>
                            <span className="fd-legend-value">{s.info.formatted}</span>
                            <span className="fd-legend-pct">{s.info.percentage.toFixed(1)}%</span>
                        </div>
                    ))}
                    {data.highest_cost_driver && (
                        <div className="fd-highest-driver">
                            Highest Driver: <strong>{data.highest_cost_driver.category}</strong> ({data.highest_cost_driver.percentage.toFixed(1)}%)
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

/* --- Forecast Bar Chart (Enhanced) --- */
function ForecastBarChart({ data, chartTheme = 'violet' }) {
    const themeColors = (CHART_THEMES.find(t => t.id === chartTheme) || CHART_THEMES[0]).colors;
    const [hoveredBar, setHoveredBar] = useState(null);
    const [animate, setAnimate] = useState(false);

    useEffect(() => {
        const t = setTimeout(() => setAnimate(true), 200);
        return () => clearTimeout(t);
    }, []);

    if (!data || !data.forecast) return null;

    const items = data.forecast;
    const maxVal = Math.max(...items.map(f => f.value)) * 1.15;
    const baseVal = items[0]?.value || 0;
    const lastVal = items[items.length - 1]?.value || 0;
    const totalGrowth = baseVal > 0 ? ((lastVal - baseVal) / baseVal * 100) : 0;
    const avgVal = items.reduce((s, i) => s + i.value, 0) / items.length;
    const bullCase = formatCurrencyShort(avgVal * 1.15);
    const bearCase = formatCurrencyShort(avgVal * 0.85);
    const growthDir = totalGrowth >= 0 ? 'up' : 'down';

    return (
        <div className="fd-chart-container">
            <h4 className="fd-chart-title">3-Month Revenue Forecast</h4>
            <div className="efc-summary-row" style={{ marginBottom: 14 }}>
                <div className="efc-stat">
                    <div className="efc-stat-label">Projected Growth</div>
                    <div className={`efc-stat-value efc-stat-value--${growthDir}`}>
                        {totalGrowth >= 0 ? '+' : ''}{totalGrowth.toFixed(1)}%
                    </div>
                </div>
                <div className="efc-stat">
                    <div className="efc-stat-label">Method</div>
                    <div className="efc-stat-value" style={{ fontSize: '0.78rem' }}>{data.method}</div>
                </div>
                <div className="efc-stat">
                    <div className="efc-stat-label">Confidence</div>
                    <div className="efc-stat-value" style={{ fontSize: '0.82rem' }}>{data.confidence}</div>
                </div>
            </div>
            <div className="fd-bar-grid">
                {items.map((item, i) => {
                    const pct = (item.value / maxVal) * 100;
                    const isHovered = hoveredBar === i;
                    return (
                        <div key={i} className="fd-bar-col"
                            onMouseEnter={() => setHoveredBar(i)}
                            onMouseLeave={() => setHoveredBar(null)}
                            style={{ cursor: 'pointer' }}>
                            <div className="fd-bar-value" style={{ color: isHovered ? 'var(--brand-600)' : 'var(--text-primary)', transition: 'color 0.2s' }}>
                                {item.formatted}
                            </div>
                             <div className="fd-bar-track" style={{ borderColor: isHovered ? 'var(--brand-400)' : 'var(--brand-100)', transition: 'border-color 0.2s' }}>
                                <div className="fd-bar-fill" style={{ height: animate ? `${pct}%` : '0%', background: themeColors[0], opacity: isHovered ? 1 : 0.78, transitionDelay: `${i * 150}ms` }} />
                            </div>
                            <div className="fd-bar-label" style={{ fontWeight: isHovered ? 700 : 500, color: isHovered ? 'var(--brand-600)' : 'var(--text-muted)' }}>
                                {item.period}
                            </div>
                        </div>
                    );
                })}
            </div>
            <div className="efc-scenario-row" style={{ marginTop: 14 }}>
                <div className="efc-scenario efc-scenario--bull">
                    <div className="efc-scenario-label">📈 Bull Case (+15%)</div>
                    <div className="efc-scenario-value">{bullCase}</div>
                    <div className="efc-scenario-desc">If growth trend accelerates</div>
                </div>
                <div className="efc-scenario efc-scenario--bear">
                    <div className="efc-scenario-label">📉 Bear Case (-15%)</div>
                    <div className="efc-scenario-value">{bearCase}</div>
                    <div className="efc-scenario-desc">If conditions deteriorate</div>
                </div>
            </div>
        </div>
    );
}

/* --- Drilldown Modal --- */
function DrilldownModal({ spec, onClose }) {
    const [search, setSearch] = React.useState('');
    const [sortDir, setSortDir] = React.useState('desc');
    if (!spec) return null;
    const items = spec.data?.breakdown || [];
    const filtered = items
        .filter(item => item.category.toLowerCase().includes(search.toLowerCase()))
        .sort((a, b) => sortDir === 'desc' ? b.value - a.value : a.value - b.value);
    const maxVal = Math.max(...items.map(i => i.value));
    return (
        <div className="drilldown-overlay" onClick={onClose}>
            <div className="drilldown-modal" onClick={e => e.stopPropagation()}>
                <div className="drilldown-header">
                    <div className="drilldown-title">🔍 {spec.title} — Full Breakdown</div>
                    <button className="drilldown-close-btn" onClick={onClose}>✕</button>
                </div>
                <div className="drilldown-search">
                    <input placeholder="Search categories..." value={search}
                        onChange={e => setSearch(e.target.value)} autoFocus />
                </div>
                <div className="drilldown-body">
                    <table className="drilldown-table">
                        <thead><tr>
                            <th>#</th><th>Category</th>
                            <th style={{ cursor: 'pointer' }}
                                onClick={() => setSortDir(d => d === 'desc' ? 'asc' : 'desc')}>
                                Value {sortDir === 'desc' ? '↓' : '↑'}
                            </th>
                            <th>Share</th>
                        </tr></thead>
                        <tbody>
                            {filtered.map((item, i) => {
                                const rankIdx = items.findIndex(x => x.category === item.category);
                                const barW = maxVal > 0 ? Math.round((item.value / maxVal) * 80) : 0;
                                return (
                                    <tr key={i}>
                                        <td><span className={`drilldown-rank drilldown-rank--${rankIdx+1}`}>{rankIdx+1}</span></td>
                                        <td><span className="drilldown-bar-inline" style={{ width: barW }} />{item.category}</td>
                                        <td style={{ fontWeight: 700, fontFamily: 'Outfit,sans-serif' }}>{item.formatted}</td>
                                        <td>{item.percentage}%</td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
                <div className="drilldown-footer">
                    {filtered.length} of {items.length} shown
                    {spec.data?.formatted_total ? ' · Total: ' + spec.data.formatted_total : ''}
                </div>
            </div>
        </div>
    );
}

/* ─── Auto-Discovered Breakdown Chart ─── */
const BREAKDOWN_COLORS = ['#7c3aed', '#2563eb', '#16a34a', '#ea580c', '#dc2626', '#8b5cf6', '#0891b2', '#ca8a04', '#be185d', '#4f46e5'];

function BreakdownChart({ spec, onDrilldown, chartTheme = 'violet' }) {
    const themeColors = (CHART_THEMES.find(t => t.id === chartTheme) || CHART_THEMES[0]).colors;
    const [hoveredIdx, setHoveredIdx] = useState(null);
    const { data, title } = spec;
    if (!data || !data.breakdown || data.breakdown.length === 0) return null;

    const items = data.breakdown;
    const maxVal = Math.max(...items.map(i => i.value));
    const hint = data.chart_hint || 'bar';

    /* PIE variant */
    if (hint === 'pie' && items.length <= 6) {
        const total = items.reduce((s, i) => s + i.value, 0);
        const cx = 80, cy = 80, r = 65;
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
            return { d, color: themeColors[i % themeColors.length], item, i };
        });

        return (
            <div className="fd-chart-card fd-breakdown-card">
                <h4 className="fd-chart-title">{title}</h4>
                <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
                    <svg viewBox="0 0 160 160" width="120" height="120">
                        {slices.map(({ d, color, i }) => (
                            <path key={i} d={d} fill={color}
                                opacity={hoveredIdx === null || hoveredIdx === i ? 1 : 0.4}
                                onMouseEnter={() => setHoveredIdx(i)}
                                onMouseLeave={() => setHoveredIdx(null)}
                                style={{ transition: 'opacity 0.2s', cursor: 'pointer' }} />
                        ))}
                    </svg>
                    <div className="fd-breakdown-legend">
                        {items.map((item, i) => (
                            <div key={i} className="fd-legend-row"
                                onMouseEnter={() => setHoveredIdx(i)}
                                onMouseLeave={() => setHoveredIdx(null)}
                                style={{ opacity: hoveredIdx === null || hoveredIdx === i ? 1 : 0.5 }}>
                                <span className="fd-legend-dot" style={{ background: themeColors[i % themeColors.length] }} />
                                <span className="fd-legend-label">{item.category}</span>
                                <span className="fd-legend-val">{item.formatted} ({item.percentage}%)</span>
                            </div>
                        ))}
                    </div>
                </div>
                <div className="fd-breakdown-total">Total: {data.formatted_total}</div>
                {onDrilldown && items.length > 3 && (
                    <button className="fd-breakdown-expand-btn" onClick={() => onDrilldown(spec)}>
                        🔍 View all ({items.length})
                    </button>
                )}
            </div>
        );
    }

    /* BAR variant (horizontal) */
    return (
        <div className="fd-chart-card fd-breakdown-card">
            <h4 className="fd-chart-title">{title}</h4>
            <div className="fd-breakdown-bars">
                {items.map((item, i) => {
                    const pct = maxVal > 0 ? (item.value / maxVal) * 100 : 0;
                    const isHovered = hoveredIdx === i;
                    return (
                        <div key={i} className="fd-bbar-row"
                            onMouseEnter={() => setHoveredIdx(i)}
                            onMouseLeave={() => setHoveredIdx(null)}>
                            <div className="fd-bbar-label" style={{ fontWeight: isHovered ? 700 : 500 }}>
                                {item.category}
                            </div>
                            <div className="fd-bbar-track">
                                <div className="fd-bbar-fill"
                                    style={{
                                        width: `${pct}%`,
                                        background: themeColors[i % themeColors.length],
                                        opacity: isHovered ? 1 : 0.8
                                    }} />
                            </div>
                            <div className="fd-bbar-value" style={{ fontWeight: isHovered ? 700 : 500 }}>
                                {item.formatted}
                                <span className="fd-bbar-pct">({item.percentage}%)</span>
                            </div>
                        </div>
                    );
                })}
            </div>
            <div className="fd-breakdown-total">Total: {data.formatted_total}</div>
            {onDrilldown && items.length > 3 && (
                <button className="fd-breakdown-expand-btn" onClick={() => onDrilldown(spec)}>
                    🔍 View all ({items.length})
                </button>
            )}
        </div>
    );
}

/* ─── Period Comparison Card (YoY / QoQ / MoM) ─── */
function PeriodComparisonCard({ data }) {
    if (!data || !data.available) return null;

    const { comparison_type, periods, metrics, insights, all_periods } = data;
    const numMetrics = Object.values(metrics);
    const currentPeriod = periods[periods.length - 1];
    const previousPeriod = periods[periods.length - 2];

    const badgeColor = (direction) => {
        if (direction === 'up') return '#16a34a';
        if (direction === 'down') return '#dc2626';
        return '#6b7280';
    };
    const badgeIcon = (direction) => direction === 'up' ? '▲' : direction === 'down' ? '▼' : '━';

    const typeLabel = {
        'YoY': 'Year-over-Year',
        'QoQ': 'Quarter-over-Quarter',
        'MoM': 'Month-over-Month',
    }[comparison_type] || comparison_type;

    return (
        <div className="fd-period-wrapper">
            <div className="fd-period-header">
                <span className="fd-period-badge">{typeLabel}</span>
                <span className="fd-period-range">{previousPeriod} → {currentPeriod}</span>
            </div>

            {/* Metric Grid */}
            <div className="fd-period-grid">
                {numMetrics.map((m, i) => (
                    <div key={i} className="fd-period-metric">
                        <div className="fd-pm-name">{m.name}</div>
                        <div className="fd-pm-values">
                            <span className="fd-pm-prev">{m.previous_formatted}</span>
                            <span className="fd-pm-arrow">→</span>
                            <span className="fd-pm-curr">{m.current_formatted}</span>
                        </div>
                        <div className="fd-pm-badge" style={{ color: badgeColor(m.direction), background: badgeColor(m.direction) + '18' }}>
                            {badgeIcon(m.direction)}
                            {' '}{m.is_percentage
                                ? `${m.change >= 0 ? '+' : ''}${m.change.toFixed(1)}pp`
                                : `${m.change_pct >= 0 ? '+' : ''}${m.change_pct.toFixed(1)}%`
                            }
                        </div>
                    </div>
                ))}
            </div>

            {/* Insights */}
            {insights && insights.length > 0 && (
                <div className="fd-period-insights">
                    {insights.map((ins, i) => (
                        <div key={i} className="fd-period-insight-item">{ins}</div>
                    ))}
                </div>
            )}

            {/* All Periods Table (Spark) */}
            {all_periods && all_periods.length > 2 && (
                <div className="fd-period-table-wrap">
                    <table className="fd-period-table">
                        <thead>
                            <tr>
                                <th>Period</th>
                                {Object.values(metrics).slice(0,4).map((m, i) => <th key={i}>{m.name}</th>)}
                            </tr>
                        </thead>
                        <tbody>
                            {all_periods.map((row, i) => (
                                <tr key={i} className={i === all_periods.length - 1 ? 'fd-pt-current' : ''}>
                                    <td>{row.period}</td>
                                    {Object.keys(metrics).slice(0,4).map((key, j) => (
                                        <td key={j}>{metrics[key]?.current_formatted && i === all_periods.length - 1
                                            ? metrics[key].current_formatted
                                            : i === all_periods.length - 2
                                            ? metrics[key].previous_formatted
                                            : '—'}
                                        </td>
                                    ))}
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    );
}

/* ─── Smart Alerts Section ─── */
const SEVERITY_CONFIG = {
    CRITICAL: { bg: 'rgba(220,38,38,0.06)',  border: '#dc2626', badge: '#dc2626', badgeBg: 'rgba(220,38,38,0.12)', label: 'Critical' },
    HIGH:     { bg: 'rgba(217,119,6,0.06)',  border: '#d97706', badge: '#d97706', badgeBg: 'rgba(217,119,6,0.12)',  label: 'High' },
    MEDIUM:   { bg: 'rgba(37,99,235,0.05)',  border: '#2563eb', badge: '#2563eb', badgeBg: 'rgba(37,99,235,0.10)', label: 'Medium' },
};

function SmartAlertCard({ alert, index }) {
    const [expanded, setExpanded] = React.useState(false);
    const cfg = SEVERITY_CONFIG[alert.severity] || SEVERITY_CONFIG.MEDIUM;

    return (
        <div
            className="sa-card"
            style={{ borderLeft: `4px solid ${cfg.border}`, background: cfg.bg }}
            onClick={() => setExpanded(e => !e)}
        >
            <div className="sa-card-header">
                <span className="sa-icon">{alert.icon || '⚠️'}</span>
                <div className="sa-card-main">
                    <div className="sa-message">{alert.message}</div>
                    {alert.source_file && (
                        <div className="sa-source">from {alert.source_file}</div>
                    )}
                </div>
                <div className="sa-right">
                    <span className="sa-badge" style={{ color: cfg.badge, background: cfg.badgeBg }}>
                        {cfg.label}
                    </span>
                    <span className="sa-toggle">{expanded ? '▲' : '▼'}</span>
                </div>
            </div>
            {expanded && (
                <div className="sa-expanded">
                    {alert.detail && <p className="sa-detail">{alert.detail}</p>}
                    {alert.action && (
                        <div className="sa-action">
                            <span className="sa-action-icon">💡</span>
                            <span>{alert.action}</span>
                        </div>
                    )}
                    {alert.period && (
                        <div className="sa-meta">
                            Period: <strong>{alert.prev_period}</strong> → <strong>{alert.period}</strong>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}

function SmartAlertsSection({ alerts }) {
    const [filter, setFilter] = React.useState('ALL');
    if (!alerts || alerts.length === 0) return null;

    const counts = { ALL: alerts.length };
    alerts.forEach(a => { counts[a.severity] = (counts[a.severity] || 0) + 1; });
    const filtered = filter === 'ALL' ? alerts : alerts.filter(a => a.severity === filter);
    const hasCritical = counts.CRITICAL > 0;

    return (
        <div className="sa-wrapper">
            <div className="sa-toolbar">
                <div className="sa-filter-group">
                    {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM'].map(f => (
                        counts[f] ? (
                            <button
                                key={f}
                                className={`sa-filter-btn ${filter === f ? 'sa-filter-btn--active' : ''}`}
                                onClick={e => { e.stopPropagation(); setFilter(f); }}
                                style={filter === f && SEVERITY_CONFIG[f] ? {
                                    background: SEVERITY_CONFIG[f].badgeBg,
                                    color: SEVERITY_CONFIG[f].badge,
                                    borderColor: SEVERITY_CONFIG[f].badge,
                                } : {}}
                            >
                                {f === 'ALL' ? 'All' : f.charAt(0) + f.slice(1).toLowerCase()}
                                <span className="sa-filter-count">{counts[f]}</span>
                            </button>
                        ) : null
                    ))}
                </div>
                {hasCritical && (
                    <div className="sa-critical-hint">🚨 {counts.CRITICAL} critical issue{counts.CRITICAL > 1 ? 's' : ''} need immediate attention</div>
                )}
            </div>
            <div className="sa-list">
                {filtered.map((alert, i) => (
                    <SmartAlertCard key={i} alert={alert} index={i} />
                ))}
            </div>
        </div>
    );
}

/* ─── MAIN DASHBOARD COMPONENT ─── */

/* --- Benchmark Comparison Section --- */
function BenchmarkSection({ data }) {
    const [animate, setAnimate] = React.useState(false);
    React.useEffect(() => {
        const t = setTimeout(() => setAnimate(true), 300);
        return () => clearTimeout(t);
    }, []);

    if (!data || !data.available) return null;
    const { sector_label, overall, comparisons, summary, sources_note } = data;

    const statusClass = (s) => s === 'good' ? 'bm-card--good' : s === 'needs_attention' ? 'bm-card--needs' : 'bm-card--critical';
    const deltaClass  = (d) => d === 'above' ? 'bm-delta--good' : 'bm-delta--bad';

    return (
        <div className="fd-card" style={{ marginBottom: 16 }}>
            <div className="bm-header">
                <div className="bm-overall-badge" style={{ background: overall.color + '18', color: overall.color, border: `1px solid ${overall.color}40` }}>
                    {overall.icon} {overall.label}
                </div>
                <span className="bm-sector-tag">Sector: {sector_label}</span>
            </div>
            {summary && <div className="bm-summary-text">{summary}</div>}
            <div className="bm-grid">
                {comparisons.map((c, i) => {
                    const maxVal = Math.max(parseFloat(c.actual), parseFloat(c.benchmark)) || 1;
                    const actualNum = parseFloat(c.actual);
                    const benchNum  = parseFloat(c.benchmark);
                    const yoursPct  = animate ? Math.min((actualNum / maxVal) * 100, 100) : 0;
                    const benchPct  = Math.min((benchNum  / maxVal) * 100, 100);
                    return (
                        <div key={i} className={`bm-card ${statusClass(c.status)}`}>
                            <div className="bm-card-header">
                                <span className="bm-card-icon">{c.icon}</span>
                                <span className="bm-card-label">{c.metric}</span>
                            </div>
                            <div className="bm-values-row">
                                <div className="bm-val-block">
                                    <div className="bm-val-label">Yours</div>
                                    <div className="bm-val-number bm-val-number--yours">{c.actual}</div>
                                </div>
                                <div className="bm-val-block">
                                    <div className="bm-val-label">Industry</div>
                                    <div className="bm-val-number">{c.benchmark}</div>
                                </div>
                            </div>
                            <div className="bm-bar-wrap">
                                <div className="bm-bar-bench"  style={{ width: `${benchPct}%` }} />
                                <div className="bm-bar-yours"  style={{ width: `${yoursPct}%` }} />
                            </div>
                            <div className={`bm-delta ${deltaClass(c.direction)}`}>{c.delta}</div>
                            <div className="bm-source">Source: {c.source}</div>
                        </div>
                    );
                })}
            </div>
            {sources_note && <div className="bm-sources-note">{sources_note}</div>}
        </div>
    );
}

/* --- File Comparison Section --- */
function FileComparisonSection({ data }) {
    if (!data || !data.available) return null;
    const { label_a, label_b, stats_a, stats_b, column_comparisons, revenue_comparison, insights } = data;

    const pctClass = (dir) => dir === 'up' ? 'fc-pct-chip--up' : dir === 'down' ? 'fc-pct-chip--down' : 'fc-pct-chip--flat';
    const pctLabel = (val) => val == null ? '—' : `${val > 0 ? '+' : ''}${val}%`;

    return (
        <div className="fd-card" style={{ marginBottom: 16 }}>
            <div className="fc-header">
                <span style={{ fontWeight: 700, fontSize: '0.9rem', color: 'var(--text-primary)' }}>
                    {label_a} <span className="fc-vs-badge">VS</span> {label_b}
                </span>
                {data.total_files > 2 && (
                    <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        (+{data.total_files - 2} more files)
                    </span>
                )}
            </div>

            {revenue_comparison && (
                <div className="fc-overview-row">
                    <div className="fc-file-card">
                        <div className="fc-file-label">File A</div>
                        <div className="fc-file-name">{label_a}</div>
                        <div className="fc-file-revenue">{revenue_comparison.revenue_a}</div>
                        <div className="fc-file-rows">{stats_a?.rows} rows</div>
                    </div>
                    <div className="fc-divider">
                        <span className="fc-vs-text">VS</span>
                        {revenue_comparison.pct_change != null && (
                            <span className={`fc-pct-chip ${pctClass(revenue_comparison.direction)}`}>
                                {pctLabel(revenue_comparison.pct_change)}
                            </span>
                        )}
                        {revenue_comparison.winner && (
                            <span className="fc-winner-chip">Winner: {revenue_comparison.winner}</span>
                        )}
                    </div>
                    <div className="fc-file-card">
                        <div className="fc-file-label">File B</div>
                        <div className="fc-file-name">{label_b}</div>
                        <div className="fc-file-revenue">{revenue_comparison.revenue_b}</div>
                        <div className="fc-file-rows">{stats_b?.rows} rows</div>
                    </div>
                </div>
            )}

            {column_comparisons?.length > 0 && (
                <div style={{ overflowX: 'auto', marginBottom: 12 }}>
                    <table className="fc-columns-table">
                        <thead>
                            <tr>
                                <th>Column</th>
                                <th>{label_a}</th>
                                <th>{label_b}</th>
                                <th>Change</th>
                            </tr>
                        </thead>
                        <tbody>
                            {column_comparisons.slice(0, 8).map((row, i) => (
                                <tr key={i}>
                                    <td><span className="fc-col-name">{row.column}</span></td>
                                    <td>{row.value_a}</td>
                                    <td>{row.value_b}</td>
                                    <td>
                                        <span className={`fc-pct-chip ${pctClass(row.direction)}`}>
                                            {pctLabel(row.pct_change)}
                                        </span>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            {insights?.length > 0 && (
                <div className="fc-insights">
                    {insights.map((ins, i) => (
                        <div key={i} className="fc-insight-item">{ins}</div>
                    ))}
                </div>
            )}
        </div>
    );
}

function GuidedDashboard({ data }) {
    if (!data) return <div className="fd-empty">Error: No data received by component</div>;

    const [chartTheme, setChartTheme] = React.useState('violet');
    const [explainerCard, setExplainerCard] = React.useState(null);
    const [drilldownSpec, setDrilldownSpec] = React.useState(null);
    const SECTIONS = [
        'fd-metrics','fd-insights',
        'fd-summary','fd-risks','fd-actions','fd-alerts',
        'fd-benchmark','fd-period-comparison','fd-file-compare',
    ];
    const [collapsed, toggleCollapse] = useCollapse(SECTIONS);

    const dashboard = data.dashboard || {};
    const chartSpecs = dashboard.chart_specs || [];
    const fm = dashboard.financial_metrics || {};
    const benchmarkData   = dashboard.benchmark_comparison  || null;
    const fileCompareData = dashboard.file_comparison       || null;

    if (!data.dashboard) {
        return (
            <div className="fd-dashboard">
                <div className="fd-empty" style={{ color: 'var(--red)' }}>
                    Detailed analysis data is missing from the backend response.
                    <br /><small>Check backend logs for 'financial_metrics' generation</small>
                </div>
            </div>
        );
    }

    // Extract chart data by ID
    const revenueTrend = chartSpecs.find(c => c.id === 'revenue_trend')?.data;
    const profitTrend = chartSpecs.find(c => c.id === 'profit_trend')?.data;
    const expenseBreakdown = chartSpecs.find(c => c.id === 'expense_breakdown')?.data;
    const revenueForecast = chartSpecs.find(c => c.id === 'revenue_forecast')?.data;
    const periodComparison = dashboard.period_comparison || null;
    const smartAlerts     = dashboard.smart_alerts || [];

    // Auto-discovered breakdown charts
    const breakdownCharts = chartSpecs.filter(c => c.type === 'breakdown');
    const autoKpis = dashboard.auto_kpis || [];

    // Build metric cards (skip any metrics that returned errors)
    const metricCards = [];
    // Get actual chart spec titles (fall back to defaults for P&L data)
    const revenueTrendSpec = chartSpecs.find(c => c.id === 'revenue_trend');
    const profitTrendSpec = chartSpecs.find(c => c.id === 'profit_trend');
    const revenueTrendTitle = revenueTrendSpec?.title || 'Monthly Revenue Trend';
    const profitTrendTitle = profitTrendSpec?.title || 'Monthly Net Profit Trend';

    if (fm.total_revenue && fm.total_revenue.formatted && !fm.total_revenue.error) {
        metricCards.push({
            label: 'Total Revenue',
            value: fm.total_revenue.formatted,
            icon: '💰',
            source: fm.total_revenue.source,
            sublabel: fm.total_revenue.validation?.status === 'CONSISTENT'
                ? '✅ Validated against sales data'
                : fm.total_revenue.validation ? `⚠️ ${fm.total_revenue.validation.difference_pct?.toFixed(1)}% difference vs sales` : ''
        });
    }
    if (fm.total_cost && fm.total_cost.formatted && !fm.total_cost.error) {
        metricCards.push({
            label: 'Total Cost',
            value: fm.total_cost.formatted,
            icon: '💸',
            source: fm.total_cost.definition,
            sublabel: `COGS: ${fm.total_cost.breakdown?.cogs?.formatted || 'N/A'} | OpEx: ${fm.total_cost.breakdown?.operating_expenses?.formatted || 'N/A'}`
        });
    }
    if (fm.total_profit && fm.total_profit.formatted && !fm.total_profit.error) {
        const isLoss = fm.total_profit.status === 'LOSS_MAKING';
        metricCards.push({
            label: 'Net Profit',
            value: fm.total_profit.formatted,
            icon: isLoss ? '📉' : '📈',
            source: fm.total_profit.formula,
            sublabel: isLoss ? '⚠️ Loss-Making' : '✅ Profitable',
            highlight: isLoss ? 'loss' : 'profit'
        });
    }
    if (fm.profit_margin && fm.profit_margin.formatted && !fm.profit_margin.error) {
        metricCards.push({
            label: 'Profit Margin',
            value: fm.profit_margin.formatted,
            icon: '📊',
            source: fm.profit_margin.formula,
            sublabel: fm.profit_margin.interpretation
        });
    }

    // ── FALLBACK: Use top_kpis from backend when FinancialEngine metrics are empty ──
    // This handles retail/dirty data where the FinancialEngine doesn't produce
    // structured P&L metrics, but compute_top_kpis() has already computed
    // the correct KPIs (Total Revenue, GST, ATV, Duplicates, Null Categories, etc.)
    const topKpis = data.top_kpis || [];

    if (metricCards.length === 0 && topKpis.length > 0) {
        // Map icons based on KPI label
        const iconMap = {
            'total revenue': '💰',
            'total gst collected': '🧾',
            'average transaction value': '📊',
            'total valid transactions': '📋',
            'duplicate rows detected': '⚠️',
            'null categories': '🔍',
            'net profit': '📈',
            'profit margin': '📊',
            'gross margin': '📊',
        };

        for (const kpi of topKpis) {
            const labelLower = (kpi.label || '').toLowerCase();
            const icon = iconMap[labelLower] || '📊';
            const rawValue = kpi.value;

            // Format value for display
            let displayValue;
            if (typeof rawValue === 'number') {
                if (labelLower.includes('transaction') && !labelLower.includes('value')) {
                    // Count-type KPI (no currency symbol)
                    displayValue = rawValue.toLocaleString('en-IN');
                } else if (labelLower.includes('duplicate') || labelLower.includes('null')) {
                    // Data quality count
                    displayValue = rawValue.toString();
                } else {
                    // Currency-type KPI
                    const abs = Math.abs(rawValue);
                    if (abs >= 1e7) displayValue = `₹${(abs / 1e7).toFixed(2)} Cr`;
                    else if (abs >= 1e5) displayValue = `₹${(abs / 1e5).toFixed(2)} L`;
                    else displayValue = `₹${abs.toLocaleString('en-IN')}`;
                }
            } else {
                displayValue = String(rawValue);
            }

            // Determine highlight
            let highlight = '';
            if (labelLower.includes('duplicate') || labelLower.includes('null')) {
                highlight = 'warning';
            }

            metricCards.push({
                label: kpi.label,
                value: displayValue,
                icon: icon,
                source: kpi.description || '',
                sublabel: kpi.description || '',
                highlight: highlight,
            });
        }
    }

    // Merge auto KPIs into metric cards if financial metrics are sparse
    const allKpiCards = [...metricCards];
    if (autoKpis.length > 0) {
        // Keyword groups — if both an existing card and a new KPI match ANY group, it's a duplicate
        const DEDUP_GROUPS = [
            ['revenue', 'sales amount', 'total sales', 'income', 'turnover'],
            ['cost', 'expense', 'unit cost'],
            ['profit', 'margin'],
            ['quantity', 'units', 'qty'],
            ['gst', 'tax'],
            ['duplicate', 'null categor'],
            ['transaction'],
        ];
        for (const kpi of autoKpis) {
            const kpiLower = kpi.label.toLowerCase();
            const isDuplicate = allKpiCards.some(c => {
                const cLower = c.label.toLowerCase();
                return DEDUP_GROUPS.some(group =>
                    group.some(kw => cLower.includes(kw)) &&
                    group.some(kw => kpiLower.includes(kw))
                );
            });
            // Also skip if exact same value is already shown
            const sameValue = allKpiCards.some(c => c.value === kpi.value);
            if (!isDuplicate && !sameValue) {
                allKpiCards.push(kpi);
            }
        }
    }

    return (
        <>
        <div id="financial-dashboard" className="fd-dashboard">
            {/* ── Header ── */}
            <div className="fd-header">
                <h2>Financial Overview</h2>
            </div>

            {/* ── 1. KEY FINANCIAL METRICS ── */}
            <Section id="fd-metrics" icon="🔍" title="Key Financial Metrics"
                collapsed={collapsed['fd-metrics']} onToggle={toggleCollapse}>
                <div className="fd-metrics-grid">
                    {allKpiCards.length > 0 ? allKpiCards.map((card, i) => (
                        <AnimatedKPICard key={i} card={card} index={i} onExplain={setExplainerCard} />
                    )) : (
                        <div className="fd-empty">Upload financial data to see metrics.</div>
                    )}
                </div>
            </Section>

            {/* ── 2. DATA INSIGHTS & EXPLORER (merged) ── */}
            <Section id="fd-insights" icon="📊" title="Data Insights & Explorer"
                collapsed={collapsed['fd-insights']} onToggle={toggleCollapse}
                extra={<ChartThemeSwitcher theme={chartTheme} onTheme={setChartTheme} />}>

                {/* 1) NL Chart Explorer — search bar + suggestions at top */}
                <NLChartExplorer sessionId={data.session_id} chartTheme={chartTheme} />

                {/* 2) Divider */}
                {breakdownCharts.length > 0 && (
                    <div className="fd-explorer-divider">
                        <span className="fd-explorer-divider-line" />
                        <span className="fd-explorer-divider-text">Auto-Generated Charts</span>
                        <span className="fd-explorer-divider-line" />
                    </div>
                )}

                {/* 3) Auto-generated breakdown charts */}
                {breakdownCharts.length > 0 && (
                    <div className="fd-charts-row fd-breakdown-grid">
                        {breakdownCharts.map((spec, i) => (
                            <BreakdownChart key={spec.id || i} spec={spec} onDrilldown={setDrilldownSpec} chartTheme={chartTheme} />
                        ))}
                    </div>
                )}

                {/* 4) Trend charts + forecast */}
                {(revenueTrend || profitTrend) && (
                    <div className="fd-charts-row" style={{ marginTop: 16 }}>
                        {revenueTrend && <TrendLineChart data={revenueTrend} title={revenueTrendTitle} chartTheme={chartTheme} />}
                        {profitTrend  && <TrendLineChart data={profitTrend}  title={profitTrendTitle}  chartTheme={chartTheme} />}
                    </div>
                )}
                {(expenseBreakdown || revenueForecast) && (
                    <div className="fd-charts-row" style={{ marginTop: 8 }}>
                        {expenseBreakdown && <ExpensePieChart data={expenseBreakdown} chartTheme={chartTheme} />}
                        {revenueForecast  && <ForecastBarChart data={revenueForecast} chartTheme={chartTheme} />}
                    </div>
                )}
            </Section>

            {/* ── 4. EXECUTIVE SUMMARY ── */}
            <Section id="fd-summary" icon="📋" title="Executive Summary"
                collapsed={collapsed['fd-summary']} onToggle={toggleCollapse}>
                {dashboard.executive_overview && (
                    <div className="fd-executive-card">
                        <p>{dashboard.executive_overview}</p>
                    </div>
                )}
                {(dashboard.key_findings || []).length > 0 && (
                    <div className="fd-findings-grid">
                        {dashboard.key_findings.map((item, i) => (
                            <div key={i} className="fd-finding-card">
                                <span className="fd-finding-bullet">{i + 1}</span>
                                <span className="fd-finding-text">{item}</span>
                            </div>
                        ))}
                    </div>
                )}
            </Section>

            {/* ── 5. RISKS & OPPORTUNITIES ── */}
            <Section id="fd-risks" icon="⚠️" title="Risks & Opportunities"
                collapsed={collapsed['fd-risks']} onToggle={toggleCollapse}>
                {(dashboard.risks_opportunities || []).length > 0 ? (
                    <div className="fd-risks-list">
                        {dashboard.risks_opportunities.map((item, i) => (
                            <div key={i} className="fd-risk-card">
                                <span className="fd-risk-icon">⚡</span>
                                <span className="fd-risk-text">{item}</span>
                            </div>
                        ))}
                    </div>
                ) : (
                    <div className="fd-no-risks">✅ No significant risks detected at this time.</div>
                )}
            </Section>

            {/* ── 6. RECOMMENDED ACTIONS ── */}
            <Section id="fd-actions" icon="🚀" title="Recommended Actions"
                collapsed={collapsed['fd-actions']} onToggle={toggleCollapse}>
                {(dashboard.recommendations || []).length > 0 ? (
                    <div className="fd-actions-list">
                        {dashboard.recommendations.map((item, i) => (
                            <div key={i} className="fd-action-card">
                                <span className="fd-action-num">{i + 1}</span>
                                <span className="fd-action-text">{item}</span>
                            </div>
                        ))}
                    </div>
                ) : (
                    <div className="fd-empty">No specific recommendations at this time.</div>
                )}
            </Section>

            {/* ── 7. SMART ALERTS ── */}
            {smartAlerts.length > 0 && (
                <Section id="fd-alerts" icon="🔔"
                    title={<>Smart Alerts <span className={`sa-count-chip ${
                        smartAlerts.some(a => a.severity === 'CRITICAL') ? 'sa-count-chip--critical'
                      : smartAlerts.some(a => a.severity === 'HIGH')     ? 'sa-count-chip--high'
                      : 'sa-count-chip--medium'}`}>{smartAlerts.length}</span></>}
                    collapsed={collapsed['fd-alerts']} onToggle={toggleCollapse}>
                    <SmartAlertsSection alerts={smartAlerts} />
                </Section>
            )}

            {/* ── 8. BENCHMARK COMPARISON (only if available) ── */}
            {benchmarkData?.available && (
                <Section id="fd-benchmark" icon="🏆" title="Industry Benchmark Comparison"
                    collapsed={collapsed['fd-benchmark']} onToggle={toggleCollapse}>
                    <BenchmarkSection data={benchmarkData} />
                </Section>
            )}

            {/* ── 9. PERIOD COMPARISON (only if available) ── */}
            {periodComparison && periodComparison.available && (
                <Section id="fd-period-comparison" icon="📅"
                    title={`${periodComparison.comparison_type} Performance Comparison`}
                    collapsed={collapsed['fd-period-comparison']} onToggle={toggleCollapse}>
                    <PeriodComparisonCard data={periodComparison} />
                </Section>
            )}

            {/* ── 10. FILE COMPARISON (only if multi-file) ── */}
            {fileCompareData?.available && (
                <Section id="fd-file-compare" icon="📂" title="Multi-File Comparison"
                    collapsed={collapsed['fd-file-compare']} onToggle={toggleCollapse}>
                    <FileComparisonSection data={fileCompareData} />
                </Section>
            )}
        </div>

        {/* Modals */}
        {explainerCard && <KPIExplainerModal card={explainerCard} onClose={() => setExplainerCard(null)} />}
        {drilldownSpec  && <DrilldownModal   spec={drilldownSpec}  onClose={() => setDrilldownSpec(null)} />}
        </>
    );
}

export default GuidedDashboard;


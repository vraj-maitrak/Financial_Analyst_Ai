import React from 'react';

function KPICards({ data }) {
    // SINGLE SOURCE OF TRUTH: Use top_kpis from backend
    const kpis = (data.top_kpis || []).map(kpi => ({
        label: kpi.label,
        value: typeof kpi.value === 'number' ? formatNumber(kpi.value) : kpi.value,
        change: kpi.change != null ? `${kpi.change > 0 ? '▲' : '▼'} ${Math.abs(kpi.change).toFixed(1)}%` : null,
        changeType: kpi.trend === 'increasing' || (kpi.change > 0 && kpi.trend !== 'decreasing') ? 'positive' : 'negative',
        description: kpi.description
    }));

    if (kpis.length === 0) return null;

    return (
        <div className="kpi-section">
            <div className="kpi-grid">
                {kpis.map((kpi, index) => (
                    <div key={index} className="kpi-card" title={kpi.description}>
                        <div className="kpi-label">{kpi.label}</div>
                        <div className="kpi-value">{kpi.value}</div>
                        {kpi.change && (
                            <div className={`kpi-change ${kpi.changeType}`}>
                                {kpi.change}
                            </div>
                        )}
                        {kpi.description && <div className="kpi-desc-tooltip">{kpi.description}</div>}
                    </div>
                ))}
            </div>
        </div>
    );
}

// Keep formatters

function formatCurrency(value) {
    if (value >= 1000000) {
        return `$${(value / 1000000).toFixed(2)}M`;
    } else if (value >= 1000) {
        return `$${(value / 1000).toFixed(1)}K`;
    }
    return `$${value.toFixed(0)}`;
}

function formatNumber(value) {
    if (value >= 1000000) {
        return `${(value / 1000000).toFixed(2)}M`;
    } else if (value >= 1000) {
        return `${(value / 1000).toFixed(1)}K`;
    }
    return value.toFixed(0);
}

export default KPICards;

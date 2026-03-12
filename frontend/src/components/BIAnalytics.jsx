import React from 'react';

/**
 * BI Analytics Component
 * Renders analytics sections directly from Python-calculated metrics
 * Independent of LLM output for guaranteed visibility
 */
function BIAnalytics({ biData }) {
    if (!biData || !biData.has_data) {
        return (
            <div className="bi-analytics-section">
                <div className="bi-no-data">
                    <p>📊 Financial analytics will appear here once revenue and cost data are detected.</p>
                </div>
            </div>
        );
    }

    const { financial_metrics, bi_summary } = biData;
    const profitability = bi_summary?.profitability || {};
    const scale = bi_summary?.scale || {};

    // Format currency
    const formatCurrency = (value) => {
        if (!value && value !== 0) return 'N/A';
        const absValue = Math.abs(value);
        if (absValue >= 1000000) {
            return `$${(value / 1000000).toFixed(2)}M`;
        } else if (absValue >= 1000) {
            return `$${(value / 1000).toFixed(1)}K`;
        }
        return `$${value.toFixed(2)}`;
    };

    // 1. EXECUTIVE SUMMARY
    const isLossMaking = profitability.is_loss_making || false;
    const profitStatus = isLossMaking ? 'LOSS-MAKING' : 'PROFITABLE';
    const statusClass = isLossMaking ? 'status-loss' : 'status-profit';

    const executiveSummary = isLossMaking
        ? `⚠️ The business is currently LOSS-MAKING with a net loss of ${formatCurrency(Math.abs(profitability.total_profit))} (${profitability.profit_margin_pct?.toFixed(1)}% margin).`
        : `✅ The business is PROFITABLE with net profit of ${formatCurrency(profitability.total_profit)} (${profitability.profit_margin_pct?.toFixed(1)}% margin).`;

    // 2. KEY FINDINGS (Quantified Metrics)
    const keyFindings = [
        {
            label: 'Total Revenue',
            value: formatCurrency(scale.total_revenue),
            icon: '💰'
        },
        {
            label: 'Total Cost',
            value: formatCurrency(scale.total_cost),
            icon: '💸'
        },
        {
            label: 'Net Profit',
            value: formatCurrency(profitability.total_profit),
            icon: profitability.total_profit >= 0 ? '📈' : '📉',
            highlight: true
        },
        {
            label: 'Profit Margin',
            value: `${profitability.profit_margin_pct?.toFixed(1)}%`,
            icon: '📊'
        }
    ];

    // 3. RISKS & OPPORTUNITIES
    const risks = [];
    const opportunities = [];

    if (isLossMaking) {
        risks.push({
            severity: 'critical',
            text: `CRITICAL: Operating at ${profitability.profit_margin_pct?.toFixed(1)}% negative margin`
        });
        risks.push({
            severity: 'high',
            text: `Total losses amount to ${formatCurrency(Math.abs(profitability.total_profit))}`
        });
    }

    if (profitability.profit_trend === 'deteriorating') {
        risks.push({
            severity: 'high',
            text: 'Profit trend is deteriorating over time'
        });
    } else if (profitability.profit_trend === 'improving') {
        opportunities.push({
            text: 'Profit trend is improving - momentum is positive'
        });
    }

    if (profitability.profit_margin_pct < 10 && profitability.profit_margin_pct > 0) {
        risks.push({
            severity: 'medium',
            text: 'Profit margin below 10% - limited buffer for cost increases'
        });
    }

    if (!isLossMaking && profitability.profit_margin_pct > 15) {
        opportunities.push({
            text: `Strong ${profitability.profit_margin_pct?.toFixed(1)}% margin provides reinvestment capacity`
        });
    }

    // 4. RECOMMENDATIONS
    const recommendations = [];

    if (isLossMaking) {
        recommendations.push('🔴 URGENT: Conduct immediate cost structure review');
        recommendations.push('🔍 Analyze revenue streams for underperformance');
        recommendations.push('⚡ Implement short-term cash preservation measures');
    } else {
        if (profitability.profit_margin_pct < 10) {
            recommendations.push('📊 Monitor cost trends closely to protect thin margins');
        }
        recommendations.push('💡 Identify opportunities to reinvest profits into growth');
        recommendations.push('🎯 Maintain current operational efficiency');
    }

    return (
        <div className="bi-analytics-section">
            {/* 1. EXECUTIVE SUMMARY */}
            <div className={`bi-executive-summary ${statusClass}`}>
                <div className="bi-summary-header">
                    <h3>📢 Executive Summary</h3>
                    <span className={`bi-status-badge ${statusClass}`}>{profitStatus}</span>
                </div>
                <p className="bi-summary-text">{executiveSummary}</p>
            </div>

            <div className="bi-content-grid">
                {/* LEFT COLUMN */}
                <div className="bi-main-column">
                    {/* 2. KEY FINDINGS */}
                    <div className="bi-card">
                        <h3 className="bi-card-header">🔍 Key Financial Metrics</h3>
                        <div className="bi-metrics-grid">
                            {keyFindings.map((finding, idx) => (
                                <div key={idx} className={`bi-metric-item ${finding.highlight ? 'highlight' : ''}`}>
                                    <span className="bi-metric-icon">{finding.icon}</span>
                                    <div className="bi-metric-content">
                                        <div className="bi-metric-label">{finding.label}</div>
                                        <div className="bi-metric-value">{finding.value}</div>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>

                    {/* PROFIT TREND INDICATOR */}
                    {profitability.profit_trend && profitability.profit_trend !== 'unknown' && (
                        <div className="bi-card">
                            <h3 className="bi-card-header">📈 Profit Trend Analysis</h3>
                            <div className="bi-trend-indicator">
                                <span className={`trend-badge trend-${profitability.profit_trend}`}>
                                    {profitability.profit_trend === 'improving' && '↗️ Improving'}
                                    {profitability.profit_trend === 'deteriorating' && '↘️ Deteriorating'}
                                    {profitability.profit_trend === 'stable' && '→ Stable'}
                                </span>
                                <p className="trend-description">
                                    {profitability.profit_trend === 'improving' && 'Profit is increasing over the analysis period'}
                                    {profitability.profit_trend === 'deteriorating' && 'Profit is decreasing over the analysis period'}
                                    {profitability.profit_trend === 'stable' && 'Profit remains relatively constant'}
                                </p>
                            </div>
                        </div>
                    )}
                </div>

                {/* RIGHT COLUMN */}
                <div className="bi-side-column">
                    {/* 3. RISKS & OPPORTUNITIES */}
                    <div className="bi-card">
                        <h3 className="bi-card-header">⚠️ Risks & Opportunities</h3>

                        {risks.length > 0 && (
                            <div className="bi-risks-section">
                                <h4 className="bi-subsection-title">Risks</h4>
                                <ul className="bi-list">
                                    {risks.map((risk, idx) => (
                                        <li key={idx} className={`bi-risk-item severity-${risk.severity}`}>
                                            <span className="risk-bullet">⚡</span>
                                            {risk.text}
                                        </li>
                                    ))}
                                </ul>
                            </div>
                        )}

                        {opportunities.length > 0 && (
                            <div className="bi-opportunities-section">
                                <h4 className="bi-subsection-title">Opportunities</h4>
                                <ul className="bi-list">
                                    {opportunities.map((opp, idx) => (
                                        <li key={idx} className="bi-opportunity-item">
                                            <span className="opp-bullet">✨</span>
                                            {opp.text}
                                        </li>
                                    ))}
                                </ul>
                            </div>
                        )}

                        {risks.length === 0 && opportunities.length === 0 && (
                            <p className="bi-no-items">No significant risks or opportunities identified.</p>
                        )}
                    </div>

                    {/* 5. RECOMMENDATIONS */}
                    <div className="bi-card">
                        <h3 className="bi-card-header">🚀 Recommended Actions</h3>
                        <ul className="bi-recommendations-list">
                            {recommendations.map((rec, idx) => (
                                <li key={idx} className="bi-recommendation-item">
                                    {rec}
                                </li>
                            ))}
                        </ul>
                    </div>
                </div>
            </div>
        </div>
    );
}

export default BIAnalytics;

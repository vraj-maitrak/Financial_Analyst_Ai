styles = """
/* ====================================================
   GUIDED ANALYTICS FLOW STYLES
   ==================================================== */

.dashboard-subtitle {
    color: var(--secondary-color);
    margin-bottom: 2rem;
    font-size: 1.1rem;
}

.section-title-clean {
    font-size: 1.4rem;
    font-weight: 700;
    color: var(--text-color);
    margin-bottom: 1.5rem;
    border-bottom: 2px solid #f1f3f5;
    padding-bottom: 0.5rem;
}

/* KPI Cards Custom */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
    gap: 1.5rem;
    margin-bottom: 3rem;
}

.kpi-card-custom {
    background: var(--card-bg);
    border: 1px solid var(--border-color);
    border-radius: 12px;
    padding: 1.5rem;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
}

.kpi-label {
    color: var(--secondary-color);
    font-size: 0.9rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-bottom: 0.5rem;
}

.kpi-value {
    font-size: 2rem;
    font-weight: 800;
    color: var(--text-color);
}

.kpi-change {
    margin-top: 0.5rem;
    font-size: 0.95rem;
    font-weight: 600;
}

.kpi-change.increasing { color: var(--success-color); }
.kpi-change.decreasing { color: var(--danger-color); }
.kpi-change.volatile { color: var(--warning-color); }

/* Option Cards */
.options-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 1.5rem;
    margin-bottom: 4rem;
}

.option-card {
    background: var(--card-bg);
    border: 2px solid transparent;
    border-radius: 14px;
    padding: 1.5rem;
    cursor: pointer;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    box-shadow: 0 4px 15px rgba(0, 0, 0, 0.05);
    display: flex;
    flex-direction: column;
}

.option-card:hover {
    transform: translateY(-5px);
    border-color: var(--primary-color);
    box-shadow: 0 10px 25px rgba(0, 120, 212, 0.15);
}

.option-card.selected {
    border-color: var(--primary-color);
    background: rgba(0, 120, 212, 0.03);
}

.option-type-tag {
    display: inline-block;
    padding: 4px 10px;
    background: #eef7ff;
    color: var(--primary-color);
    border-radius: 6px;
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    margin-bottom: 1rem;
    width: fit-content;
}

.option-title {
    font-size: 1.2rem;
    font-weight: 700;
    color: var(--text-color);
    margin-bottom: 0.75rem;
}

.option-reason {
    font-size: 0.95rem;
    color: var(--secondary-color);
    line-height: 1.5;
    margin-bottom: 1.5rem;
    flex-grow: 1;
}

.option-confidence {
    font-size: 0.8rem;
    font-weight: 600;
    margin-bottom: 1rem;
}

.option-confidence.high { color: var(--success-color); }
.option-confidence.medium { color: var(--warning-color); }
.option-confidence.low { color: var(--danger-color); }

.option-action {
    color: var(--primary-color);
    font-weight: 700;
    font-size: 0.9rem;
}

/* Content Viewer */
.content-viewer-section {
    background: #fcfcfc;
    border: 1px solid var(--border-color);
    border-radius: 16px;
    padding: 2.5rem;
    margin-bottom: 3rem;
    animation: fadeIn 0.5s ease-out;
}

.detailed-content {
    max-width: 900px;
    margin: 0 auto;
}

.content-meta {
    display: flex;
    gap: 1rem;
    margin-bottom: 2rem;
}

.confidence-tag {
    padding: 5px 12px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 800;
}

.confidence-tag.high { background: #e6fcf5; color: #099268; }
.confidence-tag.medium { background: #fff9db; color: #f08c00; }
.confidence-tag.low { background: #fff5f5; color: #fa5252; }

.content-type-tag {
    background: #f1f3f5;
    color: #495057;
    padding: 5px 12px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 700;
}

.chart-area {
    margin-bottom: 2.5rem;
    background: white;
    padding: 1rem;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0,0,0,0.02);
}

.generated-chart-img {
    width: 100%;
    height: auto;
    border-radius: 8px;
}

.text-content {
    font-size: 1.1rem;
    line-height: 1.8;
    color: #343a40;
    margin-bottom: 3rem;
    white-space: pre-wrap;
}

.content-footer-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
    gap: 1.5rem;
}

.footer-card {
    background: white;
    padding: 1.5rem;
    border-radius: 12px;
    border-left: 4px solid var(--primary-color);
    box-shadow: 0 2px 8px rgba(0,0,0,0.05);
}

.footer-card.gap { border-left-color: var(--warning-color); }
.footer-card.next { border-left-color: var(--success-color); }

.footer-card h4 {
    margin-top: 0;
    margin-bottom: 1rem;
    font-size: 1rem;
    color: #495057;
}

.footer-card ul {
    margin: 0;
    padding-left: 1.2rem;
}

.footer-card li {
    margin-bottom: 0.5rem;
    font-size: 0.9rem;
    color: #495057;
}

/* Data Gaps Alert */
.data-gap-container {
    background: #fff9db;
    border: 1px solid #ffe066;
    border-radius: 10px;
    padding: 1.2rem;
    margin-bottom: 2.5rem;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
}

.data-gap-header {
    font-weight: 700;
    color: #f08c00;
    font-size: 0.9rem;
}

.data-gap-content {
    font-size: 0.95rem;
    color: #856404;
}

.content-loading {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1rem;
    padding: 3rem;
    color: var(--secondary-color);
}

@keyframes fadeIn {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
}
"""

with open('frontend/src/insight-first.css', 'a', encoding='utf-8') as f:
    f.write(styles)

print("Successfully appended guided analytics styles to insight-first.css")

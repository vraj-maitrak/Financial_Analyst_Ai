"""
benchmarks.py — Industry Benchmark Comparison Engine
Compares dashboard KPIs against curated industry averages.
Fully deterministic — no LLM calls.
"""
from __future__ import annotations
from typing import Optional

# ── Industry benchmark database ──────────────────────────────────────────────
# Structure: sector → { metric_key: { label, value, unit, source } }
INDUSTRY_BENCHMARKS: dict = {
    "retail": {
        "profit_margin":   {"label": "Net Profit Margin",   "value": 5.5,   "unit": "%",  "source": "NRF 2024"},
        "gross_margin":    {"label": "Gross Margin",        "value": 38.0,  "unit": "%",  "source": "NRF 2024"},
        "aov":             {"label": "Avg Order Value",     "value": 2200,  "unit": "₹",  "source": "FICCI India", "notes": "Approx INR"},
        "revenue_growth":  {"label": "Revenue Growth YoY",  "value": 12.0,  "unit": "%",  "source": "IBEF 2024"},
    },
    "ecommerce": {
        "profit_margin":   {"label": "Net Profit Margin",   "value": 3.0,   "unit": "%",  "source": "Statista 2024"},
        "gross_margin":    {"label": "Gross Margin",        "value": 42.0,  "unit": "%",  "source": "Statista 2024"},
        "aov":             {"label": "Avg Order Value",     "value": 1800,  "unit": "₹",  "source": "Unicommerce India"},
        "revenue_growth":  {"label": "Revenue Growth YoY",  "value": 18.5,  "unit": "%",  "source": "IBEF 2024"},
    },
    "saas": {
        "profit_margin":   {"label": "Net Profit Margin",   "value": 15.0,  "unit": "%",  "source": "KeyBanc 2024"},
        "gross_margin":    {"label": "Gross Margin",        "value": 72.0,  "unit": "%",  "source": "KeyBanc 2024"},
        "revenue_growth":  {"label": "Revenue Growth YoY",  "value": 25.0,  "unit": "%",  "source": "SaaS Capital"},
        "cac_ratio":       {"label": "CAC Payback (months)","value": 18,    "unit": "mo", "source": "OpenView 2024"},
    },
    "manufacturing": {
        "profit_margin":   {"label": "Net Profit Margin",   "value": 8.0,   "unit": "%",  "source": "Deloitte 2024"},
        "gross_margin":    {"label": "Gross Margin",        "value": 28.0,  "unit": "%",  "source": "Deloitte 2024"},
        "revenue_growth":  {"label": "Revenue Growth YoY",  "value": 7.5,   "unit": "%",  "source": "CMIE 2024"},
    },
    "hospitality": {
        "profit_margin":   {"label": "Net Profit Margin",   "value": 6.0,   "unit": "%",  "source": "HVS 2024"},
        "gross_margin":    {"label": "Gross Margin",        "value": 55.0,  "unit": "%",  "source": "HVS 2024"},
        "revenue_growth":  {"label": "Revenue Growth YoY",  "value": 14.0,  "unit": "%",  "source": "FHRAI 2024"},
    },
    "generic": {
        "profit_margin":   {"label": "Net Profit Margin",   "value": 8.0,   "unit": "%",  "source": "Damodaran 2024"},
        "gross_margin":    {"label": "Gross Margin",        "value": 40.0,  "unit": "%",  "source": "Damodaran 2024"},
        "revenue_growth":  {"label": "Revenue Growth YoY",  "value": 10.0,  "unit": "%",  "source": "IMF World 2024"},
    },
}

# ── Sector auto-detection from column names / file names ─────────────────────
SECTOR_KEYWORDS = {
    "retail":        ["shop", "store", "retail", "product", "sku", "inventory", "pos"],
    "ecommerce":     ["order", "cart", "checkout", "delivery", "shipping", "marketplace"],
    "saas":          ["subscription", "mrr", "arr", "churn", "license", "seat", "user_id"],
    "manufacturing": ["factory", "production", "units_produced", "raw_material", "cogs"],
    "hospitality":   ["hotel", "room", "occupancy", "restaurant", "booking", "guest"],
}


def detect_sector(parsed_data: dict) -> str:
    """Auto-detect industry sector from column names and file names."""
    # Gather all column names + file names
    tokens: list[str] = []
    for fname, meta in parsed_data.items():
        tokens.append(fname.lower())
        cols = meta.get("columns", [])
        tokens.extend([str(c).lower() for c in cols])

    all_text = " ".join(tokens)

    best_sector, best_score = "generic", 0
    for sector, keywords in SECTOR_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in all_text)
        if score > best_score:
            best_score, best_sector = score, sector

    return best_sector


def _delta_label(actual: float, benchmark: float, unit: str) -> tuple[str, str]:
    """Return human-readable delta and a direction string."""
    diff = actual - benchmark
    pct = (diff / benchmark * 100) if benchmark != 0 else 0
    direction = "above" if diff > 0 else "below"
    sign = "+" if diff > 0 else ""
    if unit == "%":
        label = f"{sign}{diff:.1f}pp {direction} benchmark"
    elif unit == "₹":
        label = f"{sign}₹{abs(diff):,.0f} {direction} benchmark"
    else:
        label = f"{sign}{diff:.1f} {unit} {direction} benchmark"
    return label, direction


def compare_benchmarks(
    financial_metrics: dict,
    parsed_data: dict,
    sector_override: Optional[str] = None,
) -> dict:
    """
    Compare extracted financial metrics against industry benchmarks.

    Returns a dict with:
      sector, comparisons (list), summary, overall_rating
    """
    sector = sector_override or detect_sector(parsed_data)
    benchmarks = INDUSTRY_BENCHMARKS.get(sector, INDUSTRY_BENCHMARKS["generic"])

    comparisons: list[dict] = []

    # ── Profit Margin ──────────────────────────────────────────────────────
    pm = financial_metrics.get("profit_margin", {})
    if pm and pm.get("value") is not None and not pm.get("error"):
        actual_val = float(pm["value"])
        bm = benchmarks.get("profit_margin")
        if bm:
            delta_label, direction = _delta_label(actual_val, bm["value"], "%")
            status = "good" if actual_val >= bm["value"] else "needs_attention" if actual_val >= bm["value"] * 0.7 else "critical"
            comparisons.append({
                "metric":    "Net Profit Margin",
                "actual":    f"{actual_val:.1f}%",
                "benchmark": f"{bm['value']:.1f}%",
                "delta":     delta_label,
                "direction": direction,
                "status":    status,
                "source":    bm["source"],
                "icon":      "📊",
            })

    # ── Gross Margin ───────────────────────────────────────────────────────
    gm = financial_metrics.get("gross_margin", {})
    if gm and gm.get("value") is not None and not gm.get("error"):
        actual_val = float(gm["value"])
        bm = benchmarks.get("gross_margin")
        if bm:
            delta_label, direction = _delta_label(actual_val, bm["value"], "%")
            status = "good" if actual_val >= bm["value"] else "needs_attention" if actual_val >= bm["value"] * 0.75 else "critical"
            comparisons.append({
                "metric":    "Gross Margin",
                "actual":    f"{actual_val:.1f}%",
                "benchmark": f"{bm['value']:.1f}%",
                "delta":     delta_label,
                "direction": direction,
                "status":    status,
                "source":    bm["source"],
                "icon":      "📈",
            })

    # ── Revenue Growth (from period comparison if available) ───────────────
    # (This is optional — skip if no trend data)

    # ── AOV (if present) ──────────────────────────────────────────────────
    aov_data = financial_metrics.get("aov", {})
    if aov_data and aov_data.get("value") is not None and not aov_data.get("error"):
        bm_aov = benchmarks.get("aov")
        if bm_aov:
            actual_val = float(aov_data["value"])
            delta_label, direction = _delta_label(actual_val, bm_aov["value"], "₹")
            status = "good" if actual_val >= bm_aov["value"] else "needs_attention"
            comparisons.append({
                "metric":    "Avg Order Value",
                "actual":    f"₹{actual_val:,.0f}",
                "benchmark": f"₹{bm_aov['value']:,.0f}",
                "delta":     delta_label,
                "direction": direction,
                "status":    status,
                "source":    bm_aov["source"],
                "icon":      "🛒",
            })

    # ── Overall Rating ─────────────────────────────────────────────────────
    if not comparisons:
        return {"available": False, "sector": sector, "reason": "Insufficient metrics for benchmarking"}

    good_count = sum(1 for c in comparisons if c["status"] == "good")
    total = len(comparisons)
    pct_good = good_count / total * 100

    if pct_good >= 66:
        overall = {"rating": "STRONG", "label": "Above Industry", "color": "#16a34a", "icon": "🏆"}
    elif pct_good >= 33:
        overall = {"rating": "AVERAGE", "label": "On Par with Industry", "color": "#d97706", "icon": "📊"}
    else:
        overall = {"rating": "BELOW",   "label": "Below Industry",        "color": "#dc2626", "icon": "⚠️"}

    above = [c["metric"] for c in comparisons if c["direction"] == "above"]
    below = [c["metric"] for c in comparisons if c["direction"] == "below"]

    summary = f"Your business is performing {overall['rating'].lower()} average for the {sector.title()} sector. "
    if above:
        summary += f"Strengths: {', '.join(above)}. "
    if below:
        summary += f"Areas to improve: {', '.join(below)}."

    return {
        "available":    True,
        "sector":       sector,
        "sector_label": sector.replace("_", " ").title(),
        "comparisons":  comparisons,
        "overall":      overall,
        "summary":      summary,
        "sources_note": "Benchmarks sourced from NRF, Damodaran, IBEF, and sector-specific reports (2024).",
    }

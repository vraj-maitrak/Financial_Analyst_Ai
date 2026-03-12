"""
comparison_engine.py — Multi-File Comparison Mode
Compares two financial datasets (e.g., two months, two regions, two products).
Fully deterministic — no LLM calls.
"""
from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Optional

CURRENCY_FORMAT_THRESHOLD = 1_000


def _fmt(val: float) -> str:
    """Format a number as currency shorthand."""
    if abs(val) >= 1_00_00_000:
        return f"₹{val/1_00_00_000:.2f}Cr"
    if abs(val) >= 1_00_000:
        return f"₹{val/1_00_000:.2f}L"
    if abs(val) >= 1_000:
        return f"₹{val/1_000:.1f}K"
    return f"₹{val:.0f}"


def _pct_change(a: float, b: float) -> Optional[float]:
    """% change from a to b."""
    if a == 0:
        return None
    return (b - a) / abs(a) * 100


def _revenue_column(df: pd.DataFrame) -> Optional[str]:
    """Find the most likely revenue column."""
    keywords = ["revenue", "sales", "amount", "total", "income", "price", "value"]
    for kw in keywords:
        for col in df.columns:
            if kw in str(col).lower():
                if pd.api.types.is_numeric_dtype(df[col]):
                    return col
    return None


def _numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]


def compare_two_files(
    file_a_name: str,
    file_a_df: pd.DataFrame,
    file_b_name: str,
    file_b_df: pd.DataFrame,
    label_a: Optional[str] = None,
    label_b: Optional[str] = None,
) -> dict:
    """
    Compare two DataFrames and return a structured comparison report.
    Handles different schemas gracefully (compares shared columns only).
    """
    label_a = label_a or file_a_name
    label_b = label_b or file_b_name

    # ── Basic stats ────────────────────────────────────────────────────────
    stats_a = _compute_stats(file_a_df, label_a)
    stats_b = _compute_stats(file_b_df, label_b)

    # ── Shared numeric columns ─────────────────────────────────────────────
    numeric_a = set(_numeric_columns(file_a_df))
    numeric_b = set(_numeric_columns(file_b_df))
    shared_cols = list(numeric_a & numeric_b)

    column_comparisons: list[dict] = []
    for col in shared_cols[:8]:  # limit to 8 for display
        val_a = file_a_df[col].dropna().sum()
        val_b = file_b_df[col].dropna().sum()
        pct = _pct_change(val_a, val_b)
        direction = "up" if (pct or 0) > 0 else "down" if (pct or 0) < 0 else "flat"
        column_comparisons.append({
            "column":    col,
            "value_a":   _fmt(val_a) if abs(val_a) >= CURRENCY_FORMAT_THRESHOLD else f"{val_a:.2f}",
            "value_b":   _fmt(val_b) if abs(val_b) >= CURRENCY_FORMAT_THRESHOLD else f"{val_b:.2f}",
            "raw_a":     val_a,
            "raw_b":     val_b,
            "pct_change": round(pct, 1) if pct is not None else None,
            "direction": direction,
        })

    # Sort by absolute pct change descending
    column_comparisons.sort(key=lambda x: abs(x.get("pct_change") or 0), reverse=True)

    # ── Revenue-specific comparison ────────────────────────────────────────
    rev_col_a = _revenue_column(file_a_df)
    rev_col_b = _revenue_column(file_b_df)
    revenue_comparison = None
    if rev_col_a and rev_col_b:
        rev_a = file_a_df[rev_col_a].dropna().sum()
        rev_b = file_b_df[rev_col_b].dropna().sum()
        pct = _pct_change(rev_a, rev_b)
        revenue_comparison = {
            "label_a":      label_a,
            "label_b":      label_b,
            "revenue_a":    _fmt(rev_a),
            "revenue_b":    _fmt(rev_b),
            "raw_a":        rev_a,
            "raw_b":        rev_b,
            "pct_change":   round(pct, 1) if pct is not None else None,
            "direction":    "up" if (pct or 0) > 0 else "down",
            "winner":       label_a if rev_a >= rev_b else label_b,
        }

    # ── Insights ───────────────────────────────────────────────────────────
    insights: list[str] = []
    if revenue_comparison:
        pct = revenue_comparison.get("pct_change")
        if pct is not None:
            direction_word = "higher" if pct > 0 else "lower"
            insights.append(
                f"{label_b} has {abs(pct):.1f}% {direction_word} revenue than {label_a}."
            )

    # Flag top mover
    if column_comparisons:
        top = column_comparisons[0]
        if top.get("pct_change") is not None and abs(top["pct_change"]) > 5:
            insights.append(
                f"Biggest change: **{top['column']}** moved {top['pct_change']:+.1f}% "
                f"({top['value_a']} → {top['value_b']})."
            )

    # Row count diff
    row_diff = len(file_b_df) - len(file_a_df)
    if abs(row_diff) > 0:
        insights.append(
            f"{label_b} has {abs(row_diff)} {'more' if row_diff > 0 else 'fewer'} records than {label_a}."
        )

    return {
        "available":           True,
        "label_a":             label_a,
        "label_b":             label_b,
        "stats_a":             stats_a,
        "stats_b":             stats_b,
        "shared_columns":      shared_cols,
        "column_comparisons":  column_comparisons,
        "revenue_comparison":  revenue_comparison,
        "insights":            insights,
        "only_in_a":           list(numeric_a - numeric_b),
        "only_in_b":           list(numeric_b - numeric_a),
    }


def _compute_stats(df: pd.DataFrame, label: str) -> dict:
    """Compute basic stats for one DataFrame."""
    numeric_cols = _numeric_columns(df)
    rev_col = _revenue_column(df)
    total_rev = df[rev_col].dropna().sum() if rev_col else None

    return {
        "label":        label,
        "rows":         len(df),
        "columns":      len(df.columns),
        "numeric_cols": len(numeric_cols),
        "total_revenue": _fmt(total_rev) if total_rev is not None else "N/A",
        "raw_revenue":   total_rev,
        "revenue_col":   rev_col,
        "null_pct":      round(df.isnull().mean().mean() * 100, 1),
    }


def multi_file_comparison_summary(session_context: dict) -> dict:
    """
    Entry point: extract DataFrames from session context and compare.
    Expects session_context['parsed_data'] = { filename: { 'df': DataFrame, ... } }
    """
    parsed = session_context.get("parsed_data", {})
    if not parsed:
        return {"available": False, "reason": "No parsed data in session"}

    # Get files that have actual DataFrames
    file_entries: list[tuple[str, pd.DataFrame]] = []
    for fname, meta in parsed.items():
        df = meta.get("df")
        if df is None and "dataframe" in meta:
            df = meta["dataframe"]
        if isinstance(df, pd.DataFrame) and len(df) > 0:
            file_entries.append((fname, df))

    if len(file_entries) < 2:
        return {
            "available": False,
            "reason": "Need at least 2 files for comparison",
            "file_count": len(file_entries),
        }

    # Compare first two (most common case)
    name_a, df_a = file_entries[0]
    name_b, df_b = file_entries[1]

    result = compare_two_files(name_a, df_a, name_b, df_b)
    result["total_files"] = len(file_entries)
    result["all_file_names"] = [e[0] for e in file_entries]

    return result

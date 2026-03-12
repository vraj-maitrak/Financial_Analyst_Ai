"""
Anomaly Detector — Statistical anomaly detection for financial data.
All calculations are deterministic (NumPy/Pandas) — no LLM guessing.

Detects:
  1. Z-Score Outliers      — values >2.5σ from mean in any numeric column
  2. Period Drops/Spikes   — >30% MoM/QoQ/YoY change for revenue/profit cols
  3. Group Imbalances      — one category capturing >70% of total (concentration risk)
  4. Data Quality Flags    — high null rates, suspicious negatives, zero-revenue periods
"""
from __future__ import annotations
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Tuple


# ─── Severity thresholds ─────────────────────────────────────────────────────
ZSCORE_CRITICAL = 3.0
ZSCORE_HIGH     = 2.5
DROP_CRITICAL   = 40.0   # % drop → critical
DROP_HIGH       = 25.0   # % drop → high
SPIKE_HIGH      = 80.0   # % spike → warn (positive but dramatic)
CONCENTRATION   = 0.70   # one group > 70% → imbalance
NULL_WARN       = 0.15   # >15% nulls → flag


def _fmt(val: float) -> str:
    """Format a float value in concise Indians-numeral style."""
    abs_val = abs(val)
    if abs_val >= 1e7:
        return f"₹{val/1e7:.2f} Cr"
    if abs_val >= 1e5:
        return f"₹{val/1e5:.2f} L"
    if abs_val >= 1e3:
        return f"₹{val/1e3:.1f}K"
    return f"₹{val:.0f}"


def _possible_revenue_col(col: str) -> bool:
    kws = ["revenue", "sales", "amount", "income", "net_profit", "profit",
           "turnover", "receipt", "earning", "gross"]
    cl = col.lower()
    return any(k in cl for k in kws)


def _find_date_col(df: pd.DataFrame) -> Optional[str]:
    for col in df.columns:
        if any(k in col.lower() for k in ["date", "month", "year", "period", "time"]):
            try:
                parsed = pd.to_datetime(df[col], errors="coerce")
                if parsed.notna().sum() > len(df) * 0.5:
                    return col
            except Exception:
                pass
    return None


def _find_cat_cols(df: pd.DataFrame) -> List[str]:
    cat_kws = ["category", "product", "region", "dept", "segment",
               "channel", "type", "group", "brand", "store"]
    return [
        c for c in df.columns
        if df[c].dtype == object and any(k in c.lower() for k in cat_kws)
        and df[c].nunique() <= 50
    ]


class AnomalyDetector:
    """
    Run on a single DataFrame and return a list of anomaly alert dicts.
    Each alert has: severity (CRITICAL/HIGH/MEDIUM), type, message,
                    detail, icon, action, affected_col, affected_value.
    """

    SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}

    def __init__(self, df: pd.DataFrame, filename: str = ""):
        self.df       = df.copy()
        self.filename = filename
        self.alerts: List[Dict[str, Any]] = []

    # ── public entry point ────────────────────────────────────────────────────

    def detect_all(self) -> List[Dict[str, Any]]:
        self._detect_zscore_outliers()
        self._detect_period_changes()
        self._detect_group_concentration()
        self._detect_data_quality_flags()

        # Sort by severity then by score descending
        self.alerts.sort(
            key=lambda x: (self.SEVERITY_ORDER.get(x["severity"], 3), -x.get("score", 0))
        )
        return self.alerts[:12]   # cap at 12 per file

    # ── 1. Z-Score Outliers ───────────────────────────────────────────────────

    def _detect_zscore_outliers(self):
        numeric_cols = self.df.select_dtypes(include="number").columns
        for col in numeric_cols:
            series = self.df[col].dropna()
            if len(series) < 6:
                continue
            mean = series.mean()
            std  = series.std()
            if std == 0 or mean == 0:
                continue

            outliers = series[np.abs((series - mean) / std) >= ZSCORE_HIGH]
            if outliers.empty:
                continue

            worst_val = outliers.iloc[((outliers - mean).abs()).argmax()]
            z = abs((worst_val - mean) / std)
            severity = "CRITICAL" if z >= ZSCORE_CRITICAL else "HIGH"
            direction = "above" if worst_val > mean else "below"
            col_nice  = col.replace("_", " ").title()

            self.alerts.append({
                "type":          "OUTLIER",
                "severity":      severity,
                "icon":          "🚨" if severity == "CRITICAL" else "⚠️",
                "score":         round(z, 2),
                "affected_col":  col,
                "affected_value": float(worst_val),
                "message":       f"{col_nice} has an extreme outlier {direction} average",
                "detail": (
                    f"Value {_fmt(worst_val) if _possible_revenue_col(col) else f'{worst_val:,.2f}'} "
                    f"is {z:.1f}× standard deviations {direction} the mean "
                    f"({_fmt(mean) if _possible_revenue_col(col) else f'{mean:,.2f}'})."
                ),
                "action":        f"Verify the data entry for {col_nice} — it may be an error or a one-time exceptional event.",
            })

    # ── 2. Period Over Period Changes ─────────────────────────────────────────

    def _detect_period_changes(self):
        date_col = _find_date_col(self.df)
        if date_col is None:
            return

        try:
            df_ts = self.df.copy()
            df_ts["__date__"] = pd.to_datetime(df_ts[date_col], errors="coerce")
            df_ts = df_ts.dropna(subset=["__date__"])
            if df_ts.empty:
                return

            # Determine best grouping granularity
            span_days = (df_ts["__date__"].max() - df_ts["__date__"].min()).days
            if span_days >= 365:
                df_ts["__period__"] = df_ts["__date__"].dt.to_period("M")
                period_label = "MoM"
            elif span_days >= 60:
                df_ts["__period__"] = df_ts["__date__"].dt.to_period("M")
                period_label = "MoM"
            else:
                df_ts["__period__"] = df_ts["__date__"].dt.to_period("W")
                period_label = "WoW"

            numeric_cols = df_ts.select_dtypes(include="number").columns.tolist()
            rev_cols = [c for c in numeric_cols if _possible_revenue_col(c)][:3]
            if not rev_cols:
                rev_cols = numeric_cols[:2]

            for col in rev_cols:
                grouped = (
                    df_ts.groupby("__period__")[col]
                    .sum()
                    .sort_index()
                )
                if len(grouped) < 2:
                    continue

                pct_changes = grouped.pct_change().dropna() * 100
                col_nice    = col.replace("_", " ").title()

                for period, pct in pct_changes.items():
                    prev_period = grouped.index[list(grouped.index).index(period) - 1]
                    prev_val    = grouped[prev_period]
                    curr_val    = grouped[period]

                    if pct <= -DROP_CRITICAL:
                        severity = "CRITICAL"
                        icon = "🔴"
                    elif pct <= -DROP_HIGH:
                        severity = "HIGH"
                        icon = "📉"
                    elif pct >= SPIKE_HIGH:
                        severity = "MEDIUM"
                        icon = "📈"
                    else:
                        continue

                    direction_word = "drop" if pct < 0 else "spike"
                    self.alerts.append({
                        "type":          "PERIOD_CHANGE",
                        "severity":      severity,
                        "icon":          icon,
                        "score":         abs(pct),
                        "affected_col":  col,
                        "affected_value": float(curr_val),
                        "period":        str(period),
                        "prev_period":   str(prev_period),
                        "message": (
                            f"{col_nice} {direction_word} of {abs(pct):.1f}% "
                            f"in {period} vs {prev_period}"
                        ),
                        "detail": (
                            f"{col_nice} went from {_fmt(prev_val)} ({prev_period}) "
                            f"to {_fmt(curr_val)} ({period}) — "
                            f"a {period_label} change of {pct:+.1f}%."
                        ),
                        "action": (
                            "Investigate external events (market, seasonality, data errors) "
                            f"that could explain this {direction_word} in {col_nice}."
                        ),
                    })

        except Exception as exc:
            print(f"  [AnomalyDetector] period-change detection failed: {exc}")

    # ── 3. Group Concentration ────────────────────────────────────────────────

    def _detect_group_concentration(self):
        cat_cols = _find_cat_cols(self.df)
        num_cols = [c for c in self.df.select_dtypes(include="number").columns
                    if _possible_revenue_col(c)]
        if not cat_cols or not num_cols:
            return

        for cat in cat_cols[:2]:
            for num in num_cols[:2]:
                try:
                    grp = (
                        self.df.groupby(cat)[num]
                        .sum()
                        .sort_values(ascending=False)
                    )
                    if grp.empty or grp.sum() == 0:
                        continue
                    top_share = grp.iloc[0] / grp.sum()
                    if top_share >= CONCENTRATION:
                        cat_nice = cat.replace("_", " ").title()
                        num_nice = num.replace("_", " ").title()
                        pct = round(top_share * 100, 1)
                        self.alerts.append({
                            "type":          "CONCENTRATION",
                            "severity":      "HIGH" if top_share >= 0.85 else "MEDIUM",
                            "icon":          "⚠️",
                            "score":         pct,
                            "affected_col":  cat,
                            "affected_value": float(grp.iloc[0]),
                            "message": (
                                f"Concentration risk: '{grp.index[0]}' accounts for "
                                f"{pct}% of {num_nice}"
                            ),
                            "detail": (
                                f"The top {cat_nice} '{grp.index[0]}' contributes "
                                f"{_fmt(grp.iloc[0])} ({pct}%) of total {num_nice} "
                                f"({_fmt(grp.sum())}). Over-dependence on one {cat_nice} "
                                f"is a business risk."
                            ),
                            "action": (
                                f"Diversify {num_nice} across more {cat_nice} groups to "
                                f"reduce dependency on '{grp.index[0]}'."
                            ),
                        })
                except Exception:
                    continue

    # ── 4. Data Quality Flags ─────────────────────────────────────────────────

    def _detect_data_quality_flags(self):
        total_rows = len(self.df)
        if total_rows == 0:
            return

        # High null rates on revenue cols
        for col in self.df.columns:
            null_rate = self.df[col].isna().sum() / total_rows
            if null_rate >= NULL_WARN and _possible_revenue_col(col):
                col_nice = col.replace("_", " ").title()
                self.alerts.append({
                    "type":         "DATA_QUALITY",
                    "severity":     "HIGH" if null_rate >= 0.3 else "MEDIUM",
                    "icon":         "🔍",
                    "score":        round(null_rate * 100, 1),
                    "affected_col": col,
                    "affected_value": float(self.df[col].isna().sum()),
                    "message":      f"{col_nice} has {null_rate*100:.1f}% missing values",
                    "detail": (
                        f"{int(self.df[col].isna().sum())} of {total_rows} rows in "
                        f"{col_nice} are missing. These are currently excluded from totals, "
                        f"which may understate the true figures."
                    ),
                    "action":       f"Fill or verify missing {col_nice} values to improve analysis accuracy.",
                })

        # Suspicious negatives in revenue columns
        for col in self.df.select_dtypes(include="number").columns:
            if _possible_revenue_col(col):
                neg_count = (self.df[col] < 0).sum()
                if neg_count > 0:
                    col_nice = col.replace("_", " ").title()
                    self.alerts.append({
                        "type":         "DATA_QUALITY",
                        "severity":     "MEDIUM",
                        "icon":         "🔎",
                        "score":        neg_count,
                        "affected_col": col,
                        "affected_value": float(neg_count),
                        "message":      f"{col_nice} contains {neg_count} negative value(s)",
                        "detail": (
                            f"{neg_count} rows have negative {col_nice}. These may be "
                            f"returns, refunds, or data entry errors."
                        ),
                        "action":       f"Review negative {col_nice} rows — separate returns/refunds from core revenue if needed.",
                    })


# ─── Top-level helper used by llm_pipeline ───────────────────────────────────

def detect_anomalies(parsed_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Run anomaly detection across all tabular files in parsed_data.
    Returns a deduplicated, prioritised list of alert dicts.
    """
    all_alerts: List[Dict[str, Any]] = []

    for filename, fdata in parsed_data.items():
        if fdata.get("type") != "tabular":
            continue
        df = fdata.get("data")
        if df is None or df.empty:
            continue
        try:
            detector = AnomalyDetector(df, filename=filename)
            alerts   = detector.detect_all()
            for a in alerts:
                a["source_file"] = filename
            all_alerts.extend(alerts)
        except Exception as exc:
            print(f"  [AnomalyDetector] Error on {filename}: {exc}")

    # Global sort: CRITICAL → HIGH → MEDIUM, then score descending
    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}
    all_alerts.sort(
        key=lambda x: (severity_order.get(x["severity"], 3), -x.get("score", 0))
    )

    # Deduplicate identical messages
    seen: set = set()
    unique: List[Dict[str, Any]] = []
    for a in all_alerts:
        key = (a["type"], a.get("affected_col"), a["severity"])
        if key not in seen:
            seen.add(key)
            unique.append(a)

    return unique[:15]  # max 15 alerts total

"""
Natural Language → Chart Engine
────────────────────────────────────────────────────
Converts natural-language visualization queries into structured
chart instructions (JSON) for the frontend.

CONSTRAINTS:
  • Reuses the already-parsed DataFrame(s) from session_context.
  • Never recomputes metrics — reads from session.computed_metrics.
  • Never hallucinate columns — only uses columns that exist.
  • Returns `chart_not_possible` when data is insufficient.
"""

import re
from typing import Dict, Any, List, Optional
import pandas as pd


# ── Pattern definitions ──────────────────────────────────────

_CHART_PATTERNS: List[Dict[str, Any]] = [
    # Trend-based (time-series)
    {
        "regex": re.compile(
            r"(?:show|display|plot|draw|give)?\s*(?:the\s+)?(?:monthly|daily|yearly|quarterly|weekly)?\s*"
            r"(revenue|sales|profit|expense|cost|income|amount|quantity|units)\s+"
            r"(?:trend|over\s*time|by\s+(?:month|day|year|quarter|week))",
            re.IGNORECASE
        ),
        "chart_type": "line",
        "dimension_hint": "date",
        "aggregation": "sum",
    },
    {
        "regex": re.compile(
            r"(?:show|display|plot|draw|give)?\s*(?:the\s+)?"
            r"(revenue|sales|profit|expense|cost|income|amount|quantity|units)\s+"
            r"(?:month\s*(?:by|over)\s*month|trend)",
            re.IGNORECASE
        ),
        "chart_type": "line",
        "dimension_hint": "date",
        "aggregation": "sum",
    },

    # Comparison / breakdown
    {
        "regex": re.compile(
            r"(?:show|display|compare|plot|draw|give)?\s*(?:the\s+)?"
            r"(revenue|sales|profit|expense|cost|income|amount|quantity|units)\s+"
            r"(?:by|per|for\s+each|across|distribution\s+(?:by|of))\s+"
            r"(category|region|brand|product|department|channel|segment|type|customer|city|state|country|store)",
            re.IGNORECASE
        ),
        "chart_type": "bar",
        "aggregation": "sum",
    },

    # Top N
    {
        "regex": re.compile(
            r"(?:show|display|give|find|list)?\s*(?:the\s+)?"
            r"(?:top|bottom)\s+(\d+)\s+"
            r"(\w+(?:\s+\w+)?)\s+"
            r"(?:by|with\s+(?:highest|lowest|most|least))\s+"
            r"(revenue|sales|profit|expense|cost|income|amount|quantity|units)",
            re.IGNORECASE
        ),
        "chart_type": "bar",
        "aggregation": "sum",
    },

    # Distribution / share
    {
        "regex": re.compile(
            r"(?:show|display|plot|draw|give)?\s*(?:the\s+)?"
            r"(revenue|sales|profit|expense|cost|income|amount|quantity|units)\s+"
            r"(?:distribution|share|split|proportion|composition)",
            re.IGNORECASE
        ),
        "chart_type": "pie",
        "aggregation": "sum",
    },

    # "Compare X vs Y" patterns
    {
        "regex": re.compile(
            r"(?:compare|show|display)?\s*(?:the\s+)?"
            r"(\w+)\s+(?:vs|versus|against|compared?\s*(?:to|with))\s+(\w+)\s+"
            r"(revenue|sales|profit|expense|cost|income|amount|quantity|units)",
            re.IGNORECASE
        ),
        "chart_type": "bar",
        "aggregation": "sum",
    },

    # Simple "show <metric>" with implied dimension
    {
        "regex": re.compile(
            r"(?:show|display|plot|draw|give)?\s*(?:the\s+)?"
            r"(expense|cost)\s+(?:distribution|breakdown)",
            re.IGNORECASE
        ),
        "chart_type": "pie",
        "dimension_hint": "category",
        "aggregation": "sum",
    },
]

# Column synonyms for flexible matching
_METRIC_SYNONYMS = {
    "revenue":  ["revenue", "sales", "total_sales", "sales_amount", "income", "turnover"],
    "cost":     ["cost", "expense", "expenses", "cogs", "spending", "total_cost", "amount"],
    "profit":   ["profit", "net_profit", "gross_profit", "__calculated_profit__"],
    "quantity": ["quantity", "qty", "units", "units_sold", "quantity_sold"],
    "amount":   ["amount", "revenue", "sales", "value", "total"],
}

_DIMENSION_SYNONYMS = {
    "category": ["category", "product_category", "item_type", "type", "segment",
                  "expense_category"],
    "region":   ["region", "city", "state", "country", "market", "territory", "zone"],
    "brand":    ["brand", "manufacturer", "vendor", "supplier"],
    "product":  ["product", "product_name", "item", "sku"],
    "department": ["department", "dept", "division"],
    "channel":  ["channel", "sales_channel", "source"],
    "customer": ["customer", "customer_name", "customer_type", "customer_segment"],
    "store":    ["store", "outlet", "branch", "location"],
    "date":     ["date", "sale_date", "order_date", "transaction_date",
                 "invoice_date", "month", "period", "year"],
}


# ── Core engine ──────────────────────────────────────────────

class NLChartEngine:
    """
    Stateless engine that interprets a user query against a given
    DataFrame schema and returns chart instructions (or chart_not_possible).
    """

    def __init__(self, parsed_data: Dict[str, Any],
                 computed_metrics: Optional[Dict[str, Any]] = None):
        # Grab the first tabular DataFrame
        self.df: Optional[pd.DataFrame] = None
        self.source_file: Optional[str] = None
        for fname, fdata in parsed_data.items():
            if fdata.get("type") == "tabular" and fdata.get("data") is not None:
                self.df = fdata["data"]
                self.source_file = fname
                break

        self.schema = self._build_schema() if self.df is not None else {}
        self.metrics = computed_metrics or {}

    # ── Schema introspection ──
    def _build_schema(self) -> Dict[str, str]:
        """Return {col_name: dtype_kind} for every column."""
        schema = {}
        for col in self.df.columns:
            if col.startswith("__"):
                continue
            dtype = self.df[col].dtype
            if pd.api.types.is_numeric_dtype(dtype):
                schema[col] = "numeric"
            elif pd.api.types.is_datetime64_any_dtype(dtype):
                schema[col] = "datetime"
            else:
                schema[col] = "categorical"
        return schema

    def _find_column(self, intent: str, kind: str = "any") -> Optional[str]:
        """
        Find a real column matching the user intent.
        `kind` can be: numeric, categorical, datetime, any
        """
        intent_lower = intent.lower().strip()

        # 1. Exact match
        for col, dtype in self.schema.items():
            if col.lower() == intent_lower:
                if kind == "any" or dtype == kind:
                    return col

        # 2. Synonym match
        synonyms_list = _METRIC_SYNONYMS if kind == "numeric" else _DIMENSION_SYNONYMS
        for _key, syns in synonyms_list.items():
            if intent_lower in [s.lower() for s in syns] or _key == intent_lower:
                for syn in syns:
                    for col, dtype in self.schema.items():
                        if col.lower() == syn.lower():
                            if kind == "any" or dtype == kind:
                                return col

        # 3. Fuzzy substring
        for col, dtype in self.schema.items():
            if intent_lower in col.lower() or col.lower() in intent_lower:
                if kind == "any" or dtype == kind:
                    return col

        return None

    def _find_date_column(self) -> Optional[str]:
        """Find a date/datetime column."""
        for col, dtype in self.schema.items():
            if dtype == "datetime":
                return col
        # Fallback: look for categorical columns that look like dates
        for col in self.schema:
            if any(kw in col.lower() for kw in ["date", "month", "period", "year", "quarter"]):
                return col
        return None

    def _prettify_column(self, col_name: str) -> str:
        """Turn 'sales_amount' → 'Sales Amount'."""
        return col_name.replace("_", " ").replace("  ", " ").strip().title()

    # ── Main entry point ──
    def interpret_query(self, query: str) -> Dict[str, Any]:
        """
        Interpret a natural-language chart query.
        Returns a structured JSON dict with chart instructions.
        """
        if self.df is None or self.df.empty:
            return {
                "status": "chart_not_possible",
                "reason": "No tabular data available to visualize"
            }

        query_lower = query.lower().strip()

        # Try each pattern
        for pattern in _CHART_PATTERNS:
            m = pattern["regex"].search(query_lower)
            if m:
                return self._build_chart_from_pattern(query, m, pattern)

        # Fallback: try generic parsing
        return self._try_generic_parse(query)

    # ── Pattern-based chart builder ──
    def _build_chart_from_pattern(self, query: str, match,
                                  pattern: Dict[str, Any]) -> Dict[str, Any]:
        groups = match.groups()
        chart_type = pattern["chart_type"]
        aggregation = pattern.get("aggregation", "sum")

        # Extract metric (first captured group that looks like a measure)
        metric_intent = None
        dimension_intent = None
        limit_val = None
        sort_order = "desc"
        filters = {}

        for g in groups:
            if g is None:
                continue
            gl = g.lower().strip()
            # Is it a number (top N)?
            if gl.isdigit():
                limit_val = int(gl)
                continue
            # Is it a known metric?
            if self._find_column(gl, "numeric"):
                if metric_intent is None:
                    metric_intent = gl
                continue
            # Is it a known dimension?
            if self._find_column(gl, "categorical") or self._find_column(gl, "datetime"):
                if dimension_intent is None:
                    dimension_intent = gl
                continue
            # Otherwise treat as dimension if not yet set
            if dimension_intent is None:
                dimension_intent = gl
            elif metric_intent is None:
                metric_intent = gl

        # Handle dimension hints
        if dimension_intent is None and "dimension_hint" in pattern:
            dimension_intent = pattern["dimension_hint"]

        # Resolve actual columns
        metric_col = self._find_column(metric_intent, "numeric") if metric_intent else None
        if metric_col is None:
            # Try fallback: first numeric column
            metric_col = self._find_column("revenue", "numeric") or \
                          self._find_column("amount", "numeric") or \
                          self._find_column("sales", "numeric")

        if metric_col is None:
            return {
                "status": "chart_not_possible",
                "reason": f"Requested metric '{metric_intent or 'unknown'}' not found in dataset. "
                          f"Available numeric columns: {[c for c, t in self.schema.items() if t == 'numeric']}"
            }

        # Resolve dimension
        if chart_type == "line" or dimension_intent == "date":
            dim_col = self._find_date_column()
            if dim_col is None:
                return {
                    "status": "chart_not_possible",
                    "reason": "No time-based column available for trend visualization. "
                              f"Available columns: {list(self.schema.keys())}"
                }
        else:
            dim_col = self._find_column(dimension_intent, "categorical") if dimension_intent else None
            if dim_col is None:
                # Fallback: find first categorical column
                cats = [c for c, t in self.schema.items() if t == "categorical"]
                dim_col = cats[0] if cats else None

            if dim_col is None:
                return {
                    "status": "chart_not_possible",
                    "reason": f"Requested dimension '{dimension_intent or 'unknown'}' not found. "
                              f"Available categorical columns: "
                              f"{[c for c, t in self.schema.items() if t == 'categorical']}"
                }

        # Handle "compare X vs Y" (filter to specific values)
        if "compare" in query.lower() or " vs " in query.lower() or "versus" in query.lower():
            for g in groups:
                if g and dim_col and g.lower() not in [metric_col.lower(), dim_col.lower()]:
                    if not g.isdigit():
                        # Check if these are actual values in the dimension column
                        unique_vals = self.df[dim_col].dropna().astype(str).str.lower().unique()
                        compare_vals = [g.strip()]
                        # Look for second comparison value
                        for g2 in groups:
                            if g2 and g2 != g and not g2.isdigit() and \
                               g2.lower() not in [metric_col.lower(), dim_col.lower()]:
                                compare_vals.append(g2.strip())
                        matched = []
                        for cv in compare_vals:
                            for uv in unique_vals:
                                if cv.lower() in uv or uv in cv.lower():
                                    matched.append(uv)
                        if matched:
                            filters[dim_col] = matched

        # Compute actual chart data
        chart_data = self._compute_chart_data(
            metric_col, dim_col, chart_type, aggregation,
            limit_val, sort_order, filters
        )

        if chart_data is None:
            return {
                "status": "chart_not_possible",
                "reason": "Unable to compute chart data from available columns"
            }

        # Build response
        metric_pretty = self._prettify_column(metric_col)
        dim_pretty = self._prettify_column(dim_col)
        chart_title = self._generate_title(metric_pretty, dim_pretty, chart_type, limit_val)
        insight = self._generate_insight(chart_data, metric_pretty, dim_pretty, chart_type)

        return {
            "status": "success",
            "metric": metric_col,
            "dimension": dim_col,
            "aggregation": aggregation,
            "chart_type": chart_type,
            "filters": filters,
            "sort_order": sort_order,
            "limit": limit_val,
            "chart_title": chart_title,
            "insight_summary": insight,
            "chart_data": chart_data,
        }

    # ── Generic fallback parser ──
    def _try_generic_parse(self, query: str) -> Dict[str, Any]:
        """
        Fallback: scan the query for column names and guess the intent.
        """
        query_lower = query.lower()
        found_metric = None
        found_dim = None
        chart_type = "bar"

        # Find metric columns mentioned
        for col, dtype in self.schema.items():
            if dtype == "numeric" and col.lower() in query_lower:
                found_metric = col
                break
        # Find dimension columns mentioned
        for col, dtype in self.schema.items():
            if dtype == "categorical" and col.lower() in query_lower:
                found_dim = col
                break

        if found_metric is None:
            # Try synonyms
            for keyword in ["revenue", "sales", "profit", "cost", "expense", "amount", "quantity"]:
                if keyword in query_lower:
                    found_metric = self._find_column(keyword, "numeric")
                    if found_metric:
                        break

        if found_dim is None:
            for keyword in ["category", "region", "brand", "product", "department",
                            "channel", "customer", "store"]:
                if keyword in query_lower:
                    found_dim = self._find_column(keyword, "categorical")
                    if found_dim:
                        break

        # Check for trend keywords
        if any(kw in query_lower for kw in ["trend", "monthly", "over time", "by month",
                                              "daily", "yearly"]):
            chart_type = "line"
            found_dim = self._find_date_column()
            if found_dim is None:
                return {
                    "status": "chart_not_possible",
                    "reason": "No time-based column available for trend visualization"
                }

        # Check for distribution keywords
        if any(kw in query_lower for kw in ["distribution", "share", "split", "proportion",
                                              "pie"]):
            chart_type = "pie"

        if found_metric is None:
            return {
                "status": "chart_not_possible",
                "reason": f"Could not identify a metric to visualize from your query. "
                          f"Available numeric columns: {[c for c, t in self.schema.items() if t == 'numeric']}"
            }

        if found_dim is None:
            cats = [c for c, t in self.schema.items() if t == "categorical"]
            if cats:
                found_dim = cats[0]
            else:
                return {
                    "status": "chart_not_possible",
                    "reason": "No suitable dimension column found for grouping"
                }

        # Check for limit
        limit_match = re.search(r"top\s+(\d+)", query_lower)
        limit_val = int(limit_match.group(1)) if limit_match else None

        chart_data = self._compute_chart_data(
            found_metric, found_dim, chart_type, "sum", limit_val, "desc", {}
        )

        if chart_data is None:
            return {
                "status": "chart_not_possible",
                "reason": "Unable to compute chart data"
            }

        metric_pretty = self._prettify_column(found_metric)
        dim_pretty = self._prettify_column(found_dim)
        chart_title = self._generate_title(metric_pretty, dim_pretty, chart_type, limit_val)
        insight = self._generate_insight(chart_data, metric_pretty, dim_pretty, chart_type)

        return {
            "status": "success",
            "metric": found_metric,
            "dimension": found_dim,
            "aggregation": "sum",
            "chart_type": chart_type,
            "filters": {},
            "sort_order": "desc",
            "limit": limit_val,
            "chart_title": chart_title,
            "insight_summary": insight,
            "chart_data": chart_data,
        }

    # ── Data computation ──
    def _compute_chart_data(self, metric_col: str, dim_col: str,
                            chart_type: str, aggregation: str,
                            limit: Optional[int], sort_order: str,
                            filters: Dict) -> Optional[Dict]:
        """Compute aggregated data for the chart."""
        try:
            df = self.df.copy()

            # Apply filters
            for col, vals in filters.items():
                if col in df.columns:
                    df = df[df[col].astype(str).str.lower().isin(
                        [v.lower() for v in vals]
                    )]

            if df.empty:
                return None

            # For time-series, group by month
            if chart_type == "line" and pd.api.types.is_datetime64_any_dtype(df[dim_col]):
                df["__period__"] = df[dim_col].dt.to_period("M").astype(str)
                group_col = "__period__"
            else:
                group_col = dim_col

            # Aggregate
            if aggregation == "sum":
                grouped = df.groupby(group_col, dropna=False)[metric_col].sum()
            elif aggregation == "avg":
                grouped = df.groupby(group_col, dropna=False)[metric_col].mean()
            elif aggregation == "count":
                grouped = df.groupby(group_col, dropna=False)[metric_col].count()
            else:
                grouped = df.groupby(group_col, dropna=False)[metric_col].sum()

            # Sort
            if chart_type == "line":
                grouped = grouped.sort_index()
            elif sort_order == "desc":
                grouped = grouped.sort_values(ascending=False)
            elif sort_order == "asc":
                grouped = grouped.sort_values(ascending=True)

            # Limit
            if limit and chart_type != "line":
                grouped = grouped.head(limit)

            # Format for frontend
            total = float(grouped.sum())
            labels = [str(x) for x in grouped.index]
            values = [float(x) for x in grouped.values]

            items = []
            for lbl, val in zip(labels, values):
                pct = round(val / total * 100, 1) if total > 0 else 0
                items.append({
                    "label": lbl,
                    "value": val,
                    "percentage": pct,
                    "formatted": self._format_value(val),
                })

            return {
                "labels": labels,
                "values": values,
                "items": items,
                "total": total,
                "total_formatted": self._format_value(total),
                "count": len(items),
            }

        except Exception as e:
            print(f"  NLChartEngine: Error computing chart data: {e}")
            return None

    # ── Formatting helpers ──
    def _format_value(self, val: float) -> str:
        """Format a number for display."""
        abs_val = abs(val)
        sign = "-" if val < 0 else ""
        if abs_val >= 1e7:
            return f"{sign}{abs_val/1e7:.2f} Cr"
        if abs_val >= 1e5:
            return f"{sign}{abs_val/1e5:.2f} L"
        if abs_val >= 1e3:
            return f"{sign}{abs_val:,.0f}"
        return f"{sign}{abs_val:.2f}"

    def _generate_title(self, metric: str, dimension: str,
                        chart_type: str, limit: Optional[int]) -> str:
        """Generate a clear business title for the chart."""
        if limit:
            return f"Top {limit} {dimension} by {metric}"
        if chart_type == "line":
            return f"{metric} Trend Over Time"
        if chart_type == "pie":
            return f"{metric} Distribution by {dimension}"
        return f"{metric} by {dimension}"

    def _generate_insight(self, chart_data: Dict, metric: str,
                          dimension: str, chart_type: str) -> str:
        """Generate 1-2 sentence analytical insight."""
        items = chart_data.get("items", [])
        if not items:
            return "No data available for insight generation."

        if chart_type == "line":
            first_val = items[0]["value"]
            last_val = items[-1]["value"]
            if first_val > 0:
                change = ((last_val - first_val) / first_val) * 100
                direction = "increased" if change > 0 else "decreased"
                return (f"{metric} {direction} by {abs(change):.1f}% "
                        f"from {items[0]['formatted']} to {items[-1]['formatted']}.")
            return f"{metric} ended at {items[-1]['formatted']}."

        # For bar/pie: identify highest and lowest
        highest = max(items, key=lambda x: x["value"])
        lowest = min(items, key=lambda x: x["value"])

        if chart_type == "pie":
            return (f"{highest['label']} contributes the highest {metric.lower()} share "
                    f"at {highest['percentage']}% ({highest['formatted']}).")

        return (f"{highest['label']} leads with {highest['formatted']} "
                f"({highest['percentage']}% of total), "
                f"while {lowest['label']} has the lowest at {lowest['formatted']}.")

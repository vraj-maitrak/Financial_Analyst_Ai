"""
Enhanced Auto-Analysis Engine
Performs deep profiling and signal detection on uploaded data
"""
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Tuple
from datetime import datetime

def profile_column(series: pd.Series, column_name: str) -> Dict[str, Any]:
    """
    Deep profile a single column
    Returns type, statistics, and quality metrics
    """
    profile = {
        "name": column_name,
        "dtype": str(series.dtype),
        "null_count": int(series.isnull().sum()),
        "null_percentage": float(series.isnull().sum() / len(series) * 100),
        "unique_count": int(series.nunique()),
        "sample_values": series.dropna().head(5).tolist()
    }
    
    # Detect column type
    if pd.api.types.is_numeric_dtype(series):
        profile["column_type"] = "numeric"
        profile["stats"] = {
            "min": float(series.min()) if not series.empty else 0,
            "max": float(series.max()) if not series.empty else 0,
            "mean": float(series.mean()) if not series.empty else 0,
            "median": float(series.median()) if not series.empty else 0,
            "std": float(series.std()) if len(series) > 1 else 0,
            "sum": float(series.sum()) if not series.empty else 0
        }
        
        # Detect volatility
        if len(series) > 1 and series.std() > 0:
            cv = series.std() / series.mean() if series.mean() != 0 else 0
            profile["volatility"] = "high" if cv > 0.5 else "medium" if cv > 0.2 else "low"
            profile["coefficient_of_variation"] = float(cv)
        else:
            profile["volatility"] = "none"
            profile["coefficient_of_variation"] = 0.0
            
    elif pd.api.types.is_datetime64_any_dtype(series) or _is_date_column(series):
        profile["column_type"] = "date"
        try:
            date_series = pd.to_datetime(series, errors='coerce')
            profile["date_range"] = {
                "start": str(date_series.min()),
                "end": str(date_series.max()),
                "span_days": (date_series.max() - date_series.min()).days if not date_series.empty else 0
            }
        except:
            profile["column_type"] = "text"
    else:
        profile["column_type"] = "categorical"
        value_counts = series.value_counts()
        profile["top_values"] = value_counts.head(10).to_dict()
        profile["cardinality"] = "high" if len(value_counts) > 50 else "medium" if len(value_counts) > 10 else "low"
    
    return profile

def _is_date_column(series: pd.Series) -> bool:
    """Heuristic to detect date columns"""
    if series.dtype == 'object':
        sample = series.dropna().head(100)
        if len(sample) == 0:
            return False
        try:
            pd.to_datetime(sample, errors='coerce')
            return True
        except:
            return False
    return False

def compute_growth_rates(series: pd.Series) -> Dict[str, float]:
    """Compute various growth metrics"""
    if len(series) < 2:
        return {"total_growth": 0.0, "average_growth": 0.0, "trend": "stable"}
    
    first_val = series.iloc[0]
    last_val = series.iloc[-1]
    
    if first_val == 0:
        total_growth = 0.0
    else:
        total_growth = ((last_val - first_val) / abs(first_val)) * 100
    
    # Compute period-over-period growth
    pct_changes = series.pct_change().dropna()
    avg_growth = pct_changes.mean() * 100 if len(pct_changes) > 0 else 0.0
    
    # Determine trend
    if total_growth > 10:
        trend = "increasing"
    elif total_growth < -10:
        trend = "decreasing"
    else:
        trend = "stable"
    
    return {
        "total_growth": float(total_growth),
        "average_growth": float(avg_growth),
        "trend": trend,
        "direction": "up" if total_growth > 0 else "down" if total_growth < 0 else "flat"
    }

def detect_strongest_signals(data: Dict[str, pd.DataFrame], metrics: Dict[str, Any]) -> Dict[str, List]:
    """
    Detect strongest data signals
    Returns trends, volatility, increases, decreases
    """
    signals = {
        "strongest_trends": [],
        "highest_volatility": [],
        "top_increases": [],
        "top_decreases": [],
        "time_series_available": False
    }
    
    all_metrics = []
    
    # Collect all numeric metrics with their stats
    for filename, file_metrics in metrics.get('summary_statistics', {}).items():
        for metric_name, stats in file_metrics.items():
            if isinstance(stats, dict) and 'sum' in stats:
                metric_info = {
                    "file": filename,
                    "metric": metric_name,
                    "value": stats.get('sum', 0),
                    "growth": stats.get('growth_rate', 0),
                    "volatility": stats.get('std', 0) / stats.get('mean', 1) if stats.get('mean', 0) != 0 else 0,
                    "trend": stats.get('trend', 'stable')
                }
                all_metrics.append(metric_info)
    
    # Sort by absolute growth for trends
    sorted_by_growth = sorted(all_metrics, key=lambda x: abs(x['growth']), reverse=True)
    signals["strongest_trends"] = sorted_by_growth[:3]
    
    # Sort by volatility
    sorted_by_volatility = sorted(all_metrics, key=lambda x: x['volatility'], reverse=True)
    signals["highest_volatility"] = sorted_by_volatility[:3]
    
    # Top increases
    sorted_by_increase = sorted(all_metrics, key=lambda x: x['growth'], reverse=True)
    signals["top_increases"] = [m for m in sorted_by_increase if m['growth'] > 0][:3]
    
    # Top decreases
    sorted_by_decrease = sorted(all_metrics, key=lambda x: x['growth'])
    signals["top_decreases"] = [m for m in sorted_by_decrease if m['growth'] < 0][:3]
    
    # Check for time series data
    for filename, df in data.items():
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]) or _is_date_column(df[col]):
                signals["time_series_available"] = True
                break
    
    return signals

def detect_data_gaps(column_profiles: Dict[str, Dict[str, Any]]) -> List[str]:
    """
    Detect missing dimensions that would improve analysis with human-understandable reasons
    """
    gaps = []
    
    all_columns = []
    for file_profiles in column_profiles.values():
        all_columns.extend(file_profiles.keys())
    
    all_columns_lower = [c.lower() for c in all_columns]
    
    # Check for common missing dimensions with value-driven descriptions
    if not any('price' in c or 'cost' in c for c in all_columns_lower):
        gaps.append("Pricing & Costs (to enable deep margin and profitability analysis)")
    
    if not any('customer' in c or 'client' in c for c in all_columns_lower):
        gaps.append("Customer Segments (to identify your most valuable users and LTV)")
    
    if not any('marketing' in c or 'campaign' in c or 'channel' in c for c in all_columns_lower):
        gaps.append("Marketing Channels (to see which source drives the most revenue)")
    
    if not any('region' in c or 'location' in c or 'geography' in c for c in all_columns_lower):
        gaps.append("Geographic Data (to analyze sales performance by region)")
    
    if not any('product' in c or 'category' in c or 'sku' in c for c in all_columns_lower):
        gaps.append("Product Hierarchies (to compare performance across categories)")
    
    return gaps[:3]

def compute_top_kpis(metrics: Dict[str, Any], signals: Dict[str, List], parsed_data: Dict[str, Any] = None) -> List[Dict[str, Any]]:
    """
    Compute top KPIs using production-ready financial engine.
    Ensures dashboard values match chatbot outputs.
    Handles retail/dirty data by surfacing data-quality KPIs.
    """
    kpis = []

    # ── Check for retail data KPIs from metrics engine ──
    financial_metrics = metrics.get("financial_metrics", {})
    if financial_metrics.get("is_retail_data"):
        total_rev = financial_metrics.get("total_revenue", 0)
        total_gst = financial_metrics.get("total_gst", 0)
        avg_txn = financial_metrics.get("avg_transaction_value", 0)
        n_txns = financial_metrics.get("total_valid_transactions", 0)
        n_dups = financial_metrics.get("duplicates_detected", 0)
        null_cats = financial_metrics.get("null_categories", 0)

        kpis.append({
            "label": "Total Revenue",
            "value": total_rev,
            "change": None,
            "trend": "stable",
            "description": "Sum of all revenue after cleaning & deduplication"
        })
        if total_gst > 0:
            kpis.append({
                "label": "Total GST Collected",
                "value": total_gst,
                "change": None,
                "trend": "stable",
                "description": "Sum of GST/tax column (missing GST treated as 0)"
            })
        kpis.append({
            "label": "Average Transaction Value",
            "value": avg_txn,
            "change": None,
            "trend": "stable",
            "description": f"Revenue ÷ {n_txns} valid transactions"
        })
        kpis.append({
            "label": "Total Valid Transactions",
            "value": n_txns,
            "change": None,
            "trend": "stable",
            "description": "After removing duplicates and empty rows"
        })
        if n_dups > 0:
            kpis.append({
                "label": "Duplicate Rows Detected",
                "value": n_dups,
                "change": None,
                "trend": "volatile",
                "description": "Exact duplicate rows removed during cleaning"
            })
        if null_cats > 0:
            kpis.append({
                "label": "Null Categories",
                "value": null_cats,
                "change": None,
                "trend": "volatile",
                "description": "Missing category values filled with 'Unknown'"
            })

        return kpis[:6]

    # ── Check for expense-only data KPIs ──
    if financial_metrics.get("is_expense_data"):
        total_exp = financial_metrics.get("total_expense", 0)
        avg_monthly = financial_metrics.get("avg_monthly_expense", 0)
        highest_m = financial_metrics.get("highest_month", "N/A")
        highest_amt = financial_metrics.get("highest_month_amount", 0)
        anomalies = financial_metrics.get("anomalies", [])
        raw_count = financial_metrics.get("raw_category_count", 0)
        norm_count = financial_metrics.get("normalized_category_count", 0)

        if total_exp > 0:
            kpis.append({
                "label": "Total Expenses",
                "value": total_exp,
                "change": None,
                "trend": "stable",
                "description": f"Total expense across all months"
            })
        if avg_monthly > 0:
            kpis.append({
                "label": "Avg Monthly Expense",
                "value": avg_monthly,
                "change": None,
                "trend": "stable",
                "description": "Average monthly expense"
            })
        if highest_m != "N/A":
            kpis.append({
                "label": "Highest Month",
                "value": highest_amt,
                "change": None,
                "trend": "volatile" if anomalies else "stable",
                "description": f"Peak spending month: {highest_m}"
            })
        if anomalies:
            kpis.append({
                "label": "Expense Anomalies",
                "value": len(anomalies),
                "change": None,
                "trend": "volatile",
                "description": f"Spike detected in {anomalies[0]['month']} (+{anomalies[0].get('pct_increase', 0):.0f}%)"
            })

        return kpis[:6]

    # ── Check for international / multi-currency data ──
    if financial_metrics.get("is_international_data"):
        total_inr = financial_metrics.get("total_revenue", 0)
        regions = financial_metrics.get("region_count", 0)
        top_region = financial_metrics.get("top_region", "N/A")
        lowest_region = financial_metrics.get("lowest_region", "N/A")
        currencies = financial_metrics.get("currencies_detected", [])
        region_revenue = financial_metrics.get("region_revenue", {})

        if total_inr > 0:
            kpis.append({
                "label": "Total Revenue (INR)",
                "value": total_inr,
                "change": None,
                "trend": "stable",
                "description": "After FX conversion to INR"
            })
        if regions > 0:
            kpis.append({
                "label": "Regions",
                "value": regions,
                "change": None,
                "trend": "stable",
                "description": f"Top: {top_region}, Lowest: {lowest_region}"
            })
        if top_region != "N/A":
            top_rev = region_revenue.get(top_region, 0)
            kpis.append({
                "label": "Top Region",
                "value": top_rev,
                "change": None,
                "trend": "stable",
                "description": f"{top_region} — highest revenue contributor"
            })
        if currencies:
            kpis.append({
                "label": "Currencies Detected",
                "value": len(currencies),
                "change": None,
                "trend": "stable",
                "description": f"{', '.join(currencies)}"
            })

        return kpis[:6]

    # ── Check for executive summary / text-based KPI data ──
    if financial_metrics.get("is_executive_summary"):
        exec_kpis = financial_metrics.get("extracted_kpis", {})
        
        for label, kpi_data in exec_kpis.items():
            val = kpi_data.get('value', 0)
            unit = kpi_data.get('unit', 'currency')
            formatted = kpi_data.get('formatted', str(val))
            derived = kpi_data.get('derived', False)
            
            kpis.append({
                "label": label,
                "value": val,
                "change": None,
                "trend": "stable",
                "description": f"{'Derived from document' if derived else 'Extracted from document'}",
                "unit": unit,
                "formatted": formatted,
            })
        
        return kpis[:6]

    try:
        if parsed_data:
            from financial_engine import FinancialEngine
            
            # Initialize engine
            engine = FinancialEngine(parsed_data)
            
            # Get accurate financial metrics
            revenue_data = engine.get_total_revenue()
            profit_data = engine.get_total_profit()
            margin_data = engine.get_profit_margin()
            
            # KPI 1: Total Revenue
            if revenue_data and 'error' not in revenue_data:
                kpis.append({
                    "label": "Total Revenue",
                    "value": revenue_data['value'],
                    "change": None,
                    "trend": "stable",
                    "description": "Official revenue from PnL data"
                })
            
            # KPI 2: Net Profit
            if profit_data and 'error' not in profit_data:
                kpis.append({
                    "label": "Net Profit",
                    "value": profit_data['value'],
                    "change": None,
                    "trend": "stable",
                    "description": f"{profit_data['status'].replace('_', ' ').title()}"
                })
            
            # KPI 3: Profit Margin
            if margin_data and 'error' not in margin_data:
                kpis.append({
                    "label": "Profit Margin",
                    "value": margin_data['value'],
                    "change": None,
                    "trend": margin_data['health'].lower(),
                    "description": f"{margin_data['health']} margin health"
                })
            
            # KPI 4: Gross Margin (if available and different from net margin)
            if engine.pnl_df is not None and 'gross_profit' in engine.pnl_df.columns:
                try:
                    gp = float(engine.pnl_df['gross_profit'].sum())
                    rev = float(engine.pnl_df['revenue'].sum())
                    if rev > 0:
                        gm = gp / rev * 100
                        kpis.append({
                            "label": "Gross Margin",
                            "value": gm,
                            "change": None,
                            "trend": "excellent" if gm >= 40 else "good" if gm >= 25 else "moderate",
                            "description": f"Gross Profit / Revenue"
                        })
                except Exception:
                    pass

            # Add data quality KPIs if available
            for fname, dq in metrics.get("data_quality", {}).items():
                dups = dq.get("duplicates_removed", 0)
                null_cats = dq.get("null_categories", 0)
                if dups > 0:
                    kpis.append({
                        "label": "Duplicate Rows Detected",
                        "value": dups,
                        "change": None,
                        "trend": "volatile",
                        "description": "Exact duplicate rows removed during cleaning"
                    })
                if null_cats > 0:
                    kpis.append({
                        "label": "Null Categories",
                        "value": null_cats,
                        "change": None,
                        "trend": "volatile",
                        "description": "Missing category values filled with 'Unknown'"
                    })
            
            if kpis:
                return kpis[:6]
            
    except Exception as e:
        print(f"KPI computation error: {str(e)}")
    
    # Fallback to original logic if financial engine fails
    all_metrics = []
    
    # Collect all numeric column stats
    for filename, file_metrics in metrics.get('summary_statistics', {}).items():
        for metric_name, stats in file_metrics.items():
            if isinstance(stats, dict) and 'sum' in stats:
                all_metrics.append({
                    "file": filename,
                    "metric": metric_name,
                    "sum": stats.get('sum', 0),
                    "growth": stats.get('growth_rate', 0),
                    "cv": stats.get('std', 0) / stats.get('mean', 1) if stats.get('mean', 0) != 0 else 0,
                    "trend": stats.get('trend', 'stable')
                })
    
    if all_metrics:
        # KPI 1: Highest Absolute Value
        top_val = max(all_metrics, key=lambda x: abs(x['sum']))
        kpis.append({
            "label": f"Total {top_val['metric']}",
            "value": top_val['sum'],
            "change": top_val['growth'],
            "trend": top_val['trend'],
            "description": f"Overall total from {top_val['file']}"
        })
        
        # KPI 2: Highest Positive Growth
        pos_growth_metrics = [m for m in all_metrics if m['growth'] and m['growth'] > 0]
        if pos_growth_metrics:
            top_growth = max(pos_growth_metrics, key=lambda x: x['growth'])
            kpis.append({
                "label": f"{top_growth['metric']} Growth",
                "value": top_growth['sum'],
                "change": top_growth['growth'],
                "trend": "increasing",
                "description": "High momentum metric"
            })
        
        # KPI 3: Highest Volatility Indicator
        if all_metrics:
            top_vol = max(all_metrics, key=lambda x: x['cv'])
            kpis.append({
                "label": f"{top_vol['metric']} Stability",
                "value": top_vol['cv'] * 100,
                "change": top_vol['growth'],
                "trend": "volatile",
                "description": "Coefficient of Variation"
            })
    
    # Pad with defaults if needed
    while len(kpis) < 3:
        kpis.append({
            "label": "Data Point",
            "value": 0,
            "change": 0,
            "trend": "stable"
        })
    
    return kpis[:3]


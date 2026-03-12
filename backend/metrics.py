import pandas as pd
import numpy as np
from typing import Dict, Any


def compute_metrics(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute statistical + business metrics.
    This function performs ONLY deterministic calculations.
    """
    metrics = {
        "summary_statistics": {},
        "financial_metrics": {},
        "bi_summary": {},
        "data_quality": {},
    }

    # ---------- PASS 0: DATA QUALITY (from cleaning metadata) ----------
    for filename, file_data in parsed_data.items():
        cleaning_meta = file_data.get('cleaning_metadata', {})
        if cleaning_meta:
            dq = {
                'original_rows': cleaning_meta.get('original_rows', 0),
                'final_rows': cleaning_meta.get('final_rows', 0),
                'duplicates_removed': cleaning_meta.get('duplicates_removed', 0),
                'nulls_filled': cleaning_meta.get('nulls_filled', {}),
                'null_categories': cleaning_meta.get('null_categories', 0),
                'columns_merged': cleaning_meta.get('columns_merged', []),
                'date_normalized': cleaning_meta.get('date_normalized', False),
                'cleaning_actions': cleaning_meta.get('cleaning_actions', []),
            }
            metrics['data_quality'][filename] = dq

    # ---------- PASS 1: BASIC STATS ----------
    for filename, file_data in parsed_data.items():
        if file_data.get("type") != "tabular":
            continue

        df = file_data["data"]
        file_metrics = {}

        numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()

        for col in numeric_cols:
            col_data = df[col].dropna()
            if col_data.empty:
                continue

            missing_count = len(df[col]) - len(col_data)

            stats = {
                "count": int(len(col_data)),
                "count_total": int(len(df[col])),
                "missing_count": int(missing_count),
                "missing_pct": float((missing_count / len(df[col])) * 100),
                "sum": float(col_data.sum()),
                "mean": float(col_data.mean()),
                "median": float(col_data.median()),
                "std": float(col_data.std()) if len(col_data) > 1 else 0.0,
                "min": float(col_data.min()),
                "max": float(col_data.max()),
                "range": float(col_data.max() - col_data.min()),
            }

            # Simple growth & trend
            if len(col_data) > 1:
                first = col_data.iloc[0]
                last = col_data.iloc[-1]

                if first != 0:
                    stats["growth_rate"] = float(((last - first) / abs(first)) * 100)
                else:
                    stats["growth_rate"] = None

                if last > first:
                    stats["trend"] = "increasing"
                elif last < first:
                    stats["trend"] = "decreasing"
                else:
                    stats["trend"] = "stable"

            file_metrics[col] = stats

        file_metrics["inferred_type"] = infer_dataset_type(df)
        metrics["summary_statistics"][filename] = file_metrics

    # ---------- PASS 1.5: EXECUTIVE SUMMARY / TEXT KPI DETECTION ----------
    # If only text-based KPIs were extracted (no tabular data at all),
    # build financial_metrics directly from extracted_kpis.
    has_tabular = any(fd.get('type') == 'tabular' for fd in parsed_data.values())
    exec_kpis = {}
    for fname, fdata in parsed_data.items():
        if fdata.get('is_executive_summary') and fdata.get('extracted_kpis'):
            exec_kpis = fdata['extracted_kpis']
            break
    
    if exec_kpis and not has_tabular:
        rev = exec_kpis.get('Total Revenue', {}).get('value', 0)
        np_val = exec_kpis.get('Net Profit', {}).get('value', 0)
        gm = exec_kpis.get('Gross Margin', {}).get('value', 0)
        npm = exec_kpis.get('Net Profit Margin', {}).get('value', 0)
        yoy = exec_kpis.get('YoY Growth', {}).get('value', 0)
        gp = exec_kpis.get('Gross Profit', {}).get('value', 0)
        
        financials = {
            "has_financials": True,
            "is_executive_summary": True,
            "total_revenue": rev,
            "total_cost": 0.0,
            "total_profit": np_val,
            "profit_margin_pct": npm,
            "gross_margin_pct": gm,
            "gross_profit": gp,
            "yoy_growth": yoy,
            "is_loss_making": np_val < 0 if np_val else False,
            "profit_trend": "unknown",
            "revenue_col": None,
            "cost_col": None,
            "is_retail_data": False,
            "extracted_kpis": exec_kpis,
            "source": "executive_summary_text",
        }
        metrics["financial_metrics"] = financials
        
        # BI summary
        metrics["bi_summary"] = {
            "profitability": {
                "total_profit": np_val,
                "profit_margin_pct": npm,
                "is_loss_making": np_val < 0,
                "profit_trend": "unknown",
            },
            "scale": {
                "total_revenue": rev,
                "total_cost": 0.0,
            }
        }
        
        print(f"  ✅ Executive Summary mode: Rev={rev:,.0f}, NP={np_val:,.0f}, GM={gm}%, NPM={npm}%, YoY={yoy}%")
        return metrics

    # ---------- PASS 2: BUSINESS LOGIC ----------
    financials = calculate_financial_metrics(parsed_data, metrics)

    metrics["financial_metrics"] = financials

    # ---------- PASS 3: BI SUMMARY ----------
    if financials.get("has_financials"):
        metrics["bi_summary"] = {
            "profitability": {
                "total_profit": financials["total_profit"],
                "profit_margin_pct": financials["profit_margin_pct"],
                "is_loss_making": financials["is_loss_making"],
                "profit_trend": financials["profit_trend"],
            },
            "scale": {
                "total_revenue": financials["total_revenue"],
                "total_cost": financials["total_cost"],
            }
        }

    return metrics


def infer_dataset_type(df: pd.DataFrame) -> str:
    cols = " ".join([c.lower() for c in df.columns])

    if any(k in cols for k in ["revenue", "sales", "income"]):
        return "revenue_sales"
    if any(k in cols for k in ["expense", "cost", "cogs"]):
        return "expenses"
    if any(k in cols for k in ["profit", "loss", "pnl"]):
        return "profit_loss"
    if any(k in cols for k in ["cash", "flow"]):
        return "cash_flow"
    if any(k in cols for k in ["asset", "liability", "equity"]):
        return "balance_sheet"

    return "general_financial"


def _detect_vertical_pnl_metrics(df: pd.DataFrame) -> Dict[str, float]:
    """Detect vertical/summary P&L format and extract metrics.
    
    A vertical P&L has 2 columns: one text (metric names), one numeric (values).
    Returns dict with standardized metric names, or empty dict if not vertical PnL.
    """
    if len(df.columns) != 2:
        return {}
    
    c0, c1 = df.columns
    if df[c0].dtype == 'object' and pd.api.types.is_numeric_dtype(df[c1]):
        label_col, value_col = c0, c1
    elif df[c1].dtype == 'object' and pd.api.types.is_numeric_dtype(df[c0]):
        label_col, value_col = c1, c0
    else:
        return {}
    
    EXACT_MAP = {
        'revenue': 'revenue', 'total revenue': 'revenue', 'net revenue': 'revenue',
        'sales': 'revenue', 'total sales': 'revenue',
        'revenue from operations': 'revenue',
        'cogs': 'cogs', 'cost of goods sold': 'cogs', 'cost of sales': 'cogs',
        'gross profit': 'gross_profit', 'gross margin': 'gross_profit',
        'operating expenses': 'operating_expenses', 'opex': 'operating_expenses',
        'operating expense': 'operating_expenses', 'operating costs': 'operating_expenses',
        'net profit': 'net_profit', 'net income': 'net_profit', 'profit': 'net_profit',
        'pat': 'net_profit', 'profit after tax': 'net_profit',
    }
    
    SUBSTRING_MAP = [
        ('revenue', 'revenue'),
        ('total sales', 'revenue'),
        ('turnover', 'revenue'),
        ('contribution', 'revenue'),
        ('cost of goods', 'cogs'),
        ('cost of sales', 'cogs'),
        ('gross profit', 'gross_profit'),
        ('net profit', 'net_profit'),
        ('net income', 'net_profit'),
        ('operating expense', 'operating_expenses'),
    ]
    
    EXPENSE_KEYWORDS = ['expense', 'cost', 'allocation', 'budget', 'spending']
    
    mapped = {}
    expense_items_total = 0.0
    has_expense_items = False
    
    for _, row in df.iterrows():
        label = str(row[label_col]).strip().lower()
        value = float(row[value_col])
        canonical = EXACT_MAP.get(label)
        if not canonical:
            for substring, canon in SUBSTRING_MAP:
                if substring in label:
                    canonical = canon
                    break
        if canonical:
            if canonical == 'operating_expenses' and canonical in mapped:
                mapped[canonical] += value
            else:
                mapped[canonical] = value
        else:
            if any(kw in label for kw in EXPENSE_KEYWORDS):
                expense_items_total += value
                has_expense_items = True
    
    # Sum individual expense items into operating_expenses
    if has_expense_items and 'operating_expenses' not in mapped:
        mapped['operating_expenses'] = expense_items_total
    
    # Derive gross_profit if missing
    if 'revenue' in mapped and 'cogs' in mapped and 'gross_profit' not in mapped:
        mapped['gross_profit'] = mapped['revenue'] - mapped['cogs']
    
    # Derive net_profit for budget data
    if 'revenue' in mapped and 'net_profit' not in mapped:
        total_cost = mapped.get('cogs', 0) + mapped.get('operating_expenses', 0)
        if total_cost > 0:
            mapped['net_profit'] = mapped['revenue'] - total_cost
    
    return mapped if len(mapped) >= 2 else {}


def calculate_financial_metrics(parsed_data: Dict[str, Any], metrics: Dict[str, Any]) -> Dict[str, Any]:
    """
    Business Metrics Engine:
    - Detect revenue & cost (including vertical/summary P&L format)
    - Compute row-level profit
    - Inject profit as first-class metric
    - Handle retail/sales datasets with Revenue + GST (no explicit cost)
    """
    financials = {
        "has_financials": False,
        "total_revenue": 0.0,
        "total_cost": 0.0,
        "total_profit": 0.0,
        "profit_margin_pct": 0.0,
        "is_loss_making": False,
        "profit_trend": "unknown",
        "revenue_col": None,
        "cost_col": None,
        # Retail / data-quality KPIs
        "total_gst": 0.0,
        "avg_transaction_value": 0.0,
        "total_valid_transactions": 0,
        "duplicates_detected": 0,
        "null_categories": 0,
        "is_retail_data": False,
    }

    def find_col(df, keywords):
        for col in df.columns:
            if any(k in col.lower() for k in keywords) and pd.api.types.is_numeric_dtype(df[col]):
                return col
        return None

    # ── Try ecommerce Orders/Returns/Refunds pattern first ──
    ecom_sheets = {}
    for fname, fdata in parsed_data.items():
        if fdata.get('type') != 'tabular':
            continue
        ecom_sheets[fname] = fdata['data']
    
    # Identify Orders, Returns, Refunds sheets by name
    # Use the 'sheet' metadata from file_loader for multi-sheet Excel files
    orders_df = returns_df = refunds_df = None
    for fname, df in ecom_sheets.items():
        fdata = parsed_data.get(fname, {})
        sheet_name = fdata.get('sheet', fname).lower()
        has_oid = any('orderid' in c.replace(' ', '').replace('_', '').lower() or c.lower() in ('orderid', 'order_id') for c in df.columns)
        if 'order' in sheet_name and 'return' not in sheet_name and 'refund' not in sheet_name and has_oid:
            orders_df = df
        elif 'return' in sheet_name and has_oid:
            returns_df = df
        elif 'refund' in sheet_name and has_oid:
            refunds_df = df
    
    if orders_df is not None and (returns_df is not None or refunds_df is not None):
        # Ecommerce pattern detected — compute metrics with cross-validation
        def _find_oid(df_):
            for c in df_.columns:
                if 'orderid' in c.replace(' ', '').replace('_', '').lower() or c.lower() in ('orderid', 'order_id'):
                    return c
            return None
        def _find_amt(df_, kws):
            for c in df_.columns:
                if any(k in c.lower().replace(' ', '_') for k in kws) and pd.api.types.is_numeric_dtype(df_[c]):
                    return c
            return None
        
        oid_o = _find_oid(orders_df)
        rev_c = _find_amt(orders_df, ['revenue', 'amount', 'total', 'sales', 'price'])
        
        if oid_o and rev_c:
            order_ids = set(orders_df[oid_o].dropna().unique())
            gross_revenue = float(orders_df[rev_c].sum())
            
            # Cross-validate returns
            valid_refund_amt = 0.0
            valid_refund_cnt = 0
            invalid_returns = []
            if returns_df is not None:
                oid_r = _find_oid(returns_df)
                amt_r = _find_amt(returns_df, ['return', 'amount', 'refund', 'value'])
                if oid_r and amt_r:
                    for _, row in returns_df.iterrows():
                        if row[oid_r] in order_ids:
                            valid_refund_amt += float(row[amt_r])
                            valid_refund_cnt += 1
                        else:
                            invalid_returns.append({'OrderID': str(row[oid_r]), 'Amount': float(row[amt_r])})
            
            # Cross-validate refunds
            refund_amt = 0.0
            if refunds_df is not None:
                oid_rf = _find_oid(refunds_df)
                amt_rf = _find_amt(refunds_df, ['refund', 'amount', 'value'])
                if oid_rf and amt_rf:
                    for _, row in refunds_df.iterrows():
                        if row[oid_rf] in order_ids:
                            refund_amt += float(row[amt_rf])
            
            actual_refund = refund_amt if refund_amt > 0 else valid_refund_amt
            net_revenue = gross_revenue - actual_refund
            return_rate = (actual_refund / gross_revenue * 100) if gross_revenue > 0 else 0.0
            
            financials.update({
                "has_financials": True,
                "total_revenue": net_revenue,
                "total_cost": 0.0,
                "total_profit": net_revenue,
                "gross_revenue": gross_revenue,
                "refund_amount": actual_refund,
                "return_rate": return_rate,
                "profit_margin_pct": 0.0,
                "is_loss_making": False,
                "profit_trend": "unknown",
                "revenue_col": "ecommerce",
                "cost_col": None,
                "total_orders": len(orders_df),
                "valid_refunds": valid_refund_cnt,
                "invalid_return_records": invalid_returns,
                "is_ecommerce_data": True,
                "is_retail_data": True,
                "source": "Orders/Returns/Refunds",
            })
            print(f"  OK Ecommerce metrics computed")
            if invalid_returns:
                for inv in invalid_returns:
                    print(f"     INVALID return: OrderID {inv['OrderID']}")
            return financials

    # ── Try multi-currency / international sales pattern ──
    for fname, fdata in parsed_data.items():
        if fdata.get('type') != 'tabular':
            continue
        fx_meta = fdata.get('currency_normalization') or \
                  fdata.get('cleaning_metadata', {}).get('fx_conversion')
        if not fx_meta or not fx_meta.get('conversion_applied'):
            continue
        
        df = fdata['data']
        total_inr = fx_meta.get('total_revenue_inr', 0)
        details = fx_meta.get('conversion_details', [])
        currencies = fx_meta.get('currencies_detected', [])
        fx_rates = fx_meta.get('fx_rates', {})
        region_col = fx_meta.get('region_col')
        
        # Region breakdown
        region_revenue = {}
        for d in details:
            region = d.get('region', d.get('currency', 'Unknown'))
            region_revenue[region] = d.get('inr_amount', 0)
        
        # Region share percentages
        region_share = {}
        if total_inr > 0:
            for r, v in region_revenue.items():
                region_share[r] = round(v / total_inr * 100, 1)
        
        top_region = max(region_revenue, key=region_revenue.get) if region_revenue else 'N/A'
        lowest_region = min(region_revenue, key=region_revenue.get) if region_revenue else 'N/A'
        
        financials.update({
            "has_financials": True,
            "total_revenue": total_inr,
            "total_cost": 0.0,
            "total_profit": 0.0,
            "profit_margin_pct": 0.0,
            "is_international_data": True,
            "is_retail_data": False,
            "fx_conversion_applied": True,
            "fx_rates": fx_rates,
            "currencies_detected": currencies,
            "region_count": len(region_revenue),
            "region_revenue": region_revenue,
            "region_share": region_share,
            "top_region": top_region,
            "lowest_region": lowest_region,
            "conversion_details": details,
            "source": fname,
        })
        print(f"  OK International sales: Total INR={total_inr:,.0f}, Regions={len(region_revenue)}, Currencies={currencies}")
        return financials

    # ── Try expense-only pattern (Month + Category + Amount, no revenue) ──
    for fname, fdata in parsed_data.items():
        if fdata.get('type') != 'tabular':
            continue
        df = fdata['data']
        cols_lower = {c.lower(): c for c in df.columns}
        has_category = bool(set(cols_lower.keys()) & {'category', 'expense_category', 'department'})
        has_amount = bool(set(cols_lower.keys()) & {'amount', 'cost', 'expense', 'spending'})
        has_month = bool(set(cols_lower.keys()) & {'month', 'period'})
        has_revenue = bool(set(cols_lower.keys()) & {'revenue', 'sales'})
        
        if has_category and has_amount and has_month and not has_revenue:
            amt_col = cols_lower.get('amount') or cols_lower.get('cost') or cols_lower.get('expense')
            month_col = cols_lower.get('month') or cols_lower.get('period')
            cat_col = cols_lower.get('category') or cols_lower.get('expense_category') or cols_lower.get('department')
            
            total_expense = float(df[amt_col].sum())
            monthly = {}
            for _, row in df.iterrows():
                m = str(row[month_col]).strip()
                monthly[m] = monthly.get(m, 0) + float(row[amt_col])
            
            avg_monthly = total_expense / len(monthly) if monthly else 0
            highest_month = max(monthly, key=monthly.get) if monthly else 'N/A'
            highest_amount = monthly.get(highest_month, 0)
            
            # Anomaly detection
            anomalies = []
            if len(monthly) >= 3:
                for m_key in monthly:
                    other_vals = [v for k, v in monthly.items() if k != m_key]
                    other_avg = sum(other_vals) / len(other_vals) if other_vals else 0
                    if other_avg > 0:
                        ratio = monthly[m_key] / other_avg
                        if ratio >= 2.0:
                            anomalies.append({
                                'month': m_key, 'amount': monthly[m_key],
                                'avg_others': other_avg, 'ratio': ratio,
                                'pct_increase': (ratio - 1) * 100
                            })
            
            # Categories
            cat_totals = df.groupby(cat_col)[amt_col].sum().to_dict() if cat_col else {}
            
            # Category normalization from cleaning metadata
            cleaning_meta = fdata.get('cleaning_metadata', {})
            cat_norm = cleaning_meta.get('category_normalization', {})
            raw_count = cat_norm.get('raw_count', len(cat_totals))
            norm_count = cat_norm.get('normalized_count', len(cat_totals))
            
            financials.update({
                "has_financials": True,
                "total_revenue": 0.0,       # No revenue in expense-only data
                "total_cost": 0.0,
                "total_profit": 0.0,         # No profit in expense-only data
                "profit_margin_pct": 0.0,
                "total_expense": total_expense,
                "avg_monthly_expense": avg_monthly,
                "highest_month": highest_month,
                "highest_month_amount": highest_amount,
                "monthly_expenses": monthly,
                "anomalies": anomalies,
                "expense_categories": cat_totals,
                "raw_category_count": raw_count,
                "normalized_category_count": norm_count,
                "category_normalization": cat_norm.get('mapping', {}),
                "is_expense_data": True,
                "is_retail_data": False,
                "source": fname,
            })
            print(f"  OK Expense-only metrics: Total={total_expense:,.0f}, Months={len(monthly)}, Anomalies={len(anomalies)}")
            return financials

    for filename, file_data in parsed_data.items():
        if file_data.get("type") != "tabular":
            continue

        df = file_data["data"]
        cleaning_meta = file_data.get('cleaning_metadata', {})

        # ── Try ledger format detection first (Date | Type | Value) ──
        if len(df.columns) == 3:
            cols_lower = {c.lower(): c for c in df.columns}
            date_col = cols_lower.get('date')
            type_col = cols_lower.get('type') or cols_lower.get('category')
            val_col = cols_lower.get('value') or cols_lower.get('amount')
            
            if date_col and type_col and val_col and pd.api.types.is_numeric_dtype(df[val_col]):
                types = set(df[type_col].str.strip().str.lower().unique())
                SALES_TYPES = {'sales', 'revenue', 'income'}
                COST_TYPES = {'cogs', 'cost', 'cost of goods sold'}
                REFUND_TYPES = {'refund', 'return', 'credit note'}
                
                if types & SALES_TYPES:
                    total_sales = sum(float(r[val_col]) for _, r in df.iterrows() if str(r[type_col]).strip().lower() in SALES_TYPES)
                    total_cogs = sum(float(r[val_col]) for _, r in df.iterrows() if str(r[type_col]).strip().lower() in COST_TYPES)
                    total_refunds = sum(abs(float(r[val_col])) for _, r in df.iterrows() if str(r[type_col]).strip().lower() in REFUND_TYPES)
                    net_revenue = total_sales - total_refunds
                    gross_profit = net_revenue - total_cogs
                    
                    financials.update({
                        "has_financials": True,
                        "total_revenue": net_revenue,
                        "total_cost": total_cogs,
                        "total_profit": gross_profit,
                        "gross_profit": gross_profit,
                        "cogs": total_cogs,
                        "operating_expenses": 0.0,
                        "profit_margin_pct": (gross_profit / net_revenue * 100) if net_revenue else 0.0,
                        "gross_margin_pct": (gross_profit / net_revenue * 100) if net_revenue else 0.0,
                        "is_loss_making": gross_profit < 0,
                        "profit_trend": "stable",
                        "revenue_col": "ledger",
                        "cost_col": "ledger",
                        "source": filename,
                    })
                    print(f"  ✅ Ledger metrics from '{filename}': Sales={total_sales:,.0f}, Refunds={total_refunds:,.0f}, NetRev={net_revenue:,.0f}, COGS={total_cogs:,.0f}, GP={gross_profit:,.0f}")
                    break

        # ── Try vertical P&L detection first ──
        vertical_metrics = _detect_vertical_pnl_metrics(df)
        if vertical_metrics:
            total_revenue = vertical_metrics.get('revenue', 0.0)
            total_cogs = vertical_metrics.get('cogs', 0.0)
            total_opex = vertical_metrics.get('operating_expenses', 0.0)
            total_profit = vertical_metrics.get('net_profit', total_revenue - total_cogs - total_opex)
            total_cost = total_cogs + total_opex
            gross_profit = vertical_metrics.get('gross_profit', total_revenue - total_cogs)

            financials.update({
                "has_financials": True,
                "total_revenue": total_revenue,
                "total_cost": total_cost,
                "total_profit": total_profit,
                "gross_profit": gross_profit,
                "cogs": total_cogs,
                "operating_expenses": total_opex,
                "profit_margin_pct": (total_profit / total_revenue) * 100 if total_revenue else 0.0,
                "gross_margin_pct": (gross_profit / total_revenue) * 100 if total_revenue else 0.0,
                "is_loss_making": total_profit < 0,
                "profit_trend": "stable",
                "revenue_col": "vertical_pnl",
                "cost_col": "vertical_pnl",
                "source": filename,
            })
            print(f"  ✅ Vertical P&L metrics from '{filename}': Rev={total_revenue:,.0f}, COGS={total_cogs:,.0f}, NP={total_profit:,.0f}")
            break

        # ── Standard horizontal format: find revenue + cost columns ──
        rev_col = find_col(df, ["revenue", "sales", "turnover", "billings"])
        cost_col = find_col(df, ["cost", "expense", "cogs", "spending"])
        gst_col = find_col(df, ["gst", "tax", "vat"])

        # ── RETAIL DATA PATH: Revenue + GST, no explicit cost ──
        if rev_col and not cost_col and gst_col:
            total_revenue = float(df[rev_col].sum())
            total_gst = float(df[gst_col].sum())
            n_transactions = len(df)
            avg_txn = total_revenue / n_transactions if n_transactions > 0 else 0.0

            # Data quality stats from cleaning metadata
            dups = cleaning_meta.get('duplicates_removed', 0)
            null_cats = cleaning_meta.get('null_categories', 0)

            financials.update({
                "has_financials": True,
                "total_revenue": total_revenue,
                "total_cost": 0.0,
                "total_profit": 0.0,
                "profit_margin_pct": 0.0,
                "is_loss_making": False,
                "profit_trend": "unknown",
                "revenue_col": rev_col,
                "cost_col": None,
                "total_gst": total_gst,
                "avg_transaction_value": round(avg_txn, 0),
                "total_valid_transactions": n_transactions,
                "duplicates_detected": dups,
                "null_categories": null_cats,
                "is_retail_data": True,
                "source": filename,
            })
            print(f"  ✅ Retail metrics from '{filename}': Rev={total_revenue:,.0f}, GST={total_gst:,.0f}, ATV={avg_txn:,.0f}, Txns={n_transactions}")
            break

        # ── RETAIL DATA PATH (Revenue only, no cost, no GST) ──
        if rev_col and not cost_col and not gst_col:
            total_revenue = float(df[rev_col].sum())
            n_transactions = len(df)
            avg_txn = total_revenue / n_transactions if n_transactions > 0 else 0.0

            dups = cleaning_meta.get('duplicates_removed', 0)
            null_cats = cleaning_meta.get('null_categories', 0)

            financials.update({
                "has_financials": True,
                "total_revenue": total_revenue,
                "total_cost": 0.0,
                "total_profit": 0.0,
                "profit_margin_pct": 0.0,
                "is_loss_making": False,
                "profit_trend": "unknown",
                "revenue_col": rev_col,
                "cost_col": None,
                "total_gst": 0.0,
                "avg_transaction_value": round(avg_txn, 0),
                "total_valid_transactions": n_transactions,
                "duplicates_detected": dups,
                "null_categories": null_cats,
                "is_retail_data": True,
                "source": filename,
            })
            print(f"  ✅ Retail metrics (no GST) from '{filename}': Rev={total_revenue:,.0f}, ATV={avg_txn:,.0f}, Txns={n_transactions}")
            break

        if not rev_col or not cost_col:
            continue

        # ---------- ROW-LEVEL PROFIT ----------
        df["__calculated_profit__"] = df[rev_col] - df[cost_col]

        total_revenue = float(df[rev_col].sum())
        total_cost = float(df[cost_col].sum())
        total_profit = float(df["__calculated_profit__"].sum())

        financials.update({
            "has_financials": True,
            "total_revenue": total_revenue,
            "total_cost": total_cost,
            "total_profit": total_profit,
            "profit_margin_pct": (total_profit / total_revenue) * 100 if total_revenue else 0.0,
            "is_loss_making": total_profit < 0,
            "revenue_col": rev_col,
            "cost_col": cost_col,
        })

        # Data quality from cleaning
        dups = cleaning_meta.get('duplicates_removed', 0)
        null_cats = cleaning_meta.get('null_categories', 0)
        financials['duplicates_detected'] = dups
        financials['null_categories'] = null_cats

        # ---------- PROFIT TREND ----------
        if len(df["__calculated_profit__"]) > 1:
            if df["__calculated_profit__"].iloc[-1] > df["__calculated_profit__"].iloc[0]:
                financials["profit_trend"] = "improving"
            elif df["__calculated_profit__"].iloc[-1] < df["__calculated_profit__"].iloc[0]:
                financials["profit_trend"] = "deteriorating"
            else:
                financials["profit_trend"] = "stable"

        # ---------- INJECT INTO SUMMARY STATS ----------
        if filename in metrics.get("summary_statistics", {}):
            metrics["summary_statistics"][filename]["Calculated_Profit"] = {
                "count": int(df["__calculated_profit__"].count()),
                "sum": float(df["__calculated_profit__"].sum()),
                "mean": float(df["__calculated_profit__"].mean()),
                "median": float(df["__calculated_profit__"].median()),
                "std": float(df["__calculated_profit__"].std()),
                "min": float(df["__calculated_profit__"].min()),
                "max": float(df["__calculated_profit__"].max()),
                "trend": financials["profit_trend"],
            }

        break  # assume primary dataset only

    return financials

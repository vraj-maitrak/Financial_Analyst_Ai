from utils import get_currency_symbol, format_currency
"""
LLM Pipeline with Intent Routing 
Handles all LLM interactions with proper mode separation
"""
import os
import pandas as pd
from typing import Dict, Any, List, Optional

def generate_comprehensive_dashboard(session_context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate a full business analysis report using production-ready financial engine.
    Robust: each engine call is wrapped individually so partial failures
    never wipe out the entire dashboard.
    """
    import traceback
    import pandas as pd
    print("\n" + "=" * 60)
    print("DASHBOARD GENERATION START")
    print("=" * 60)

    # ── guaranteed default structure ──
    dashboard_data: Dict[str, Any] = {
        "executive_overview": "",
        "key_findings": [],
        "risks_opportunities": [],
        "recommendations": [],
        "observations": [],
        "chart_specs": [],
        "financial_metrics": {
            "total_revenue": {},
            "total_profit": {},
            "profit_margin": {},
            "total_cost": {},
            "expense_breakdown": {},
            "forecast": {}
        }
    }

    # ── helper: safe execution wrapper ──
    def safe_call(func, step_name, default_value=None):
        """Run *func* and return its result; on failure return *default_value*."""
        if default_value is None:
            default_value = {}
        try:
            result = func()
            print(f"  ✅ STEP: {step_name} OK")
            return result
        except Exception as exc:
            print(f"  ❌ STEP: {step_name} FAILED → {exc}")
            traceback.print_exc()
            return default_value

    # ── 0.  Import & init ──
    try:
        from financial_engine import FinancialEngine
    except ImportError as exc:
        msg = f"Cannot import FinancialEngine: {exc}"
        print(f"  ❌ {msg}")
        dashboard_data["executive_overview"] = msg
        return dashboard_data

    parsed_data = session_context.get("parsed_data", {})
    if not parsed_data:
        print("  ❌ No parsed_data in session_context")
        dashboard_data["executive_overview"] = "No financial data available for analysis."
        return dashboard_data

    # ── EXECUTIVE SUMMARY MODE: text-based KPIs only (no tabular data) ──
    has_tabular = any(fd.get('type') == 'tabular' for fd in parsed_data.values())
    exec_kpis = {}
    for fname, fdata in parsed_data.items():
        if fdata.get('is_executive_summary') and fdata.get('extracted_kpis'):
            exec_kpis = fdata['extracted_kpis']
            break
    
    if exec_kpis and not has_tabular:
        from utils import get_currency_symbol
        
        rev = exec_kpis.get('Total Revenue', {}).get('value', 0)
        rev_fmt = exec_kpis.get('Total Revenue', {}).get('formatted', 'N/A')
        np_val = exec_kpis.get('Net Profit', {}).get('value', 0)
        np_fmt = exec_kpis.get('Net Profit', {}).get('formatted', 'N/A')
        gm = exec_kpis.get('Gross Margin', {}).get('value', 0)
        npm = exec_kpis.get('Net Profit Margin', {}).get('value', 0)
        npm_fmt = exec_kpis.get('Net Profit Margin', {}).get('formatted', 'N/A')
        yoy = exec_kpis.get('YoY Growth', {}).get('value', 0)
        gp = exec_kpis.get('Gross Profit', {}).get('value', 0)
        gp_fmt = exec_kpis.get('Gross Profit', {}).get('formatted', 'N/A')

        # Executive overview
        dashboard_data["executive_overview"] = (
            f"The company reported {rev_fmt} in revenue with a strong gross margin of {gm}% "
            f"and net profit of {np_fmt}, achieving {yoy}% year-over-year growth."
        )

        # Key findings — ONLY from what exists in the document
        findings = [
            f"Total Revenue: {rev_fmt}",
            f"Net Profit: {np_fmt}",
            f"Gross Margin: {gm}%",
        ]
        if npm:
            findings.append(f"Net Profit Margin: {npm_fmt}")
        if yoy:
            findings.append(f"YoY Growth: {yoy}%")
        if gp:
            findings.append(f"Estimated Gross Profit: {gp_fmt} (Revenue × Gross Margin)")
        dashboard_data["key_findings"] = findings

        # KPI cards — directly extracted from document
        kpi_order = ['Total Revenue', 'Net Profit', 'Gross Margin', 'Net Profit Margin', 'YoY Growth', 'Gross Profit']
        icons = {
            'Total Revenue': '💰', 'Net Profit': '💵', 'Gross Margin': '📊',
            'Net Profit Margin': '📈', 'YoY Growth': '🚀', 'Gross Profit': '💎',
        }
        auto_kpis = []
        for label in kpi_order:
            kpi = exec_kpis.get(label)
            if kpi:
                auto_kpis.append({
                    "label": label,
                    "value": kpi['formatted'],
                    "icon": icons.get(label, '📋'),
                    "source": "Document" if not kpi.get('derived') else "Derived",
                    "sublabel": "Extracted from document" if not kpi.get('derived') else kpi.get('raw_text', ''),
                })
        dashboard_data["auto_kpis"] = auto_kpis

        # Charts — ONLY summary-level visuals, NO trends/categories/monthly
        charts = []

        # Chart 1: Profit vs Revenue comparison
        if rev > 0 and np_val > 0:
            cost_estimate = rev - np_val
            charts.append({
                "id": "profit_vs_revenue",
                "title": "Revenue vs Net Profit",
                "type": "breakdown",
                "data": {
                    "breakdown": [
                        {"category": "Net Profit", "value": np_val,
                         "formatted": np_fmt, "percentage": round(np_val / rev * 100, 1)},
                        {"category": "Costs", "value": cost_estimate,
                         "formatted": f"₹{cost_estimate/1_00_00_000:.2f} Crore" if cost_estimate >= 1_00_00_000 else f"₹{cost_estimate:,.0f}",
                         "percentage": round(cost_estimate / rev * 100, 1)},
                    ],
                    "total": float(rev),
                    "formatted_total": rev_fmt,
                    "chart_hint": "pie"
                }
            })

        # Chart 2: Margin visualization
        if gm > 0 or npm > 0:
            margin_breakdown = []
            if gm > 0:
                margin_breakdown.append({"category": "Gross Margin", "value": gm, "formatted": f"{gm}%", "percentage": gm})
            if npm > 0:
                margin_breakdown.append({"category": "Net Margin", "value": npm, "formatted": f"{npm}%", "percentage": npm})
            if margin_breakdown:
                charts.append({
                    "id": "margin_comparison",
                    "title": "Margin Analysis",
                    "type": "breakdown",
                    "data": {
                        "breakdown": margin_breakdown,
                        "chart_hint": "bar"
                    }
                })

        # Chart 3: Trend — explicitly unavailable
        charts.append({
            "id": "trend_note",
            "title": "Trend Visualization",
            "type": "text_note",
            "data": {"message": "Trend visualization unavailable — no time-series data provided in this document."}
        })

        dashboard_data["chart_specs"] = charts

        # Risks & Opportunities — data-limitation-aware
        risks_opps = [
            "⚠️ Limited data visibility: Only summary-level KPIs are available. Cannot analyze cost drivers, department performance, or product-level breakdowns.",
            "⚠️ No time-series data: Unable to identify seasonal patterns, monthly trends, or growth trajectory.",
            "⚠️ Cannot verify calculations: Without underlying transactional data, reported figures cannot be independently validated.",
        ]
        if gm >= 30:
            risks_opps.append(f"✅ Opportunity: Strong gross margin of {gm}% indicates healthy pricing power and cost control.")
        if yoy > 0:
            risks_opps.append(f"✅ Opportunity: Positive YoY growth of {yoy}% indicates business expansion.")
        if npm > 20:
            risks_opps.append(f"✅ Opportunity: Net margin of {npm:.2f}% is strong, indicating efficient operations.")
        dashboard_data["risks_opportunities"] = risks_opps

        # Recommendations — focused on what's actually missing
        dashboard_data["recommendations"] = [
            "Provide detailed transactional data (invoices, line items) for deeper analysis",
            "Track monthly revenue and expense trends to identify patterns",
            "Break down revenue by product, region, or business unit",
            "Include cost structure data (COGS, operating expenses) for margin analysis",
            "Add historical data to enable trend analysis and forecasting",
        ]

        # Observations
        dashboard_data["observations"] = [
            f"Document contains {len(exec_kpis)} key financial metrics",
            "Summary-level analysis only — no granular data available",
        ]

        # Financial metrics for the dashboard
        dashboard_data["financial_metrics"] = {
            "total_revenue": {"value": rev, "formatted": rev_fmt, "source": "Document"},
            "total_profit": {"value": np_val, "formatted": np_fmt, "status": "PROFITABLE" if np_val > 0 else "LOSS_MAKING"},
            "profit_margin": {"value": npm, "formatted": npm_fmt, "health": "Healthy" if npm > 15 else "Moderate"},
        }

        print(f"  chart_specs final count: {len(dashboard_data['chart_specs'])}")
        print("=" * 60)
        print("DASHBOARD GENERATION COMPLETE (EXECUTIVE SUMMARY MODE)")
        print(f"  Revenue: {rev_fmt}")
        print(f"  Net Profit: {np_fmt}")
        print(f"  Gross Margin: {gm}%")
        print(f"  Net Margin: {npm_fmt}")
        print(f"  YoY Growth: {yoy}%")
        print("=" * 60 + "\n")
        return dashboard_data

    engine = safe_call(lambda: FinancialEngine(parsed_data), "Engine Init", None)
    if engine is None:
        dashboard_data["executive_overview"] = "Failed to initialise Financial Engine."
        return dashboard_data

    # ── 1.  Core financial metrics (each independent) ──
    revenue_data  = safe_call(engine.get_total_revenue,  "Total Revenue")
    profit_data   = safe_call(engine.get_total_profit,   "Total Profit")
    margin_data   = safe_call(engine.get_profit_margin,  "Profit Margin")
    cost_data     = safe_call(engine.get_total_cost,     "Total Cost")
    expense_data  = safe_call(engine.get_expense_breakdown, "Expense Breakdown")
    forecast_data = safe_call(lambda: engine.forecast_revenue(3), "Revenue Forecast")

    # Build financial metrics dict, filtering out 0-value entries
    raw_metrics = {
        "total_revenue":      revenue_data,
        "total_profit":       profit_data,
        "profit_margin":      margin_data,
        "total_cost":         cost_data,
        "expense_breakdown":  expense_data,
        "forecast":           forecast_data
    }
    # Remove entries where the numeric value is 0 (meaningless to display)
    filtered_metrics = {}
    for k, v in raw_metrics.items():
        if isinstance(v, dict):
            val = v.get('value', None)
            # Keep if value is non-zero, or if it's a non-numeric result (like expense_breakdown)
            if val is None or (isinstance(val, (int, float)) and val != 0):
                filtered_metrics[k] = v
            # Also keep if it has meaningful sub-data (e.g., forecast list)
            elif v.get('forecast') or v.get('highest_cost_driver'):
                filtered_metrics[k] = v
        elif v is not None:
            filtered_metrics[k] = v
    dashboard_data["financial_metrics"] = filtered_metrics

    print(f"  financial_metrics keys populated: {[k for k,v in dashboard_data['financial_metrics'].items() if v]}")

    # ── ECOMMERCE MODE: Generate specialised dashboard ──
    if getattr(engine, '_ecommerce_mode', False):
        ecom = engine._ecommerce_data
        
        # Executive overview
        invalid_count = len(ecom.get('invalid_return_records', []))
        dashboard_data["executive_overview"] = (
            f"The system recorded {get_currency_symbol()}{ecom['gross_revenue']:,.0f} in gross revenue across {ecom['total_orders']} orders, "
            f"with {get_currency_symbol()}{ecom['refund_amount']:,.0f} refunded, resulting in net revenue of {get_currency_symbol()}{ecom['net_revenue']:,.0f} "
            f"and a return rate of {ecom['return_rate']:.1f}%."
        )
        if invalid_count > 0:
            dashboard_data["executive_overview"] += (
                f" ⚠️ {invalid_count} invalid return record(s) were detected (return recorded without matching order) "
                f"and were correctly excluded from revenue calculations."
            )
        
        # Key findings
        findings = [
            f"Gross Revenue: {get_currency_symbol()}{ecom['gross_revenue']:,.0f}",
            f"Net Revenue: {get_currency_symbol()}{ecom['net_revenue']:,.0f}",
            f"Refund Amount: {get_currency_symbol()}{ecom['refund_amount']:,.0f}",
            f"Return Rate: {ecom['return_rate']:.1f}%",
            f"Total Orders: {ecom['total_orders']}",
            f"Valid Refunds: {ecom['valid_refunds']}",
        ]
        if invalid_count > 0:
            findings.append(f"⚠️ Invalid Return Records: {invalid_count}")
        dashboard_data["key_findings"] = findings
        
        # Ecommerce-specific KPI cards
        auto_kpis = [
            {"label": "Gross Revenue", "value": f"{get_currency_symbol()}{ecom['gross_revenue']:,.0f}", "icon": "💰", "source": "Orders", "sublabel": "Total before refunds"},
            {"label": "Net Revenue", "value": f"{get_currency_symbol()}{ecom['net_revenue']:,.0f}", "icon": "💵", "source": "Calculated", "sublabel": f"After {get_currency_symbol()}{ecom['refund_amount']:,.0f} in refunds"},
            {"label": "Refund Amount", "value": f"{get_currency_symbol()}{ecom['refund_amount']:,.0f}", "icon": "🔄", "source": "Refunds", "sublabel": f"{ecom['valid_refunds']} valid refund(s)"},
            {"label": "Return Rate", "value": f"{ecom['return_rate']:.1f}%", "icon": "📉", "source": "Calculated", "sublabel": "Refund / Gross Revenue"},
            {"label": "Total Orders", "value": str(ecom['total_orders']), "icon": "📦", "source": "Orders", "sublabel": f"Completed: {ecom['completed_orders']}, Refunded: {ecom['refunded_orders']}"},
            {"label": "Valid Refunds", "value": str(ecom['valid_refunds']), "icon": "✅", "source": "Cross-validated", "sublabel": "Refund with matching order"},
        ]
        if invalid_count > 0:
            auto_kpis.append({
                "label": "Invalid Return Records",
                "value": str(invalid_count),
                "icon": "⚠️",
                "source": "Data Validation",
                "sublabel": "Return without matching order — NOT subtracted",
                "highlight": "danger"
            })
        dashboard_data["auto_kpis"] = auto_kpis
        
        # Charts: Revenue by Order (bar chart)
        per_order = ecom.get('per_order_revenue', [])
        if per_order:
            order_breakdown = []
            total_rev = sum(o['Revenue'] for o in per_order)
            for o in per_order:
                pct = (o['Revenue'] / total_rev * 100) if total_rev > 0 else 0
                order_breakdown.append({
                    "category": f"Order {o['OrderID']}",
                    "value": o['Revenue'],
                    "formatted": f"{get_currency_symbol()}{o['Revenue']:,.0f}",
                    "percentage": round(pct, 1)
                })
            dashboard_data["chart_specs"].append({
                "id": "revenue_by_order",
                "title": "Revenue by Order",
                "type": "breakdown",
                "data": {
                    "breakdown": order_breakdown,
                    "total": float(total_rev),
                    "formatted_total": f"{get_currency_symbol()}{total_rev:,.0f}",
                    "chart_hint": "bar"
                }
            })
        
        # Charts: Refund Impact (pie chart)
        dashboard_data["chart_specs"].append({
            "id": "refund_impact",
            "title": "Refund Impact on Revenue",
            "type": "breakdown",
            "data": {
                "breakdown": [
                    {"category": "Revenue Retained", "value": ecom['net_revenue'], "formatted": f"{get_currency_symbol()}{ecom['net_revenue']:,.0f}", "percentage": round(100 - ecom['return_rate'], 1)},
                    {"category": "Refunded", "value": ecom['refund_amount'], "formatted": f"{get_currency_symbol()}{ecom['refund_amount']:,.0f}", "percentage": round(ecom['return_rate'], 1)},
                ],
                "total": float(ecom['gross_revenue']),
                "formatted_total": f"{get_currency_symbol()}{ecom['gross_revenue']:,.0f}",
                "chart_hint": "pie"
            }
        })
        
        # Charts: Order Status (pie chart)
        dashboard_data["chart_specs"].append({
            "id": "order_status",
            "title": "Order Status Distribution",
            "type": "breakdown",
            "data": {
                "breakdown": [
                    {"category": "Completed", "value": ecom['completed_orders'], "formatted": str(ecom['completed_orders']), "percentage": round(ecom['completed_orders'] / ecom['total_orders'] * 100, 1) if ecom['total_orders'] > 0 else 0},
                    {"category": "Refunded", "value": ecom['refunded_orders'], "formatted": str(ecom['refunded_orders']), "percentage": round(ecom['refunded_orders'] / ecom['total_orders'] * 100, 1) if ecom['total_orders'] > 0 else 0},
                ],
                "total": float(ecom['total_orders']),
                "formatted_total": str(ecom['total_orders']),
                "chart_hint": "pie"
            }
        })
        
        # Trend: not available (no date column)
        dashboard_data["chart_specs"].append({
            "id": "trend_note",
            "title": "Trend Visualization",
            "type": "text_note",
            "data": {"message": "Trend analysis unavailable due to missing time dimension. No date column exists in the dataset."}
        })
        
        # Risks & opportunities from engine
        risks_raw = safe_call(engine.detect_risks, "Risk Detection", [])
        if isinstance(risks_raw, list):
            dashboard_data["risks_opportunities"] = [
                f"{r.get('message','')}: {r.get('detail','')}" for r in risks_raw
            ]
        
        # Recommendations (ecommerce-specific)
        recs = []
        if invalid_count > 0:
            for inv in ecom.get('invalid_return_records', []):
                recs.append(f"Investigate OrderID {inv['OrderID']} data entry error")
            recs.append("Implement foreign key validation between Orders and Returns tables")
        recs.extend([
            "Track refund reasons for each return",
            "Monitor refund rate trend over time"
        ])
        dashboard_data["recommendations"] = recs
        
        # Observations
        dashboard_data["observations"] = [
            f"Return rate of {ecom['return_rate']:.1f}% is {'above acceptable threshold' if ecom['return_rate'] > 10 else 'within acceptable range'}",
            f"{ecom['completed_orders']} of {ecom['total_orders']} orders completed successfully"
        ]
        
        print(f"  chart_specs final count: {len(dashboard_data['chart_specs'])}")
        print("=" * 60)
        print("DASHBOARD GENERATION COMPLETE (ECOMMERCE MODE)")
        print("=" * 60 + "\n")
        return dashboard_data

    # ── INTERNATIONAL / MULTI-CURRENCY MODE ──
    if getattr(engine, '_international_mode', False) and engine._international_data:
        intl = engine._international_data
        total_inr = intl.get('total_revenue_inr', 0)
        currencies = intl.get('currencies_detected', [])
        fx_rates = intl.get('fx_rates', {})
        details = intl.get('conversion_details', [])
        region_revenue = intl.get('region_revenue', {})
        
        # Region shares
        region_share = {}
        if total_inr > 0:
            for r, v in region_revenue.items():
                region_share[r] = round(v / total_inr * 100, 1)
        
        top_region = max(region_revenue, key=region_revenue.get) if region_revenue else 'N/A'
        lowest_region = min(region_revenue, key=region_revenue.get) if region_revenue else 'N/A'
        
        # Format total
        if total_inr >= 1e7:
            total_fmt = f"{get_currency_symbol()}{total_inr/1e7:.2f} Cr"
        elif total_inr >= 1e5:
            total_fmt = f"{get_currency_symbol()}{total_inr/1e5:.2f} Lakhs"
        else:
            total_fmt = f"{get_currency_symbol()}{total_inr:,.0f}"
        
        # Executive overview
        overview = (
            f"The company generated {total_fmt} in international revenue after currency normalization, "
            f"with {top_region} contributing the largest share ({region_share.get(top_region, 0)}%), "
            f"followed by {', '.join(r for r in region_revenue if r != top_region)}."
        )
        dashboard_data["executive_overview"] = overview
        
        # Key findings
        findings = [
            f"Total Revenue (INR): {total_fmt} after FX conversion",
            f"Regions: {len(region_revenue)} ({', '.join(region_revenue.keys())})",
            f"Top Region: {top_region} — {get_currency_symbol()}{region_revenue.get(top_region, 0):,.0f} ({region_share.get(top_region, 0)}%)",
            f"Lowest Region: {lowest_region} — {get_currency_symbol()}{region_revenue.get(lowest_region, 0):,.0f} ({region_share.get(lowest_region, 0)}%)",
            f"Currencies detected: {', '.join(currencies)}",
            f"FX conversion applied: Yes ({', '.join(f'{k}→INR @{v}' for k, v in fx_rates.items())})",
        ]
        dashboard_data["key_findings"] = findings
        
        # KPI cards (auto_kpis)
        kpi_cards = [
            {"label": "Total Revenue (INR)", "value": total_fmt, "icon": "💰",
             "sublabel": "After FX conversion", "source": "International Sales"},
            {"label": "Regions", "value": str(len(region_revenue)), "icon": "🌍",
             "sublabel": f"Top: {top_region}, Lowest: {lowest_region}", "source": "Sales Data"},
            {"label": "Top Region", "value": f"{get_currency_symbol()}{region_revenue.get(top_region, 0):,.0f}", "icon": "🏆",
             "sublabel": f"{top_region} — {region_share.get(top_region, 0)}% share", "source": "Sales Data"},
            {"label": "Lowest Region", "value": f"{get_currency_symbol()}{region_revenue.get(lowest_region, 0):,.0f}", "icon": "📉",
             "sublabel": f"{lowest_region} — {region_share.get(lowest_region, 0)}% share", "source": "Sales Data"},
            {"label": "Currencies Detected", "value": ', '.join(currencies), "icon": "💱",
             "sublabel": f"{len(currencies)} currencies", "source": "Notes Sheet"},
            {"label": "FX Conversion", "value": "Applied", "icon": "✅",
             "sublabel": ', '.join(f'{k}={v}' for k, v in fx_rates.items()), "source": "FX Rates"},
        ]
        dashboard_data["auto_kpis"] = kpi_cards
        
        # Charts
        charts = []
        
        # 1. Revenue by Region (Pie)
        region_breakdown = []
        for r, v in sorted(region_revenue.items(), key=lambda x: -x[1]):
            region_breakdown.append({
                "category": r,
                "value": v,
                "formatted": f"{get_currency_symbol()}{v:,.0f}",
                "percentage": f"{region_share.get(r, 0):.1f}",
            })
        charts.append({
            "id": "region_revenue",
            "title": "Revenue by Region (INR)",
            "type": "breakdown",
            "data": {
                "breakdown": region_breakdown,
                "formatted_total": total_fmt,
                "chart_hint": "pie",
            }
        })
        
        # 2. Revenue by Currency (Bar)
        currency_totals = {}
        for d in details:
            c = d.get('currency', 'Unknown')
            currency_totals[c] = currency_totals.get(c, 0) + d.get('inr_amount', 0)
        curr_breakdown = []
        for c, v in sorted(currency_totals.items(), key=lambda x: -x[1]):
            curr_breakdown.append({
                "category": c,
                "value": v,
                "formatted": f"{get_currency_symbol()}{v:,.0f}",
                "percentage": f"{v/total_inr*100:.1f}" if total_inr > 0 else "0",
            })
        charts.append({
            "id": "currency_revenue",
            "title": "Revenue by Currency (INR Equivalent)",
            "type": "breakdown",
            "data": {
                "breakdown": curr_breakdown,
                "formatted_total": total_fmt,
                "chart_hint": "bar",
            }
        })
        
        # 3. Revenue Before vs After Conversion (Bar)
        conversion_breakdown = []
        for d in details:
            region = d.get('region', d.get('currency', '?'))
            conversion_breakdown.append({
                "category": f"{region} (Original: {d['currency']} {d['original_amount']:,.0f})",
                "value": d['inr_amount'],
                "formatted": f"{get_currency_symbol()}{d['inr_amount']:,.0f}",
                "percentage": f"{d['inr_amount']/total_inr*100:.1f}" if total_inr > 0 else "0",
            })
        charts.append({
            "id": "conversion_comparison",
            "title": "Revenue Before vs After FX Conversion",
            "type": "breakdown",
            "data": {
                "breakdown": conversion_breakdown,
                "formatted_total": total_fmt,
                "chart_hint": "bar",
            }
        })
        
        dashboard_data["chart_specs"] = charts
        
        # Risks & Opportunities
        risks = [
            f"Currency Exposure Risk: Revenue dependent on foreign exchange rates ({', '.join(currencies)})",
            f"FX Rate Fluctuations: Changes in {', '.join(f'{k}/INR' for k in fx_rates)} directly impact reported revenue",
            f"Data Quality Risk: FX rates stored in Notes sheet, not structured columns — fragile extraction",
            f"Concentration Risk: {top_region} contributes {region_share.get(top_region, 0)}% of total revenue",
        ]
        opportunities = [
            f"Strong International Diversification: Revenue across {len(region_revenue)} regions reduces geographic dependency",
            f"Multiple Revenue Sources: {len(currencies)} currencies indicate broad market penetration",
        ]
        dashboard_data["risks_opportunities"] = risks + opportunities
        
        # Recommendations
        dashboard_data["recommendations"] = [
            "Automate FX rate integration — pull live rates from a reliable API instead of manual Notes sheet",
            "Store a normalized Revenue_INR column in the source data for consistency",
            "Track region performance trends over time to identify growth/decline patterns",
            "Implement currency risk monitoring and hedging strategies for USD and EUR exposure",
        ]
        
        print("=" * 60)
        print("DASHBOARD GENERATION COMPLETE (INTERNATIONAL MODE)")
        print(f"  Total Revenue (INR): {total_fmt}")
        print(f"  Regions: {list(region_revenue.keys())}")
        print(f"  Currencies: {currencies}")
        print("=" * 60 + "\n")
        return dashboard_data

    # ── EXPENSE-ONLY MODE: Generate specialised dashboard ──
    if getattr(engine, '_expense_only_mode', False) and engine._expense_data:
        exp = engine._expense_data
        total_exp = exp.get('total_expense', 0)
        avg_exp = exp.get('avg_monthly_expense', 0)
        highest_m = exp.get('highest_month', 'N/A')
        highest_amt = exp.get('highest_month_amount', 0)
        anomalies = exp.get('anomalies', [])
        raw_cat_count = exp.get('raw_category_count', exp.get('unique_categories', 0))
        norm_cat_count = exp.get('normalized_category_count', exp.get('unique_categories', 0))
        categories = exp.get('categories', {})
        monthly = exp.get('monthly', {})
        
        # Executive overview
        overview = (
            f"Total marketing expenses reached {get_currency_symbol()}{total_exp/100000:.1f} Lakhs"
        )
        if highest_m and highest_amt > 0:
            overview += f", with a significant spike in {highest_m} to {get_currency_symbol()}{highest_amt/100000:.1f} Lakhs"
        if anomalies:
            a = anomalies[0]
            overview += f"—{a['ratio']:.0f} times higher than the monthly average"
        overview += "."
        if raw_cat_count > norm_cat_count:
            overview += f" Category drift detected: {raw_cat_count} naming variations normalized to {norm_cat_count} category."
        dashboard_data["executive_overview"] = overview
        
        # Key findings
        findings = [
            f"Total Expenses: {get_currency_symbol()}{total_exp:,.0f}",
            f"Average Monthly Expense: {get_currency_symbol()}{avg_exp:,.0f}",
            f"Highest Month: {highest_m} ({get_currency_symbol()}{highest_amt:,.0f})",
        ]
        if anomalies:
            findings.append(f"Expense Spike Detected: Yes (+{anomalies[0]['pct_increase']:.0f}%)")
        findings.append(f"Unique Categories (raw): {raw_cat_count}")
        findings.append(f"Normalized Categories: {norm_cat_count}")
        dashboard_data["key_findings"] = findings
        
        # KPI cards
        auto_kpis = [
            {"label": "Total Expenses", "value": f"{get_currency_symbol()}{total_exp:,.0f}", "icon": "💸", "source": "Expense Data", "sublabel": f"Across {exp.get('month_count', 0)} months"},
            {"label": "Avg Monthly Expense", "value": f"{get_currency_symbol()}{avg_exp:,.0f}", "icon": "📊", "source": "Calculated", "sublabel": f"{get_currency_symbol()}{total_exp:,.0f} / {exp.get('month_count', 0)} months"},
            {"label": "Highest Month", "value": f"{highest_m}", "icon": "📈", "source": "Expense Data", "sublabel": f"{get_currency_symbol()}{highest_amt:,.0f}"},
        ]
        if anomalies:
            auto_kpis.append({
                "label": "Expense Spike Detected",
                "value": "Yes",
                "icon": "⚠️",
                "source": "Anomaly Detection",
                "sublabel": f"+{anomalies[0]['pct_increase']:.0f}% in {anomalies[0]['month']}",
                "highlight": "danger"
            })
        auto_kpis.extend([
            {"label": "Unique Categories (raw)", "value": str(raw_cat_count), "icon": "🏷️", "source": "Data", "sublabel": f"{raw_cat_count} different names found"},
            {"label": "Normalized Categories", "value": str(norm_cat_count), "icon": "✅", "source": "After Normalization", "sublabel": "After merging similar names"},
        ])
        dashboard_data["auto_kpis"] = auto_kpis
        
        # Chart 1: Expense by Month (bar chart)
        if monthly:
            month_order = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
            sorted_months = sorted(monthly.keys(), key=lambda x: month_order.index(x) if x in month_order else 99)
            month_breakdown = []
            for m in sorted_months:
                pct = (monthly[m] / total_exp * 100) if total_exp > 0 else 0
                month_breakdown.append({
                    "category": m,
                    "value": monthly[m],
                    "formatted": f"{get_currency_symbol()}{monthly[m]:,.0f}",
                    "percentage": round(pct, 1)
                })
            dashboard_data["chart_specs"].append({
                "id": "expense_by_month",
                "title": "Expense by Month",
                "type": "breakdown",
                "data": {
                    "breakdown": month_breakdown,
                    "total": float(total_exp),
                    "formatted_total": f"{get_currency_symbol()}{total_exp:,.0f}",
                    "chart_hint": "bar"
                }
            })
        
        # Chart 2: Category Distribution (pie chart)
        if categories:
            cat_breakdown = []
            for cat, amt in categories.items():
                pct = (amt / total_exp * 100) if total_exp > 0 else 0
                cat_breakdown.append({
                    "category": cat,
                    "value": float(amt),
                    "formatted": f"{get_currency_symbol()}{float(amt):,.0f}",
                    "percentage": round(pct, 1)
                })
            dashboard_data["chart_specs"].append({
                "id": "category_distribution",
                "title": "Category Distribution",
                "type": "breakdown",
                "data": {
                    "breakdown": cat_breakdown,
                    "total": float(total_exp),
                    "formatted_total": f"{get_currency_symbol()}{total_exp:,.0f}",
                    "chart_hint": "pie"
                }
            })
        
        # Chart 3: Expense Trend (line — using monthly data as trend)
        if monthly and len(monthly) >= 2:
            month_order = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
            sorted_months = sorted(monthly.keys(), key=lambda x: month_order.index(x) if x in month_order else 99)
            dashboard_data["chart_specs"].append({
                "id": "expense_trend",
                "title": "Expense Trend",
                "type": "trend",
                "data": {
                    "periods": sorted_months,
                    "values": [monthly[m] for m in sorted_months],
                    "formatted_values": [f"{get_currency_symbol()}{monthly[m]:,.0f}" for m in sorted_months],
                    "metric": "Monthly Expense",
                    "trend_direction": "spike" if anomalies else "stable"
                }
            })
        
        # Risks & Opportunities
        risks_list = []
        for a in anomalies:
            risks_list.append(
                f"🚨 Expense Spike: {a['month']} expense increased {a['pct_increase']:.0f}% above baseline "
                f"({get_currency_symbol()}{a['amount']:,.0f} vs avg {get_currency_symbol()}{a['avg_others']:,.0f}). "
                f"Possible causes: campaign launch, data entry error, or one-time expense."
            )
        if raw_cat_count > norm_cat_count:
            cat_map = exp.get('category_mapping', {})
            map_str = ', '.join(f"'{k}'→'{v}'" for k, v in cat_map.items()) if cat_map else ''
            risks_list.append(
                f"🚨 Data Quality Risk: Category Drift — same category recorded under {raw_cat_count} different names "
                f"({map_str}). This causes reporting errors."
            )
        if not anomalies:
            risks_list.append("✅ Expense pattern is stable with no anomalies detected.")
        # Opportunity
        stable_months = {k: v for k, v in monthly.items() if not any(a['month'] == k for a in anomalies)}
        if len(stable_months) >= 2:
            stable_avg = sum(stable_months.values()) / len(stable_months)
            risks_list.append(
                f"📊 Opportunity: Stable expense baseline exists ({', '.join(stable_months.keys())} avg {get_currency_symbol()}{stable_avg:,.0f}). "
                f"Use for budget forecasting."
            )
        dashboard_data["risks_opportunities"] = risks_list
        
        # Recommendations
        recs = []
        if raw_cat_count > norm_cat_count:
            recs.append("Standardize category naming rules")
            recs.append("Create controlled category master list")
        if anomalies:
            for a in anomalies:
                recs.append(f"Investigate {a['month']} expense spike cause")
            recs.append("Implement anomaly detection alerts")
        recs.append("Track expense trends monthly to maintain budget discipline")
        dashboard_data["recommendations"] = recs
        
        # Observations
        observations = []
        if anomalies:
            observations.append(f"Sudden expense increase in {anomalies[0]['month']} — valid trend analysis")
        stable_months_list = [k for k in monthly.keys() if not any(a['month'] == k for a in anomalies)]
        if stable_months_list:
            observations.append(f"Stable baseline in {', '.join(stable_months_list)}")
        dashboard_data["observations"] = observations
        
        print(f"  chart_specs final count: {len(dashboard_data['chart_specs'])}")
        print("=" * 60)
        print("DASHBOARD GENERATION COMPLETE (EXPENSE-ONLY MODE)")
        print("=" * 60 + "\n")
        return dashboard_data

    # ── 2.  Chart specs (each independent) ──
    revenue_trend = safe_call(lambda: engine.get_monthly_trend('revenue'),    "Revenue Trend Chart")
    profit_trend  = safe_call(lambda: engine.get_monthly_trend('net_profit'), "Profit Trend Chart")

    if revenue_trend and 'error' not in revenue_trend:
        # Only include trends with sufficient data points
        if len(revenue_trend.get('periods', [])) >= 2:
            dashboard_data["chart_specs"].append({
                "id": "revenue_trend", "title": "Monthly Revenue Trend",
                "type": "line", "data": revenue_trend
            })
        else:
            print("  ℹ️ Revenue trend skipped — insufficient time-series data")
    if profit_trend and 'error' not in profit_trend:
        if len(profit_trend.get('periods', [])) >= 2:
            dashboard_data["chart_specs"].append({
                "id": "profit_trend", "title": "Monthly Net Profit Trend",
                "type": "line", "data": profit_trend
            })
    if expense_data and 'error' not in expense_data:
        dashboard_data["chart_specs"].append({
            "id": "expense_breakdown", "title": "Expense Breakdown",
            "type": "pie", "data": expense_data
        })
    if forecast_data and 'error' not in forecast_data:
        dashboard_data["chart_specs"].append({
            "id": "revenue_forecast", "title": "3-Month Revenue Forecast",
            "type": "bar", "data": forecast_data
        })

    # ── 2b. Department/Regional Revenue chart (from supplementary data) ──
    if engine and hasattr(engine, 'supplementary') and 'department_revenue' in engine.supplementary:
        try:
            dept_data = engine.supplementary['department_revenue']['data']
            # Find group and value columns
            group_col = None
            val_col = None
            for col in dept_data.columns:
                if dept_data[col].dtype == 'object' and not group_col:
                    group_col = col
                elif pd.api.types.is_numeric_dtype(dept_data[col]) and not val_col:
                    val_col = col
            if group_col and val_col:
                grouped = dept_data.groupby(group_col)[val_col].sum().sort_values(ascending=False)
                total = float(grouped.sum())
                dept_chart = {
                    "id": "department_revenue",
                    "title": f"Revenue by {group_col}",
                    "type": "pie",
                    "data": {
                        "breakdown": {
                            str(k): {
                                'value': float(v),
                                'formatted': f"{get_currency_symbol()}{float(v):,.0f} Lakhs",
                                'percentage': float(v / total * 100) if total > 0 else 0
                            }
                            for k, v in grouped.items()
                        },
                        'formatted_total': f"{get_currency_symbol()}{total:,.0f} Lakhs",
                        'total': total
                    }
                }
                dashboard_data["chart_specs"].append(dept_chart)
                print(f"  ✅ STEP: Department Revenue Chart OK ({len(grouped)} segments)")
        except Exception as exc:
            print(f"  ❌ STEP: Department Revenue Chart FAILED → {exc}")

    # ── 2c. Revenue Structure chart (COGS/OpEx/Net Profit as % of revenue) ──
    if revenue_data and cost_data and profit_data:
        try:
            rev_val = revenue_data.get('value', 0)
            if rev_val > 0 and not revenue_data.get('error') and not cost_data.get('error'):
                cogs_val = cost_data.get('breakdown', {}).get('cogs', {}).get('value', 0)
                opex_val = cost_data.get('breakdown', {}).get('operating_expenses', {}).get('value', 0)
                np_val = profit_data.get('value', 0)

                if cogs_val or opex_val:
                    structure_chart = {
                        "id": "revenue_structure",
                        "title": "Revenue vs Expense Structure",
                        "type": "pie",
                        "data": {
                            "breakdown": {
                                'COGS': {
                                    'value': float(cogs_val),
                                    'formatted': f"{get_currency_symbol()}{float(cogs_val):,.0f}",
                                    'percentage': float(cogs_val / rev_val * 100)
                                },
                                'Operating Expenses': {
                                    'value': float(opex_val),
                                    'formatted': f"{get_currency_symbol()}{float(opex_val):,.0f}",
                                    'percentage': float(opex_val / rev_val * 100)
                                },
                                'Net Profit': {
                                    'value': float(np_val),
                                    'formatted': f"{get_currency_symbol()}{float(np_val):,.0f}",
                                    'percentage': float(np_val / rev_val * 100)
                                },
                            },
                            'formatted_total': f"{get_currency_symbol()}{float(rev_val):,.0f}",
                            'total': float(rev_val)
                        }
                    }
                    dashboard_data["chart_specs"].append(structure_chart)
                    print(f"  ✅ STEP: Revenue Structure Chart OK")
        except Exception as exc:
            print(f"  ❌ STEP: Revenue Structure Chart FAILED → {exc}")

    print(f"  chart_specs count: {len(dashboard_data['chart_specs'])}")

    # ── 3.  Executive overview text ──
    try:
        rev_val = revenue_data.get('value', 0) if isinstance(revenue_data, dict) else 0
        if rev_val and rev_val > 0:
            status_str = "PROFITABLE" if profit_data.get("status") == "PROFITABLE" else "LOSS-MAKING"
            dashboard_data["executive_overview"] = (
                f"The business is currently {status_str} with total revenue of "
                f"{revenue_data.get('formatted', 'N/A')} and net profit of "
                f"{profit_data.get('formatted', 'N/A')} "
                f"({margin_data.get('formatted', 'N/A')} margin)."
            )
        else:
            # Fallback for sales-only data — generate a rich summary from raw data
            import pandas as pd
            overview_parts = []
            for fname, fdata in parsed_data.items():
                if fdata.get('type') != 'tabular':
                    continue
                df = fdata['data']
                if df is None or df.empty:
                    continue

                # Find the best value column
                val_col = engine._find_revenue_col(df) if engine else None
                if val_col:
                    total_val = df[val_col].sum()
                    avg_val = df[val_col].mean()
                    overview_parts.append(
                        f"Total sales volume is \u20b9{total_val:,.0f} across {len(df)} transactions "
                        f"(average \u20b9{avg_val:,.0f} per transaction)."
                    )

                # Date range
                date_col = engine._find_date_col(df) if engine else None
                if date_col:
                    try:
                        dates = pd.to_datetime(df[date_col], errors='coerce', dayfirst=True).dropna()
                        if not dates.empty:
                            overview_parts.append(
                                f"Data covers {dates.min().strftime('%d %b %Y')} to {dates.max().strftime('%d %b %Y')}."
                            )
                    except Exception:
                        pass

                # Top category
                for col in df.columns:
                    if 'category' in col.lower() and df[col].dtype == 'object':
                        top_cat = df[col].value_counts().head(1)
                        if not top_cat.empty:
                            overview_parts.append(
                                f"Top category: {top_cat.index[0]} ({top_cat.values[0]} orders)."
                            )
                        break

                # Gross profit if available
                for col in df.columns:
                    if 'gross_profit' in col.lower().replace(' ', '_') and pd.api.types.is_numeric_dtype(df[col]):
                        gp = df[col].sum()
                        overview_parts.append(f"Total gross profit: \u20b9{gp:,.0f}.")
                        break

                break  # Only first file

            dashboard_data["executive_overview"] = " ".join(overview_parts) if overview_parts else "Sales data uploaded and analyzed."

        print("  \u2705 STEP: Executive Overview OK")
    except Exception as exc:
        print(f"  \u274c STEP: Executive Overview FAILED \u2192 {exc}")
        dashboard_data["executive_overview"] = "Unable to generate executive overview."

    # ── 4.  Key findings ──
    try:
        findings = []
        rev_val = revenue_data.get('value', 0) if isinstance(revenue_data, dict) else 0

        if rev_val and rev_val > 0:
            if revenue_data.get("formatted"):
                findings.append(f"Total Revenue: {revenue_data['formatted']}")
            if cost_data.get("formatted"):
                findings.append(f"Total Cost: {cost_data['formatted']}")
            if profit_data.get("formatted"):
                findings.append(f"Net Profit: {profit_data['formatted']}")
            if isinstance(forecast_data.get("forecast"), list) and forecast_data["forecast"]:
                last = forecast_data["forecast"][-1]
                findings.append(
                    f"Three-Month Forecast: Growth to {last['formatted']} "
                    f"({forecast_data.get('confidence', 'N/A')} Confidence)"
                )
            if isinstance(expense_data.get("highest_cost_driver"), dict):
                hcd = expense_data["highest_cost_driver"]
                findings.append(f"Top Expense Driver: {hcd.get('category','?')} ({hcd.get('formatted','?')})")
            validation = revenue_data.get("validation", {})
            if validation.get("status") and validation["status"] != "CONSISTENT":
                findings.append(
                    f"⚠️ Revenue discrepancy: {validation.get('difference_pct', 0):.1f}% "
                    f"difference between sales and PnL data"
                )
            # Department revenue discrepancy
            dept_validation = revenue_data.get('department_validation', {})
            if dept_validation.get('status') == 'DISCREPANCY_DETECTED':
                findings.append(
                    f"⚠️ Revenue mismatch: Department totals ({get_currency_symbol()}{dept_validation.get('department_total', 0):,.0f}) "
                    f"vs P&L ({get_currency_symbol()}{revenue_data.get('value', 0):,.0f}) — "
                    f"{dept_validation.get('difference_pct', 0):.1f}% variance"
                )
        else:
            # Fallback: generate findings from raw data columns
            import pandas as pd
            for fname, fdata in parsed_data.items():
                if fdata.get('type') != 'tabular':
                    continue
                df = fdata['data']
                if df is None or df.empty:
                    continue

                val_col = engine._find_revenue_col(df) if engine else None
                if val_col:
                    findings.append(f"Total {val_col}: \u20b9{df[val_col].sum():,.0f}")
                    findings.append(f"Average {val_col}: \u20b9{df[val_col].mean():,.0f}")

                for col in df.columns:
                    if 'gross_profit' in col.lower().replace(' ', '_') and pd.api.types.is_numeric_dtype(df[col]):
                        findings.append(f"Total {col}: \u20b9{df[col].sum():,.0f}")
                        break

                for col in df.columns:
                    if any(k in col.lower() for k in ['quantity', 'qty']) and pd.api.types.is_numeric_dtype(df[col]):
                        findings.append(f"Total {col}: {int(df[col].sum()):,} units")
                        break

                findings.append(f"Dataset contains {len(df):,} transactions across {len(df.columns)} fields")
                break

        dashboard_data["key_findings"] = findings
        print(f"  \u2705 STEP: Key Findings OK ({len(findings)} items)")
    except Exception as exc:
        print(f"  \u274c STEP: Key Findings FAILED \u2192 {exc}")

    # ── 5.  Risks & opportunities ──
    risks_raw = safe_call(engine.detect_risks, "Risk Detection", [])
    if isinstance(risks_raw, list):
        dashboard_data["risks_opportunities"] = [
            f"{r.get('message','')}: {r.get('detail','')}" for r in risks_raw
        ]
    print(f"  risks count: {len(dashboard_data['risks_opportunities'])}")

    # ── 6.  Recommendations ──
    try:
        recs = []
        if profit_data.get("status") == "LOSS_MAKING":
            recs.extend([
                "URGENT: Conduct immediate cost structure review",
                "Analyze revenue streams for underperformance",
                "Implement short-term cash preservation measures"
            ])
        else:
            if (margin_data.get("value") or 100) < 10:
                recs.append("Monitor cost trends closely to protect thin margins")
            recs.extend([
                "Identify opportunities to reinvest profits into growth",
                "Maintain current operational efficiency"
            ])
        
        # Add multi-sheet specific recommendations
        if engine and hasattr(engine, 'discrepancies') and engine.discrepancies:
            for disc in engine.discrepancies:
                if disc.get('type') == 'DEPARTMENT_REVENUE_MISMATCH':
                    recs.insert(0, "Investigate revenue discrepancy across departments and reconcile with consolidated P&L")
                    recs.append("Standardize financial reporting units across departments")
                    break
        
        if engine and hasattr(engine, 'supplementary') and engine.supplementary:
            if 'department_revenue' in engine.supplementary:
                recs.append("Monitor departmental revenue contributions for balanced growth")
        
        # Cost structure recommendations
        if cost_data and not cost_data.get('error'):
            cogs_breakdown = cost_data.get('breakdown', {}).get('cogs', {})
            if cogs_breakdown.get('percentage', 0) > 55:
                recs.append(f"Monitor COGS trend ({cogs_breakdown.get('percentage', 0):.0f}% of costs) to prevent margin compression")
        
        dashboard_data["recommendations"] = recs
        print(f"  ✅ STEP: Recommendations OK ({len(recs)} items)")
    except Exception as exc:
        print(f"  ❌ STEP: Recommendations FAILED → {exc}")

    # ── 7.  Observations ──
    try:
        obs = []
        if margin_data.get("health"):
            obs.append(f"Margin health: {margin_data['health']}")
        if margin_data.get("interpretation"):
            obs.append(margin_data["interpretation"])
        dashboard_data["observations"] = obs
    except Exception:
        pass

    # ── 7b. Period-over-Period Comparison (YoY / QoQ / MoM) ──
    try:
        period_comp = safe_call(engine.get_period_comparison, "Period Comparison", {})
        if period_comp and period_comp.get('available'):
            dashboard_data["period_comparison"] = period_comp
            comp_type = period_comp.get('comparison_type', 'Period')
            # Append period insights to key findings
            for insight in period_comp.get('insights', []):
                if insight not in dashboard_data.get("key_findings", []):
                    dashboard_data.setdefault("key_findings", []).append(insight)
            print(f"  ✅ STEP: Period Comparison OK ({comp_type}, {len(period_comp.get('metrics', {}))} metrics)")
        else:
            print("  ℹ️ Period Comparison: not enough time-series data")
    except Exception as exc:
        print(f"  ❌ STEP: Period Comparison FAILED → {exc}")

    # ── 8.  Auto-discovered breakdown charts (works with ANY tabular file) ──
    try:
        parsed_data = session_context.get("parsed_data", {})
        breakdown_charts = _generate_breakdown_charts(parsed_data)
        dashboard_data["chart_specs"].extend(breakdown_charts)
        print(f"  ✅ STEP: Auto Breakdowns OK ({len(breakdown_charts)} charts)")
    except Exception as exc:
        print(f"  ❌ STEP: Auto Breakdowns FAILED → {exc}")

    # ── 9.  Auto-derived KPI cards for non-financial data ──
    try:
        auto_kpis = _generate_auto_kpis(parsed_data)
        print(f"  DEBUG auto_kpis returned: {len(auto_kpis)} items")
        if auto_kpis:
            dashboard_data["auto_kpis"] = auto_kpis
            print(f"  ✅ STEP: Auto KPIs OK ({len(auto_kpis)} cards)")
        else:
            print(f"  ⚠️ Auto KPIs returned empty list")
    except Exception as exc:
        import traceback
        print(f"  ❌ STEP: Auto KPIs FAILED → {exc}")
        traceback.print_exc()
    # ── 9b.  Anomaly Detection & Smart Alerts ──
    try:
        from anomaly_detector import detect_anomalies
        smart_alerts = detect_anomalies(session_context.get("parsed_data", {}))
        dashboard_data["smart_alerts"] = smart_alerts
        # Surface CRITICAL alerts in key findings (if not already there)
        for alert in smart_alerts:
            if alert.get("severity") == "CRITICAL":
                finding = f"{alert.get('icon', '🚨')} {alert['message']}"
                if finding not in dashboard_data.get("key_findings", []):
                    dashboard_data.setdefault("key_findings", []).insert(0, finding)
        print(f"  ✅ STEP: Anomaly Detection OK ({len(smart_alerts)} alerts)")
    except Exception as exc:
        print(f"  ❌ STEP: Anomaly Detection FAILED → {exc}")
        dashboard_data["smart_alerts"] = []

    # ── 10.  Auto-discovered MONTHLY TREND charts (for any tabular file with dates) ──

    # Only generate if FinancialEngine didn't produce valid trends (≥2 data points)
    needs_auto_trends = False

    for chart_id in ('revenue_trend', 'profit_trend'):
        existing = next((c for c in dashboard_data['chart_specs'] if c.get('id') == chart_id), None)
        has_valid = existing and len((existing.get('data') or {}).get('periods', [])) >= 2
        if not has_valid:
            if existing:
                dashboard_data['chart_specs'].remove(existing)
            needs_auto_trends = True

    if needs_auto_trends:
        try:
            trend_charts = _generate_auto_trend_charts(parsed_data)
            dashboard_data["chart_specs"].extend(trend_charts)
            print(f"  ✅ STEP: Auto Trends OK ({len(trend_charts)} charts)")
        except Exception as exc:
            print(f"  ❌ STEP: Auto Trends FAILED → {exc}")

    print(f"  chart_specs final count: {len(dashboard_data['chart_specs'])}")

    # ── 11. Benchmark Comparison ──────────────────────────────────────────────
    try:
        from benchmarks import compare_benchmarks
        fm_for_bench = dashboard_data.get("financial_metrics", {})
        bm_result = compare_benchmarks(fm_for_bench, parsed_data)
        dashboard_data["benchmark_comparison"] = bm_result
        if bm_result.get("overall"):
            print(f"  ✅ Benchmark: {bm_result['overall']['rating']} vs {bm_result.get('sector_label','?')}")
    except Exception as exc:
        print(f"  ⚠️  Benchmark comparison skipped: {exc}")
        dashboard_data["benchmark_comparison"] = {"available": False, "reason": str(exc)}

    # ── 12. Multi-File Comparison (when 2+ files uploaded) ───────────────────
    try:
        from comparison_engine import multi_file_comparison_summary
        file_count = len(parsed_data)
        if file_count >= 2:
            mfc_result = multi_file_comparison_summary(session_context)
            dashboard_data["file_comparison"] = mfc_result
            print(f"  ✅ File comparison: {file_count} files compared")
        else:
            dashboard_data["file_comparison"] = {"available": False, "reason": "Single file — upload 2+ files to enable comparison"}
    except Exception as exc:
        print(f"  ⚠️  File comparison skipped: {exc}")
        dashboard_data["file_comparison"] = {"available": False, "reason": str(exc)}

    print("=" * 60)
    print("DASHBOARD GENERATION COMPLETE")
    print("=" * 60 + "\n")
    return dashboard_data


# ══════════════════════════════════════════════════════════════
#  AUTO-DISCOVERY HELPERS — generate charts from ANY tabular file
# ══════════════════════════════════════════════════════════════

def _generate_breakdown_charts(parsed_data: Dict[str, Any]) -> list:
    """
    Scan every tabular DataFrame for categorical columns and create
    breakdown bar / pie charts automatically.
    """
    import pandas as pd

    charts = []
    existing_ids = set()

    for filename, file_data in parsed_data.items():
        if file_data.get("type") != "tabular":
            continue

        df = file_data["data"]
        if df.empty:
            continue

        # Identify useful columns
        cat_cols = []
        for col in df.columns:
            if df[col].dtype == "object" and 2 <= df[col].nunique() <= 20:
                cat_cols.append(col)

        num_cols = []
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]) and df[col].nunique() > 1:
                # Skip ID-like columns
                if any(k in col.lower() for k in ["id", "index", "gst", "discount"]):
                    continue
                num_cols.append(col)

        # Pick the best "value" column (prefer revenue/sales/amount/total)
        value_col = None
        for pref in ["final_invoice", "final_invoice_amount", "invoice_amount",
                      "sales_amount", "total_sales", "revenue", "sales", "amount",
                      "subtotal", "sub_total", "amount_after",
                      "total", "turnover", "value", "income", "gross_profit",
                      "invoice", "final"]:
            for col in num_cols:
                if pref in col.lower().replace(" ", "_").replace("({get_currency_symbol()})", "").replace("(", "").replace(")", ""):
                    value_col = col
                    break
            if value_col:
                break
        if not value_col and num_cols:
            value_col = num_cols[0]

        if not value_col:
            continue

        # Also consider quantity column
        qty_col = None
        for col in num_cols:
            if any(k in col.lower() for k in ["quantity", "qty", "units", "count"]):
                qty_col = col
                break

        # Generate breakdown charts for each categorical column
        for cat_col in cat_cols[:5]:  # Limit to 5 most interesting
            chart_id = f"breakdown_{cat_col.lower().replace(' ', '_')}"
            if chart_id in existing_ids:
                continue
            existing_ids.add(chart_id)

            try:
                grouped = df.groupby(cat_col)[value_col].sum().sort_values(ascending=False)
                if len(grouped) < 2:
                    continue

                # Limit to top 5 categories
                if len(grouped) > 5:
                    top5 = grouped.head(5)
                    others_sum = grouped.iloc[5:].sum()
                    top5['Others'] = others_sum
                    grouped = top5

                total = grouped.sum()
                categories = grouped.index.tolist()
                values = [float(v) for v in grouped.values]
                
                # Format values
                def fmt(v):
                    abs_v = abs(v)
                    if abs_v >= 1_000_000:
                        return f"${abs_v/1e6:.1f}M" if v >= 0 else f"-${abs_v/1e6:.1f}M"
                    if abs_v >= 1_000:
                        return f"${abs_v/1e3:.0f}K" if v >= 0 else f"-${abs_v/1e3:.0f}K"
                    return f"${abs_v:,.0f}" if v >= 0 else f"-${abs_v:,.0f}"

                # Check if values look like currency (large numbers) or counts
                is_currency = total > 1000  
                
                breakdown_items = []
                for cat, val in zip(categories, values):
                    pct = (val / total * 100) if total > 0 else 0
                    breakdown_items.append({
                        "category": str(cat),
                        "value": val,
                        "formatted": fmt(val) if is_currency else f"{val:,.0f}",
                        "percentage": round(pct, 1)
                    })

                # Decide chart type: pie for ≤6 categories, bar for more
                chart_type = "pie" if len(categories) <= 6 else "bar"
                pretty_cat = cat_col.replace("_", " ").title()
                pretty_val = value_col.replace("_", " ").replace("({get_currency_symbol()})", f"{get_currency_symbol()}").title()

                charts.append({
                    "id": chart_id,
                    "title": f"{pretty_val} by {pretty_cat}",
                    "type": "breakdown",  # New chart type for the frontend
                    "data": {
                        "breakdown": breakdown_items,
                        "total": float(total),
                        "formatted_total": fmt(total) if is_currency else f"{total:,.0f}",
                        "value_column": value_col,
                        "category_column": cat_col,
                        "chart_hint": chart_type,
                    }
                })

                # If we have a quantity column too, create a separate quantity breakdown
                if qty_col and qty_col != value_col:
                    qty_id = f"qty_{cat_col.lower().replace(' ', '_')}"
                    if qty_id not in existing_ids:
                        existing_ids.add(qty_id)
                        q_grouped = df.groupby(cat_col)[qty_col].sum().sort_values(ascending=False)
                        # Limit to top 5
                        if len(q_grouped) > 5:
                            q_top5 = q_grouped.head(5)
                            q_top5['Others'] = q_grouped.iloc[5:].sum()
                            q_grouped = q_top5
                        q_total = q_grouped.sum()
                        q_items = []
                        for cat, val in zip(q_grouped.index.tolist(), q_grouped.values):
                            pct = (float(val) / float(q_total) * 100) if q_total > 0 else 0
                            q_items.append({
                                "category": str(cat),
                                "value": float(val),
                                "formatted": f"{int(val):,}",
                                "percentage": round(pct, 1)
                            })
                        pretty_qty = qty_col.replace("_", " ").title()
                        charts.append({
                            "id": qty_id,
                            "title": f"{pretty_qty} by {pretty_cat}",
                            "type": "breakdown",
                            "data": {
                                "breakdown": q_items,
                                "total": float(q_total),
                                "formatted_total": f"{int(q_total):,}",
                                "value_column": qty_col,
                                "category_column": cat_col,
                                "chart_hint": "bar",
                            }
                        })

            except Exception:
                continue

    return charts[:5]  # Limit to 5 breakdown charts


def _generate_auto_kpis(parsed_data: Dict[str, Any]) -> list:
    """
    Generate summary KPI cards from any tabular file by auto-detecting
    important numeric columns. Also includes data quality KPIs from
    cleaning metadata.
    """
    import pandas as pd

    kpis = []

    for filename, file_data in parsed_data.items():
        if file_data.get("type") != "tabular":
            continue

        df = file_data["data"]
        if df.empty:
            continue

        cleaning_meta = file_data.get('cleaning_metadata', {})

        # Detect key numeric columns and create KPIs
        for col in df.columns:
            if not pd.api.types.is_numeric_dtype(df[col]):
                continue
            if any(k in col.lower() for k in ["id", "index"]):
                continue

            col_lower = col.lower().replace(" ", "_").replace("({get_currency_symbol()})", "")
            total = float(df[col].sum())
            mean = float(df[col].mean())
            
            # Skip columns with zero total — no point displaying {get_currency_symbol()}0 KPIs
            if total == 0.0:
                continue
            
            # Categorize the metric
            if any(k in col_lower for k in ["sales", "revenue", "total_sales", "turnover", "income"]):
                icon = "💰"
                label = col.replace("_", " ").replace("({get_currency_symbol()})", " {get_currency_symbol()}").title()
                abs_v = abs(total)
                if abs_v >= 1_000_000:
                    formatted = f"{get_currency_symbol()}{abs_v/1e6:.2f}M"
                elif abs_v >= 1_000:
                    formatted = f"{get_currency_symbol()}{abs_v:,.0f}"
                else:
                    formatted = f"{get_currency_symbol()}{abs_v:,.2f}"
                kpis.append({
                    "label": f"Total {label}",
                    "value": formatted,
                    "icon": icon,
                    "source": filename,
                    "sublabel": f"Avg per transaction: {get_currency_symbol()}{mean:,.0f}"
                })
            elif any(k in col_lower for k in ["gst", "tax", "vat"]):
                icon = "🧾"
                abs_v = abs(total)
                if abs_v >= 1_000_000:
                    formatted = f"{get_currency_symbol()}{abs_v/1e6:.2f}M"
                elif abs_v >= 1_000:
                    formatted = f"{get_currency_symbol()}{abs_v:,.0f}"
                else:
                    formatted = f"{get_currency_symbol()}{abs_v:,.2f}"
                kpis.append({
                    "label": "Total GST Collected",
                    "value": formatted,
                    "icon": icon,
                    "source": filename,
                    "sublabel": "Missing GST treated as 0"
                })
            elif any(k in col_lower for k in ["quantity", "qty", "units", "units_sold"]):
                icon = "📦"
                label = col.replace("_", " ").title()
                kpis.append({
                    "label": f"Total {label}",
                    "value": f"{int(total):,}",
                    "icon": icon,
                    "source": filename,
                    "sublabel": f"Avg per order: {mean:.1f}"
                })
            elif any(k in col_lower for k in ["cost", "price", "unit_cost", "unit_price"]):
                icon = "🏷️"
                label = col.replace("_", " ").replace("({get_currency_symbol()})", " {get_currency_symbol()}").title()
                kpis.append({
                    "label": f"Avg {label}",
                    "value": f"{get_currency_symbol()}{mean:,.0f}",
                    "icon": icon,
                    "source": filename,
                    "sublabel": f"Range: {get_currency_symbol()}{df[col].min():,.0f} – {get_currency_symbol()}{df[col].max():,.0f}"
                })
            elif any(k in col_lower for k in ["discount"]):
                continue  # skip discount in auto KPIs

        # Add record count KPI
        kpis.append({
            "label": "Total Records",
            "value": f"{len(df):,}",
            "icon": "📊",
            "source": filename,
            "sublabel": f"{len(df.columns)} columns analyzed"
        })

        # Add data quality KPIs from cleaning metadata
        if cleaning_meta:
            dups = cleaning_meta.get('duplicates_removed', 0)
            null_cats = cleaning_meta.get('null_categories', 0)
            if dups > 0:
                kpis.append({
                    "label": "Duplicate Rows Detected",
                    "value": str(dups),
                    "icon": "⚠️",
                    "source": filename,
                    "sublabel": "Exact duplicate rows removed during cleaning",
                    "highlight": "warning"
                })
            if null_cats > 0:
                kpis.append({
                    "label": "Null Categories",
                    "value": str(null_cats),
                    "icon": "🔍",
                    "source": filename,
                    "sublabel": "Missing category values filled with 'Unknown'",
                    "highlight": "warning"
                })

        break  # Only process the first/primary file

    return kpis


def _generate_auto_trend_charts(parsed_data: Dict[str, Any]) -> list:
    """
    Auto-generate monthly trend line charts from any tabular file that has
    a date column + numeric value columns. Produces up to 2 chart specs:
      • id='revenue_trend'  →  Monthly Sales Amount / Revenue
      • id='profit_trend'   →  Monthly Quantity Sold  (or Transaction Count)
    Both use the format TrendLineChart expects: {periods, values, formatted_values}.
    
    Also handles:
      - Ledger format (Date | Type | Value) — filters Sales only
      - Daily fallback when monthly has < 2 data points
      - P&L/budget data with no time series — Revenue vs Expense bar chart
    """
    import pandas as pd
    import calendar

    DATE_KEYWORDS = ['date', 'sale_date', 'order_date', 'transaction_date', 'invoice_date']
    VALUE_KEYWORDS = ['final_invoice_amount', 'final invoice amount', 'invoice_amount',
                       'sales_amount', 'revenue', 'total_sales', 'amount', 'sales',
                       'subtotal', 'sub_total', 'amount_after',
                       'total_sales_({get_currency_symbol()})', 'turnover', 'income',
                       'gross_profit', 'invoice', 'final']
    QTY_KEYWORDS = ['quantity_sold', 'quantity', 'qty', 'units', 'units_sold', 'qty_sold']

    charts = []

    for fname, fdata in parsed_data.items():
        if fdata.get('type') != 'tabular':
            continue
        df = fdata['data']
        if df is None or df.empty:
            continue

        cols_lower = {c.lower().strip(): c for c in df.columns}

        # ── Special: Ledger format (Date | Type | Value) ──
        type_col = cols_lower.get('type') or cols_lower.get('category')
        if type_col and 'date' in cols_lower and ('value' in cols_lower or 'amount' in cols_lower):
            date_col = cols_lower['date']
            val_col = cols_lower.get('value') or cols_lower.get('amount')
            
            if pd.api.types.is_numeric_dtype(df[val_col]):
                types = set(df[type_col].str.strip().str.lower().unique())
                SALES_TYPES = {'sales', 'revenue', 'income'}
                
                if types & SALES_TYPES:
                    # Filter to sales-only for revenue trend
                    sales_df = df[df[type_col].str.strip().str.lower().isin(SALES_TYPES | {'refund', 'return', 'credit note'})].copy()
                    sales_df['_dt'] = pd.to_datetime(sales_df[date_col], errors='coerce')
                    sales_df = sales_df.dropna(subset=['_dt'])
                    
                    if not sales_df.empty:
                        # Try daily trend (ledger data is often daily)
                        daily = sales_df.groupby(sales_df['_dt'].dt.date)[val_col].sum().sort_index()
                        
                        if len(daily) >= 2:
                            periods = [str(d) for d in daily.index]
                            values = [float(v) for v in daily.values]
                            
                            def _fmt_currency(v):
                                sign = '-' if v < 0 else ''
                                av = abs(v)
                                if av >= 1_00_00_000: return f"{sign}{get_currency_symbol()}{av/1_00_00_000:,.2f}Cr"
                                if av >= 1_00_000: return f"{sign}{get_currency_symbol()}{av/1_00_000:,.2f}L"
                                if av >= 1_000: return f"{sign}{get_currency_symbol()}{av:,.0f}"
                                return f"{sign}{get_currency_symbol()}{av:,.2f}"
                            
                            first_v, last_v = values[0], values[-1]
                            pct = ((last_v - first_v) / first_v * 100) if first_v != 0 else 0
                            trend = 'INCREASING' if pct > 10 else 'DECREASING' if pct < -10 else 'STABLE'
                            
                            charts.append({
                                "id": "revenue_trend",
                                "title": "Daily Revenue Trend",
                                "type": "line",
                                "data": {
                                    "metric": "Net Revenue",
                                    "periods": periods,
                                    "values": values,
                                    "formatted_values": [_fmt_currency(v) for v in values],
                                    "trend": trend,
                                    "change_pct": float(pct),
                                    "source": fname,
                                    "note": "Auto-generated from ledger (Sales + Refunds)"
                                }
                            })
                            print(f"  Auto-trend (ledger daily): {len(periods)} days from '{fname}'")
                        
                        # Also generate COGS vs Revenue bar chart
                        COST_TYPES = {'cogs', 'cost', 'cost of goods sold'}
                        all_df = df.copy()
                        total_sales = float(all_df[all_df[type_col].str.strip().str.lower().isin(SALES_TYPES)][val_col].sum())
                        total_cogs = float(all_df[all_df[type_col].str.strip().str.lower().isin(COST_TYPES)][val_col].sum())
                        total_refunds = float(abs(all_df[all_df[type_col].str.strip().str.lower().isin({'refund', 'return', 'credit note'})][val_col].sum()))
                        net_rev = total_sales - total_refunds
                        gross_profit = net_rev - total_cogs
                        
                        if net_rev > 0:
                            charts.append({
                                "id": "profit_trend",
                                "title": "Revenue vs Costs Breakdown",
                                "type": "line",
                                "data": {
                                    "metric": "Financial Breakdown",
                                    "periods": ["Revenue", "COGS", "Refunds", "Gross Profit"],
                                    "values": [net_rev, total_cogs, total_refunds, gross_profit],
                                    "formatted_values": [_fmt_currency(v) for v in [net_rev, total_cogs, total_refunds, gross_profit]],
                                    "trend": "STABLE",
                                    "change_pct": 0.0,
                                    "source": fname,
                                    "note": "Revenue vs Cost structure"
                                }
                            })
                    
                    if charts:
                        break  # Don't process other files
                    continue  # Skip standard processing for ledger files

        # Find date column
        date_col = None
        for kw in DATE_KEYWORDS:
            if kw in cols_lower:
                date_col = cols_lower[kw]
                break
        if not date_col:
            # ── No date column: generate Revenue vs Expense chart from P&L/budget data ──
            # Check if this is a 2-col P&L-like data (Metric | Value)
            if len(df.columns) == 2:
                c0, c1 = df.columns
                if df[c0].dtype == 'object' and pd.api.types.is_numeric_dtype(df[c1]):
                    label_col, val_col = c0, c1
                elif df[c1].dtype == 'object' and pd.api.types.is_numeric_dtype(df[c0]):
                    label_col, val_col = c1, c0
                else:
                    continue
                
                labels = [str(r[label_col]).strip() for _, r in df.iterrows()]
                values = [float(r[val_col]) for _, r in df.iterrows()]
                
                if len(labels) >= 2:
                    def _fmt(v):
                        sign = '-' if v < 0 else ''
                        av = abs(v)
                        if av >= 1_00_00_000: return f"{sign}{get_currency_symbol()}{av/1_00_00_000:,.2f}Cr"
                        if av >= 1_00_000: return f"{sign}{get_currency_symbol()}{av/1_00_000:,.2f}L"
                        if av >= 1_000: return f"{sign}{get_currency_symbol()}{av:,.0f}"
                        return f"{sign}{get_currency_symbol()}{av:,.2f}"
                    
                    charts.append({
                        "id": "revenue_trend",
                        "title": "Financial Overview",
                        "type": "line",
                        "data": {
                            "metric": "Financial Items",
                            "periods": labels,
                            "values": values,
                            "formatted_values": [_fmt(v) for v in values],
                            "trend": "STABLE",
                            "change_pct": 0.0,
                            "source": fname,
                            "note": "Financial summary from document"
                        }
                    })
                    print(f"  Auto-trend (P&L overview): {len(labels)} items from '{fname}'")
            continue

        # Find primary value column (revenue / sales amount) — substring match
        value_col = None
        for kw in VALUE_KEYWORDS:
            for col_lower, col_original in cols_lower.items():
                if kw in col_lower and pd.api.types.is_numeric_dtype(df[col_original]):
                    value_col = col_original
                    break
            if value_col:
                break
        if not value_col:
            for c in df.columns:
                if pd.api.types.is_numeric_dtype(df[c]):
                    value_col = c
                    break
        if not value_col:
            continue

        # Find secondary column (quantity sold)
        qty_col = None
        for kw in QTY_KEYWORDS:
            if kw in cols_lower:
                qty_col = cols_lower[kw]
                break

        # Parse dates into a shared temp df
        all_cols = [date_col, value_col]
        if qty_col and qty_col != value_col:
            all_cols.append(qty_col)
        temp = df[all_cols].copy()
        temp['_dt'] = pd.to_datetime(temp[date_col], errors='coerce', dayfirst=True)
        temp = temp.dropna(subset=['_dt'])
        if temp.empty:
            continue

        temp['_month_num'] = temp['_dt'].dt.month

        def _fmt_currency(v):
            sign = '-' if v < 0 else ''
            av = abs(v)
            if av >= 1_000_000:
                return f"{sign}{get_currency_symbol()}{av/1e6:,.2f}M"
            if av >= 1_000:
                return f"{sign}{get_currency_symbol()}{av:,.0f}"
            return f"{sign}{get_currency_symbol()}{av:,.2f}"

        def _calc_trend(vals):
            if len(vals) < 2:
                return 'INSUFFICIENT_DATA', 0
            first_val, last_val = vals[0], vals[-1]
            pct = ((last_val - first_val) / first_val * 100) if first_val != 0 else 0
            if pct > 10:
                return 'INCREASING', pct
            elif pct < -10:
                return 'DECREASING', pct
            return 'STABLE', pct

        # ── Chart 1: Monthly Sales Amount (id = 'revenue_trend') ──
        monthly_rev = temp.groupby('_month_num')[value_col].sum().sort_index()
        if len(monthly_rev) >= 2:
            periods = [calendar.month_abbr[int(m)] for m in monthly_rev.index]
            values = [float(v) for v in monthly_rev.values]
            trend, change_pct = _calc_trend(values)
            col_display = value_col.replace('_', ' ').title()

            charts.append({
                "id": "revenue_trend",
                "title": f"Monthly {col_display} Trend",
                "type": "line",
                "data": {
                    "metric": col_display,
                    "periods": periods,
                    "values": values,
                    "formatted_values": [_fmt_currency(v) for v in values],
                    "trend": trend,
                    "change_pct": float(change_pct),
                    "source": fname,
                    "note": "Auto-generated from date + sales data"
                }
            })
            print(f"  Auto-trend (revenue): {len(periods)} months from '{date_col}' + '{value_col}'")
        else:
            # Fallback: daily trend if monthly doesn't work
            daily_rev = temp.groupby(temp['_dt'].dt.date)[value_col].sum().sort_index()
            if len(daily_rev) >= 2:
                periods = [str(d) for d in daily_rev.index]
                values = [float(v) for v in daily_rev.values]
                trend, change_pct = _calc_trend(values)
                col_display = value_col.replace('_', ' ').title()

                charts.append({
                    "id": "revenue_trend",
                    "title": f"Daily {col_display} Trend",
                    "type": "line",
                    "data": {
                        "metric": col_display,
                        "periods": periods,
                        "values": values,
                        "formatted_values": [_fmt_currency(v) for v in values],
                        "trend": trend,
                        "change_pct": float(change_pct),
                        "source": fname,
                        "note": "Auto-generated daily trend (monthly had < 2 months)"
                    }
                })
                print(f"  Auto-trend (daily fallback): {len(periods)} days from '{date_col}' + '{value_col}'")

        # ── Chart 2: Monthly Quantity Sold / Transaction Count (id = 'profit_trend') ──
        if qty_col and pd.api.types.is_numeric_dtype(temp[qty_col]):
            monthly_qty = temp.groupby('_month_num')[qty_col].sum().sort_index()
            if len(monthly_qty) >= 2:
                periods2 = [calendar.month_abbr[int(m)] for m in monthly_qty.index]
                values2 = [float(v) for v in monthly_qty.values]
                trend2, change_pct2 = _calc_trend(values2)
                qty_display = qty_col.replace('_', ' ').title()

                charts.append({
                    "id": "profit_trend",
                    "title": f"Monthly {qty_display} Trend",
                    "type": "line",
                    "data": {
                        "metric": qty_display,
                        "periods": periods2,
                        "values": values2,
                        "formatted_values": [f"{int(v):,}" for v in values2],
                        "trend": trend2,
                        "change_pct": float(change_pct2),
                        "source": fname,
                        "note": "Auto-generated from date + quantity data"
                    }
                })
                print(f"  Auto-trend (quantity): {len(periods2)} months from '{date_col}' + '{qty_col}'")
        else:
            # Fallback: Monthly Transaction Count
            monthly_count = temp.groupby('_month_num')[value_col].count().sort_index()
            if len(monthly_count) >= 2:
                periods2 = [calendar.month_abbr[int(m)] for m in monthly_count.index]
                values2 = [float(v) for v in monthly_count.values]
                trend2, change_pct2 = _calc_trend(values2)

                charts.append({
                    "id": "profit_trend",
                    "title": "Monthly Transaction Count",
                    "type": "line",
                    "data": {
                        "metric": "Transaction Count",
                        "periods": periods2,
                        "values": values2,
                        "formatted_values": [f"{int(v):,}" for v in values2],
                        "trend": trend2,
                        "change_pct": float(change_pct2),
                        "source": fname,
                        "note": "Auto-generated from date column"
                    }
                })
                print(f"  Auto-trend (count): {len(periods2)} months from '{date_col}'")

        break  # Only process first file

    return charts



# ====================================================
# CHAT CHART GENERATION
# ====================================================

def _generate_chat_chart(parsed_data: Dict[str, Any], user_message: str) -> Optional[Dict[str, Any]]:
    """Generate chart data for chatbot responses when user asks for visualizations."""
    import pandas as pd
    
    msg_lower = user_message.lower()
    
    for fname, fdata in parsed_data.items():
        if fdata.get('type') != 'tabular':
            continue
        df = fdata['data']
        if df is None or df.empty:
            continue
        
        # Detect which category column to use
        cat_col = None
        cat_keywords = {
            'category': ['category', 'type', 'group'],
            'city': ['city', 'location', 'region', 'area'],
            'product': ['product', 'item', 'product_name'],
            'customer': ['customer', 'client', 'customer_name'],
            'staff': ['staff', 'employee', 'salesperson', 'staff_member'],
            'payment': ['payment', 'payment_method', 'pay'],
            'status': ['status', 'sale_status', 'order_status'],
        }
        
        for group_name, keywords in cat_keywords.items():
            if any(kw in msg_lower for kw in keywords):
                for col in df.columns:
                    if any(kw in col.lower().replace(' ', '_') for kw in keywords):
                        if df[col].dtype == 'object' and 2 <= df[col].nunique() <= 20:
                            cat_col = col
                            break
                if cat_col:
                    break
        
        if not cat_col:
            for col in df.columns:
                if df[col].dtype == 'object' and 2 <= df[col].nunique() <= 15:
                    if not any(k in col.lower() for k in ['id', 'name', 'date', 'day', 'reason']):
                        cat_col = col
                        break
        
        if not cat_col:
            continue
        
        # Detect which value column to use
        val_col = None
        val_keywords = {
            'revenue': ['revenue', 'sales', 'invoice', 'amount', 'final'],
            'quantity': ['quantity', 'qty', 'units'],
            'profit': ['profit', 'gross_profit'],
            'cost': ['cost', 'cost_price'],
        }
        
        for group_name, keywords in val_keywords.items():
            if any(kw in msg_lower for kw in keywords):
                for col in df.columns:
                    if any(kw in col.lower().replace(' ', '_') for kw in keywords):
                        if pd.api.types.is_numeric_dtype(df[col]):
                            val_col = col
                            break
                if val_col:
                    break
        
        if not val_col:
            for col in df.columns:
                if pd.api.types.is_numeric_dtype(df[col]) and not any(k in col.lower() for k in ['id', 'index', 'gst', 'discount']):
                    val_col = col
                    break
        
        if not val_col:
            continue
        
        # Generate breakdown
        grouped = df.groupby(cat_col)[val_col].sum().sort_values(ascending=False)
        if len(grouped) < 2:
            continue
        
        # Limit to top 5
        if len(grouped) > 5:
            top5 = grouped.head(5)
            top5['Others'] = grouped.iloc[5:].sum()
            grouped = top5
        
        total = grouped.sum()
        
        items = []
        for cat, val in zip(grouped.index, grouped.values):
            pct = (float(val) / float(total) * 100) if total > 0 else 0
            items.append({
                "label": str(cat),
                "value": float(val),
                "percentage": round(pct, 1)
            })
        
        pretty_cat = cat_col.replace('_', ' ').title()
        pretty_val = val_col.replace('_', ' ').title()
        
        chart_type = "pie" if len(items) <= 6 else "bar"
        
        return {
            "type": chart_type,
            "title": f"{pretty_val} by {pretty_cat}",
            "items": items,
            "total": float(total)
        }
    
    return None


# ====================================================
# CHATBOT PIPELINE (INDEPENDENT)
# ====================================================

def chat_with_assistant(
    user_message: str,
    session_context: Dict[str, Any],
    chatbot_history: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Production-Ready Financial Analyst
    Two-tier approach:
      1. DataQueryEngine  — handles generic sales/tabular questions via pandas
      2. FinancialEngine + QueryRouter — handles PnL-specific financial queries
    """
    # Check for greetings first
    greetings = ['hi', 'hello', 'hey', 'hii', 'hiii', 'helo', 'hola', 'greetings', 
                 'good morning', 'good afternoon', 'good evening', 'howdy', 'sup', 'yo']
    
    msg_lower = user_message.lower().strip()
    
    # If message is just a greeting
    if any(msg_lower == greeting or msg_lower.startswith(greeting + ' ') or msg_lower.startswith(greeting + '!') for greeting in greetings):
        return {
            "response": "Hello! 👋 I'm your Financial Analyst AI. I can help you analyze revenue, profit, costs, and other financial metrics. What would you like to know?",
            "query_result": {
                "success": True,
                "query_type": "greeting",
                "data": {"message": "Greeting acknowledged"}
            },
            "success": True
        }

    # ── FOLLOW-UP CONTEXT RESOLVER ──────────────────────────────────────────
    # Detect conversational references and rewrite the query before routing.
    # Patterns: "what about X?", "compare it", "and profit?", pronouns, etc.
    last_topic   = session_context.get("last_topic")
    last_metric  = session_context.get("last_metric")
    last_value   = session_context.get("last_value")
    turn_count   = session_context.get("turn_count", 0)

    if turn_count > 0:
        # Pronouns that refer back to the last result
        BACK_REFS = ["it", "that", "this", "the same", "previous", "those", "the result"]
        has_back_ref = any(tok in msg_lower.split() for tok in ["it", "that", "this", "those"]) or \
                       any(phrase in msg_lower for phrase in ["the same", "previous", "the result"])

        # % / growth comparison against last value
        PERCENT_PATTERNS = ["percent", "percentage", "%", "growth", "change", "increase", "decrease"]
        is_pct_follow_up = any(p in msg_lower for p in PERCENT_PATTERNS) and has_back_ref

        if is_pct_follow_up and last_value is not None and last_metric:
            metric_nice = str(last_metric).replace("_", " ").title()
            return {
                "response": (
                    f"The last {metric_nice} result was **{last_value:,.2f}**. "
                    "To get a meaningful percentage, please specify: percentage of what? "
                    f"For example: *What is the profit margin?* or *What % of revenue is {metric_nice}?*"
                ),
                "query_result": {"success": True, "query_type": "follow_up_clarification"},
                "success": True,
                "follow_up": True,
            }

        # "What about [metric]?" — pull a different metric in context
        WHAT_ABOUT = ["what about", "how about", "and ", "also ", "what's the"]
        is_brief_follow_up = (
            len(user_message.split()) <= 5 and
            any(msg_lower.startswith(p) for p in WHAT_ABOUT)
        )

        # "Compare X to Y" or "compare with" follow-up
        is_compare = "compare" in msg_lower or "versus" in msg_lower or " vs " in msg_lower

        if is_compare and last_metric and last_value is not None:
            # Inject last context into message so the query engine can resolve
            metric_nice = str(last_metric).replace("_", " ").title()
            user_message = f"{user_message} (context: last result was {metric_nice} = {last_value:,.2f})"
            msg_lower = user_message.lower()

        # "Show me more" / "tell me more" follow-up
        MORE_REFS = ["tell me more", "explain more", "more details", "show more", "elaborate", "what else"]
        is_more = any(phrase in msg_lower for phrase in MORE_REFS)
        if is_more and last_topic:
            friendly_topic = {
                "total_metric":    "revenue and total metrics",
                "profit_margin":   "profit margin analysis",
                "top_by_group":    "top group breakdown",
                "group_breakdown": "category breakdown",
                "avg_by_group":    "average analysis",
                "forecast":        "revenue forecast",
            }.get(last_topic, last_topic.replace("_", " "))
            return {
                "response": (
                    f"You were asking about **{friendly_topic}**. "
                    "Here are some questions you can ask to go deeper:\n"
                    "• *What is the profit margin?*\n"
                    "• *Which category has the highest revenue?*\n"
                    "• *Show the monthly trend*\n"
                    "• *What are the top 5 products by revenue?*"
                ),
                "query_result": {"success": True, "query_type": "follow_up_more"},
                "success": True,
                "follow_up": True,
            }
    # ── END FOLLOW-UP RESOLVER ───────────────────────────────────────────────

    # Get parsed data from session
    parsed_data = session_context.get("parsed_data", {})
    
    if not parsed_data:
        print("WARNING: No parsed financial data found in session context.")
        return {
            "response": "I don't see any financial data uploaded yet. Please upload your data files (CSV/Excel) so I can analyze them.",
            "query_result": {"success": False, "error": "No data found"},
            "success": False
        }
    
    # DEBUG LOGGING
    print("=" * 60)
    print("FINANCIAL ANALYST - QUERY DEBUG")
    print("=" * 60)
    print(f"User Message: {user_message}")
    print(f"Parsed data keys: {list(parsed_data.keys())}")
    
    # ── TIER 0: Executive Summary Handler (text-based KPI documents) ──
    exec_kpis = {}
    has_tabular = any(fd.get('type') == 'tabular' for fd in parsed_data.values())
    for fname, fdata in parsed_data.items():
        if fdata.get('is_executive_summary') and fdata.get('extracted_kpis'):
            exec_kpis = fdata['extracted_kpis']
            break
    
    if exec_kpis and not has_tabular:
        print("  📋 Executive Summary mode — answering from extracted KPIs")
        
        # Check for unavailable data queries
        unavailable_keywords = [
            'monthly', 'trend', 'month by month', 'monthly trend', 'quarterly',
            'category', 'top category', 'categories', 'product', 'region',
            'department', 'breakdown', 'top selling', 'best selling',
            'customer', 'segment', 'channel',
        ]
        if any(kw in msg_lower for kw in unavailable_keywords):
            return {
                "response": "This data is not available. The uploaded document contains only summary-level KPIs (Revenue, Profit, Margins, Growth). For detailed breakdowns, trends, or category analysis, please upload transactional data.",
                "query_result": {"success": True, "query_type": "executive_summary_unavailable"},
                "success": True
            }
        
        # Match question against extracted KPIs using aliases
        # Use longest-match to prefer "net profit margin" over "net profit"
        all_matches = []
        for label, kpi_data in exec_kpis.items():
            aliases = kpi_data.get('aliases', [label.lower()])
            for alias in aliases:
                if alias in msg_lower:
                    all_matches.append((len(alias), label, kpi_data))
        
        # Sort by alias length descending — longest match wins
        all_matches.sort(key=lambda x: -x[0])
        matched_kpi = (all_matches[0][1], all_matches[0][2]) if all_matches else None
        
        if matched_kpi:
            label, kpi_data = matched_kpi
            val = kpi_data['formatted']
            derived_note = " (derived from available data)" if kpi_data.get('derived') else ""
            return {
                "response": f"**{label}:** {val}{derived_note}",
                "query_result": {
                    "success": True,
                    "query_type": "executive_summary_kpi",
                    "data": {label: kpi_data}
                },
                "success": True
            }
        
        # General summary question
        summary_keywords = ['summary', 'overview', 'tell me', 'what do you know', 'all kpis', 'all metrics']
        if any(kw in msg_lower for kw in summary_keywords):
            lines = ["Here are the key metrics from the executive summary:\n"]
            for label, kpi_data in exec_kpis.items():
                derived = " *(derived)*" if kpi_data.get('derived') else ""
                lines.append(f"• **{label}:** {kpi_data['formatted']}{derived}")
            return {
                "response": "\n".join(lines),
                "query_result": {"success": True, "query_type": "executive_summary_all"},
                "success": True
            }
        
        # If no specific match, try DataQueryEngine/FinancialEngine as fallback
        # but they won't have tabular data, so just respond with available info
        lines = ["Based on the executive summary document, here are the available metrics:\n"]
        for label, kpi_data in exec_kpis.items():
            derived = " *(derived)*" if kpi_data.get('derived') else ""
            lines.append(f"• **{label}:** {kpi_data['formatted']}{derived}")
        lines.append("\nFor questions about specific trends, categories, or breakdowns — that data is not available in this document.")
        return {
            "response": "\n".join(lines),
            "query_result": {"success": True, "query_type": "executive_summary_fallback"},
            "success": True
        }
    
    # ── TIER 1: DataQueryEngine (generic tabular/sales data) ──
    try:
        from data_query_engine import DataQueryEngine
        
        dqe = DataQueryEngine(parsed_data)
        if dqe.df is not None:
            result = dqe.answer_question(user_message)
            if result and result.get('success'):
                print(f"  ✅ DataQueryEngine handled: {result.get('query_type')}")
                
                # Check if user wants a chart/graph
                chart_keywords = ['chart', 'graph', 'plot', 'draw', 'visualize', 'visual', 'bar chart',
                                  'pie chart', 'show me a chart', 'show chart', 'diagram', 'show graph']
                wants_chart = any(kw in msg_lower for kw in chart_keywords)
                
                if wants_chart:
                    chart_data = _generate_chat_chart(parsed_data, user_message)
                    if chart_data:
                        result['chart_data'] = chart_data
                        print(f"  📊 Chart data generated: {chart_data.get('title', 'unknown')}")
                
                print("=" * 60)
                return result
            else:
                print(f"  ℹ️ DataQueryEngine returned None — falling through to Tier 2")
    except Exception as e:
        print(f"  ⚠️ DataQueryEngine error: {e}")
        import traceback
        traceback.print_exc()
    
    # ── TIER 2: FinancialEngine + QueryRouter (PnL-based) ──
    try:
        from financial_engine import FinancialEngine
        from query_router import QueryRouter
        from response_formatter import ResponseFormatter
        
        engine = FinancialEngine(parsed_data)
        router = QueryRouter(engine)
        query_result = router.route_query(user_message)
        
        print(f"  ✅ QueryRouter handled: {query_result.get('type')}")
        print("=" * 60)
        
        formatted_response = ResponseFormatter.format_response(query_result)
        
        result = {
            "response": formatted_response,
            "query_result": query_result,
            "success": True
        }
        
        # Chart data for Tier 2 as well
        chart_keywords = ['chart', 'graph', 'plot', 'draw', 'visualize', 'visual', 'bar chart',
                          'pie chart', 'show me a chart', 'show chart', 'diagram', 'show graph']
        if any(kw in msg_lower for kw in chart_keywords):
            chart_data = _generate_chat_chart(parsed_data, user_message)
            if chart_data:
                result['chart_data'] = chart_data
        
        return result
    
    except Exception as e:
        print(f"ERROR in chat_with_assistant: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return {
            "response": "I'm currently unable to process that request. Please try asking about revenue, profit, or costs.",
            "query_result": None,
            "success": False,
            "error": str(e)
        }





"""
UPGRADED Unified Query Engine with Advanced Capabilities
- Expression Engine (revenue minus cost, etc.)
- Conditional Queries (highest, lowest, max, min)
- Time Segmentation (yearly, YoY, compare years)
- Growth Engine (MoM, YoY, pct_change)
- Ratio Engine (margins, percentages)
- Clean Data Source Logic
"""
import pandas as pd
import numpy as np
import re
from typing import Dict, Any, List, Optional, Tuple
from unified_data_layer import FinancialDataUnifier


class UnifiedQueryEngine:
    """
    Advanced query engine with 6 core capabilities
    """
    
    # Expression operators
    EXPRESSION_OPS = {
        'minus': '-',
        'plus': '+',
        'divided by': '/',
        'times': '*',
        'per': '/',
        'as percentage of': '/',
        'as percent of': '/'
    }
    
    # Conditional keywords
    CONDITIONAL_KEYWORDS = ['highest', 'lowest', 'max', 'min', 'loss making', 'negative', 'best', 'worst', 'loss']
    
    # Growth keywords
    GROWTH_KEYWORDS = ['growth', 'mom', 'month over month', 'yoy', 'year over year', 'change']
    
    # Ratio keywords
    RATIO_KEYWORDS = ['margin', 'percentage', 'percent', 'ratio', 'as % of']
    
    # Boolean keywords
    BOOLEAN_KEYWORDS = ['equal to', 'does profit equal', 'is profit equal', 'equals']

    def __init__(self, parsed_data: Dict[str, Any], financial_metrics: Dict[str, Any]):
        """Initialize with parsed data and build master dataframe"""
        # Build unified master dataframe
        unifier = FinancialDataUnifier(parsed_data)
        self.master_df = unifier.build_master_dataframe()
        self.date_column = unifier.date_column
        self.available_metrics = unifier.get_available_metrics()
        
        # Add year column for time segmentation
        if self.date_column in self.master_df.columns:
            self.master_df['year'] = self.master_df[self.date_column].dt.year
        
        print(f"📊 Available Metrics: {self.available_metrics}\n")
    
    def execute_query(self, user_message: str) -> Dict[str, Any]:
        """
        Main query execution with advanced routing (Financial vs Sales Only)
        """
    def execute_query(self, user_message: str) -> Dict[str, Any]:
        """
        Main query execution with advanced routing (Financial vs Sales Only)
        """
        # 1️⃣ Add Dataset Mode Detection (Before Any Financial Logic)
        has_revenue = "revenue" in self.master_df.columns
        has_cost = "cost" in self.master_df.columns
        has_profit = "profit" in self.master_df.columns
        has_quantity = "quantity" in self.master_df.columns
        
        # Check for meaningful data (sums) to distinguish Sales vs Financial
        # UnifiedDataLayer adds missing columns as 0.0, so existence check is insufficient.
        rev_sum = self.master_df["revenue"].sum() if has_revenue else 0
        cost_sum = self.master_df["cost"].sum() if has_cost else 0
        prof_sum = self.master_df["profit"].sum() if has_profit else 0
        qty_sum = self.master_df["quantity"].sum() if has_quantity else 0
        
        print(f"Revenue Sum: {rev_sum:,.2f}")
        print(f"Cost Sum: {cost_sum:,.2f}")
        print(f"Profit Sum: {prof_sum:,.2f}")
        print(f"Quantity Sum: {qty_sum:,.2f}")

        if has_revenue and has_cost and has_profit and cost_sum > 0:
            dataset_mode = "financial"
        elif has_revenue and has_quantity and cost_sum == 0:
            dataset_mode = "sales_only"
        else:
            dataset_mode = "unknown"
            # Fallback to financial if unknown but has minimal data
            if has_revenue and cost_sum > 0: 
                 dataset_mode = "financial" # Treat as financial if cost exists
            elif has_revenue:
                 dataset_mode = "unknown" # Likely sales without qty? Or just partial.

        print(f"Dataset Mode: {dataset_mode}")
        
        result = None

        # 3️⃣ Routing Logic
        if dataset_mode == "financial":
            print("ROUTING → FINANCIAL")
            # DO NOT MODIFY financial_engine.
            result = self._execute_financial_query(user_message)
        
        elif dataset_mode == "sales_only":
            print("ROUTING → SALES_ONLY")
            result = self._handle_sales_only_query(user_message)
            
        else:
            print("ROUTING → UNKNOWN/ERROR")
            # If unknown, try financial if it looks remotely compatible, otherwise error
            if has_revenue or has_profit:
                 print("Attempting Financial Fallback...")
                 result = self._execute_financial_query(user_message)
            else:
                 return self._error_response("Unsupported dataset structure.")

        # 4️⃣ Visualization Support (Only When Asked)
        if result and result.get("success"):
            msg_lower = user_message.lower()
            if any(kw in msg_lower for kw in ['chart', 'plot', 'graph', 'visualize']):
                # Only valid if we have time series data or logical x/y
                if result.get("query_type") in ["time_series", "comparison"]:
                     result["response_type"] = "CHART"
                     metric_name = result["data"].get("metric", "Value")
                     result["chart_spec"] = {
                        "type": "bar",
                        "x": "date",
                        "y": metric_name,
                        "title": f"{metric_name} Over Time"
                     }
        
        return result

    def _handle_sales_only_query(self, user_message: str) -> Dict[str, Any]:
        """
        Sales-Only Query Handler
        Allowed: revenue, quantity, per unit, growth
        Disallowed: profit, margin, cost
        """
        msg_lower = user_message.lower()
        
        # Disallowed Queries
        forbidden = ['profit', 'margin', 'cost', 'operating margin', 'gross margin']
        if any(bad in msg_lower for bad in forbidden):
             return {
                "success": False,
                "error": "Profit and cost data are not available in this dataset.",
                "query_type": "error"
            }
        
        # Allowed Logic
        # 1. Grouping support (Time)
        scope = 'total'
        if any(w in msg_lower for w in ['monthly', 'month', 'per month']): scope = 'monthly'
        elif any(w in msg_lower for w in ['yearly', 'year', 'annual']): scope = 'yearly'
        
        # 2. Metric extraction
        metric = None
        if 'revenue' in msg_lower: metric = 'revenue'
        elif 'quantity' in msg_lower: metric = 'quantity'
        
        # 3. Derived Metrics
        # "average selling price" or "revenue per unit"
        if 'average selling price' in msg_lower or 'asp' in msg_lower or 'revenue per unit' in msg_lower:
             # Calculate Revenue / Quantity
             return self._execute_sales_expression('revenue', 'quantity', '/', scope)

        # 4. Standard Aggregation
        if metric:
             # Check for growth
             if any(w in msg_lower for w in ['growth', 'change', 'mom', 'yoy']):
                  return self._execute_sales_growth(metric, scope)
             
             return self._execute_sales_metric(metric, scope)
        
        # Grouping by region/product checks (mock implementation as data is missing)
        if any(w in msg_lower for w in ['region', 'product', 'category']):
             return self._error_response("Grouping by region/category not supported in current view.")

        return self._error_response("Query not understood in Sales-Only mode.")

    def _execute_sales_metric(self, metric: str, scope: str) -> Dict[str, Any]:
         df = self.master_df.copy()
         if scope == 'monthly':
             df['period'] = df[self.date_column].dt.to_period('M')
             grouped = df.groupby('period')[metric].sum()
             return {
                 "success": True, 
                 "query_type": "time_series", 
                 "data": {
                     "periods": [str(p) for p in grouped.index], 
                     "values": grouped.values.tolist(),
                     "metric": f"Monthly {metric.title()}",
                     "unit": "currency" if metric=='revenue' else "numeric"
                 }
             }
         elif scope == 'yearly':
             df['period'] = df[self.date_column].dt.to_period('Y')
             grouped = df.groupby('period')[metric].sum()
             return {
                 "success": True, 
                 "query_type": "time_series", 
                 "data": {
                     "periods": [str(p) for p in grouped.index], 
                     "values": grouped.values.tolist(),
                     "metric": f"Yearly {metric.title()}",
                     "unit": "currency" if metric=='revenue' else "numeric"
                 }
             }
         else:
             val = df[metric].sum()
             return {
                 "success": True, 
                 "query_type": "scalar", 
                 "data": {
                     "value": float(val), 
                     "metric": f"Total {metric.title()}", 
                     "unit": "currency" if metric=='revenue' else "numeric"
                 }
             }

    def _execute_sales_expression(self, m1, m2, op, scope):
         # basic division support
         total_m1 = self.master_df[m1].sum()
         total_m2 = self.master_df[m2].sum()
         val = total_m1 / total_m2 if total_m2 else 0
         return {
             "success": True, "query_type": "scalar", 
             "data": {"value": float(val), "metric": "Revenue Per Unit (ASP)", "unit": "currency"}
         }

    def _execute_sales_growth(self, metric, scope):
         # basic growth support
         df = self.master_df.copy()
         period = 'Y' if scope == 'yearly' else 'M'
         df['period'] = df[self.date_column].dt.to_period(period)
         grouped = df.groupby('period')[metric].sum()
         growth = grouped.pct_change().fillna(0) * 100
         return {
             "success": True, "query_type": "time_series",
             "data": {
                 "periods": [str(p) for p in growth.index], 
                 "values": growth.values.tolist(),
                 "metric": f"{metric.title()} Growth",
                 "unit": "percentage"
             }
         }

    def _execute_financial_query(self, user_message: str) -> Dict[str, Any]:
        """
        Original Financial Engine Logic (Renamed)
        """
        print("\n" + "@"*40)
        print("DEBUG: master_df shape:", self.master_df.shape)
        print("DEBUG: master_df columns:", self.master_df.columns.tolist())
        print("@"*40 + "\n")

        msg_lower = user_message.lower()
        
        print(f"\n🔍 UNIFIED QUERY ENGINE (ADVANCED)")
        print(f"Query: '{user_message}'")
        
        # Store original df
        original_df = self.master_df
        
        try:
            # 1️⃣ Boolean Comparison Check (Priority High)
            if any(kw in msg_lower for kw in self.BOOLEAN_KEYWORDS):
                return self._handle_boolean_comparison(msg_lower)

            # 2️⃣ Check for year comparison (e.g., "compare 2023 vs 2024")
            if 'compare' in msg_lower and 'vs' in msg_lower:
                return self._handle_year_comparison(msg_lower)
            
            # 3️⃣ Extract year filter
            year_filter = self._extract_year_filter(msg_lower)
            if year_filter:
                print(f"   📅 Filtering data for year: {year_filter}")
                df_filtered = self.master_df[self.master_df['year'] == year_filter]
                if df_filtered.empty:
                    return self._error_response(f"No data found for year {year_filter}")
                self.master_df = df_filtered
            
            # 4️⃣ Check for conditional queries (highest, lowest, etc.)
            conditional = self._extract_conditional(msg_lower)
            if conditional:
                return self._handle_conditional_query(msg_lower, conditional)
            
            # 5️⃣ Check for growth queries
            if any(kw in msg_lower for kw in self.GROWTH_KEYWORDS):
                return self._handle_growth_query(msg_lower)
            
            # 6️⃣ Check for ratio queries (Explicit Mappings) - MOVED UP
            if any(kw in msg_lower for kw in self.RATIO_KEYWORDS) or "cost" in msg_lower and "revenue" in msg_lower:
                return self._handle_ratio_query(msg_lower)

            # 7️⃣ Check for "per unit" queries (Priority over generic expressions)
            if "per unit" in msg_lower or " / unit" in msg_lower:
                 return self._handle_per_unit_query(msg_lower)

            # 8️⃣ Check for expression queries (revenue minus cost, etc.)
            expression = self._check_expression(msg_lower)
            if expression:
                return self._handle_expression_query(msg_lower, expression)
            
            # 9️⃣ Trend Reasoning
            if any(kw in msg_lower for kw in ['improving', 'deteriorating', 'trend']):
                return self._handle_trend_query(msg_lower)

            # 🔟 Standard single metric query
            metric = self._extract_metric(msg_lower)
            scope = self._extract_scope(msg_lower)
            operation = self._extract_operation(msg_lower)
            
            print(f"Metric: {metric}")
            print(f"Scope: {scope}")
            print(f"Operation: {operation}")
            print()
            
            if metric:
                return self._execute_single_metric(metric, scope, operation)
            else:
                return self._error_response(f"Could not identify metric. Available: {self.available_metrics}")
        
        finally:
            # RESTORE original df
            self.master_df = original_df
    
    # ========================================
    # 1️⃣ EXPRESSION ENGINE
    # ========================================
    
    def _check_expression(self, msg_lower: str) -> Optional[str]:
        """Detect expression operators"""
        for op_phrase, op_symbol in self.EXPRESSION_OPS.items():
            # Use strict word boundary for 'per' to avoid partial match in 'operating'
            if op_phrase == 'per':
                 if re.search(r'\bper\b', msg_lower):
                     return op_symbol
            elif op_phrase in msg_lower:
                return op_symbol
        return None
    
    def _handle_expression_query(self, msg_lower: str, expression: str) -> Dict[str, Any]:
        """
        Handle expression queries like 'revenue minus cost'
        """
        print(f"   🧮 Expression detected: {expression}")
        
        # Extract two metrics
        metrics = self._extract_multiple_metrics(msg_lower, count=2)
        if not metrics or len(metrics) < 2:
            return self._error_response("Expression requires two metrics")
        
        metric1, metric2 = metrics[0], metrics[1]
        scope = self._extract_scope(msg_lower)
        operation = self._extract_operation(msg_lower)
        
        return self._execute_expression(metric1, metric2, expression, scope, operation)

    def _handle_per_unit_query(self, msg_lower: str) -> Dict[str, Any]:
        """Handle 'profit per unit' or 'revenue per unit'"""
        metric = self._extract_metric(msg_lower)
        if not metric: 
            return self._error_response("Metric not found for per unit calculation")
        
        if 'quantity' not in self.master_df.columns:
             return self._error_response("Quantity data not available for per unit calculation")
             
        return self._execute_expression(metric, 'quantity', '/', 'total', 'average')

    
    def _execute_expression(self, metric1: str, metric2: str, expression: str, 
                           scope: str, operation: str) -> Dict[str, Any]:
        """Execute arithmetic expression between two metrics"""
        if metric1 not in self.master_df.columns or metric2 not in self.master_df.columns:
            return self._error_response(f"Metrics not found: {metric1}, {metric2}")
        
        # Calculate expression
        if expression == '-':
            result_series = self.master_df[metric1] - self.master_df[metric2]
            expr_label = f"{metric1} - {metric2}"
        elif expression == '+':
            result_series = self.master_df[metric1] + self.master_df[metric2]
            expr_label = f"{metric1} + {metric2}"
        elif expression == '/':
            result_series = np.where(
                self.master_df[metric2] != 0,
                (self.master_df[metric1] / self.master_df[metric2]), 
                0
            ) 
            # If percentage logic is implied (like 'as percentage of'), multiply by 100
            # But for simple division (per unit), don't
            if "percentage" in expr_label or "percent" in expr_label:
                 result_series = result_series * 100
                 expr_label = f"{metric1} / {metric2} * 100"
            else:
                 expr_label = f"{metric1} / {metric2}"

        elif expression == '*':
            result_series = self.master_df[metric1] * self.master_df[metric2]
            expr_label = f"{metric1} * {metric2}"
        else:
            return self._error_response(f"Unsupported expression: {expression}")
        
        # Apply scope
        if scope == 'total':
            if expression in ['/', 'per']:
                 # Weighted average for ratios/per unit
                 total_m1 = self.master_df[metric1].sum()
                 total_m2 = self.master_df[metric2].sum()
                 value = total_m1 / total_m2 if total_m2 != 0 else 0
                 if "percentage" in expr_label or "percent" in expr_label:
                     value *= 100
            else:
                 value = result_series.sum() if expression in ['-', '+', '*'] else result_series.mean()
            
            unit = 'percentage' if  "percentage" in expr_label else 'currency'
            if "quantity" in metric2: unit = "currency" # per unit is usually currency

            return {
                "success": True,
                "query_type": "scalar",
                "data": {
                    "value": float(value),
                    "metric": expr_label,
                    "unit": unit
                },
                "metadata": {
                    "expression": expr_label,
                    "scope": scope,
                    "operation": operation
                }
            }
        
        elif scope in ['monthly', 'yearly', 'quarterly']:
            # Time-based grouping
            df = self.master_df.copy()
            
            if scope == 'monthly':
                df['period'] = df[self.date_column].dt.to_period('M')
            elif scope == 'yearly':
                df['period'] = df[self.date_column].dt.to_period('Y')
            elif scope == 'quarterly':
                df['period'] = df[self.date_column].dt.to_period('Q')
            
            # Recalculate group-wise to ensure accuracy (esp for ratios)
            g_m1 = df.groupby('period')[metric1].sum()
            g_m2 = df.groupby('period')[metric2].sum()
            
            if expression == '-':
                grouped = g_m1 - g_m2
            elif expression == '+':
                grouped = g_m1 + g_m2
            elif expression == '/' or expression == 'per':
                 grouped = g_m1 / g_m2
                 grouped = grouped.fillna(0)
                 if "percentage" in expr_label: grouped *= 100
            elif expression == '*':
                 grouped = g_m1 * g_m2 # Multiplication at group level usually means sum first? Or row wise? Ambiguous. Assuming row wise sum.
                 # Actually for multiplication, aggregating first matches "revenue * whatever" usually?
                 # Let's stick to row-wise sum for now to match logic above
                 df['result'] = result_series
                 grouped = df.groupby('period')['result'].sum()

            unit = 'percentage' if "percentage" in expr_label else 'currency'
            if "quantity" in metric2: unit = "currency"

            return {
                "success": True,
                "query_type": "time_series",
                "data": {
                    "periods": [str(p) for p in grouped.index],
                    "values": grouped.values.tolist(),
                    "metric": f"{scope.title()} {expr_label}",
                    "unit": unit
                },
                "metadata": {
                    "expression": expr_label,
                    "scope": scope
                }
            }
        
        return self._error_response(f"Unsupported scope for expression: {scope}")
    
    # ========================================
    # 2️⃣ CONDITIONAL QUERIES
    # ========================================
    
    def _extract_conditional(self, msg_lower: str) -> Optional[str]:
        """Extract conditional keyword"""
        for kw in self.CONDITIONAL_KEYWORDS:
            if kw in msg_lower:
                return kw
        return None
    
    def _handle_conditional_query(self, msg_lower: str, conditional: str) -> Dict[str, Any]:
        """
        Handle conditional queries like 'highest revenue month'
        """
        print(f"   🎯 Conditional detected: {conditional}")
        
        # 4️⃣ Add Conditional Filter Support (Loss Making)
        if conditional in ['loss making', 'negative', 'loss']:
             return self._handle_loss_making_query(msg_lower)

        metric = self._extract_metric(msg_lower)
        scope = self._extract_scope(msg_lower)
        
        if not metric:
            return self._error_response("Conditional query requires a metric")
        
        if metric not in self.master_df.columns:
            return self._error_response(f"Metric not found: {metric}")
        
        # Group by scope
        if scope == 'monthly':
            df = self.master_df.copy()
            df['period'] = df[self.date_column].dt.to_period('M')
            grouped = df.groupby('period')[metric].sum()
        elif scope == 'yearly':
            grouped = self.master_df.groupby('year')[metric].sum()
        else:
            # Default to monthly
            df = self.master_df.copy()
            df['period'] = df[self.date_column].dt.to_period('M')
            grouped = df.groupby('period')[metric].sum()
        
        # Apply conditional
        if conditional in ['highest', 'max', 'best']:
            idx = grouped.idxmax()
            value = grouped.max()
        elif conditional in ['lowest', 'min', 'worst']:
            idx = grouped.idxmin()
            value = grouped.min()
        else:
            return self._error_response(f"Unsupported conditional: {conditional}")
        
        return {
            "success": True,
            "query_type": "scalar",
            "data": {
                "value": float(value),
                "metric": f"{conditional.title()} {metric.replace('_', ' ').title()} ({idx})",
                "unit": self._determine_unit(metric),
                "period": str(idx)
            },
            "metadata": {
                "conditional": conditional,
                "metric": metric,
                "period": str(idx)
            }
        }
    
    def _handle_loss_making_query(self, msg_lower: str) -> Dict[str, Any]:
        """Handle 'loss making' queries"""
        if 'profit' not in self.master_df.columns:
            return self._error_response("Profit data not found")
        
        df = self.master_df.copy()
        df['period'] = df[self.date_column].dt.to_period('M')
        grouped = df.groupby('period')['profit'].sum()
        
        loss_months = grouped[grouped < 0]
        
        if loss_months.empty:
             return {
                "success": True,
                "query_type": "scalar",
                "data": {
                    "value": 0,
                    "metric": "No months are loss-making.",
                    "unit": "text"
                }
            }
        
        return {
            "success": True,
            "query_type": "time_series",
            "data": {
                "periods": [str(p) for p in loss_months.index],
                "values": loss_months.values.tolist(),
                "metric": "Loss Making Months",
                "unit": "currency"
            },
            "metadata": {
                 "conditional": "loss"
            }
        }

    # ========================================
    # 3️⃣ TIME SEGMENTATION & YEAR COMPARISON
    # ========================================
    
    def _extract_year_filter(self, msg_lower: str) -> Optional[int]:
        """Extract year from query"""
        for year in ['2023', '2024', '2025', '2026']:
            if year in msg_lower and 'compare' not in msg_lower:
                return int(year)
        return None
    
    def _handle_year_comparison(self, msg_lower: str) -> Dict[str, Any]:
        """
        Handle year comparison queries like 'compare 2023 vs 2024 revenue'
        """
        print("   📊 Year comparison detected")
        
        # Extract years
        years = re.findall(r'\\b(202[3-6])\\b', msg_lower)
        if len(years) < 2:
             # Fallback regex if first one fails
             years = re.findall(r'202[0-9]', msg_lower)
        
        if len(years) < 2:
            return self._error_response("Year comparison requires two years")
        
        year1, year2 = int(years[0]), int(years[1])
        
        # Extract metric
        metric = self._extract_metric(msg_lower)
        if not metric:
            metric = 'revenue'  # Default
        
        if metric not in self.master_df.columns:
            return self._error_response(f"Metric not found: {metric}")
        
        # Calculate for each year
        value1 = self.master_df[self.master_df['year'] == year1][metric].sum()
        value2 = self.master_df[self.master_df['year'] == year2][metric].sum()
        
        # Calculate growth
        growth = ((value2 - value1) / value1 * 100) if value1 != 0 else 0
        
        return {
            "success": True,
            "query_type": "comparison",
            "data": {
                "year1": year1,
                "year2": year2,
                "value1": float(value1),
                "value2": float(value2),
                "growth": float(growth),
                "metric": metric.replace('_', ' ').title(),
                "unit": self._determine_unit(metric)
            },
            "metadata": {
                "comparison_type": "year_over_year",
                "metric": metric
            }
        }
    
    # ========================================
    # 4️⃣ GROWTH ENGINE
    # ========================================
    
    def _handle_growth_query(self, msg_lower: str) -> Dict[str, Any]:
        """
        Handle growth queries (MoM, YoY, pct_change)
        """
        print("   📈 Growth query detected")
        
        metric = self._extract_metric(msg_lower)
        if not metric:
            metric = 'revenue'  # Default
        
        if metric not in self.master_df.columns:
            return self._error_response(f"Metric not found: {metric}")
        
        # Determine growth type
        if 'yoy' in msg_lower or 'year over year' in msg_lower or 'yearly' in msg_lower:
            scope = 'yearly'
        else:
            scope = 'monthly'
        
        # Group and calculate growth
        df = self.master_df.copy()
        
        if scope == 'monthly':
            df['period'] = df[self.date_column].dt.to_period('M')
        else:
            df['period'] = df[self.date_column].dt.to_period('Y')
        
        grouped = df.groupby('period')[metric].sum()
        
        # 6️⃣ Safe Growth Guard
        growth_values = []
        periods = []
        has_undefined = False

        for i in range(len(grouped)):
            period = grouped.index[i]
            val = grouped.iloc[i]
            periods.append(str(period))
            
            if i == 0:
                growth_values.append(0.0)
            else:
                prev = grouped.iloc[i-1]
                if prev == 0:
                    growth_values.append(None)
                    has_undefined = True
                else:
                    growth = (val - prev) / prev * 100
                    growth_values.append(growth)
        
        return {
            "success": True,
            "query_type": "time_series",
            "data": {
                "periods": periods,
                "values": growth_values,
                "metric": f"{scope.title()} {metric.replace('_', ' ').title()} (Growth)",
                "unit": "percentage",
                "has_undefined": has_undefined
            },
            "metadata": {
                "metric": metric,
                "scope": scope,
                "operation": "growth"
            }
        }
    
    # ========================================
    # 5️⃣ RATIO ENGINE (Fixed Fixes)
    # ========================================
    
    def _handle_ratio_query(self, msg_lower: str) -> Dict[str, Any]:
        """
        Handle ratio queries (margins, percentages) with explicit mapping
        """
        print("   📊 Ratio query detected")
        
        # 2️⃣ Fix Ratio Engine (Explicit Mapping Only)
        numerator, denominator, label = None, None, None
        
        # 1️⃣ Expand Ratio Phrase Matching
        cost_ratio_phrases = [
            "cost as a percentage of revenue", "cost percentage of revenue", 
            "cost percent of revenue", "cost to revenue ratio", "cost as % of revenue"
        ]
        
        if 'profit margin' in msg_lower:
             numerator, denominator, label = 'profit', 'revenue', 'Profit Margin'
        elif 'gross margin' in msg_lower:
             numerator, denominator, label = 'gross_profit', 'revenue', 'Gross Margin'
        elif 'operating margin' in msg_lower:
             # 2️⃣ Add Explicit Operating Margin Mapping
             numerator, denominator, label = 'profit', 'revenue', 'Operating Margin'
        elif any(phrase in msg_lower for phrase in cost_ratio_phrases) or ('cost' in msg_lower and 'revenue' in msg_lower and 'percentage' in msg_lower):
             numerator, denominator, label = 'cost', 'revenue', 'Cost Percentage'
        
        if numerator:
             # Check for Gross Profit special case
             if numerator == 'gross_profit' and numerator not in self.master_df.columns:
                 if 'revenue' in self.master_df.columns and 'cogs' in self.master_df.columns:
                     # Calculate explicitly
                      total_rev = self.master_df['revenue'].sum()
                      total_cogs = self.master_df['cogs'].sum()
                      val = ((total_rev - total_cogs) / total_rev * 100) if total_rev != 0 else 0
                      return {
                        "success": True,
                        "query_type": "scalar",
                        "data": {
                            "value": round(val, 1),
                            "metric": label,
                            "unit": "percentage"
                        }
                    }

             if numerator not in self.master_df.columns:
                  return self._error_response(f"Metric {numerator} missing for {label}")
             
             scope = self._extract_scope(msg_lower)
             
             if scope == 'total':
                 total_num = self.master_df[numerator].sum()
                 total_den = self.master_df[denominator].sum()
                 val = (total_num / total_den * 100) if total_den != 0 else 0
                 return {
                        "success": True,
                        "query_type": "scalar",
                        "data": {
                            "value": round(val, 1),
                            "metric": label,
                            "unit": "percentage"
                        }
                    }
             else:
                 # Time series ratio
                 df = self.master_df.copy()
                 if scope == 'monthly':
                     df['period'] = df[self.date_column].dt.to_period('M')
                 else:
                     df['period'] = df[self.date_column].dt.to_period('Y')
                 
                 g_num = df.groupby('period')[numerator].sum()
                 g_den = df.groupby('period')[denominator].sum()
                 
                 ratios = (g_num / g_den * 100).fillna(0)
                 
                 return {
                    "success": True,
                    "query_type": "time_series",
                    "data": {
                        "periods": [str(p) for p in ratios.index],
                        "values": [round(v, 1) for v in ratios.values],
                        "metric": f"{scope.title()} {label}",
                        "unit": "percentage"
                    }
                }

        # 4️⃣ Improve Ratio Fallback Handling
        # If we reached here with a ratio keyword but no mapping matched
        return self._error_response("Required metrics not available for ratio calculation.")

    # ========================================
    # 7️⃣ TREND REASONING
    # ========================================
    def _handle_trend_query(self, msg_lower: str) -> Dict[str, Any]:
         """Compare start vs end"""
         # Default to profit margin for "profitability"
         metric = 'profit'
         if 'margin' in msg_lower or 'profitability' in msg_lower:
             # Calculate margin trend
             df = self.master_df.copy()
             df['period'] = df[self.date_column].dt.to_period('M')
             g_prof = df.groupby('period')['profit'].sum()
             g_rev = df.groupby('period')['revenue'].sum()
             margins = g_prof / g_rev
             
             start_val = margins.iloc[0]
             end_val = margins.iloc[-1]
             
             trend = "improving" if end_val > start_val else "declining"
             return {
                "success": True,
                "query_type": "scalar",
                "data": {
                    "value": 0, # Placeholder
                    "metric": f"Profitability is {trend}.",
                    "unit": "text"
                }
             }
         
         return self._error_response("Trend analysis requires profitability context")

    # ========================================
    # 1️⃣ BOOLEAN COMPARISON
    # ========================================
    def _handle_boolean_comparison(self, msg_lower: str) -> Dict[str, Any]:
        """Handle equality checks"""
        # Specific check: profit = revenue - cost
        if 'profit' in msg_lower and ('revenue' in msg_lower and 'cost' in msg_lower):
             t_prof = self.master_df['profit'].sum()
             t_rev = self.master_df['revenue'].sum()
             t_cost = self.master_df['cost'].sum()
             
             calc_prof = t_rev - t_cost
             diff = abs(t_prof - calc_prof)
             
             match = diff < 1.0 # Tolerance
             
             msg = f"Yes. Total profit equals revenue minus cost (${t_prof/1000:.0f}K)." if match else "No. Values differ."
             
             return {
                "success": True,
                "query_type": "scalar",
                "data": {
                    "value": 0,
                    "metric": msg,
                    "unit": "text"
                },
                "metadata": {
                    "boolean": True
                }
            }
        return self._error_response("Boolean query type not fully implemented")

    # ========================================
    # HELPER METHODS
    # ========================================
    
    def _extract_metric(self, msg_lower: str) -> Optional[str]:
        """Extract single metric from query"""
        sorted_metrics = sorted(self.available_metrics, key=len, reverse=True)
        
        for metric in sorted_metrics:
            metric_with_space = metric.replace('_', ' ')
            if metric_with_space in msg_lower or metric in msg_lower:
                return metric
        
        return None
    
    def _extract_multiple_metrics(self, msg_lower: str, count: int = 2) -> List[str]:
        """Extract multiple metrics from query"""
        found_metrics = []
        sorted_metrics = sorted(self.available_metrics, key=len, reverse=True)
        
        for metric in sorted_metrics:
            metric_with_space = metric.replace('_', ' ')
            if metric_with_space in msg_lower or metric in msg_lower:
                found_metrics.append(metric)
                if len(found_metrics) >= count:
                    break
        
        return found_metrics
    
    def _extract_scope(self, msg_lower: str) -> str:
        """Extract scope from query"""
        # 5️⃣ Fix Scope Priority (Yearly > Monthly)
        if any(word in msg_lower for word in ['yearly', 'year', 'annual', 'per year', 'yoy']):
            return 'yearly'
        elif any(word in msg_lower for word in ['monthly', 'month', 'per month']):
            return 'monthly'
        elif any(word in msg_lower for word in ['quarterly', 'quarter']):
            return 'quarterly'
        elif any(word in msg_lower for word in ['weekly', 'week']):
            return 'weekly'
        elif any(word in msg_lower for word in ['daily', 'day']):
            return 'daily'
        else:
            return 'total'
    
    def _extract_operation(self, msg_lower: str) -> str:
        """Extract operation from query"""
        if any(word in msg_lower for word in ['average', 'avg', 'mean']):
            return 'average'
        elif any(word in msg_lower for word in ['max', 'maximum', 'highest']):
            return 'max'
        elif any(word in msg_lower for word in ['min', 'minimum', 'lowest']):
            return 'min'
        elif any(word in msg_lower for word in ['growth', 'change', 'mom', 'yoy']):
            return 'growth'
        elif any(word in msg_lower for word in ['difference', 'diff']):
            return 'difference'
        else:
            return 'sum'
    
    def _execute_single_metric(self, metric: str, scope: str, operation: str) -> Dict[str, Any]:
        """Execute query for single metric"""
        if metric not in self.master_df.columns:
            return self._error_response(f"Metric '{metric}' not found in data")
        
        if scope == 'total':
            # SPECIAL HANDLING: For percentage metrics like margin
            if metric == 'profit_margin' and 'profit' in self.master_df.columns and 'revenue' in self.master_df.columns:
                total_rev = self.master_df['revenue'].sum()
                if total_rev != 0:
                    value = (self.master_df['profit'].sum() / total_rev) * 100
                else:
                    value = 0
            elif metric == 'gross_margin' and 'revenue' in self.master_df.columns and 'cogs' in self.master_df.columns:
                total_rev = self.master_df['revenue'].sum()
                if total_rev != 0:
                    value = ((total_rev - self.master_df['cogs'].sum()) / total_rev) * 100
                else:
                    value = 0
            elif any(word in metric for word in ['margin', 'pct', 'ratio']):
                if operation == 'sum':
                    value = self.master_df[metric].mean()
                else:
                    value = self._apply_operation(self.master_df[metric], operation)
            else:
                value = self._apply_operation(self.master_df[metric], operation)
            
            return {
                "success": True,
                "query_type": "scalar",
                "data": {
                    "value": float(value),
                    "metric": metric.replace('_', ' ').title(),
                    "unit": self._determine_unit(metric)
                },
                "metadata": {
                    "metric": metric,
                    "scope": scope,
                    "operation": operation,
                    "calculation": f"WEIGHTED_RATIO({metric})" if "margin" in metric else f"{operation.upper()}({metric})"
                }
            }
        
        else:
            # Time-based grouping
            if not self.date_column or self.date_column not in self.master_df.columns:
                return self._error_response("Time-based query requires date column")
            
            df = self.master_df.copy()
            
            # Group by time period
            if scope == 'monthly':
                df['period'] = df[self.date_column].dt.to_period('M')
            elif scope == 'yearly':
                df['period'] = df[self.date_column].dt.to_period('Y')
            elif scope == 'quarterly':
                df['period'] = df[self.date_column].dt.to_period('Q')
            elif scope == 'weekly':
                df['period'] = df[self.date_column].dt.to_period('W')
            elif scope == 'daily':
                df['period'] = df[self.date_column].dt.date
            else:
                return self._error_response(f"Unsupported scope: {scope}")
            
            grouped = df.groupby('period')[metric]
            
            # Apply operation
            if operation == 'sum':
                result_series = grouped.sum()
            elif operation == 'average':
                result_series = grouped.mean()
            elif operation == 'max':
                result_series = grouped.max()
            elif operation == 'min':
                result_series = grouped.min()
            elif operation == 'growth':
                # 6️⃣ Safe Growth logic
                totals = grouped.sum()
                growth_vals = []
                for i in range(len(totals)):
                    if i==0: growth_vals.append(0.0)
                    else:
                        prev = totals.iloc[i-1]
                        if prev == 0: growth_vals.append(None)
                        else: growth_vals.append((totals.iloc[i]-prev)/prev * 100)
                result_series = pd.Series(growth_vals, index=totals.index)
            elif operation == 'difference':
                result_series = grouped.sum().diff().fillna(0)
            else:
                result_series = grouped.sum()
            
            final_unit = 'percentage' if operation == 'growth' else self._determine_unit(metric)
            
            return {
                "success": True,
                "query_type": "time_series",
                "data": {
                    "periods": [str(p) for p in result_series.index],
                    "values": result_series.values.tolist(),
                    "metric": f"{scope.title()} {metric.replace('_', ' ').title()} ({operation.title()})",
                    "unit": final_unit
                },
                "metadata": {
                    "metric": metric,
                    "scope": scope,
                    "operation": operation
                }
            }
    
    def _apply_operation(self, series: pd.Series, operation: str) -> float:
        """Apply aggregation operation to series"""
        if operation == 'sum':
            return series.sum()
        elif operation == 'average':
            return series.mean()
        elif operation == 'max':
            return series.max()
        elif operation == 'min':
            return series.min()
        else:
            return series.sum()
    
    def _determine_unit(self, metric: str) -> str:
        """Determine unit type for metric"""
        if any(word in metric for word in ['margin', 'pct', 'percentage', 'growth']):
            return 'percentage'
        elif any(word in metric for word in ['revenue', 'cost', 'profit', 'expense', 'asp', 'amount']):
            return 'currency'
        else:
            return 'numeric'
    
    def _error_response(self, error_msg: str) -> Dict[str, Any]:
        """Generate error response"""
        return {
            "success": False,
            "error": error_msg,
            "query_type": "error"
        }


def format_unified_result(query_result: Dict[str, Any]) -> str:
    """Format query result for display"""
    if not query_result.get("success"):
        return query_result.get("error", "Unable to process query")
    
    query_type = query_result.get("query_type")
    data = query_result.get("data", {})
    
    if query_type == "scalar":
        value = data.get("value", 0)
        metric = data.get("metric", "Result")
        unit = data.get("unit", "numeric")
        period = data.get("period", "")
        
        if unit == "text":
            return f"{metric}"

        if unit == "percentage":
            formatted_value = f"{value:.1f}%"
        elif unit == "currency":
            formatted_value = format_currency(value)
        else:
            formatted_value = f"{value:,.0f}"
        
        if period:
            return f"**{metric}**: {formatted_value}"
        else:
            return f"**{metric}**: {formatted_value}"
    
    elif query_type == "comparison":
        year1 = data.get("year1")
        year2 = data.get("year2")
        value1 = data.get("value1", 0)
        value2 = data.get("value2", 0)
        growth = data.get("growth", 0)
        metric = data.get("metric", "Metric")
        unit = data.get("unit", "currency")
        
        if unit == "currency":
            v1_str = format_currency(value1)
            v2_str = format_currency(value2)
        else:
            v1_str = f"{value1:,.0f}"
            v2_str = f"{value2:,.0f}"
        
        return f"**{metric} Comparison**:\n\n**{year1}**: {v1_str}\n**{year2}**: {v2_str}\n**Growth**: {growth:+.1f}%"
    
    elif query_type == "time_series":
        metric = data.get("metric", "Metric")
        periods = data.get("periods", [])
        values = data.get("values", [])
        unit = data.get("unit") or query_result.get("metadata", {}).get("expression", "")
        
        is_percentage = unit == "percentage" or "percentage" in unit or "%" in metric or "Growth" in metric
        
        formatted_lines = []
        for p, v in zip(periods, values):
            if v is None:
                 formatted_lines.append(f"**{p}**: Undefined (previous period was zero)")
            elif is_percentage:
                 formatted_lines.append(f"**{p}**: {v:.1f}%")
            else:
                 formatted_lines.append(f"**{p}**: {format_currency(v)}")

        breakdown = "\n".join(formatted_lines)
        return f"**{metric}**:\n\n{breakdown}"
    
    return "Result processed successfully"


def format_currency(value: float) -> str:
    """Format value as currency"""
    if abs(value) >= 1_000_000:
        return f"${value/1_000_000:.1f}M"
    elif abs(value) >= 1_000:
        return f"${value/1_000:.1f}K"
    else:
        return f"${value:.2f}"

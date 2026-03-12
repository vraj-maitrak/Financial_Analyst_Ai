from utils import get_currency_symbol, format_currency
"""
Financial Analysis Engine - Production-Ready
Handles all financial calculations, validations, and cross-dataset consistency checks
"""
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')


class FinancialEngine:
    """
    Core financial calculation and validation engine
    Ensures accuracy, consistency, and production-ready outputs
    """

    # ── Metric keywords for vertical P&L detection ──
    VERTICAL_PNL_METRIC_MAP = {
        'revenue': 'revenue',
        'total revenue': 'revenue',
        'net revenue': 'revenue',
        'sales': 'revenue',
        'total sales': 'revenue',
        'revenue from operations': 'revenue',
        'cogs': 'cogs',
        'cost of goods sold': 'cogs',
        'cost of sales': 'cogs',
        'gross profit': 'gross_profit',
        'gross margin': 'gross_profit',
        'operating expenses': 'operating_expenses',
        'opex': 'operating_expenses',
        'operating expense': 'operating_expenses',
        'operating costs': 'operating_expenses',
        'net profit': 'net_profit',
        'net income': 'net_profit',
        'profit': 'net_profit',
        'pat': 'net_profit',
        'profit after tax': 'net_profit',
    }
    
    VERTICAL_PNL_SUBSTRING_MAP = [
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
    
    def __init__(self, parsed_data: Dict[str, Any]):
        """Initialize with parsed data from all three datasets"""
        self.parsed_data = parsed_data
        self.sales_df = None
        self.pnl_df = None
        self.expenses_df = None
        self.supplementary = {}  # Additional sheets: department_revenue, balance_sheet, cash_flow, etc.
        self.validation_results = []
        self.discrepancies = []
        
        # Ecommerce Orders/Returns/Refunds data
        self._ecommerce_mode = False
        self._ecommerce_data = {}  # Holds computed ecommerce metrics
        
        # Load and prepare datasets
        self._load_datasets()
        self._validate_datasets()
    
    # ══════════════════════════════════════════════════════════════
    #  VERTICAL P&L DETECTION  (rows = metric names, 1 value column)
    # ══════════════════════════════════════════════════════════════

    def _detect_and_pivot_vertical_pnl(self, df: pd.DataFrame) -> Optional[pd.DataFrame]:
        """Detect a vertical/summary P&L layout and pivot it to horizontal.

        A vertical P&L looks like:
            Metric              | Amount (INR Lakhs)
            Revenue             | 12540
            COGS                | 7200
            Gross Profit        | 5340
            Operating Expenses  | 2100
            Net Profit          | 3240

        We detect this when:
          • The DataFrame has exactly 2 columns
          • One column is object/string (metric labels), the other is numeric (values)
          • At least 3 of the known P&L metric names appear in the label column

        Returns a 1-row horizontal DataFrame with standardized column names,
        or None if the layout is not a vertical P&L.
        """
        if len(df.columns) != 2:
            return None

        # Figure out which column is labels vs values
        c0, c1 = df.columns
        if df[c0].dtype == 'object' and pd.api.types.is_numeric_dtype(df[c1]):
            label_col, value_col = c0, c1
        elif df[c1].dtype == 'object' and pd.api.types.is_numeric_dtype(df[c0]):
            label_col, value_col = c1, c0
        else:
            return None

        # Map labels to canonical metric names
        mapped = {}
        expense_items_total = 0.0
        has_expense_items = False
        EXPENSE_KEYWORDS = ['expense', 'cost', 'allocation', 'budget', 'spending']
        
        for _, row in df.iterrows():
            label = str(row[label_col]).strip().lower()
            value = float(row[value_col])
            canonical = self.VERTICAL_PNL_METRIC_MAP.get(label)
            # Fallback to substring matching
            if not canonical:
                for substring, canon in self.VERTICAL_PNL_SUBSTRING_MAP:
                    if substring in label:
                        canonical = canon
                        break
            if canonical:
                if canonical == 'operating_expenses' and canonical in mapped:
                    mapped[canonical] += value
                else:
                    mapped[canonical] = value
            else:
                # Budget proposals: individual expense line items
                if any(kw in label for kw in EXPENSE_KEYWORDS):
                    expense_items_total += value
                    has_expense_items = True

        # Sum individual expense items into operating_expenses
        if has_expense_items and 'operating_expenses' not in mapped:
            mapped['operating_expenses'] = expense_items_total

        # Need at least 2 recognised metrics (compact annual reports)
        if len(mapped) < 2:
            return None

        # --- ensure we have all five standard columns ---
        if 'revenue' in mapped and 'cogs' in mapped and 'gross_profit' not in mapped:
            mapped['gross_profit'] = mapped['revenue'] - mapped['cogs']
        if 'gross_profit' in mapped and 'operating_expenses' in mapped and 'net_profit' not in mapped:
            mapped['net_profit'] = mapped['gross_profit'] - mapped['operating_expenses']
        # Derive net_profit for budget data: revenue - total expenses
        if 'revenue' in mapped and 'net_profit' not in mapped:
            total_cost = mapped.get('cogs', 0) + mapped.get('operating_expenses', 0)
            if total_cost > 0:
                mapped['net_profit'] = mapped['revenue'] - total_cost
        if 'revenue' in mapped and 'net_profit' in mapped and 'cogs' not in mapped:
            mapped['cogs'] = 0.0
        if 'operating_expenses' not in mapped:
            mapped['operating_expenses'] = 0.0
        if 'gross_profit' not in mapped and 'revenue' in mapped:
            mapped['gross_profit'] = mapped['revenue'] - mapped.get('cogs', 0.0)

        horizontal = pd.DataFrame([mapped])
        print(f"  ✅ Vertical P&L detected and pivoted → columns: {list(horizontal.columns)}")
        return horizontal

    # ══════════════════════════════════════════════════════════════
    #  SUPPLEMENTARY SHEET DETECTION
    # ══════════════════════════════════════════════════════════════

    def _classify_supplementary(self, filename: str, df: pd.DataFrame) -> Optional[str]:
        """Classify a DataFrame as a known supplementary type.

        Returns one of: 'department_revenue', 'balance_sheet', 'cash_flow', 'notes',
        or None if unrecognised.
        """
        fname = filename.lower()
        cols_lower = set(c.lower() for c in df.columns)

        # Department / Regional Revenue breakdown
        if ('department' in fname or 'region' in fname) and 'revenue' in fname:
            return 'department_revenue'
        if 'department' in cols_lower or 'division' in cols_lower:
            for c in df.columns:
                if any(k in c.lower() for k in ['revenue', 'sales', 'amount', 'value']):
                    if pd.api.types.is_numeric_dtype(df[c]):
                        return 'department_revenue'

        # Balance Sheet
        if 'balance' in fname:
            return 'balance_sheet'
        if cols_lower & {'asset', 'assets', 'liability', 'liabilities', 'equity'}:
            return 'balance_sheet'

        # Cash Flow
        if 'cash' in fname and 'flow' in fname:
            return 'cash_flow'
        if cols_lower & {'cash flow', 'net cash flow', 'cash_flow'}:
            return 'cash_flow'
        for c in cols_lower:
            if 'cash' in c and 'flow' in c:
                return 'cash_flow'

        # Notes (text-only sheets)
        if 'note' in fname:
            return 'notes'
        if len(df.columns) == 1 and df.iloc[:, 0].dtype == 'object':
            return 'notes'

        return None

    # ══════════════════════════════════════════════════════════════
    #  DATASET LOADING — handles single-file AND multi-sheet Excel
    # ══════════════════════════════════════════════════════════════

    def _detect_ecommerce_pattern(self) -> bool:
        """Detect ecommerce Orders/Returns/Refunds multi-sheet pattern.
        
        Expects sheets containing:
          - Orders: OrderID + Revenue/Amount
          - Returns: OrderID + ReturnedAmount  (may contain invalid OrderIDs)
          - Refunds: OrderID + RefundAmount
        
        Cross-validates return OrderIDs against order OrderIDs to flag invalid
        return records (data integrity issue).
        
        Returns True if the ecommerce pattern was detected and processed.
        """
        sheets = {}
        for fname, fdata in self.parsed_data.items():
            if fdata.get('type') != 'tabular':
                continue
            df = fdata['data']
            if df.empty:
                continue
            sheets[fname] = df
        
        # Identify Orders, Returns, Refunds sheets by name
        # Use the 'sheet' metadata from file_loader (more reliable than full key)
        orders_df = None
        returns_df = None
        refunds_df = None
        orders_key = returns_key = refunds_key = None
        
        for fname in list(sheets.keys()):
            df = sheets[fname]
            fdata = self.parsed_data.get(fname, {})
            # Prefer sheet name from metadata; fall back to full key
            sheet_name = fdata.get('sheet', fname).lower()
            cols_lower = set(c.lower() for c in df.columns)
            has_orderid = any('orderid' in c.replace(' ', '').replace('_', '').lower() or c.lower() == 'orderid' or c.lower() == 'order_id' for c in df.columns)
            
            if 'order' in sheet_name and 'return' not in sheet_name and 'refund' not in sheet_name:
                if has_orderid:
                    orders_df = df
                    orders_key = fname
            elif 'return' in sheet_name:
                if has_orderid:
                    returns_df = df
                    returns_key = fname
            elif 'refund' in sheet_name:
                if has_orderid:
                    refunds_df = df
                    refunds_key = fname
        
        if orders_df is None:
            return False
        
        # Must have at least Returns or Refunds
        if returns_df is None and refunds_df is None:
            return False
        
        print(f"  🛒 Ecommerce pattern detected: Orders='{orders_key}', Returns='{returns_key}', Refunds='{refunds_key}'")
        
        # Find OrderID column in each sheet
        def find_orderid_col(df):
            for c in df.columns:
                if 'orderid' in c.replace(' ', '').replace('_', '').lower() or c.lower() in ('orderid', 'order_id'):
                    return c
            return None
        
        # Find revenue/amount column
        def find_amount_col(df, keywords):
            for c in df.columns:
                cl = c.lower().replace(' ', '_')
                if any(k in cl for k in keywords) and pd.api.types.is_numeric_dtype(df[c]):
                    return c
            return None
        
        oid_col_orders = find_orderid_col(orders_df)
        rev_col = find_amount_col(orders_df, ['revenue', 'amount', 'total', 'sales', 'price'])
        
        if not oid_col_orders or not rev_col:
            return False
        
        # Step 1: Gross Revenue from Orders
        order_ids = set(orders_df[oid_col_orders].dropna().unique())
        gross_revenue = float(orders_df[rev_col].sum())
        total_orders = len(orders_df)
        
        # Step 2: Cross-validate Returns
        valid_refund_amount = 0.0
        valid_refund_count = 0
        invalid_return_records = []
        
        if returns_df is not None:
            oid_col_returns = find_orderid_col(returns_df)
            amt_col_returns = find_amount_col(returns_df, ['return', 'amount', 'refund', 'value'])
            
            if oid_col_returns and amt_col_returns:
                for _, row in returns_df.iterrows():
                    ret_oid = row[oid_col_returns]
                    ret_amt = float(row[amt_col_returns])
                    if ret_oid in order_ids:
                        valid_refund_amount += ret_amt
                        valid_refund_count += 1
                    else:
                        invalid_return_records.append({
                            'OrderID': str(ret_oid),
                            'Amount': ret_amt,
                            'Issue': 'Return recorded without matching order'
                        })
        
        # Step 3: Cross-validate Refunds (check against Orders too)
        refund_amount = 0.0
        refund_count = 0
        if refunds_df is not None:
            oid_col_refunds = find_orderid_col(refunds_df)
            amt_col_refunds = find_amount_col(refunds_df, ['refund', 'amount', 'value'])
            
            if oid_col_refunds and amt_col_refunds:
                for _, row in refunds_df.iterrows():
                    ref_oid = row[oid_col_refunds]
                    ref_amt = float(row[amt_col_refunds])
                    if ref_oid in order_ids:
                        refund_amount += ref_amt
                        refund_count += 1
        
        # Use the larger of valid_refund_amount and refund_amount for net revenue
        # (they should match if data is consistent; use refund sheet if available)
        actual_refund = refund_amount if refund_amount > 0 else valid_refund_amount
        
        net_revenue = gross_revenue - actual_refund
        return_rate = (actual_refund / gross_revenue * 100) if gross_revenue > 0 else 0.0
        
        # Determine completed vs refunded orders
        refunded_order_ids = set()
        if refunds_df is not None:
            oid_col_refunds = find_orderid_col(refunds_df)
            if oid_col_refunds:
                refunded_order_ids = set(refunds_df[oid_col_refunds].dropna().unique()) & order_ids
        elif returns_df is not None:
            oid_col_returns = find_orderid_col(returns_df)
            if oid_col_returns:
                refunded_order_ids = set(returns_df[oid_col_returns].dropna().unique()) & order_ids
        
        completed_orders = total_orders - len(refunded_order_ids)
        
        # Build per-order revenue data for charts
        per_order_revenue = []
        for _, row in orders_df.iterrows():
            per_order_revenue.append({
                'OrderID': str(row[oid_col_orders]),
                'Revenue': float(row[rev_col]),
                'Status': 'Refunded' if row[oid_col_orders] in refunded_order_ids else 'Completed'
            })
        
        self._ecommerce_mode = True
        self._ecommerce_data = {
            'gross_revenue': gross_revenue,
            'net_revenue': net_revenue,
            'refund_amount': actual_refund,
            'return_rate': return_rate,
            'total_orders': total_orders,
            'completed_orders': completed_orders,
            'refunded_orders': len(refunded_order_ids),
            'valid_refunds': refund_count if refund_count > 0 else valid_refund_count,
            'invalid_return_records': invalid_return_records,
            'per_order_revenue': per_order_revenue,
            'order_ids': order_ids,
            'refunded_order_ids': refunded_order_ids,
        }
        
        # Synthesize a PnL from ecommerce data
        self.pnl_df = pd.DataFrame([{
            'revenue': net_revenue,
            'cogs': 0.0,
            'gross_profit': net_revenue,
            'operating_expenses': 0.0,
            'net_profit': net_revenue,
            'month': pd.Period('2024-01', freq='M'),
        }])
        self._sales_only_mode = True
        
        # Flag invalid return records as discrepancies
        for inv in invalid_return_records:
            self.discrepancies.append({
                'type': 'INVALID_RETURN_RECORD',
                'order_id': inv['OrderID'],
                'amount': inv['Amount'],
                'message': f"Data integrity issue: Return record for OrderID {inv['OrderID']} ({get_currency_symbol()}{inv['Amount']:,.0f}) exists without a matching order",
                'severity': 'CRITICAL',
            })
        
        print(f"  ✅ Ecommerce metrics: Gross={gross_revenue:,.0f}, Refund={actual_refund:,.0f}, Net={net_revenue:,.0f}, ReturnRate={return_rate:.1f}%")
        print(f"     Orders={total_orders}, Completed={completed_orders}, Refunded={len(refunded_order_ids)}")
        print(f"     Valid Refunds={self._ecommerce_data['valid_refunds']}, Invalid Returns={len(invalid_return_records)}")
        if invalid_return_records:
            for inv in invalid_return_records:
                print(f"     🚨 INVALID: OrderID {inv['OrderID']} — {get_currency_symbol()}{inv['Amount']:,.0f} (no matching order)")
        
        return True

    def _load_datasets(self):
        """Load and standardize all datasets.
        
        Four-pass approach:
          0. Try ecommerce Orders/Returns/Refunds detection first.
          1. Try matching by filename/sheet-name keywords (sales, pnl, expense).
             Also detect vertical P&L format and pivot it.
          2. For any unmatched tabular file, inspect columns to infer its type.
          3. Classify remaining sheets as supplementary (department_revenue, balance_sheet, etc.)
        This ensures multi-sheet Excel files are fully processed.
        """
        # ── Pass 0: Ecommerce Orders/Returns/Refunds pattern ──
        if self._detect_ecommerce_pattern():
            return  # Ecommerce mode fully handled
        
        unclassified = []  # (filename, df) tuples for files that didn't match by name

        # ── Pass 1: filename-based detection ──
        for filename, file_data in self.parsed_data.items():
            if file_data.get('type') != 'tabular':
                continue
            
            df = file_data['data'].copy()
            fname_lower = filename.lower()
            
            if 'sales' in fname_lower and 'pnl' not in fname_lower and 'p&l' not in fname_lower:
                self.sales_df = self._prepare_timeseries(df)
            elif 'pnl' in fname_lower or 'p&l' in fname_lower or ('profit' in fname_lower and 'loss' in fname_lower):
                # Try vertical-pivot first
                pivoted = self._detect_and_pivot_vertical_pnl(df)
                if pivoted is not None:
                    self.pnl_df = self._prepare_pnl(pivoted)
                else:
                    self.pnl_df = self._prepare_pnl(df)
            elif 'expense' in fname_lower:
                self.expenses_df = self._prepare_timeseries(df)
            else:
                unclassified.append((filename, df))

        # ── Pass 2: column-based detection for unclassified files ──
        still_unclassified = []
        for filename, df in unclassified:
            cols_lower = set(c.lower() for c in df.columns)
            classified = False

            # Try ledger format (Date | Type | Value) — aggregate into PnL
            if not classified and self.pnl_df is None and len(df.columns) == 3:
                cols_map = {c.lower(): c for c in df.columns}
                d_col = cols_map.get('date')
                t_col = cols_map.get('type') or cols_map.get('category')
                v_col = cols_map.get('value') or cols_map.get('amount')
                
                if d_col and t_col and v_col and pd.api.types.is_numeric_dtype(df[v_col]):
                    types = set(df[t_col].str.strip().str.lower().unique())
                    S_TYPES = {'sales', 'revenue', 'income'}
                    C_TYPES = {'cogs', 'cost', 'cost of goods sold'}
                    R_TYPES = {'refund', 'return', 'credit note'}
                    
                    if types & S_TYPES:
                        total_sales = sum(float(r[v_col]) for _, r in df.iterrows() if str(r[t_col]).strip().lower() in S_TYPES)
                        total_cogs = sum(float(r[v_col]) for _, r in df.iterrows() if str(r[t_col]).strip().lower() in C_TYPES)
                        total_refunds = sum(abs(float(r[v_col])) for _, r in df.iterrows() if str(r[t_col]).strip().lower() in R_TYPES)
                        net_rev = total_sales - total_refunds
                        gp = net_rev - total_cogs
                        
                        ledger_pnl = pd.DataFrame([{
                            'revenue': net_rev,
                            'cogs': total_cogs,
                            'gross_profit': gp,
                            'operating_expenses': 0.0,
                            'net_profit': gp,
                        }])
                        self.pnl_df = self._prepare_pnl(ledger_pnl)
                        # Also keep as sales_df for trend queries
                        self.sales_df = self._prepare_timeseries(df)
                        print(f"  ℹ️ Ledger-detection: '{filename}' classified as Ledger→PnL (Rev={net_rev:,.0f}, COGS={total_cogs:,.0f}, GP={gp:,.0f})")
                        classified = True

            # Try vertical P&L pivot on ANY unclassified 2-col sheet
            if not classified and self.pnl_df is None:
                pivoted = self._detect_and_pivot_vertical_pnl(df)
                if pivoted is not None:
                    print(f"  ℹ️ Vertical-PnL-detection: '{filename}' classified as PnL data")
                    self.pnl_df = self._prepare_pnl(pivoted)
                    classified = True

            # PnL-like: has revenue AND (cogs or gross_profit or net_profit)
            if not classified and self.pnl_df is None:
                pnl_indicators = cols_lower & {'cogs', 'gross_profit', 'net_profit', 'operating_expenses'}
                if 'revenue' in cols_lower and len(pnl_indicators) >= 2:
                    print(f"  ℹ️ Column-detection: '{filename}' classified as PnL data")
                    self.pnl_df = self._prepare_pnl(df)
                    classified = True

            # Expenses-like: has amount/cost and category/department, prioritize over sales
            if not classified and self.expenses_df is None:
                has_amount = bool(cols_lower & {'amount', 'cost', 'expense', 'spending'})
                has_category = bool(cols_lower & {'expense_category', 'category', 'department'})
                has_explicit_revenue = bool(cols_lower & {'revenue', 'sales', 'turnover'})
                # Expense data: has amount + category, but NO explicit revenue/sales column
                if has_amount and has_category and not has_explicit_revenue:
                    print(f"  ℹ️ Column-detection: '{filename}' classified as Expenses data")
                    self.expenses_df = self._prepare_timeseries(df)
                    classified = True

            # Sales-like: has revenue and (date or order_id or product or quantity)
            if not classified and self.sales_df is None:
                has_revenue = bool(cols_lower & {'revenue', 'sales', 'turnover', 'amount', 'total'})
                has_sales_indicators = bool(cols_lower & {'date', 'order_id', 'product', 'quantity', 'region', 'category', 'customer'})
                if has_revenue and has_sales_indicators:
                    print(f"  ℹ️ Column-detection: '{filename}' classified as Sales data")
                    self.sales_df = self._prepare_timeseries(df)
                    classified = True

            if not classified:
                still_unclassified.append((filename, df))

        # ── Pass 3: Classify remaining sheets as supplementary ──
        for filename, df in still_unclassified:
            sup_type = self._classify_supplementary(filename, df)
            if sup_type:
                self.supplementary[sup_type] = {
                    'source': filename,
                    'data': df
                }
                print(f"  ℹ️ Supplementary: '{filename}' classified as {sup_type}")
            else:
                # Last resort: treat any file with a revenue-like column as generic sales
                if self.sales_df is None:
                    for col in df.columns:
                        if any(k in col.lower() for k in ['revenue', 'sales', 'income', 'turnover']):
                            print(f"  ℹ️ Fallback-detection: '{filename}' treated as generic revenue data")
                            self.sales_df = self._prepare_timeseries(df)
                            break
                    else:
                        print(f"  ⚠️ Could not classify '{filename}' — skipping for financial engine")
                else:
                    print(f"  ⚠️ Could not classify '{filename}' — skipping for financial engine")
        
        # ── Detect international / multi-currency mode ──
        self._international_mode = False
        self._international_data = {}
        for fname, fdata in self.parsed_data.items():
            fx_meta = None
            if isinstance(fdata, dict):
                fx_meta = fdata.get('currency_normalization') or \
                          fdata.get('cleaning_metadata', {}).get('fx_conversion')
            if fx_meta and fx_meta.get('conversion_applied'):
                self._international_mode = True
                self._international_data = fx_meta
                print(f"  ℹ️ International mode active: {fx_meta.get('currencies_detected')}")
                
                # Build region revenue from conversion details
                details = fx_meta.get('conversion_details', [])
                region_revenue = {}
                for d in details:
                    region = d.get('region', d.get('currency', 'Unknown'))
                    region_revenue[region] = d.get('inr_amount', 0)
                
                total_inr = fx_meta.get('total_revenue_inr', 0)
                self._international_data['region_revenue'] = region_revenue
                self._international_data['total_revenue_inr'] = total_inr
                
                # Synthesize a PnL from converted revenue
                if self.pnl_df is None:
                    import pandas as pd
                    pnl_row = {
                        'month': pd.Period('2024-01', freq='M'),
                        'revenue': total_inr,
                        'cogs': 0.0,
                        'gross_profit': total_inr,
                        'operating_expenses': 0.0,
                        'net_profit': total_inr,
                    }
                    self.pnl_df = pd.DataFrame([pnl_row])
                break
        
        # If PnL is missing but sales data exists, synthesize a basic PnL from sales
        if self.pnl_df is None and self.sales_df is not None:
            print("  ℹ️ No PnL data found – synthesizing from sales data")
            rev_col = self._find_revenue_col(self.sales_df)
            if rev_col:
                monthly = self.sales_df.groupby('month').agg(
                    revenue=(rev_col, 'sum')
                ).reset_index()
            else:
                # Fallback: sum all numeric columns as revenue
                num_cols = self.sales_df.select_dtypes(include='number').columns
                self.sales_df['__revenue__'] = self.sales_df[num_cols].sum(axis=1)
                monthly = self.sales_df.groupby('month').agg(
                    revenue=('__revenue__', 'sum')
                ).reset_index()
            monthly['cogs'] = 0.0
            monthly['gross_profit'] = monthly['revenue']
            monthly['operating_expenses'] = 0.0
            monthly['net_profit'] = monthly['revenue']
            self.pnl_df = monthly
            self._sales_only_mode = True
        # If PnL is missing but expense data exists, synthesize from expense data
        elif self.pnl_df is None and self.expenses_df is not None:
            print("  ℹ️ No PnL/Sales data found – synthesizing from expense data (expense-only mode)")
            self._expense_only_mode = True
            self._expense_data = self._build_expense_analysis(self.expenses_df)
            
            # Build a synthetic PnL from expense data
            exp_monthly = self._expense_data.get('monthly', {})
            if exp_monthly:
                rows = []
                for m_label, m_amt in exp_monthly.items():
                    rows.append({
                        'revenue': 0.0,
                        'cogs': 0.0,
                        'gross_profit': 0.0,
                        'operating_expenses': m_amt,
                        'net_profit': -m_amt,
                        'month': pd.Period(self._month_abbr_to_period(m_label), freq='M'),
                    })
                self.pnl_df = pd.DataFrame(rows).sort_values('month').reset_index(drop=True)
            else:
                total_exp = self._expense_data.get('total_expense', 0)
                self.pnl_df = pd.DataFrame([{
                    'revenue': 0.0, 'cogs': 0.0, 'gross_profit': 0.0,
                    'operating_expenses': total_exp, 'net_profit': -total_exp,
                    'month': pd.Period('2024-01', freq='M'),
                }])
        else:
            self._sales_only_mode = getattr(self, '_sales_only_mode', False)
        
        if not hasattr(self, '_expense_only_mode'):
            self._expense_only_mode = False
            self._expense_data = {}

        # Debug print
        print(f"  Dataset classification summary:")
        print(f"    PnL:        {'✅' if self.pnl_df is not None else '❌'}")
        print(f"    Sales:      {'✅' if self.sales_df is not None else '❌'}")
        print(f"    Expenses:   {'✅' if self.expenses_df is not None else '❌'}")
        print(f"    Expense-only mode: {getattr(self, '_expense_only_mode', False)}")
        print(f"    Supp. data: {list(self.supplementary.keys()) if self.supplementary else 'None'}")
        if self.pnl_df is not None:
            print(f"    PnL columns: {list(self.pnl_df.columns)}")

    # ── Date / period helpers ──
    def _find_date_col(self, df):
        """Find the best date-like column in a DataFrame."""
        for col in df.columns:
            if col.lower() in ('date', 'month', 'period', 'time', 'timestamp', 'day'):
                return col
        # Try to find any column that parses as dates
        for col in df.columns:
            if df[col].dtype == 'object':
                try:
                    pd.to_datetime(df[col].head(5))
                    return col
                except Exception:
                    pass
        return None

    def _find_revenue_col(self, df):
        """Find the best revenue-like column in a DataFrame."""
        # Priority order: most specific first
        priority_keywords = [
            'final_invoice', 'final invoice', 'invoice_amount', 'invoice amount',
            'revenue', 'total_sales', 'total sales', 'net_sales', 'net sales',
            'sales_amount', 'sales amount', 'turnover',
            'subtotal', 'sub_total', 'sub total',
            'amount_after', 'amount after',
            'income', 'sales', 'amount', 'total', 'final',
        ]
        col_lower_map = {col.lower().strip(): col for col in df.columns}
        for kw in priority_keywords:
            for col_lower, col_original in col_lower_map.items():
                if kw in col_lower and pd.api.types.is_numeric_dtype(df[col_original]):
                    return col_original
        return None

    def _prepare_timeseries(self, df):
        """Add a 'month' period column from whatever date column exists."""
        date_col = self._find_date_col(df)
        if date_col:
            # First try: check if the column has month abbreviations (Jan, Feb, Mar, etc.)
            sample_vals = df[date_col].dropna().head(5).astype(str).str.strip().str.lower()
            abbr_match = all(v in self._MONTH_ABBR for v in sample_vals)
            if abbr_match:
                # Map abbreviations to periods
                df['month'] = df[date_col].apply(
                    lambda x: pd.Period(self._month_abbr_to_period(str(x).strip()), freq='M')
                )
            else:
                try:
                    df[date_col] = pd.to_datetime(df[date_col])
                    df['month'] = df[date_col].dt.to_period('M')
                except Exception:
                    df['month'] = pd.Period('2024-01', freq='M')  # Fallback single period
        else:
            df['month'] = pd.Period('2024-01', freq='M')  # No date col found
        return df

    _MONTH_ABBR = {
        'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
        'may': '05', 'jun': '06', 'jul': '07', 'aug': '08',
        'sep': '09', 'oct': '10', 'nov': '11', 'dec': '12',
        'january': '01', 'february': '02', 'march': '03', 'april': '04',
        'june': '06', 'july': '07', 'august': '08', 'september': '09',
        'october': '10', 'november': '11', 'december': '12',
    }

    def _month_abbr_to_period(self, month_str: str) -> str:
        """Convert a month abbreviation like 'Jan' to a period string like '2024-01'."""
        m = str(month_str).strip().lower()
        num = self._MONTH_ABBR.get(m)
        if num:
            return f'2024-{num}'
        # Try parsing with pandas
        try:
            return pd.to_datetime(month_str).strftime('%Y-%m')
        except Exception:
            return '2024-01'

    def _build_expense_analysis(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze expense data: total, monthly breakdown, anomalies, categories.
        
        Handles datasets with Month/Category/Amount columns.
        """
        result = {}
        
        # Find columns — prefer ORIGINAL column names (e.g. 'Month') over generated periods
        cols_lower = {c.lower(): c for c in df.columns}
        # For month column, prefer the original (not period-generated 'month')
        month_col = None
        for c in df.columns:
            if c.lower() in ('month', 'period', 'date') and c != 'month':  # Skip the period-generated column
                month_col = c
                break
        if not month_col:
            month_col = cols_lower.get('month') or cols_lower.get('period') or cols_lower.get('date')
        cat_col = cols_lower.get('category') or cols_lower.get('expense_category') or cols_lower.get('department')
        amt_col = cols_lower.get('amount') or cols_lower.get('cost') or cols_lower.get('expense') or cols_lower.get('spending') or cols_lower.get('revenue')
        
        if not amt_col:
            # Try any numeric column
            for c in df.columns:
                if pd.api.types.is_numeric_dtype(df[c]):
                    amt_col = c
                    break
        
        if not amt_col:
            return {'error': 'No amount column found in expense data'}
        
        total_expense = float(df[amt_col].sum())
        result['total_expense'] = total_expense
        result['row_count'] = len(df)
        
        # Monthly breakdown
        if month_col:
            monthly = {}
            for _, row in df.iterrows():
                m = str(row[month_col]).strip()
                monthly[m] = monthly.get(m, 0) + float(row[amt_col])
            result['monthly'] = monthly
            result['month_count'] = len(monthly)
            result['avg_monthly_expense'] = total_expense / len(monthly) if monthly else 0
            
            # Find highest month
            if monthly:
                highest_month = max(monthly, key=monthly.get)
                result['highest_month'] = highest_month
                result['highest_month_amount'] = monthly[highest_month]
            
            # Anomaly detection: compare each month to average of OTHER months
            if len(monthly) >= 3:
                anomalies = []
                month_keys = list(monthly.keys())
                for m_key in month_keys:
                    other_vals = [v for k, v in monthly.items() if k != m_key]
                    other_avg = sum(other_vals) / len(other_vals) if other_vals else 0
                    if other_avg > 0:
                        ratio = monthly[m_key] / other_avg
                        if ratio >= 2.0:  # 2× or more = anomaly
                            pct_increase = (ratio - 1) * 100
                            anomalies.append({
                                'month': m_key,
                                'amount': monthly[m_key],
                                'avg_others': other_avg,
                                'ratio': ratio,
                                'pct_increase': pct_increase,
                                'message': f"{m_key} expense (Rs{monthly[m_key]:,.0f}) is {ratio:.1f}x higher than average (Rs{other_avg:,.0f}) — +{pct_increase:.0f}%"
                            })
                result['anomalies'] = anomalies
        
        # Category analysis (after normalization by file_loader)
        if cat_col:
            cat_totals = df.groupby(cat_col)[amt_col].sum().to_dict()
            result['categories'] = cat_totals
            result['unique_categories'] = len(cat_totals)
        
        # Get category normalization metadata from cleaning
        cleaning_meta = {}
        for fname, fdata in self.parsed_data.items():
            if fdata.get('cleaning_metadata'):
                cleaning_meta = fdata['cleaning_metadata']
                break
        
        cat_norm = cleaning_meta.get('category_normalization', {})
        if cat_norm:
            result['raw_category_count'] = cat_norm.get('raw_count', 0)
            result['normalized_category_count'] = cat_norm.get('normalized_count', 0)
            result['category_mapping'] = cat_norm.get('mapping', {})
        
        print(f"  Expense analysis: Total={total_expense:,.0f}, Months={result.get('month_count', 0)}, Avg={result.get('avg_monthly_expense', 0):,.0f}")
        if result.get('anomalies'):
            for a in result['anomalies']:
                print(f"    🚨 ANOMALY: {a['message']}")
        if cat_norm:
            print(f"    📊 Categories: {result.get('raw_category_count', 0)} raw → {result.get('normalized_category_count', 0)} normalized")
        
        return result

    def _prepare_pnl(self, df):
        """Prepare PnL DataFrame — find month column and standardize."""
        date_col = self._find_date_col(df)
        if date_col:
            try:
                df[date_col] = pd.to_datetime(df[date_col])
                df['month'] = df[date_col].dt.to_period('M')
            except Exception:
                df['month'] = pd.Period('2024-01', freq='M')
        else:
            df['month'] = pd.Period('2024-01', freq='M')
        return df
    
    def _validate_datasets(self):
        """Validate data integrity and cross-dataset consistency"""
        if self.pnl_df is None:
            self.validation_results.append({
                'type': 'WARNING',
                'message': 'PnL data is missing - analysis will be limited'
            })
            return
        
        # Skip PnL internal validation when running in synthetic/sales-only mode
        if getattr(self, '_sales_only_mode', False):
            return
        
        # Validate PnL internal consistency (only if expected cols exist)
        pnl_cols = set(self.pnl_df.columns)
        if {'revenue', 'cogs', 'gross_profit', 'operating_expenses', 'net_profit'}.issubset(pnl_cols):
            try:
                for idx, row in self.pnl_df.iterrows():
                    expected_gp = row['revenue'] - row['cogs']
                    if abs(row['gross_profit'] - expected_gp) > 0.01:
                        self.validation_results.append({
                            'type': 'WARNING',
                            'month': str(row.get('month', 'N/A')),
                            'message': f"Gross profit calculation mismatch"
                        })
                    else:
                        self.validation_results.append({
                            'type': 'OK',
                            'message': f"Revenue – COGS = Gross Profit: {row['revenue']:,.0f} – {row['cogs']:,.0f} = {row['gross_profit']:,.0f} ✅"
                        })
                    expected_np = row['gross_profit'] - row['operating_expenses']
                    if abs(row['net_profit'] - expected_np) > 0.01:
                        self.validation_results.append({
                            'type': 'WARNING',
                            'month': str(row.get('month', 'N/A')),
                            'message': f"Net profit calculation mismatch"
                        })
                    else:
                        self.validation_results.append({
                            'type': 'OK',
                            'message': f"Gross Profit – OpEx = Net Profit: {row['gross_profit']:,.0f} – {row['operating_expenses']:,.0f} = {row['net_profit']:,.0f} ✅"
                        })
            except Exception as e:
                print(f"  ⚠️ PnL validation skipped: {e}")
        
        # Cross-validate Sales vs PnL revenue
        if self.sales_df is not None:
            try:
                self._validate_revenue_consistency()
            except Exception as e:
                print(f"  ⚠️ Revenue consistency check skipped: {e}")
        
        # Validate expenses vs PnL operating expenses
        if self.expenses_df is not None:
            try:
                self._validate_expense_consistency()
            except Exception as e:
                print(f"  ⚠️ Expense consistency check skipped: {e}")

        # ── Cross-validate Department Revenue vs PnL Revenue ──
        if 'department_revenue' in self.supplementary:
            try:
                self._validate_department_revenue()
            except Exception as e:
                print(f"  ⚠️ Department revenue validation skipped: {e}")
    
    def _validate_department_revenue(self):
        """Cross-validate department-level revenue totals against PnL revenue."""
        if 'revenue' not in self.pnl_df.columns:
            return
        dept_info = self.supplementary['department_revenue']
        dept_df = dept_info['data']

        # Find the numeric revenue column in department data
        rev_col = None
        for col in dept_df.columns:
            if pd.api.types.is_numeric_dtype(dept_df[col]):
                if any(k in col.lower() for k in ['revenue', 'sales', 'amount', 'value', 'lakhs']):
                    rev_col = col
                    break
        if rev_col is None:
            # Fallback: use the first numeric column
            num_cols = dept_df.select_dtypes(include='number').columns
            if len(num_cols) > 0:
                rev_col = num_cols[0]
            else:
                return

        dept_total = float(dept_df[rev_col].sum())
        pnl_total = float(self.pnl_df['revenue'].sum())

        if pnl_total == 0:
            return

        diff = abs(pnl_total - dept_total)
        diff_pct = (diff / pnl_total) * 100

        print(f"  📊 Department Revenue: {dept_total:,.0f} vs PnL Revenue: {pnl_total:,.0f} (diff: {diff_pct:.1f}%)")

        self.discrepancies.append({
            'type': 'DEPARTMENT_REVENUE_MISMATCH',
            'pnl_revenue': pnl_total,
            'department_revenue': dept_total,
            'difference': float(diff),
            'difference_pct': float(diff_pct),
            'source': dept_info['source'],
            'severity': 'HIGH' if diff_pct > 5 else 'LOW',
            'message': (
                f"Revenue mismatch detected between department-level and P&L figures "
                f"({diff_pct:.1f}% variance). Department total: {dept_total:,.0f}, "
                f"P&L total: {pnl_total:,.0f}, Difference: {diff:,.0f}"
            ),
            'possible_causes': [
                'Department revenue not capturing all revenue streams',
                'Inter-departmental transfers not reflected',
                'Timing differences in revenue recognition',
                'Consolidation adjustments at company level'
            ]
        })

    def _validate_revenue_consistency(self):
        """Compare sales revenue with PnL revenue"""
        rev_col = self._find_revenue_col(self.sales_df)
        if not rev_col or 'revenue' not in self.pnl_df.columns:
            return
        sales_monthly = self.sales_df.groupby('month')[rev_col].sum()
        
        for month in self.pnl_df['month']:
            pnl_revenue = self.pnl_df[self.pnl_df['month'] == month]['revenue'].iloc[0]
            
            if month in sales_monthly.index:
                sales_revenue = sales_monthly[month]
                diff = abs(pnl_revenue - sales_revenue)
                diff_pct = (diff / pnl_revenue * 100) if pnl_revenue > 0 else 0
                
                if diff_pct > 5:  # More than 5% difference
                    self.discrepancies.append({
                        'type': 'REVENUE_MISMATCH',
                        'month': str(month),
                        'pnl_revenue': float(pnl_revenue),
                        'sales_revenue': float(sales_revenue),
                        'difference': float(diff),
                        'difference_pct': float(diff_pct),
                        'possible_causes': [
                            'Returns or refunds not reflected in sales data',
                            'Timing difference in revenue recognition',
                            'Data aggregation method mismatch',
                            'Accrual vs cash basis accounting'
                        ]
                    })
    
    def _validate_expense_consistency(self):
        """Compare detailed expenses with PnL operating expenses"""
        if 'amount' not in self.expenses_df.columns or 'operating_expenses' not in self.pnl_df.columns:
            return
        expenses_monthly = self.expenses_df.groupby('month')['amount'].sum()
        
        for month in self.pnl_df['month']:
            pnl_opex = self.pnl_df[self.pnl_df['month'] == month]['operating_expenses'].iloc[0]
            
            if month in expenses_monthly.index:
                detailed_expenses = expenses_monthly[month]
                diff = abs(pnl_opex - detailed_expenses)
                diff_pct = (diff / pnl_opex * 100) if pnl_opex > 0 else 0
                
                if diff_pct > 5:
                    self.discrepancies.append({
                        'type': 'EXPENSE_MISMATCH',
                        'month': str(month),
                        'pnl_opex': float(pnl_opex),
                        'detailed_expenses': float(detailed_expenses),
                        'difference': float(diff),
                        'difference_pct': float(diff_pct)
                    })
    
    def get_total_revenue(self) -> Dict[str, Any]:
        """Calculate total revenue with source validation"""
        # ── Expense-only mode: no revenue data ──
        if getattr(self, '_expense_only_mode', False):
            return {'value': 0, 'error': 'Expense-only dataset — no revenue data'}
        
        # ── International mode: return FX-converted revenue ──
        if getattr(self, '_international_mode', False):
            intl = self._international_data
            total_inr = intl.get('total_revenue_inr', 0)
            currencies = intl.get('currencies_detected', [])
            fx_rates = intl.get('fx_rates', {})
            return {
                'value': float(total_inr),
                'formatted': self._format_currency(total_inr),
                'metric': 'Total Revenue (INR)',
                'source': 'International sales data (FX normalized)',
                'fx_conversion': True,
                'currencies': currencies,
                'fx_rates': fx_rates,
            }
        
        # ── Ecommerce mode: return ecommerce-specific revenue data ──
        if self._ecommerce_mode:
            ecom = self._ecommerce_data
            return {
                'value': float(ecom['net_revenue']),
                'source': 'Ecommerce Orders/Returns/Refunds data',
                'formatted': f"{get_currency_symbol()}{ecom['net_revenue']:,.0f}",
                'metric': 'Net Revenue',
                'ecommerce': {
                    'gross_revenue': ecom['gross_revenue'],
                    'gross_revenue_formatted': f"{get_currency_symbol()}{ecom['gross_revenue']:,.0f}",
                    'refund_amount': ecom['refund_amount'],
                    'refund_amount_formatted': f"{get_currency_symbol()}{ecom['refund_amount']:,.0f}",
                    'net_revenue': ecom['net_revenue'],
                    'net_revenue_formatted': f"{get_currency_symbol()}{ecom['net_revenue']:,.0f}",
                    'return_rate': ecom['return_rate'],
                    'return_rate_formatted': f"{ecom['return_rate']:.1f}%",
                    'total_orders': ecom['total_orders'],
                    'completed_orders': ecom['completed_orders'],
                    'refunded_orders': ecom['refunded_orders'],
                    'valid_refunds': ecom['valid_refunds'],
                    'invalid_return_records': len(ecom['invalid_return_records']),
                }
            }
        
        if self.pnl_df is None:
            return {'error': 'No revenue data available'}
        
        pnl_total = self.pnl_df['revenue'].sum()
        source_label = 'Sales data (aggregated)' if getattr(self, '_sales_only_mode', False) else 'PnL data (official financial reporting)'
        
        result = {
            'value': float(pnl_total),
            'source': source_label,
            'formatted': self._format_currency(pnl_total),
            'metric': 'Total Revenue'
        }
        
        # Cross-validate with sales if available (skip if in sales-only mode)
        if self.sales_df is not None and not getattr(self, '_sales_only_mode', False):
            rev_col = self._find_revenue_col(self.sales_df)
            if rev_col:
                sales_total = self.sales_df[rev_col].sum()
            else:
                sales_total = 0
            sales_diff = abs(pnl_total - sales_total)
            sales_diff_pct = (sales_diff / pnl_total * 100) if pnl_total > 0 else 0
            
            result['validation'] = {
                'sales_revenue': float(sales_total),
                'difference': float(sales_diff),
                'difference_pct': float(sales_diff_pct),
                'status': 'CONSISTENT' if sales_diff_pct < 5 else 'DISCREPANCY_DETECTED'
            }
            
            if sales_diff_pct >= 5:
                result['discrepancy_note'] = f"Sales data shows {self._format_currency(sales_total)}, difference of {self._format_currency(sales_diff)} ({sales_diff_pct:.1f}%)"
        
        # Cross-validate with department revenue if available
        if 'department_revenue' in self.supplementary:
            dept_disc = next((d for d in self.discrepancies if d.get('type') == 'DEPARTMENT_REVENUE_MISMATCH'), None)
            if dept_disc:
                result['department_validation'] = {
                    'department_total': dept_disc['department_revenue'],
                    'difference': dept_disc['difference'],
                    'difference_pct': dept_disc['difference_pct'],
                    'status': 'DISCREPANCY_DETECTED' if dept_disc['difference_pct'] > 1 else 'CONSISTENT',
                    'note': dept_disc['message']
                }
        
        return result
    
    def get_total_cost(self) -> Dict[str, Any]:
        """Calculate total cost with breakdown"""
        if getattr(self, '_expense_only_mode', False):
            return {'value': 0, 'error': 'Expense-only dataset — use Total Expenses instead'}
        if getattr(self, '_international_mode', False):
            return {'value': 0, 'error': 'International revenue data — cost data not available'}
        if self.pnl_df is None:
            return {'error': 'No cost data available'}
        if getattr(self, '_sales_only_mode', False):
            return {'error': 'Cost data not available – only sales data uploaded'}
        
        total_cogs = self.pnl_df['cogs'].sum()
        total_opex = self.pnl_df['operating_expenses'].sum()
        total_cost = total_cogs + total_opex
        
        return {
            'value': float(total_cost),
            'formatted': self._format_currency(total_cost),
            'metric': 'Total Cost',
            'breakdown': {
                'cogs': {
                    'value': float(total_cogs),
                    'formatted': self._format_currency(total_cogs),
                    'percentage': float(total_cogs / total_cost * 100) if total_cost > 0 else 0
                },
                'operating_expenses': {
                    'value': float(total_opex),
                    'formatted': self._format_currency(total_opex),
                    'percentage': float(total_opex / total_cost * 100) if total_cost > 0 else 0
                }
            },
            'definition': 'Cost = COGS + Operating Expenses',
            'source': 'PnL data'
        }
    
    def get_total_profit(self) -> Dict[str, Any]:
        """Calculate total profit with margin"""
        if getattr(self, '_expense_only_mode', False):
            return {'value': 0, 'error': 'Expense-only dataset — no profit data'}
        if getattr(self, '_international_mode', False):
            return {'value': 0, 'error': 'International revenue data — cost/profit not available'}
        if self.pnl_df is None:
            return {'error': 'No profit data available'}
        if getattr(self, '_sales_only_mode', False):
            return {'error': 'Profit data not available – only sales data uploaded'}
        
        total_profit = self.pnl_df['net_profit'].sum()
        total_revenue = self.pnl_df['revenue'].sum()
        margin = (total_profit / total_revenue * 100) if total_revenue > 0 else 0
        
        return {
            'value': float(total_profit),
            'formatted': self._format_currency(total_profit),
            'metric': 'Total Net Profit',
            'margin': {
                'value': float(margin),
                'formatted': f"{margin:.1f}%"
            },
            'formula': 'Net Profit = Revenue - COGS - Operating Expenses',
            'source': 'PnL data',
            'status': 'PROFITABLE' if total_profit >= 0 else 'LOSS_MAKING'
        }
    
    def get_profit_margin(self) -> Dict[str, Any]:
        """Calculate overall profit margin"""
        if getattr(self, '_expense_only_mode', False):
            return {'value': 0, 'error': 'Expense-only dataset — no margin data'}
        if getattr(self, '_international_mode', False):
            return {'value': 0, 'error': 'International revenue data — margin not available'}
        if self.pnl_df is None:
            return {'error': 'No margin data available'}
        if getattr(self, '_sales_only_mode', False):
            return {'error': 'Margin data not available – only sales data uploaded'}
        
        total_profit = self.pnl_df['net_profit'].sum()
        total_revenue = self.pnl_df['revenue'].sum()
        margin = (total_profit / total_revenue * 100) if total_revenue > 0 else 0
        
        # Determine health status
        if margin >= 20:
            health = 'EXCELLENT'
            interpretation = 'Strong profitability with healthy margins'
        elif margin >= 10:
            health = 'GOOD'
            interpretation = 'Healthy margin for sustainable operations'
        elif margin >= 5:
            health = 'MODERATE'
            interpretation = 'Acceptable margin but limited buffer for cost increases'
        elif margin > 0:
            health = 'LOW'
            interpretation = 'Thin margins - vulnerable to cost fluctuations'
        else:
            health = 'NEGATIVE'
            interpretation = 'Operating at a loss - immediate action required'
        
        return {
            'value': float(margin),
            'formatted': f"{margin:.1f}%",
            'metric': 'Profit Margin',
            'formula': 'Net Profit / Revenue × 100',
            'health': health,
            'interpretation': interpretation,
            'source': 'PnL data'
        }
    
    def get_monthly_trend(self, metric: str) -> Dict[str, Any]:
        """Get monthly trend for any metric"""
        if self.pnl_df is None:
            return {'error': 'No trend data available'}
        if metric not in self.pnl_df.columns:
            return {'error': f'Metric {metric} not found in available data'}
        
        df = self.pnl_df.copy()
        df = df.sort_values('month')
        
        periods = [str(m) for m in df['month']]
        values = df[metric].tolist()
        
        # Calculate trend
        if len(values) > 1:
            first_val = values[0]
            last_val = values[-1]
            change = last_val - first_val
            change_pct = (change / first_val * 100) if first_val != 0 else 0
            
            if change_pct > 10:
                trend = 'INCREASING'
            elif change_pct < -10:
                trend = 'DECREASING'
            else:
                trend = 'STABLE'
        else:
            trend = 'INSUFFICIENT_DATA'
            change_pct = 0
        
        return {
            'metric': metric.replace('_', ' ').title(),
            'periods': periods,
            'values': [float(v) for v in values],
            'formatted_values': [self._format_currency(v) for v in values],
            'trend': trend,
            'change_pct': float(change_pct),
            'source': 'PnL data',
            'note': 'Only months with available data are shown'
        }
    
    # ══════════════════════════════════════════════════════════════
    #  PERIOD-OVER-PERIOD COMPARISON  (YoY / QoQ / MoM)
    # ══════════════════════════════════════════════════════════════

    def get_period_comparison(self) -> Dict[str, Any]:
        """
        Compare financial metrics across time periods.

        Auto-detects the best comparison granularity:
          • YoY  (Year-over-Year)   — if data spans 2+ years
          • QoQ  (Quarter-over-Quarter) — if data spans 2+ quarters in same year
          • MoM  (Month-over-Month) — if data has 2+ months

        Returns growth rates for: Revenue, Net Profit, COGS,
        Operating Expenses, and Profit Margin shift.

        All calculations are deterministic (Pandas) — no LLM math.
        """
        result = {
            'available': False,
            'comparison_type': None,
            'periods': [],
            'metrics': {},
            'insights': [],
        }

        # ── Try P&L data first (has revenue + cost + profit) ──
        if self.pnl_df is not None and len(self.pnl_df) >= 2:
            df = self.pnl_df.copy()
            if 'month' in df.columns:
                try:
                    df['month'] = pd.to_datetime(df['month'])
                except Exception:
                    pass
                
                if pd.api.types.is_datetime64_any_dtype(df['month']):
                    return self._compute_pnl_period_comparison(df)

        # ── Fallback: Try sales data (revenue-only or transaction data) ──
        if self.sales_df is not None and len(self.sales_df) >= 2:
            date_col = self._find_date_col(self.sales_df)
            rev_col = self._find_revenue_col(self.sales_df)
            if date_col and rev_col:
                df = self.sales_df.copy()
                try:
                    df[date_col] = pd.to_datetime(df[date_col])
                except Exception:
                    return result
                return self._compute_sales_period_comparison(df, date_col, rev_col)

        return result

    def _compute_pnl_period_comparison(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Compute period comparison for P&L data with full metrics."""
        result = {
            'available': False,
            'comparison_type': None,
            'periods': [],
            'metrics': {},
            'insights': [],
        }

        df['_year'] = df['month'].dt.year
        df['_quarter'] = df['month'].dt.quarter
        df['_month_num'] = df['month'].dt.month

        # Determine available metrics
        available_metrics = []
        for metric in ['revenue', 'net_profit', 'cogs', 'operating_expenses', 'gross_profit']:
            if metric in df.columns and df[metric].notna().any():
                available_metrics.append(metric)

        if not available_metrics:
            return result

        # ── Determine comparison type ──
        unique_years = sorted(df['_year'].unique())
        
        if len(unique_years) >= 2:
            # YoY comparison — aggregate by year
            comparison_type = 'YoY'
            grouped = df.groupby('_year')[available_metrics].sum()
            period_labels = [str(y) for y in grouped.index]
        else:
            unique_quarters = sorted(df['_quarter'].unique())
            if len(unique_quarters) >= 2:
                # QoQ comparison
                comparison_type = 'QoQ'
                grouped = df.groupby('_quarter')[available_metrics].sum()
                period_labels = [f"Q{int(q)} {unique_years[0]}" for q in grouped.index]
            else:
                # MoM comparison
                comparison_type = 'MoM'
                month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                               'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                grouped = df.groupby('_month_num')[available_metrics].sum()
                period_labels = [
                    f"{month_names[int(m)-1]} {unique_years[0]}" 
                    for m in grouped.index
                ]

        if len(grouped) < 2:
            return result

        result['available'] = True
        result['comparison_type'] = comparison_type
        result['periods'] = period_labels

        # ── Compute growth rates for each metric ──
        current = grouped.iloc[-1]
        previous = grouped.iloc[-2]

        friendly_names = {
            'revenue': 'Revenue',
            'net_profit': 'Net Profit',
            'cogs': 'COGS',
            'operating_expenses': 'Operating Expenses',
            'gross_profit': 'Gross Profit',
        }

        for metric in available_metrics:
            curr_val = float(current[metric])
            prev_val = float(previous[metric])
            change = curr_val - prev_val
            pct_change = (change / abs(prev_val) * 100) if prev_val != 0 else 0.0

            direction = 'up' if pct_change > 0 else ('down' if pct_change < 0 else 'flat')
            
            result['metrics'][metric] = {
                'name': friendly_names.get(metric, metric.replace('_', ' ').title()),
                'current_value': curr_val,
                'previous_value': prev_val,
                'current_formatted': self._format_currency(curr_val),
                'previous_formatted': self._format_currency(prev_val),
                'change': change,
                'change_formatted': self._format_currency(change),
                'change_pct': round(pct_change, 2),
                'direction': direction,
            }

        # ── Profit Margin shift ──
        if 'revenue' in available_metrics and 'net_profit' in available_metrics:
            curr_rev = float(current['revenue'])
            prev_rev = float(previous['revenue'])
            curr_profit = float(current['net_profit'])
            prev_profit = float(previous['net_profit'])

            curr_margin = (curr_profit / curr_rev * 100) if curr_rev != 0 else 0
            prev_margin = (prev_profit / prev_rev * 100) if prev_rev != 0 else 0
            margin_shift = curr_margin - prev_margin

            result['metrics']['profit_margin'] = {
                'name': 'Profit Margin',
                'current_value': round(curr_margin, 2),
                'previous_value': round(prev_margin, 2),
                'current_formatted': f"{curr_margin:.1f}%",
                'previous_formatted': f"{prev_margin:.1f}%",
                'change': round(margin_shift, 2),
                'change_formatted': f"{margin_shift:+.1f}pp",
                'change_pct': round(margin_shift, 2),
                'direction': 'up' if margin_shift > 0 else ('down' if margin_shift < 0 else 'flat'),
                'is_percentage': True,
            }

        # ── Generate human-readable insights ──
        result['insights'] = self._generate_comparison_insights(result, comparison_type)

        # ── Multi-period trend (all periods, not just current vs previous) ──
        all_periods_data = []
        for i, label in enumerate(period_labels):
            period_data = {'period': label}
            for metric in available_metrics:
                period_data[metric] = float(grouped.iloc[i][metric])
            all_periods_data.append(period_data)
        result['all_periods'] = all_periods_data

        return result

    def _compute_sales_period_comparison(self, df: pd.DataFrame, 
                                         date_col: str, rev_col: str) -> Dict[str, Any]:
        """Compute period comparison for sales/transaction data (revenue only)."""
        result = {
            'available': False,
            'comparison_type': None,
            'periods': [],
            'metrics': {},
            'insights': [],
        }

        df['_year'] = df[date_col].dt.year
        df['_quarter'] = df[date_col].dt.quarter
        df['_month_num'] = df[date_col].dt.month

        unique_years = sorted(df['_year'].unique())

        if len(unique_years) >= 2:
            comparison_type = 'YoY'
            rev_grouped = df.groupby('_year')[rev_col].sum()
            count_grouped = df.groupby('_year').size()
            period_labels = [str(y) for y in rev_grouped.index]
        else:
            unique_quarters = sorted(df['_quarter'].unique())
            if len(unique_quarters) >= 2:
                comparison_type = 'QoQ'
                rev_grouped = df.groupby('_quarter')[rev_col].sum()
                count_grouped = df.groupby('_quarter').size()
                period_labels = [f"Q{int(q)} {unique_years[0]}" for q in rev_grouped.index]
            else:
                comparison_type = 'MoM'
                month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                               'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                rev_grouped = df.groupby('_month_num')[rev_col].sum()
                count_grouped = df.groupby('_month_num').size()
                period_labels = [
                    f"{month_names[int(m)-1]} {unique_years[0]}" 
                    for m in rev_grouped.index
                ]

        if len(rev_grouped) < 2:
            return result

        result['available'] = True
        result['comparison_type'] = comparison_type
        result['periods'] = period_labels

        # Revenue growth
        curr_rev = float(rev_grouped.iloc[-1])
        prev_rev = float(rev_grouped.iloc[-2])
        rev_change = curr_rev - prev_rev
        rev_pct = (rev_change / abs(prev_rev) * 100) if prev_rev != 0 else 0

        result['metrics']['revenue'] = {
            'name': 'Revenue',
            'current_value': curr_rev,
            'previous_value': prev_rev,
            'current_formatted': self._format_currency(curr_rev),
            'previous_formatted': self._format_currency(prev_rev),
            'change': rev_change,
            'change_formatted': self._format_currency(rev_change),
            'change_pct': round(rev_pct, 2),
            'direction': 'up' if rev_pct > 0 else ('down' if rev_pct < 0 else 'flat'),
        }

        # Transaction count change
        curr_count = int(count_grouped.iloc[-1])
        prev_count = int(count_grouped.iloc[-2])
        count_change = curr_count - prev_count
        count_pct = (count_change / prev_count * 100) if prev_count != 0 else 0

        result['metrics']['transaction_count'] = {
            'name': 'Transaction Count',
            'current_value': curr_count,
            'previous_value': prev_count,
            'current_formatted': f"{curr_count:,}",
            'previous_formatted': f"{prev_count:,}",
            'change': count_change,
            'change_formatted': f"{count_change:+,}",
            'change_pct': round(count_pct, 2),
            'direction': 'up' if count_pct > 0 else ('down' if count_pct < 0 else 'flat'),
        }

        # Average transaction value
        curr_avg = curr_rev / curr_count if curr_count > 0 else 0
        prev_avg = prev_rev / prev_count if prev_count > 0 else 0
        avg_change_pct = ((curr_avg - prev_avg) / prev_avg * 100) if prev_avg != 0 else 0

        result['metrics']['avg_transaction_value'] = {
            'name': 'Avg Transaction Value',
            'current_value': curr_avg,
            'previous_value': prev_avg,
            'current_formatted': self._format_currency(curr_avg),
            'previous_formatted': self._format_currency(prev_avg),
            'change': curr_avg - prev_avg,
            'change_formatted': self._format_currency(curr_avg - prev_avg),
            'change_pct': round(avg_change_pct, 2),
            'direction': 'up' if avg_change_pct > 0 else ('down' if avg_change_pct < 0 else 'flat'),
        }

        # All periods data
        all_periods_data = []
        for i, label in enumerate(period_labels):
            all_periods_data.append({
                'period': label,
                'revenue': float(rev_grouped.iloc[i]),
                'transactions': int(count_grouped.iloc[i]),
            })
        result['all_periods'] = all_periods_data

        result['insights'] = self._generate_comparison_insights(result, comparison_type)
        return result

    def _generate_comparison_insights(self, comparison: Dict[str, Any], 
                                      comp_type: str) -> List[str]:
        """Generate human-readable insights from period comparison data."""
        insights = []
        metrics = comparison.get('metrics', {})
        periods = comparison.get('periods', [])

        if len(periods) < 2:
            return insights

        period_label = {
            'YoY': 'year-over-year',
            'QoQ': 'quarter-over-quarter', 
            'MoM': 'month-over-month',
        }.get(comp_type, comp_type)

        current_period = periods[-1]
        previous_period = periods[-2]

        # Revenue insight
        rev = metrics.get('revenue')
        if rev:
            pct = rev['change_pct']
            direction = '📈 grew' if pct > 0 else '📉 declined'
            insights.append(
                f"Revenue {direction} {abs(pct):.1f}% {period_label} "
                f"({rev['previous_formatted']} → {rev['current_formatted']})"
            )

        # Profit insight
        profit = metrics.get('net_profit')
        if profit:
            pct = profit['change_pct']
            direction = '📈 increased' if pct > 0 else '📉 decreased'
            insights.append(
                f"Net Profit {direction} {abs(pct):.1f}% "
                f"({profit['previous_formatted']} → {profit['current_formatted']})"
            )

        # Margin insight
        margin = metrics.get('profit_margin')
        if margin:
            shift = margin['change']
            if shift > 0:
                insights.append(f"✅ Profit margin improved by {shift:.1f}pp to {margin['current_formatted']}")
            elif shift < 0:
                insights.append(f"⚠️ Profit margin contracted by {abs(shift):.1f}pp to {margin['current_formatted']}")

        # Cost efficiency
        cogs = metrics.get('cogs')
        if cogs and rev:
            rev_pct = rev['change_pct']
            cogs_pct = cogs['change_pct']
            if rev_pct > 0 and cogs_pct < rev_pct:
                insights.append("💰 Costs grew slower than revenue — improving operational leverage")
            elif cogs_pct > rev_pct:
                insights.append("⚠️ Costs grew faster than revenue — margin pressure detected")

        # Transaction count insight
        txn = metrics.get('transaction_count')
        if txn:
            pct = txn['change_pct']
            direction = 'increased' if pct > 0 else 'decreased'
            insights.append(
                f"Transaction volume {direction} {abs(pct):.1f}% "
                f"({txn['previous_formatted']} → {txn['current_formatted']})"
            )

        return insights

    def get_expense_breakdown(self) -> Dict[str, Any]:
        """Get detailed expense breakdown"""
        if self.expenses_df is None:
            return {'error': 'Expense detail data not available'}
        
        # Find amount column
        amount_col = None
        for col in self.expenses_df.columns:
            if col.lower() in ('amount', 'cost', 'expense', 'spending', 'value'):
                if pd.api.types.is_numeric_dtype(self.expenses_df[col]):
                    amount_col = col
                    break
        if not amount_col:
            return {'error': 'No amount/cost column found in expense data'}
        
        # Find category column
        cat_col = None
        for col in self.expenses_df.columns:
            if col.lower() in ('expense_category', 'category', 'department', 'type', 'expense_type'):
                cat_col = col
                break
        if not cat_col:
            return {'error': 'No category column found in expense data'}
        
        total_expenses = self.expenses_df[amount_col].sum()
        breakdown = self.expenses_df.groupby(cat_col)[amount_col].sum().to_dict()
        
        breakdown_pct = {
            category: {
                'value': float(amount),
                'formatted': self._format_currency(amount),
                'percentage': float(amount / total_expenses * 100) if total_expenses > 0 else 0
            }
            for category, amount in breakdown.items()
        }
        
        # Find highest cost driver
        highest = max(breakdown.items(), key=lambda x: x[1])
        
        return {
            'total': float(total_expenses),
            'formatted_total': self._format_currency(total_expenses),
            'breakdown': breakdown_pct,
            'highest_cost_driver': {
                'category': highest[0],
                'amount': float(highest[1]),
                'formatted': self._format_currency(highest[1]),
                'percentage': float(highest[1] / total_expenses * 100) if total_expenses > 0 else 0
            },
            'source': 'Detailed expense data'
        }
    
    def forecast_revenue(self, periods: int = 3) -> Dict[str, Any]:
        """Forecast revenue using trend-based projection"""
        if getattr(self, '_expense_only_mode', False):
            return {'error': 'Expense-only dataset — revenue forecasting not applicable'}
        if getattr(self, '_international_mode', False):
            return {'error': 'International data — insufficient time series for forecasting'}
        if self.pnl_df is None:
            return {'error': 'No data available for forecasting'}
        
        df = self.pnl_df.copy().sort_values('month')
        
        if len(df) < 3:
            return {'error': 'Insufficient data for forecasting (minimum 3 months required)'}
        
        # Simple linear trend
        values = df['revenue'].values
        x = np.arange(len(values))
        
        # Calculate trend
        slope, intercept = np.polyfit(x, values, 1)
        
        # Generate forecast
        last_idx = len(values) - 1
        forecast_indices = np.arange(last_idx + 1, last_idx + 1 + periods)
        forecast_values = slope * forecast_indices + intercept
        
        # Generate period labels (assuming monthly)
        last_period = df['month'].iloc[-1]
        forecast_periods = []
        for i in range(1, periods + 1):
            next_period = last_period + i
            forecast_periods.append(str(next_period))
        
        # Calculate confidence based on historical variance
        historical_variance = np.std(values)
        avg_value = np.mean(values)
        cv = (historical_variance / avg_value * 100) if avg_value > 0 else 0
        
        if cv < 10:
            confidence = 'HIGH'
        elif cv < 25:
            confidence = 'MODERATE'
        else:
            confidence = 'LOW'
        
        return {
            'forecast': [
                {
                    'period': period,
                    'value': float(value),
                    'formatted': self._format_currency(value)
                }
                for period, value in zip(forecast_periods, forecast_values)
            ],
            'method': 'Linear trend projection',
            'confidence': confidence,
            'confidence_note': f'Based on historical variance (CV: {cv:.1f}%)',
            'assumption': 'Assumes current trend continues without major disruptions'
        }
    
    def scenario_analysis(self, revenue_change_pct: float) -> Dict[str, Any]:
        """Perform scenario analysis with revenue change"""
        if self.pnl_df is None:
            return {'error': 'No data available for scenario analysis'}
        if getattr(self, '_sales_only_mode', False):
            return {'error': 'Scenario analysis requires cost/expense data'}
        
        current_revenue = self.pnl_df['revenue'].sum()
        current_cogs = self.pnl_df['cogs'].sum()
        current_opex = self.pnl_df['operating_expenses'].sum()
        current_profit = self.pnl_df['net_profit'].sum()
        
        # Calculate COGS as % of revenue (variable cost assumption)
        cogs_pct = (current_cogs / current_revenue) if current_revenue > 0 else 0
        
        # New scenario
        new_revenue = current_revenue * (1 + revenue_change_pct / 100)
        new_cogs = new_revenue * cogs_pct  # Variable cost
        new_opex = current_opex  # Fixed cost assumption
        new_profit = new_revenue - new_cogs - new_opex
        
        profit_change = new_profit - current_profit
        profit_change_pct = (profit_change / current_profit * 100) if current_profit != 0 else 0
        
        return {
            'scenario': f"Revenue {'+' if revenue_change_pct >= 0 else ''}{revenue_change_pct:.1f}%",
            'current': {
                'revenue': float(current_revenue),
                'profit': float(current_profit),
                'margin': float(current_profit / current_revenue * 100) if current_revenue > 0 else 0
            },
            'projected': {
                'revenue': float(new_revenue),
                'revenue_formatted': self._format_currency(new_revenue),
                'profit': float(new_profit),
                'profit_formatted': self._format_currency(new_profit),
                'margin': float(new_profit / new_revenue * 100) if new_revenue > 0 else 0
            },
            'impact': {
                'profit_change': float(profit_change),
                'profit_change_formatted': self._format_currency(profit_change),
                'profit_change_pct': float(profit_change_pct)
            },
            'assumptions': [
                'COGS scales proportionally with revenue (variable cost)',
                'Operating expenses remain fixed',
                'No change in pricing or cost structure'
            ],
            'sensitivity': 'HIGH' if abs(profit_change_pct) > abs(revenue_change_pct) * 1.5 else 'MODERATE'
        }
    
    def detect_risks(self) -> List[Dict[str, Any]]:
        """Detect financial risks and opportunities"""
        risks = []
        
        # ── Ecommerce-specific risks ──
        if self._ecommerce_mode:
            ecom = self._ecommerce_data
            
            # CRITICAL: Invalid return records
            for inv in ecom.get('invalid_return_records', []):
                risks.append({
                    'type': 'CRITICAL',
                    'category': 'Data Integrity',
                    'message': f"Invalid return record: OrderID {inv['OrderID']} exists in Returns but not in Orders",
                    'detail': f"Return amount {get_currency_symbol()}{inv['Amount']:,.0f} was NOT subtracted from revenue. This is a data entry error that requires investigation."
                })
            
            # Refund rate risk
            if ecom['return_rate'] > 10:
                risks.append({
                    'type': 'WARNING',
                    'category': 'Refund Rate',
                    'message': f"Refund rate above 10% ({ecom['return_rate']:.1f}%)",
                    'detail': 'May indicate product quality or fulfillment issues. Monitor closely.'
                })
            
            # Opportunities
            profitable_orders = ecom['completed_orders']
            if profitable_orders > 0:
                risks.append({
                    'type': 'OPPORTUNITY',
                    'category': 'Revenue',
                    'message': f'Most orders remain profitable ({profitable_orders} of {ecom["total_orders"]} completed)',
                    'detail': 'Low refund volume overall — revenue base is solid'
                })
            
            return risks
        
        if self.pnl_df is None:
            return risks
        
        df = self.pnl_df.copy().sort_values('month')
        
        # Check revenue growth (only if multiple periods exist)
        if len(df) >= 3:
            recent_revenue = df['revenue'].tail(3).mean()
            earlier_revenue = df['revenue'].head(3).mean()
            revenue_growth = ((recent_revenue - earlier_revenue) / earlier_revenue * 100) if earlier_revenue > 0 else 0
            
            if revenue_growth < 5:
                risks.append({
                    'type': 'WARNING',
                    'category': 'Revenue',
                    'message': 'Revenue growth stagnating',
                    'detail': f'Recent growth rate: {revenue_growth:.1f}%'
                })
        
        # Check profit trend
        if len(df) >= 6:
            recent_profit = df['net_profit'].tail(6).values
            if np.std(recent_profit) < np.mean(recent_profit) * 0.1:  # Very stable
                risks.append({
                    'type': 'INFO',
                    'category': 'Profit',
                    'message': 'Profit flat over last 6 months',
                    'detail': 'Consider strategies for profit growth'
                })
        
        # Check margin compression (only with multiple periods)
        if len(df) >= 3 and 'revenue' in df.columns and 'net_profit' in df.columns:
            df['margin'] = (df['net_profit'] / df['revenue'] * 100)
            margin_trend = df['margin'].tail(3).mean() - df['margin'].head(3).mean()
            if margin_trend < -2:
                risks.append({
                    'type': 'WARNING',
                    'category': 'Margin',
                    'message': 'Profit margin compressing',
                    'detail': f'Margin declined by {abs(margin_trend):.1f} percentage points'
                })
        
        # Check operating leverage
        total_revenue = df['revenue'].sum()
        total_opex = df['operating_expenses'].sum() if 'operating_expenses' in df.columns else 0
        opex_ratio = (total_opex / total_revenue * 100) if total_revenue > 0 else 0
        
        if opex_ratio > 50:
            risks.append({
                'type': 'WARNING',
                'category': 'Operating Expenses',
                'message': 'High operating expense ratio',
                'detail': f'OpEx is {opex_ratio:.1f}% of revenue'
            })

        # ── Cross-dataset discrepancy risks ──
        for disc in self.discrepancies:
            if disc.get('type') == 'DEPARTMENT_REVENUE_MISMATCH':
                risks.append({
                    'type': 'CRITICAL',
                    'category': 'Revenue Consistency',
                    'message': disc['message'],
                    'detail': (
                        f"P&L Revenue: {disc['pnl_revenue']:,.0f}, "
                        f"Department Total: {disc['department_revenue']:,.0f}, "
                        f"Gap: {disc['difference']:,.0f} ({disc['difference_pct']:.1f}%)"
                    )
                })

        # ── COGS and margin observations (even for single-period) ──
        if 'cogs' in df.columns:
            cogs_ratio = (df['cogs'].sum() / total_revenue * 100) if total_revenue > 0 else 0
            if cogs_ratio > 60:
                risks.append({
                    'type': 'WARNING',
                    'category': 'Cost Structure',
                    'message': f'COGS ratio is {cogs_ratio:.1f}% of revenue',
                    'detail': 'Consider renegotiating supplier contracts or improving production efficiency'
                })
            elif cogs_ratio > 0:
                risks.append({
                    'type': 'INFO',
                    'category': 'Cost Structure',
                    'message': f'COGS ratio is moderate ({cogs_ratio:.1f}%)',
                    'detail': 'Cost of goods is within acceptable range'
                })

        # Net margin observation
        if 'net_profit' in df.columns and total_revenue > 0:
            net_margin = (df['net_profit'].sum() / total_revenue * 100)
            if net_margin >= 20:
                risks.append({
                    'type': 'OPPORTUNITY',
                    'category': 'Profitability',
                    'message': f'Healthy net margin ({net_margin:.1f}%)',
                    'detail': 'Strong profitability position — consider strategic reinvestment'
                })
        
        return risks
    
    def _format_currency(self, value: float) -> str:
        """Format currency with K/M notation"""
        abs_value = abs(value)
        sign = '-' if value < 0 else ''
        
        if abs_value >= 1_000_000:
            return f"{sign}${abs_value / 1_000_000:.2f}M"
        elif abs_value >= 1_000:
            return f"{sign}${abs_value / 1_000:.1f}K"
        else:
            return f"{sign}${abs_value:.2f}"
    
    def get_discrepancies(self) -> List[Dict[str, Any]]:
        """Get all detected discrepancies"""
        return self.discrepancies
    
    def get_validation_results(self) -> List[Dict[str, Any]]:
        """Get all validation results"""
        return self.validation_results

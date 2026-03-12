"""
SMART Unified Financial Data Layer
Prevents revenue double-counting through dataset type detection
"""
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime


class FinancialDataUnifier:
    """
    Builds a unified master dataframe with SMART dataset detection
    Prevents revenue double-counting by prioritizing P&L data
    """
    
    # Canonical column schema
    CANONICAL_SCHEMA = {
        'revenue': ['revenue', 'sales', 'income', 'total_revenue', 'total_sales'],
        'cost': ['cost', 'costs', 'expense', 'expenses', 'spending', 'total_cost', 'total_expense', 'amount', 'total_amount'],
        'cogs': ['cogs', 'cost_of_goods_sold', 'cost_of_sales'],
        'operating_expenses': ['operating_expenses', 'opex', 'operating_costs'],
        'profit': ['profit', 'net_profit', 'earnings', 'net_income', 'gross_profit'],
        'quantity': ['quantity', 'qty', 'units', 'volume']
    }
    
    DATE_KEYWORDS = ['date', 'month', 'period', 'timestamp', 'time', 'year', 'day']
    
    def __init__(self, parsed_data: Dict[str, Any]):
        self.parsed_data = parsed_data
        self.master_df = None
        self.date_column = 'date'
    
    def _detect_dataset_type(self, df: pd.DataFrame) -> str:
        """
        Detect dataset type based on column signatures
        Returns: 'pnl', 'sales', 'expenses', or 'unknown'
        """
        cols = set(df.columns.str.lower())
        
        # P&L signature: has revenue + cogs/operating_expenses + net_profit
        if 'revenue' in cols and ('cogs' in cols or 'operating_expenses' in cols):
            return 'pnl'
        
        # Sales signature: has revenue + quantity (transactional)
        if 'revenue' in cols and 'quantity' in cols:
            return 'sales'
        
        # Expenses signature: has expense_category or just amount
        if 'expense_category' in cols or ('amount' in cols and 'revenue' not in cols):
            return 'expenses'
        
        return 'unknown'
    
    def build_master_dataframe(self) -> pd.DataFrame:
        """
        Build unified master dataframe with SMART dataset detection
        Prevents revenue double-counting by prioritizing P&L data
        """
        print("\n" + "="*80)
        print("BUILDING MASTER DATAFRAME (SMART MERGE - NO DOUBLE COUNTING)")
        print("="*80)
        
        # Step A: Classify and aggregate each dataset separately
        pnl_df = None
        sales_df = None
        expenses_df = None
        
        for filename, file_info in self.parsed_data.items():
            if file_info['type'] != 'tabular':
                continue
            
            df = file_info['data'].copy()
            
            # Find and standardize date column
            date_col = self._find_date_column(df)
            if not date_col:
                print(f"⚠️  Skipping {filename}: No date column found")
                continue
            
            df = df.rename(columns={date_col: 'date'})
            df['date'] = pd.to_datetime(df['date'], errors='coerce')
            df = df.dropna(subset=['date'])
            
            if df.empty:
                continue
            
            # Detect dataset type
            dataset_type = self._detect_dataset_type(df)
            print(f"\n📊 {filename}: Detected as '{dataset_type.upper()}'")
            
            # Standardize columns
            df = self._standardize_columns(df)
            
            # Aggregate by month
            df['month'] = df['date'].dt.to_period('M')
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            
            if numeric_cols:
                df_monthly = df.groupby('month')[numeric_cols].sum().reset_index()
                df_monthly['date'] = df_monthly['month'].dt.to_timestamp()
                df_monthly = df_monthly.drop(columns=['month'])
                print(f"   ✓ Aggregated to monthly: {len(df)} rows → {len(df_monthly)} rows")
                
                # Store by type
                if dataset_type == 'pnl':
                    pnl_df = df_monthly
                    print(f"   ✓ Stored as P&L (PRIMARY SOURCE)")
                elif dataset_type == 'sales':
                    sales_df = df_monthly
                    print(f"   ✓ Stored as Sales (SECONDARY)")
                elif dataset_type == 'expenses':
                    expenses_df = df_monthly
                    print(f"   ✓ Stored as Expenses")
        
        # Step B: Create master table with SMART merging
        print(f"\n🔗 Creating unified master table...")
        
        # Start with P&L if available (PRIMARY SOURCE OF TRUTH)
        if pnl_df is not None:
            print("   ✓ Using P&L as primary revenue source")
            master = pnl_df.copy()
            
            # Add quantity from sales if available (but NOT revenue)
            if sales_df is not None:
                if 'quantity' in sales_df.columns:
                    sales_subset = sales_df[['date', 'quantity']].copy()
                    master = pd.merge(master, sales_subset, on='date', how='outer')
                    print("   ✓ Added 'quantity' from sales data (revenue NOT added)")
            
            # CLEAN DATA SOURCE LOGIC:
            # When P&L exists, expenses_data is for CATEGORY ANALYSIS ONLY
            # Do NOT add to total cost - P&L cost is authoritative
            if expenses_df is not None:
                if 'cost' in expenses_df.columns:
                    # Keep expenses separate for category breakdown
                    expenses_subset = expenses_df[['date', 'cost']].copy()
                    expenses_subset = expenses_subset.rename(columns={'cost': 'expense_breakdown'})
                    master = pd.merge(master, expenses_subset, on='date', how='outer')
                    print("   ✓ Added 'expense_breakdown' for category analysis (NOT added to total cost)")
                    print("   ℹ️  P&L cost (cogs + opex) is authoritative source")
        
        else:
            # No P&L - use sales as primary
            print("   ⚠️  No P&L data - using Sales as primary")
            if sales_df is not None:
                master = sales_df.copy()
            else:
                raise ValueError("No P&L or Sales data found")
            
            # Add expenses
            if expenses_df is not None:
                master = pd.merge(master, expenses_df, on='date', how='outer')
        
        # Ensure all columns are lowercase
        master.columns = master.columns.str.lower().str.strip()
        
        # Clean up
        master = self._cleanup_duplicate_columns(master)
        master = self._ensure_canonical_schema(master)
        master = self._create_derived_metrics(master)
        
        # Fill missing values
        numeric_cols = master.select_dtypes(include=[np.number]).columns
        master[numeric_cols] = master[numeric_cols].fillna(0)
        
        # Sort by date
        master = master.sort_values('date').reset_index(drop=True)
        
        # Validate integrity
        self._validate_integrity(master)
        
        # CRITICAL VALIDATION: Check for double-counting
        total_revenue = master['revenue'].sum()
        if total_revenue > 3000000:
            print("\n" + "🚨"*40)
            print(f"⚠️  WARNING: Revenue likely double counted!")
            print(f"   Total Revenue: ${total_revenue:,.0f}")
            print(f"   Expected: < $3,000,000")
            print("🚨"*40 + "\n")
        
        # Store master dataframe
        self.master_df = master
        self.date_column = 'date'
        
        # DIAGNOSTIC PRINTS
        print("!"*40)
        print("MASTER DF SHAPE:", self.master_df.shape)
        print("MASTER DF COLUMNS:", self.master_df.columns.tolist())
        print(f"TOTAL REVENUE: ${self.master_df['revenue'].sum():,.0f}")
        print(f"TOTAL COST: ${self.master_df['cost'].sum():,.0f}")
        print(f"TOTAL PROFIT: ${self.master_df['profit'].sum():,.0f}")
        print("MASTER DF HEAD:\n", self.master_df.head())
        print("!"*40 + "\n")
        
        return self.master_df
    
    def _find_date_column(self, df: pd.DataFrame) -> Optional[str]:
        """Find date column in dataframe"""
        for col in df.columns:
            col_lower = col.lower()
            if any(keyword in col_lower for keyword in self.DATE_KEYWORDS):
                return col
        return None
    
    def _standardize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Standardize column names to canonical schema
        If multiple columns map to the same canonical name, SUM them.
        """
        df = df.copy()
        new_df = pd.DataFrame(index=df.index)
        
        # Keep date
        date_col = 'date' if 'date' in df.columns else self._find_date_column(df)
        if date_col:
            new_df['date'] = df[date_col]
        
        assigned_cols = set()
        if date_col:
            assigned_cols.add(date_col)

        print(f"   Standardizing columns...")
        
        for canonical_name, synonyms in self.CANONICAL_SCHEMA.items():
            matching_cols = []
            for col in df.columns:
                if col.lower() in synonyms:
                    matching_cols.append(col)
                    assigned_cols.add(col)
            
            if matching_cols:
                # Sum all columns that map to this canonical name
                numeric_matches = [c for c in matching_cols if pd.api.types.is_numeric_dtype(df[c])]
                if numeric_matches:
                    new_df[canonical_name] = df[numeric_matches].sum(axis=1)
                    print(f"   ✓ mapped {matching_cols} → {canonical_name}")
                elif len(matching_cols) == 1:
                    new_df[canonical_name] = df[matching_cols[0]]
                    print(f"   ✓ mapped {matching_cols[0]} → {canonical_name}")

        # Keep any other numeric columns that weren't mapped
        for col in df.columns:
            if col not in assigned_cols and pd.api.types.is_numeric_dtype(df[col]):
                new_df[col.lower()] = df[col]
        
        return new_df
    
    def _cleanup_duplicate_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean up any duplicate or temporary columns"""
        df = df.copy()
        
        print("\n   Cleaning up columns:")
        
        # Remove any _temp or _dup columns that might have slipped through
        cols_to_drop = [col for col in df.columns if '_temp' in col or '_dup' in col]
        if cols_to_drop:
            df = df.drop(columns=cols_to_drop)
            print(f"   ✓ Removed leftover columns: {cols_to_drop}")
        
        # Remove any metadata columns
        metadata_patterns = ['_source', '_file', 'source_file']
        cols_to_drop = [col for col in df.columns if any(pattern in col.lower() for pattern in metadata_patterns)]
        if cols_to_drop:
            df = df.drop(columns=cols_to_drop)
            print(f"   ✓ Removed metadata columns: {cols_to_drop}")
        
        print(f"   Final columns: {list(df.columns)}")
        
        return df
    
    def _ensure_canonical_schema(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ensure all canonical columns exist"""
        df = df.copy()
        
        required_cols = ['date', 'revenue', 'cost']
        for col in required_cols:
            if col not in df.columns:
                if col == 'date':
                    raise ValueError("Date column is required")
                else:
                    df[col] = 0
                    print(f"   ✓ Added missing column: {col}")
        
        return df
    
    def _create_derived_metrics(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create derived financial metrics with EXTREME PREJUDICE against ambiguous columns
        """
        df = df.copy()
        
        print("\n   Creating derived metrics (RADICAL CLEANUP):")
        
        # 1. Capture ALL costs into canonical 'cost'
        # In pnl_data, we have cogs and operating_expenses but no 'cost'
        if 'cogs' in df.columns or 'operating_expenses' in df.columns:
            df['cost'] = df['cost'].fillna(0)
            if 'cogs' in df.columns:
                df['cost'] += df['cogs'].fillna(0)
            if 'operating_expenses' in df.columns:
                df['cost'] += df['operating_expenses'].fillna(0)
            print("   ✓ Synthesized 'cost' from cogs/operating_expenses")

        # 2. DROP ALL POLLUTED COLUMNS (Possibility 2 Check)
        polluted = ['gross_profit', 'net_profit', 'earnings', '__calculated_profit__', 
                    'profit_margin_pct', 'income_net', 'total_profit']
        for col in polluted:
            if col in df.columns:
                if col != 'profit':
                    df = df.drop(columns=[col])
                    print(f"   ✓ Purged ambiguous column: {col}")

        # 3. FORCE RECALCULATE ONE TRUE PROFIT
        # This is the bedrock of the engine. Never trust source profit.
        df['profit'] = df['revenue'] - df['cost']
        
        print(f"   ✓ profit = revenue ({df['revenue'].sum():,.0f}) - cost ({df['cost'].sum():,.0f}) = {df['profit'].sum():,.0f}")
        
        # 4. PROFIT MARGIN
        df['profit_margin'] = np.where(
            df['revenue'] != 0,
            (df['profit'] / df['revenue']) * 100,
            0
        )
        print("   ✓ profit_margin recalculated")
        
        # Gross Margin
        if 'cogs' in df.columns:
            df['gross_margin'] = np.where(
                df['revenue'] != 0,
                ((df['revenue'] - df['cogs']) / df['revenue']) * 100,
                0
            )
        
        # ASP
        if 'quantity' in df.columns:
            df['asp'] = np.where(df['quantity'] != 0, df['revenue'] / df['quantity'], 0)
        
        # Cost % of Revenue
        df['cost_pct_revenue'] = np.where(
            df['revenue'] != 0,
            (df['cost'] / df['revenue']) * 100,
            0
        )
        print("   ✓ cost_pct_revenue recalculated")
        
        return df

    def _validate_integrity(self, df: pd.DataFrame):
        """Validate data integrity"""
        print("\n   Validating integrity:")
        
        if 'revenue' in df.columns and 'cost' in df.columns and 'profit' in df.columns:
            total_revenue = df['revenue'].sum()
            total_cost = df['cost'].sum()
            total_profit = df['profit'].sum()
            calculated_profit = total_revenue - total_cost
            
            print(f"   Total Revenue: ${total_revenue:,.2f}")
            print(f"   Total Cost: ${total_cost:,.2f}")
            print(f"   Total Profit (stored): ${total_profit:,.2f}")
            print(f"   Total Profit (calculated): ${calculated_profit:,.2f}")
            
            # Allow small floating point differences
            if abs(total_profit - calculated_profit) > 0.01:
                error_msg = f"Integrity check FAILED: profit mismatch ({total_profit} != {calculated_profit})"
                print(f"   ❌ {error_msg}")
                raise ValueError(error_msg)
            
            print(f"   ✅ Integrity check PASSED")
            
            # Calculate average profit margin
            if total_revenue > 0:
                avg_margin = (total_profit / total_revenue) * 100
                print(f"   ✓ Average profit margin: {avg_margin:.1f}%")
    
    def get_available_metrics(self) -> List[str]:
        """Get list of available metrics in master dataframe"""
        if self.master_df is None:
            return []
        
        # Return all numeric columns except date
        numeric_cols = self.master_df.select_dtypes(include=[np.number]).columns.tolist()
        return numeric_cols

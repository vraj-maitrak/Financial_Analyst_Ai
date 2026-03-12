import pandas as pd
import PyPDF2
import pdfplumber
from docx import Document
from typing import List, Dict, Any, Tuple
import os
import io
import re
import numpy as np
from utils import set_currency_symbol


# ════════════════════════════════════════════════════════════
#  DATA CLEANING & NORMALIZATION PIPELINE
# ════════════════════════════════════════════════════════════

# Common business abbreviation map
_ABBREVIATION_MAP = {
    'mktg': 'marketing', 'mkt': 'marketing', 'mrktg': 'marketing',
    'admin': 'administration', 'adm': 'administration',
    'hr': 'human resources', 'ops': 'operations', 'oper': 'operations',
    'fin': 'finance', 'acct': 'accounting', 'acc': 'accounting',
    'eng': 'engineering', 'engg': 'engineering',
    'dev': 'development', 'r&d': 'research and development',
    'it': 'information technology', 'infra': 'infrastructure',
    'mgmt': 'management', 'mngmt': 'management',
    'maint': 'maintenance', 'mntnc': 'maintenance',
    'util': 'utilities', 'misc': 'miscellaneous',
    'trng': 'training', 'comm': 'communication',
    'logist': 'logistics', 'procure': 'procurement',
}

# Suffixes that should be stripped for comparison
_NOISE_SUFFIXES = ['exp', 'expense', 'expenses', 'cost', 'costs',
                   'dept', 'department', 'div', 'division', 'spend', 'spending']


def _normalize_categories(categories: list) -> dict:
    """Normalize a list of category names, mapping variations to a canonical form.
    
    Algorithm:
      1. Strip suffixes like 'Exp', 'Expense', 'Department' etc.
      2. Check if the cleaned name matches a known abbreviation
      3. Group categories that share the same canonical form
      4. Use the most common (or longest) original name as the canonical display name
    
    Returns a mapping: {original_name: canonical_name}
    """
    if not categories or len(categories) <= 1:
        return {}
    
    def _clean_key(name: str) -> str:
        """Reduce a category name to a canonical key for comparison."""
        parts = name.strip().lower().split()
        # Remove noise suffixes
        cleaned = [p for p in parts if p not in _NOISE_SUFFIXES]
        if not cleaned:
            cleaned = parts  # Don't empty it completely
        key = ' '.join(cleaned).strip()
        # Check abbreviation map
        if key in _ABBREVIATION_MAP:
            key = _ABBREVIATION_MAP[key]
        return key
    
    # Group categories by their canonical key
    groups = {}  # canonical_key -> [original_names]
    for cat in categories:
        key = _clean_key(cat)
        if key not in groups:
            groups[key] = []
        groups[key].append(cat)
    
    # If all categories map to different keys, no normalization needed
    if all(len(v) == 1 for v in groups.values()):
        # Second pass: try prefix matching (e.g., "Marketing" and "Marketing Exp")
        sorted_cats = sorted(categories, key=len, reverse=True)
        prefix_groups = {}
        used = set()
        for cat in sorted_cats:
            if cat in used:
                continue
            cat_lower = cat.strip().lower()
            group = [cat]
            used.add(cat)
            for other in sorted_cats:
                if other in used:
                    continue
                other_lower = other.strip().lower()
                # Check if other is a prefix of cat or vice versa
                if cat_lower.startswith(other_lower) or other_lower.startswith(cat_lower):
                    group.append(other)
                    used.add(other)
            if len(group) > 1:
                prefix_groups[cat] = group
        
        if not prefix_groups:
            return {}
        
        # Build mapping from prefix groups
        mapping = {}
        for canonical, members in prefix_groups.items():
            # Pick the shortest clean name as canonical
            best = min(members, key=lambda x: len(x.strip().split()))
            for m in members:
                mapping[m] = best
        return mapping
    
    # Build the mapping
    mapping = {}
    for key, members in groups.items():
        if len(members) == 1:
            mapping[members[0]] = members[0]  # Unchanged
        else:
            # Pick the shortest clean name (without suffixes) as canonical
            best = min(members, key=lambda x: len(x.strip().split()))
            # Title-case it for display
            for m in members:
                mapping[m] = best
    
    return mapping

def _clean_dirty_data(df: pd.DataFrame, filename: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Clean & normalise a raw DataFrame before any analysis.

    Steps performed (in order):
      1. Strip whitespace from column names
      2. Merge ambiguous revenue columns (Sales + Amount → Revenue)
      3. Normalise mixed date formats
      4. Fill null numerics (GST → 0) and null categoricals (Category → 'Unknown')
      5. Detect and remove exact duplicate rows
      6. Drop rows that are entirely empty

    Returns:
      (cleaned_df, cleaning_metadata)

    The cleaning_metadata dict tracks every action so downstream KPI
    computation can surface data-quality indicators like
    'Duplicate Rows Detected' and 'Null Categories'.
    """
    df = df.copy()
    meta: Dict[str, Any] = {
        'original_rows': len(df),
        'original_columns': list(df.columns),
        'duplicates_removed': 0,
        'nulls_filled': {},
        'columns_merged': [],
        'date_normalized': False,
        'cleaning_actions': [],
    }

    # ── 1. Strip column name whitespace ──
    df.columns = df.columns.str.strip()

    # ── 2. Merge ambiguous revenue columns ──
    # Detect if we have BOTH "Sales" and "Amount" (or synonyms) — coalesce them
    # BUT: if we have "Category" or "Department" with "Amount" and NO revenue/sales col,
    #       this is expense data — do NOT rename Amount to Revenue.
    cols_lower = {c.lower(): c for c in df.columns}
    has_category_col = bool(set(cols_lower.keys()) & {'category', 'expense_category', 'department'})
    has_explicit_revenue = bool(set(cols_lower.keys()) & {'revenue', 'sales', 'total_sales', 'sales_amount'})
    is_expense_only = has_category_col and not has_explicit_revenue and 'amount' in cols_lower

    if is_expense_only:
        # This is expense data — keep Amount as-is, don't rename to Revenue
        print(f"  ℹ️  [{filename}] Expense-only data detected (Amount + Category) — preserving 'Amount' column")
        meta['cleaning_actions'].append("Preserved 'Amount' column (expense data, not renamed to Revenue)")
    else:
        revenue_synonyms = ['sales', 'amount', 'sales_amount', 'total_sales', 'total_amount']
        revenue_cols = [cols_lower[k] for k in revenue_synonyms if k in cols_lower]

        if len(revenue_cols) >= 2:
            # Coalesce: take first non-null value across the revenue synonym columns
            # For each row use the first available value (Sales preferred over Amount)
            df['Revenue'] = df[revenue_cols].bfill(axis=1).iloc[:, 0]
            # Drop the original synonym columns
            df = df.drop(columns=revenue_cols)
            meta['columns_merged'] = revenue_cols
            meta['cleaning_actions'].append(
                f"Merged columns {revenue_cols} → 'Revenue' (coalesce first non-null)"
            )
            print(f"  🔧 [{filename}] Merged {revenue_cols} → Revenue")
        elif len(revenue_cols) == 1:
            # Just rename the single column for consistency
            orig_name = revenue_cols[0]
            if orig_name.lower() != 'revenue':
                df = df.rename(columns={orig_name: 'Revenue'})
                meta['columns_merged'] = [orig_name]
                meta['cleaning_actions'].append(
                    f"Renamed '{orig_name}' → 'Revenue'"
                )
                print(f"  🔧 [{filename}] Renamed '{orig_name}' → Revenue")

    # ── 2b. Category normalization (detect and merge similar category names) ──
    cat_col = None
    for syn in ['category', 'expense_category', 'department']:
        if syn in cols_lower:
            cat_col = cols_lower[syn]
            break

    if cat_col and df[cat_col].dtype == 'object':
        raw_categories = df[cat_col].dropna().unique().tolist()
        if len(raw_categories) > 1:
            normalized_map = _normalize_categories(raw_categories)
            if normalized_map:
                # Check if any normalization actually happened
                changes = {k: v for k, v in normalized_map.items() if k != v}
                if changes:
                    df[cat_col] = df[cat_col].map(lambda x: normalized_map.get(x, x) if pd.notna(x) else x)
                    normalized_count = len(set(normalized_map.values()))
                    meta['category_normalization'] = {
                        'raw_categories': raw_categories,
                        'raw_count': len(raw_categories),
                        'normalized_count': normalized_count,
                        'mapping': changes,
                    }
                    meta['cleaning_actions'].append(
                        f"Normalized {len(raw_categories)} category variations → {normalized_count} categories: {changes}"
                    )
                    print(f"  🔧 [{filename}] Normalized categories: {changes}")


    # ── 3. Normalise date column ──
    date_synonyms = ['date', 'sale_date', 'order_date', 'transaction_date', 'invoice_date']
    date_col = None
    for syn in date_synonyms:
        if syn in cols_lower:
            date_col = cols_lower[syn]
            break
    # Also check the current columns (post-merge)
    if date_col is None:
        for c in df.columns:
            if c.lower() in date_synonyms:
                date_col = c
                break

    if date_col and date_col in df.columns:
        original_nulls = int(df[date_col].isna().sum())
        # Try multiple date formats with pandas infer
        parsed_dates = pd.to_datetime(df[date_col], errors='coerce', dayfirst=True)
        # For rows that failed, try additional formats
        failed_mask = parsed_dates.isna() & df[date_col].notna()
        if failed_mask.any():
            for fmt in ['%Y/%m/%d', '%b %d %Y', '%B %d %Y', '%d-%m-%y', '%d-%m-%Y',
                        '%m/%d/%Y', '%m-%d-%Y', '%Y-%m-%d']:
                try:
                    retry = pd.to_datetime(df.loc[failed_mask, date_col], format=fmt, errors='coerce')
                    parsed_dates.loc[failed_mask] = parsed_dates.loc[failed_mask].fillna(retry)
                    failed_mask = parsed_dates.isna() & df[date_col].notna()
                    if not failed_mask.any():
                        break
                except Exception:
                    continue
        df[date_col] = parsed_dates
        new_nulls = int(df[date_col].isna().sum()) - original_nulls
        meta['date_normalized'] = True
        meta['cleaning_actions'].append(
            f"Normalised date column '{date_col}' (mixed formats → datetime)"
        )
        if new_nulls > 0:
            meta['nulls_filled'][date_col] = new_nulls
        print(f"  🔧 [{filename}] Normalised dates in '{date_col}'")

    # ── 4. Fill null values ──
    # Numeric columns → fill NaN with 0
    gst_synonyms = ['gst', 'tax', 'vat', 'gst_amount']
    for c in df.columns:
        if c.lower() in gst_synonyms and pd.api.types.is_numeric_dtype(df[c]):
            null_count = int(df[c].isna().sum())
            if null_count > 0:
                df[c] = df[c].fillna(0)
                meta['nulls_filled'][c] = null_count
                meta['cleaning_actions'].append(
                    f"Filled {null_count} null(s) in '{c}' with 0"
                )
                print(f"  🔧 [{filename}] Filled {null_count} null(s) in '{c}' → 0")

    # Category / categorical columns → fill NaN with 'Unknown'
    category_synonyms = ['category', 'product_category', 'item_type', 'type', 'segment']
    for c in df.columns:
        if c.lower() in category_synonyms and df[c].dtype == 'object':
            null_count = int(df[c].isna().sum())
            # Also count 'nan' strings
            nan_str_count = int((df[c].astype(str).str.lower() == 'nan').sum())
            total_nulls = max(null_count, nan_str_count)
            if total_nulls > 0:
                df[c] = df[c].fillna('Unknown')
                df[c] = df[c].replace({'nan': 'Unknown', 'NaN': 'Unknown', '': 'Unknown'})
                meta['nulls_filled'][c] = total_nulls
                meta['null_categories'] = total_nulls
                meta['cleaning_actions'].append(
                    f"Filled {total_nulls} null/empty value(s) in '{c}' with 'Unknown'"
                )
                print(f"  🔧 [{filename}] Filled {total_nulls} null(s) in '{c}' → 'Unknown'")

    # ── 5. Drop completely empty rows ──
    empty_before = len(df)
    df = df.dropna(how='all').reset_index(drop=True)
    empty_dropped = empty_before - len(df)
    if empty_dropped > 0:
        meta['cleaning_actions'].append(f"Dropped {empty_dropped} completely empty row(s)")

    # ── 6. Detect and remove duplicate rows ──
    # Strategy: check for duplicates in two passes
    #   a) Exact duplicates across ALL columns
    #   b) Near-duplicates: same values in all non-date columns
    #      (catches rows where one has a missing date)

    # Identify date columns for near-duplicate check
    date_cols_in_df = [c for c in df.columns
                       if pd.api.types.is_datetime64_any_dtype(df[c])]
    non_date_cols = [c for c in df.columns if c not in date_cols_in_df]

    if non_date_cols:
        dup_mask = df.duplicated(subset=non_date_cols, keep='first')
    else:
        dup_mask = df.duplicated(keep='first')

    n_dups = int(dup_mask.sum())
    if n_dups > 0:
        df = df[~dup_mask].reset_index(drop=True)
        meta['duplicates_removed'] = n_dups
        meta['cleaning_actions'].append(
            f"Removed {n_dups} duplicate row(s) (matched on non-date columns)"
        )
        print(f"  🔧 [{filename}] Removed {n_dups} duplicate row(s)")

    # ── Final summary ──
    meta['final_rows'] = len(df)
    meta['final_columns'] = list(df.columns)

    if meta['cleaning_actions']:
        print(f"  ✅ [{filename}] Cleaning complete: {meta['original_rows']} → {meta['final_rows']} rows")
        for action in meta['cleaning_actions']:
            print(f"     • {action}")
    else:
        print(f"  ℹ️  [{filename}] No cleaning needed ({len(df)} rows)")

    return df, meta


def load_files(file_paths: List[str]) -> Dict[str, Any]:
    """
    Parse multiple files and return structured data.
    Supports: CSV, Excel, PDF, DOCX, TXT
    
    Smart parsing: attempts to extract tabular data from all formats.
    Falls back to raw text only when no tabular structure is detected.
    """
    parsed_data = {}
    
    for file_path in file_paths:
        filename = os.path.basename(file_path)
        ext = os.path.splitext(filename)[1].lower()
        
        try:
            if ext == '.csv':
                df = pd.read_csv(file_path)
                df, cleaning_meta = _clean_dirty_data(df, filename)
                parsed_data[filename] = {
                    'type': 'tabular',
                    'data': df,
                    'format': 'csv',
                    'cleaning_metadata': cleaning_meta
                }
            
            elif ext in ['.xlsx', '.xls']:
                excel_file = pd.ExcelFile(file_path)
                for sheet_name in excel_file.sheet_names:
                    df = pd.read_excel(file_path, sheet_name=sheet_name)
                    df, cleaning_meta = _clean_dirty_data(df, f"{filename}_{sheet_name}")
                    key = f"{filename}_{sheet_name}" if len(excel_file.sheet_names) > 1 else filename
                    parsed_data[key] = {
                        'type': 'tabular',
                        'data': df,
                        'format': 'excel',
                        'sheet': sheet_name,
                        'cleaning_metadata': cleaning_meta
                    }
            
            elif ext == '.txt':
                result = _parse_txt_file(file_path, filename)
                if result:
                    parsed_data[filename] = result
            
            elif ext == '.pdf':
                result = _parse_pdf_file(file_path, filename)
                if result:
                    parsed_data[filename] = result
            
            elif ext == '.docx':
                result = _parse_docx_file(file_path, filename)
                if result:
                    parsed_data[filename] = result
            
            else:
                print(f"Unsupported file type: {filename}")
                
        except Exception as e:
            print(f"Error parsing {filename}: {str(e)}")
            import traceback; traceback.print_exc()
            continue
    
    # ── Post-processing: Multi-currency normalization ──
    # Look for FX rates in Notes/metadata sheets and apply to data sheets
    parsed_data = _apply_currency_normalization(parsed_data)
    
    # ── Currency Detection: Default ₹ but check for $ ──
    _detect_global_currency(parsed_data)
    
    # ── Post-processing: Extract KPIs from text-only documents ──
    _extract_text_kpis(parsed_data)
    
    return parsed_data


def _extract_text_kpis(parsed_data: Dict[str, Any]):
    """
    Extract structured KPIs from text-only documents (executive summaries, reports).
    
    Detects patterns like:
      - "Total Revenue: 12.5 Crore INR"
      - "Gross Margin: 42%"
      - "Net Profit: 3.24 Crore INR"
      - "YoY Growth: 8%"
    
    Stores extracted KPIs in parsed_data[filename]['extracted_kpis'].
    """
    # Patterns for Indian number formats
    CRORE_RE = re.compile(
        r'([\d,.]+)\s*(?:crore|cr)\b',
        re.IGNORECASE
    )
    LAKH_RE = re.compile(
        r'([\d,.]+)\s*(?:lakh|lakhs|lac|lacs)\b',
        re.IGNORECASE
    )
    PLAIN_NUM_RE = re.compile(
        r'[₹$]?\s*([\d,]+(?:\.\d+)?)\b'
    )
    PCT_RE = re.compile(r'([\d,.]+)\s*%')

    def _parse_indian_value(text: str) -> float:
        """Parse a value string that may contain Crore/Lakh notation."""
        text = text.strip()
        m = CRORE_RE.search(text)
        if m:
            return float(m.group(1).replace(',', '')) * 1_00_00_000
        m = LAKH_RE.search(text)
        if m:
            return float(m.group(1).replace(',', '')) * 1_00_000
        m = PLAIN_NUM_RE.search(text)
        if m:
            return float(m.group(1).replace(',', ''))
        return None

    # KPI detection patterns: (regex_key, display_label, unit, aliases)
    KPI_PATTERNS = [
        (r'(?:total\s+)?revenue', 'Total Revenue', 'currency',
         ['total revenue', 'revenue', 'total sales', 'sales']),
        (r'gross\s+margin', 'Gross Margin', 'percentage',
         ['gross margin']),
        (r'net\s+profit', 'Net Profit', 'currency',
         ['net profit', 'net income', 'pat', 'profit after tax']),
        (r'(?:yoy|year[- ]over[- ]year|y-o-y)\s+growth', 'YoY Growth', 'percentage',
         ['yoy growth', 'year over year growth', 'annual growth', 'growth rate']),
        (r'gross\s+profit', 'Gross Profit', 'currency',
         ['gross profit']),
        (r'operating\s+(?:profit|income)', 'Operating Profit', 'currency',
         ['operating profit', 'operating income', 'ebit']),
        (r'(?:net\s+)?profit\s+margin', 'Net Profit Margin', 'percentage',
         ['net margin', 'profit margin', 'net profit margin']),
        (r'ebitda', 'EBITDA', 'currency', ['ebitda']),
        (r'total\s+(?:cost|expenses?)', 'Total Cost', 'currency',
         ['total cost', 'total expense', 'total expenses']),
    ]

    for filename, fdata in parsed_data.items():
        # Only process text-type (non-tabular) documents
        if fdata.get('type') != 'text':
            continue
        
        text = str(fdata.get('data', ''))
        if not text or len(text.strip()) < 10:
            continue
        
        extracted = {}
        
        for pattern_re, label, unit, aliases in KPI_PATTERNS:
            # Build regex to match "Label: <value>" or "Label = <value>"
            line_re = re.compile(
                pattern_re + r'\s*[:=–-]\s*(.+)',
                re.IGNORECASE
            )
            for line in text.split('\n'):
                line = line.strip()
                m = line_re.search(line)
                if m:
                    value_str = m.group(1).strip()
                    
                    if unit == 'percentage':
                        pm = PCT_RE.search(value_str)
                        if pm:
                            val = float(pm.group(1).replace(',', ''))
                            extracted[label] = {
                                'value': val,
                                'unit': 'percentage',
                                'formatted': f"{val}%",
                                'raw_text': line,
                                'aliases': aliases,
                            }
                    else:
                        val = _parse_indian_value(value_str)
                        if val is not None and val > 0:
                            # Format in Crore/Lakh
                            if val >= 1_00_00_000:
                                formatted = f"₹{val/1_00_00_000:.2f} Crore"
                            elif val >= 1_00_000:
                                formatted = f"₹{val/1_00_000:.2f} Lakh"
                            else:
                                formatted = f"₹{val:,.0f}"
                            extracted[label] = {
                                'value': val,
                                'unit': 'currency',
                                'formatted': formatted,
                                'raw_text': line,
                                'aliases': aliases,
                            }
                    break  # Found this KPI, move to next
        
        if extracted:
            fdata['extracted_kpis'] = extracted
            fdata['is_executive_summary'] = True
            
            # Compute derived metrics
            rev = extracted.get('Total Revenue', {}).get('value', 0)
            gm = extracted.get('Gross Margin', {}).get('value', 0)
            np_val = extracted.get('Net Profit', {}).get('value', 0)
            
            if rev > 0 and gm > 0 and 'Gross Profit' not in extracted:
                gp = rev * gm / 100
                if gp >= 1_00_00_000:
                    gp_fmt = f"₹{gp/1_00_00_000:.2f} Crore"
                elif gp >= 1_00_000:
                    gp_fmt = f"₹{gp/1_00_000:.2f} Lakh"
                else:
                    gp_fmt = f"₹{gp:,.0f}"
                extracted['Gross Profit'] = {
                    'value': gp,
                    'unit': 'currency',
                    'formatted': gp_fmt,
                    'raw_text': f"Derived: Revenue × Gross Margin = {rev} × {gm}%",
                    'derived': True,
                    'aliases': ['gross profit'],
                }
            
            if rev > 0 and np_val > 0 and 'Net Profit Margin' not in extracted:
                npm = np_val / rev * 100
                extracted['Net Profit Margin'] = {
                    'value': round(npm, 2),
                    'unit': 'percentage',
                    'formatted': f"{npm:.2f}%",
                    'raw_text': f"Derived: Net Profit / Revenue = {np_val} / {rev}",
                    'derived': True,
                    'aliases': ['net margin', 'profit margin', 'net profit margin'],
                }
            
            print(f"  📋 [{filename}] Executive Summary KPIs extracted:")
            for k, v in extracted.items():
                derived_tag = " (derived)" if v.get('derived') else ""
                print(f"     • {k}: {v['formatted']}{derived_tag}")


def _detect_global_currency(parsed_data: Dict[str, Any]):
    """Detect if dollar/USD is mentioned anywhere, set global currency accordingly"""
    found_dollar = False
    for filename, fdata in parsed_data.items():
        if fdata.get('type') == 'tabular':
            df = fdata['data']
            # Check column names
            for col in df.columns:
                if '$' in str(col) or 'USD' in str(col).upper():
                    found_dollar = True
                    break
            if found_dollar:
                break
            
            # Check in values of string columns (sample top rows to be fast)
            str_cols = df.select_dtypes(include=['object', 'string']).columns
            for col in str_cols:
                # check first 500 rows for speed
                if df[col].head(500).astype(str).str.contains(r'\$|USD', regex=True).any():
                    found_dollar = True
                    break
            if found_dollar:
                break
                
        elif fdata.get('type') == 'text':
            text = fdata.get('text', '')
            if '$' in text or 'USD' in text.upper():
                found_dollar = True
                break
                
    if found_dollar:
        set_currency_symbol('$')
        print("  💱 Global currency detected: $")
    else:
        set_currency_symbol('₹')
        print("  💱 Global currency detected: ₹")


def _extract_fx_rates(parsed_data: Dict[str, Any]) -> Dict[str, float]:
    """Extract FX rates from Notes/metadata sheets.
    
    Patterns detected:
      - "USD to INR = 83"
      - "EUR to INR = 90"
      - "1 USD = 83 INR"
    
    Returns: {currency_code: rate_to_inr}
    """
    fx_rates = {'INR': 1.0}  # Base currency
    fx_pattern = re.compile(
        r'(\w{3})\s*to\s*INR\s*=\s*([\d.]+)',
        re.IGNORECASE
    )
    fx_pattern2 = re.compile(
        r'1\s*(\w{3})\s*=\s*([\d.]+)\s*INR',
        re.IGNORECASE
    )

    for fname, fdata in parsed_data.items():
        # Check Notes/metadata sheets
        sheet_name = fdata.get('sheet', fname).lower()
        is_notes = any(k in sheet_name for k in ['note', 'meta', 'config', 'rate', 'fx', 'currency'])
        
        if fdata.get('type') == 'tabular':
            df = fdata['data']
            # Scan all text columns for FX rate patterns
            for col in df.columns:
                if df[col].dtype == 'object':
                    for val in df[col].dropna():
                        val_str = str(val).strip()
                        m = fx_pattern.search(val_str)
                        if m:
                            currency = m.group(1).upper()
                            rate = float(m.group(2))
                            fx_rates[currency] = rate
                            print(f"  💱 FX rate found: {currency} to INR = {rate}")
                        m2 = fx_pattern2.search(val_str)
                        if m2:
                            currency = m2.group(1).upper()
                            rate = float(m2.group(2))
                            fx_rates[currency] = rate
                            print(f"  💱 FX rate found: 1 {currency} = {rate} INR")
        
        elif fdata.get('type') == 'text':
            text = str(fdata.get('data', ''))
            for m in fx_pattern.finditer(text):
                currency = m.group(1).upper()
                rate = float(m.group(2))
                fx_rates[currency] = rate
            for m in fx_pattern2.finditer(text):
                currency = m.group(1).upper()
                rate = float(m.group(2))
                fx_rates[currency] = rate
    
    return fx_rates


def _apply_currency_normalization(parsed_data: Dict[str, Any]) -> Dict[str, Any]:
    """Detect multi-currency data and normalize to INR.
    
    Steps:
      1. Extract FX rates from Notes/metadata sheets
      2. Find data sheets with Currency column
      3. Create Revenue_INR column with converted values
      4. Store conversion metadata
    """
    # Step 1: Extract FX rates
    fx_rates = _extract_fx_rates(parsed_data)
    
    if len(fx_rates) <= 1:
        return parsed_data  # No FX rates found, nothing to normalize
    
    # Step 2: Find data sheets with Currency column
    for fname, fdata in parsed_data.items():
        if fdata.get('type') != 'tabular':
            continue
        
        df = fdata['data']
        cols_lower = {c.lower(): c for c in df.columns}
        
        currency_col = cols_lower.get('currency') or cols_lower.get('curr') or cols_lower.get('ccy')
        if not currency_col:
            continue
        
        # Find revenue/amount column
        rev_col = None
        for kw in ['revenue', 'sales', 'amount', 'total', 'value']:
            if kw in cols_lower:
                rev_col = cols_lower[kw]
                break
        
        if not rev_col or not pd.api.types.is_numeric_dtype(df[rev_col]):
            continue
        
        # Step 3: Check if multiple currencies exist
        currencies_found = df[currency_col].dropna().unique().tolist()
        if len(currencies_found) <= 1 and currencies_found[0].upper() == 'INR':
            continue  # All INR already, no conversion needed
        
        # Check if we have rates for all currencies
        missing_rates = [c for c in currencies_found if c.upper() not in fx_rates]
        if missing_rates:
            print(f"  ⚠️ Missing FX rates for: {missing_rates}")
        
        # Step 4: Create Revenue_INR column
        original_values = {}
        converted_values = {}
        
        def convert_to_inr(row):
            currency = str(row[currency_col]).strip().upper()
            amount = float(row[rev_col])
            rate = fx_rates.get(currency, 1.0)
            return amount * rate
        
        df['Revenue_INR'] = df.apply(convert_to_inr, axis=1)
        
        # Build conversion details
        region_col = cols_lower.get('region') or cols_lower.get('country') or cols_lower.get('market')
        conversion_details = []
        for _, row in df.iterrows():
            currency = str(row[currency_col]).strip().upper()
            amount = float(row[rev_col])
            rate = fx_rates.get(currency, 1.0)
            inr_amount = amount * rate
            detail = {
                'original_amount': amount,
                'currency': currency,
                'fx_rate': rate,
                'inr_amount': inr_amount,
            }
            if region_col:
                detail['region'] = str(row[region_col])
            conversion_details.append(detail)
        
        total_inr = float(df['Revenue_INR'].sum())
        
        # Store conversion metadata
        fx_meta = {
            'fx_rates': {k: v for k, v in fx_rates.items() if k != 'INR'},
            'base_currency': 'INR',
            'currencies_detected': currencies_found,
            'conversion_applied': True,
            'total_revenue_inr': total_inr,
            'conversion_details': conversion_details,
            'revenue_col': rev_col,
            'currency_col': currency_col,
            'region_col': region_col,
        }
        
        fdata['currency_normalization'] = fx_meta
        fdata['data'] = df
        
        # Update cleaning metadata
        cleaning = fdata.get('cleaning_metadata', {})
        cleaning['fx_conversion'] = fx_meta
        cleaning.setdefault('cleaning_actions', []).append(
            f"Currency normalization: {len(currencies_found)} currencies detected, "
            f"converted to INR using FX rates {fx_rates}. Total INR = {total_inr:,.0f}"
        )
        fdata['cleaning_metadata'] = cleaning
        
        print(f"  💱 [{fname}] Currency normalization applied:")
        print(f"     Currencies: {currencies_found}")
        print(f"     FX rates: {fx_rates}")
        print(f"     Total Revenue (INR): ₹{total_inr:,.0f}")
        for d in conversion_details:
            region_label = d.get('region', '?')
            print(f"     {region_label}: {d['currency']} {d['original_amount']:,.0f} × {d['fx_rate']} = ₹{d['inr_amount']:,.0f}")
    
    return parsed_data


# ════════════════════════════════════════════════════════════
#  TXT FILE PARSER
# ════════════════════════════════════════════════════════════

def _parse_txt_file(file_path: str, filename: str) -> Dict[str, Any]:
    """
    Parse TXT file — tries CSV/TSV/delimited parsing first,
    falls back to raw text.
    Handles line-wrapped CSV data by rejoining broken lines.
    """
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        raw_text = f.read()
    
    if not raw_text.strip():
        return {'type': 'text', 'data': '', 'format': 'txt'}
    
    # Strategy 1: Fix line-wrapped CSV first (handles wrapped lines)
    fixed_text = _fix_wrapped_lines(raw_text)
    text_to_try = fixed_text if fixed_text != raw_text else raw_text
    
    for attempt_label, text_input in [('line-fixed', fixed_text), ('direct', raw_text)]:
        for sep in [',', '\t', '|', ';']:
            try:
                df = pd.read_csv(
                    io.StringIO(text_input), 
                    sep=sep, 
                    engine='python',
                    on_bad_lines='skip'
                )
                if len(df.columns) >= 2 and len(df) >= 2:
                    valid_cols = sum(1 for c in df.columns if isinstance(c, str) and len(c.strip()) > 0 and len(c) < 100)
                    if valid_cols >= 2:
                        # Verify data quality: check first few rows have complete data
                        expected_cols = len(df.columns)
                        sample = df.head(min(5, len(df)))
                        avg_notna = sample.notna().sum(axis=1).mean()
                        if avg_notna >= expected_cols * 0.9:
                            df = _clean_dataframe(df)
                            print(f"  ✅ TXT parsed as tabular ({attempt_label}, {sep!r} delimiter): {len(df)} rows × {len(df.columns)} cols")
                            return {
                                'type': 'tabular',
                                'data': df,
                                'format': 'txt'
                            }
            except Exception:
                continue
    
    # Strategy 1.5: Legacy ledger — pipe-delimited records on a single line
    ledger_df = _parse_legacy_ledger(raw_text)
    if ledger_df is not None and len(ledger_df) >= 2:
        cleaning_meta = {
            'original_rows': len(ledger_df),
            'final_rows': len(ledger_df),
            'duplicates_removed': 0,
            'cleaning_actions': ['Reconstructed ledger records from flat text'],
        }
        # Check if text numbers were converted
        if any(isinstance(v, str) for v in ledger_df.get('_original_value', [])):
            cleaning_meta['cleaning_actions'].append('Converted text-based numbers (e.g. "One Lakh" → 100000)')
        if '_original_value' in ledger_df.columns:
            ledger_df = ledger_df.drop(columns=['_original_value'])
        print(f"  ✅ TXT parsed as legacy ledger: {len(ledger_df)} rows × {len(ledger_df.columns)} cols")
        return {
            'type': 'tabular',
            'data': ledger_df,
            'format': 'txt',
            'cleaning_metadata': cleaning_meta
        }
    
    # Strategy 1.6: Extract financial data from NL text (like DOCX)
    fin_df = _extract_financial_from_text(raw_text)
    if fin_df is not None and len(fin_df) >= 2:
        print(f"  ✅ TXT parsed as financial data (from NL text): {len(fin_df)} rows")
        return {
            'type': 'tabular',
            'data': fin_df,
            'format': 'txt'
        }
    
    # Strategy 2: Return as raw text
    print(f"  ℹ️ TXT treated as plain text: {len(raw_text)} chars")
    return {
        'type': 'text',
        'data': raw_text,
        'format': 'txt'
    }


def _convert_text_number(text: str) -> float:
    """
    Convert text-based numbers to float.
    
    Handles:
        "One Lakh" → 100000
        "Two Crore" → 20000000
        "Half Lakh" → 50000
        "125000" → 125000
        "-12000" → -12000
        "1,25,000" → 125000
    """
    text = text.strip()
    
    # Try direct numeric parse first
    try:
        return float(text.replace(',', ''))
    except ValueError:
        pass
    
    # Text-based number mapping
    WORD_TO_NUM = {
        'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4,
        'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
        'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
        'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
        'eighteen': 18, 'nineteen': 19, 'twenty': 20, 'thirty': 30,
        'forty': 40, 'fifty': 50, 'sixty': 60, 'seventy': 70,
        'eighty': 80, 'ninety': 90, 'hundred': 100,
        'half': 0.5, 'quarter': 0.25,
    }
    
    MULTIPLIERS = {
        'lakh': 100000, 'lakhs': 100000,
        'crore': 10000000, 'crores': 10000000,
        'thousand': 1000, 'k': 1000,
        'million': 1000000, 'billion': 1000000000,
    }
    
    words = text.lower().split()
    
    # Check for "X Lakh" / "X Crore" pattern
    base_value = 1.0
    multiplier = 1.0
    found_base = False
    found_mult = False
    
    for word in words:
        if word in WORD_TO_NUM:
            base_value = WORD_TO_NUM[word]
            found_base = True
        elif word in MULTIPLIERS:
            multiplier = MULTIPLIERS[word]
            found_mult = True
        else:
            try:
                base_value = float(word.replace(',', ''))
                found_base = True
            except ValueError:
                continue
    
    if found_mult:
        return base_value * multiplier
    elif found_base:
        return base_value
    
    return None  # Couldn't parse


def _parse_legacy_ledger(text: str) -> pd.DataFrame:
    """
    Parse a legacy ledger where records are run together on a single line.
    
    Input format examples:
        "2024-01-01 | Sales | 125000 2024-01-01 | COGS | 72000 ..."
        "2024-01-02 | Sales | One Lakh"
    
    Splits on date patterns and parses each record as Date | Type | Value.
    Handles text-based numbers like "One Lakh" → 100000.
    
    Returns a DataFrame with Date, Type, Value columns, or None.
    """
    if not text or len(text.strip()) < 10:
        return None
    
    # Join all lines into one string (handles line breaks within records)
    flat = ' '.join(text.split())
    
    # Check if this looks like a ledger (contains dates and pipes)
    date_pattern = re.compile(r'\d{4}-\d{2}-\d{2}')
    if not date_pattern.search(flat) or '|' not in flat:
        return None
    
    # Split on date boundaries: each record starts with a date
    # "2024-01-01 | Sales | 125000 2024-01-01 | COGS | 72000"
    # → split before each date occurrence
    parts = re.split(r'(?=\d{4}-\d{2}-\d{2})', flat)
    
    rows = []
    text_numbers_found = []
    
    for part in parts:
        part = part.strip()
        if not part:
            continue
        
        # Split by pipe
        fields = [f.strip() for f in part.split('|')]
        if len(fields) < 3:
            continue
        
        date_str = fields[0].strip()
        entry_type = fields[1].strip()
        value_str = fields[2].strip()
        
        # Validate date
        if not re.match(r'\d{4}-\d{2}-\d{2}$', date_str):
            continue
        
        # Convert value (handles "One Lakh", "125000", "-12000")
        original_value = value_str
        value = _convert_text_number(value_str)
        if value is None:
            continue
        
        # Track if text number conversion happened
        try:
            float(value_str.replace(',', ''))
        except ValueError:
            text_numbers_found.append(f'{value_str} → {value}')
        
        rows.append({
            'Date': date_str,
            'Type': entry_type,
            'Value': value,
            '_original_value': original_value,
        })
    
    if len(rows) < 2:
        return None
    
    df = pd.DataFrame(rows)
    
    # Convert Date to datetime
    try:
        df['Date'] = pd.to_datetime(df['Date'])
    except Exception:
        pass
    
    if text_numbers_found:
        print(f"  📝 Text numbers converted: {text_numbers_found}")
    
    print(f"  📊 Legacy ledger parsed: {len(df)} records, types={list(df['Type'].unique())}")
    return df


def _fix_wrapped_lines(text: str) -> str:
    """
    Fix line-wrapped delimited text by joining lines that are continuations.
    
    If a TXT file has lines wrapped at a character limit, some CSV rows will
    span multiple lines. This function detects the expected number of delimiters
    per row (from the header) and joins lines until each row is complete.
    """
    lines = text.split('\n')
    if len(lines) < 2:
        return text
    
    # Detect delimiter from header line
    header = lines[0]
    best_sep = ','
    best_count = 0
    for sep in [',', '\t', '|', ';']:
        count = header.count(sep)
        if count > best_count:
            best_count = count
            best_sep = sep
    
    if best_count < 1:
        return text  # No delimiter detected
    
    expected_fields = best_count  # number of separators in a complete row
    
    # Reconstruct lines: join until each line has the expected number of separators
    fixed_lines = []
    current = ''
    
    for line in lines:
        if current:
            stripped = current.rstrip('\r')
            # Add space if current doesn't end with the delimiter (wrapped mid-value)
            if stripped and not stripped.endswith(best_sep):
                current = stripped + ' ' + line
            else:
                current = stripped + line
        else:
            current = line
        
        if current.count(best_sep) >= expected_fields:
            fixed_lines.append(current)
            current = ''
    
    # Don't forget the last line
    if current.strip():
        fixed_lines.append(current)
    
    return '\n'.join(fixed_lines)


# ════════════════════════════════════════════════════════════
#  PDF TABLE EXTRACTION ENGINE (pdfplumber)
# ════════════════════════════════════════════════════════════

def _extract_tables_with_pdfplumber(file_path: str) -> pd.DataFrame:
    """
    Extract tables from a PDF using pdfplumber's layout engine.
    
    This is far more accurate than PyPDF2 text-based parsing because
    pdfplumber uses the actual PDF page layout (lines, rectangles,
    text positioning) to detect table boundaries and cell contents.
    
    Strategy:
      1. Open the PDF with pdfplumber
      2. Extract all tables from every page
      3. Filter out junk tables (too small, no headers, etc.)
      4. Score each table by quality (column count, row count, numeric content)
      5. Try to merge continuation tables across pages
      6. Return the best (or merged) DataFrame
    
    Returns a cleaned DataFrame, or None if no valid table found.
    """
    try:
        all_tables = []
        
        with pdfplumber.open(file_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                tables = page.extract_tables({
                    'vertical_strategy': 'lines_strict',
                    'horizontal_strategy': 'lines_strict',
                })
                
                # If strict mode found nothing, try with text-based detection
                if not tables:
                    tables = page.extract_tables({
                        'vertical_strategy': 'text',
                        'horizontal_strategy': 'text',
                        'snap_y_tolerance': 5,
                        'snap_x_tolerance': 5,
                    })
                
                for table_idx, table in enumerate(tables):
                    if not table or len(table) < 2:
                        continue
                    
                    # Clean None/empty cells
                    cleaned_table = []
                    for row in table:
                        cleaned_row = [
                            (cell.strip() if isinstance(cell, str) else '')
                            for cell in row
                        ]
                        cleaned_table.append(cleaned_row)
                    
                    # First row is header
                    headers = cleaned_table[0]
                    data_rows = cleaned_table[1:]
                    
                    # Skip if headers are all empty
                    valid_headers = [h for h in headers if h and len(h) > 0]
                    if len(valid_headers) < 2:
                        continue
                    
                    # Skip if no data rows
                    if len(data_rows) < 1:
                        continue
                    
                    # Build DataFrame
                    # Handle duplicate or empty header names
                    final_headers = []
                    seen = {}
                    for h in headers:
                        h = h if h else f'Column_{len(final_headers)}'
                        if h in seen:
                            seen[h] += 1
                            h = f"{h}_{seen[h]}"
                        else:
                            seen[h] = 0
                        final_headers.append(h)
                    
                    try:
                        df = pd.DataFrame(data_rows, columns=final_headers)
                        # Remove completely empty rows
                        df = df.replace('', np.nan).dropna(how='all').reset_index(drop=True)
                        df = df.fillna('')
                        
                        if len(df) >= 1 and len(df.columns) >= 2:
                            all_tables.append({
                                'df': df,
                                'page': page_num,
                                'table_idx': table_idx,
                                'score': _score_table_quality(df),
                            })
                    except Exception:
                        continue
        
        if not all_tables:
            return None
        
        # ── Try to merge continuation tables ──
        # If multiple tables across pages have identical column structure,
        # they're likely the same table split across page breaks
        merged = _merge_continuation_tables(all_tables)
        if merged is not None and len(merged) >= 2:
            merged = _clean_dataframe(merged)
            merged = _remove_repeated_headers(merged)
            print(f"  ✅ PDF tables merged (pdfplumber): {len(merged)} rows × {len(merged.columns)} cols")
            return merged
        
        # ── Return the highest-scoring table ──
        best = max(all_tables, key=lambda t: t['score'])
        if best['score'] >= 3.0 and len(best['df']) >= 2:
            df = _clean_dataframe(best['df'])
            df = _remove_repeated_headers(df)
            print(f"  ✅ PDF table extracted (pdfplumber, page {best['page'] + 1}): {len(df)} rows × {len(df.columns)} cols")
            return df
        
        return None
    
    except Exception as e:
        print(f"  ⚠️ pdfplumber extraction failed: {e}")
        return None


def _score_table_quality(df: pd.DataFrame) -> float:
    """
    Score a table's quality for ranking purposes.
    
    Factors:
      - Number of columns (more = better, usually)
      - Number of rows (more = better)
      - Percentage of numeric content (financial data is mostly numbers)
      - Presence of known financial column names
    """
    score = 0.0
    
    # Row count bonus
    score += min(len(df) / 5.0, 3.0)  # Up to 3 points for rows (capped at 15 rows)
    
    # Column count bonus
    score += min(len(df.columns) / 3.0, 2.0)  # Up to 2 points for columns
    
    # Numeric content bonus
    numeric_cells = 0
    total_cells = 0
    for col in df.columns:
        for val in df[col]:
            val_str = str(val).replace(',', '').strip()
            total_cells += 1
            try:
                float(val_str)
                numeric_cells += 1
            except (ValueError, TypeError):
                pass
    
    if total_cells > 0:
        numeric_ratio = numeric_cells / total_cells
        score += numeric_ratio * 3.0  # Up to 3 points for numeric density
    
    # Financial column name bonus
    financial_keywords = [
        'revenue', 'sales', 'profit', 'income', 'expense', 'cost', 'cogs',
        'amount', 'total', 'price', 'quantity', 'margin', 'tax', 'gst',
        'discount', 'net', 'gross', 'date', 'month', 'year', 'quarter',
        'category', 'product', 'region', 'department', 'order',
    ]
    col_names_lower = [str(c).lower() for c in df.columns]
    financial_matches = sum(
        1 for kw in financial_keywords
        if any(kw in col for col in col_names_lower)
    )
    score += min(financial_matches, 3)  # Up to 3 bonus points
    
    return score


def _merge_continuation_tables(tables: list) -> pd.DataFrame:
    """
    Merge tables that are continuations across PDF pages.
    
    If two or more tables have identical (or very similar) column structures,
    they are likely parts of the same table split across page breaks.
    Concatenate them vertically.
    """
    if len(tables) < 2:
        return None
    
    # Group tables by column structure
    groups = {}  # tuple(columns) -> [dfs]
    
    for t in tables:
        col_key = tuple(str(c).lower().strip() for c in t['df'].columns)
        if col_key not in groups:
            groups[col_key] = []
        groups[col_key].append(t)
    
    # Find the largest group (most pages with same structure = most likely the main table)
    best_group_key = max(groups, key=lambda k: len(groups[k]))
    best_group = groups[best_group_key]
    
    if len(best_group) < 2:
        return None
    
    # Sort by page number to maintain order
    best_group.sort(key=lambda t: (t['page'], t['table_idx']))
    
    # Concatenate all DataFrames in the group
    merged_df = pd.concat(
        [t['df'] for t in best_group],
        ignore_index=True
    )
    
    return merged_df


# ════════════════════════════════════════════════════════════
#  PDF FILE PARSER
# ════════════════════════════════════════════════════════════

def _parse_pdf_file(file_path: str, filename: str) -> Dict[str, Any]:
    """
    Parse PDF file — uses pdfplumber for intelligent table extraction,
    then falls back to PyPDF2 text-based parsing.
    
    Strategy priority:
      0. pdfplumber table extraction (highest accuracy — uses PDF layout)
      1. Dotted-leader P&L extraction (text-based)
      2. PyPDF2 text-based table reconstruction
      3. CSV-like delimiter parsing
      4. Raw text fallback
    """
    # ── Strategy 0: pdfplumber table extraction (BEST accuracy) ──
    # Uses the actual PDF layout (lines, rectangles, text positioning)
    # to detect and extract real tables — not text guessing.
    plumber_df = _extract_tables_with_pdfplumber(file_path)
    if plumber_df is not None and len(plumber_df) >= 2 and len(plumber_df.columns) >= 2:
        print(f"  ✅ PDF parsed via pdfplumber: {len(plumber_df)} rows × {len(plumber_df.columns)} cols")
        return {
            'type': 'tabular',
            'data': plumber_df,
            'format': 'pdf'
        }
    
    # ── Fallback: extract text with PyPDF2 for text-based strategies ──
    text = extract_pdf_text(file_path)
    if not text.strip():
        return {'type': 'text', 'data': '', 'format': 'pdf'}
    
    # ── Pre-processing: fix line-wrapped Indian numbers ──
    text = _fix_pdf_line_wrapped_numbers(text)
    
    # ── Strategy 1: P&L / financial statement with dotted leaders ──
    pnl_df = _extract_pnl_from_dotted_leaders(text)
    if pnl_df is not None and len(pnl_df) >= 2:
        print(f"  ✅ PDF parsed as P&L (dotted leaders): {len(pnl_df)} rows")
        return {
            'type': 'tabular',
            'data': pnl_df,
            'format': 'pdf'
        }
    
    # Strategy 2: Try to detect and parse tabular structure from text
    df = _extract_table_from_pdf_text(text)
    if df is not None and len(df) >= 2 and len(df.columns) >= 2:
        df = _clean_dataframe(df)
        # Remove repeated header rows (PDF page breaks repeat column headers)
        df = _remove_repeated_headers(df)
        print(f"  ✅ PDF parsed as tabular: {len(df)} rows × {len(df.columns)} cols")
        return {
            'type': 'tabular',
            'data': df,
            'format': 'pdf'
        }
    
    # Strategy 3: Try CSV-like parsing of the entire text
    for sep in [',', '\t', '|', ';']:
        try:
            df = pd.read_csv(io.StringIO(text), sep=sep, engine='python', on_bad_lines='skip')
            if len(df.columns) >= 2 and len(df) >= 2:
                valid_cols = sum(1 for c in df.columns if isinstance(c, str) and len(c.strip()) > 0 and len(c) < 100)
                if valid_cols >= 2:
                    df = _clean_dataframe(df)
                    print(f"  ✅ PDF parsed as delimited tabular: {len(df)} rows × {len(df.columns)} cols")
                    return {
                        'type': 'tabular',
                        'data': df,
                        'format': 'pdf'
                    }
        except Exception:
            continue
    
    # Strategy 4: Return as raw text
    print(f"  ℹ️ PDF treated as plain text: {len(text)} chars")
    return {
        'type': 'text',
        'data': text,
        'format': 'pdf'
    }


def _fix_pdf_line_wrapped_numbers(text: str) -> str:
    """
    Fix Indian-format numbers that are split across lines during PDF extraction.
    
    Examples:
        '1,25,\n40,000'   →  '1,25,40,000'
        '72,00,\n000'     →  '72,00,000'
    
    Pattern: a line ending with comma + digits + comma, 
    followed by a line starting with digits (possibly with commas).
    """
    # Join lines where a line ends with "<digits>," and next starts with "<digits>"
    text = re.sub(r'(\d,)\s*\n\s*(\d)', r'\1\2', text)
    return text


def _extract_pnl_from_dotted_leaders(text: str) -> pd.DataFrame:
    """
    Extract a P&L / financial summary from text with dotted-leader formatting.
    
    Matches lines like:
        Revenue from operations .................... 1,25,40,000
        COGS ......................................... 72,00,000
        Net Profit .................................. 32,40,000
    
    Returns a 2-column DataFrame (Metric, Value) suitable for
    vertical P&L detection in DataQueryEngine.
    """
    # Pattern: Label (with optional dots/spaces) followed by an Indian/international number
    # The label is everything before the dots or big whitespace gap
    # The value is the last number token on the line
    pattern = re.compile(
        r'^(.+?)\s*[.\s]{3,}\s*([\d,]+(?:\.\d+)?)\s*$',
        re.MULTILINE
    )
    
    matches = pattern.findall(text)
    if not matches or len(matches) < 2:
        return None
    
    rows = []
    for label_raw, value_raw in matches:
        label = label_raw.strip().rstrip('.')
        # Parse the Indian number: remove commas → float
        try:
            value = float(value_raw.replace(',', ''))
        except ValueError:
            continue
        rows.append((label, value))
    
    if len(rows) < 2:
        return None
    
    df = pd.DataFrame(rows, columns=['Metric', 'Value'])
    print(f"  📊 P&L extracted: {list(df['Metric'].values)} → {list(df['Value'].values)}")
    return df


def _extract_table_from_pdf_text(text: str) -> pd.DataFrame:
    """
    Reconstruct a table from PDF text where columns are listed
    as headers followed by values in a repeating pattern.
    
    Common PDF table extraction pattern:
      Header1 Header2 Header3
      val1    val2    val3
      val4    val5    val6
    
    Or vertical pattern (PyPDF2 often extracts this way):
      Header1
      Header2
      Header3
      val1
      val2
      val3
      val4
      val5
      val6
    """
    if not text or len(text.strip()) < 20:
        return None
    
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    if len(lines) < 3:
        return None
    
    # ── Pattern A: Detect horizontal table (space/tab separated) ──
    # Check if first line looks like a header and subsequent lines have similar structure
    first_parts = re.split(r'\s{2,}|\t', lines[0])
    if len(first_parts) >= 3:
        try:
            rows = []
            for line in lines:
                parts = re.split(r'\s{2,}|\t', line)
                if len(parts) >= len(first_parts) - 1:  # allow slight mismatch
                    rows.append(parts[:len(first_parts)])
            
            if len(rows) >= 3:  # header + at least 2 data rows
                df = pd.DataFrame(rows[1:], columns=rows[0])
                if len(df) >= 2:
                    return df
        except Exception:
            pass
    
    # ── Pattern B: Vertical repeating pattern ──
    # Headers appear once at the top, then values repeat in same order
    # Try to detect the header block by finding known column-like names
    known_headers = [
        'product', 'date', 'sale', 'sales', 'rep', 'region', 'amount',
        'quantity', 'category', 'cost', 'price', 'customer', 'discount',
        'payment', 'channel', 'revenue', 'profit', 'id', 'name', 'type',
        'brand', 'unit', 'order', 'invoice', 'total', 'month', 'year'
    ]
    
    # Find potential header lines at start
    header_lines = []
    for i, line in enumerate(lines):
        line_lower = line.lower().replace('_', ' ').replace('-', ' ')
        # Check if line looks like a column header:
        # - Contains known header keywords
        # - Short enough (single column name, not a title)
        # - Not purely numeric
        # - Looks like a column identifier (few words, contains underscores typically)
        word_count = len(line.split())
        is_header_like = (
            any(h in line_lower for h in known_headers) and
            len(line) < 60 and
            word_count <= 3 and  # Column names are usually 1-3 words
            not re.match(r'^[\d.,\-]+$', line)  # not purely numeric
        )
        if is_header_like and i < 30:  # headers should be near the top
            header_lines.append(line)
        elif not is_header_like and header_lines and len(header_lines) >= 2:
            break  # we've passed the header block
        elif i > 30 and not header_lines:
            break  # no headers found near top
    
    if len(header_lines) >= 2:
        ncols = len(header_lines)
        # Skip title lines (if first line is a title before headers)
        # Find where data values start
        header_end_idx = 0
        for i, line in enumerate(lines):
            if line == header_lines[-1]:
                header_end_idx = i + 1
                break
        
        data_lines = lines[header_end_idx:]
        
        # Group data lines into rows of ncols
        if len(data_lines) >= ncols:
            rows = []
            for i in range(0, len(data_lines) - ncols + 1, ncols):
                row = data_lines[i:i + ncols]
                rows.append(row)
            
            if len(rows) >= 2:
                try:
                    df = pd.DataFrame(rows, columns=header_lines)
                    return df
                except Exception:
                    pass
    
    return None


# ════════════════════════════════════════════════════════════
#  DOCX FILE PARSER
# ════════════════════════════════════════════════════════════

def _parse_docx_file(file_path: str, filename: str) -> Dict[str, Any]:
    """
    Parse DOCX file — extracts tables as DataFrames first,
    falls back to paragraph text.
    """
    doc = Document(file_path)
    
    # Strategy 1: Extract tables (preferred — most structured)
    if doc.tables:
        best_df = None
        best_rows = 0
        
        for table in doc.tables:
            try:
                df = _docx_table_to_dataframe(table)
                if df is not None and len(df) > best_rows:
                    best_df = df
                    best_rows = len(df)
            except Exception as e:
                print(f"  ⚠️ Error extracting DOCX table: {e}")
                continue
        
        if best_df is not None and len(best_df) >= 2 and len(best_df.columns) >= 2:
            best_df = _clean_dataframe(best_df)
            print(f"  ✅ DOCX parsed as tabular (from table): {len(best_df)} rows × {len(best_df.columns)} cols")
            return {
                'type': 'tabular',
                'data': best_df,
                'format': 'docx'
            }
    
    # Strategy 2: Try parsing paragraph text as delimited data
    text = '\n'.join(p.text for p in doc.paragraphs if p.text.strip())
    if text.strip():
        for sep in [',', '\t', '|', ';']:
            try:
                df = pd.read_csv(io.StringIO(text), sep=sep, engine='python', on_bad_lines='skip')
                if len(df.columns) >= 2 and len(df) >= 2:
                    valid_cols = sum(1 for c in df.columns if isinstance(c, str) and len(c.strip()) > 0 and len(c) < 100)
                    if valid_cols >= 2:
                        df = _clean_dataframe(df)
                        print(f"  ✅ DOCX parsed as tabular (from text): {len(df)} rows × {len(df.columns)} cols")
                        return {
                            'type': 'tabular',
                            'data': df,
                            'format': 'docx'
                        }
            except Exception:
                continue
    
    # Strategy 2.5: Extract financial data from natural language text
    if text.strip():
        fin_df = _extract_financial_from_text(text)
        if fin_df is not None and len(fin_df) >= 2:
            print(f"  ✅ DOCX parsed as financial data (from NL text): {len(fin_df)} rows")
            return {
                'type': 'tabular',
                'data': fin_df,
                'format': 'docx'
            }
    
    # Strategy 3: Return as raw text
    full_text = '\n'.join(p.text for p in doc.paragraphs)
    print(f"  ℹ️ DOCX treated as plain text: {len(full_text)} chars")
    return {
        'type': 'text',
        'data': full_text,
        'format': 'docx'
    }


def _extract_financial_from_text(text: str) -> pd.DataFrame:
    """
    Extract financial figures from natural language text.
    
    Handles patterns like:
        "Marketing expenses are projected at 18,50,000 INR"
        "IT infrastructure allocation: 9,75,000 INR"
        "Expected revenue contribution: 52,00,000 INR"
        "Net Profit ....................... 32,40,000"
    
    Returns a 2-column DataFrame (Metric, Value) or None.
    """
    if not text or len(text.strip()) < 20:
        return None
    
    # Known financial keywords to classify extracted items
    REVENUE_KEYWORDS = ['revenue', 'sales', 'income', 'turnover', 'contribution']
    EXPENSE_KEYWORDS = ['expense', 'cost', 'allocation', 'budget', 'spending']
    PROFIT_KEYWORDS = ['profit', 'earnings', 'net income', 'pat']
    
    # Pattern: capture a descriptive phrase followed by an Indian/international number
    # Handles: "Label ... <number> INR", "Label: <number> INR", "Label at <number> INR"
    patterns = [
        # "Marketing expenses are projected at 18,50,000 INR"
        re.compile(r'([A-Z][A-Za-z\s]+?(?:expense|cost|allocation|revenue|income|contribution|profit|budget|spending)[A-Za-z\s]*?)(?:are|is|was|were|:|\bat\b|=|→)[\s:]*?([\d,]+(?:\.\d+)?)\s*(?:INR|₹|Rs\.?|Rupees)?', re.IGNORECASE),
        # "IT infrastructure allocation: 9,75,000 INR"
        re.compile(r'([A-Z][A-Za-z\s]+?):\s*([\d,]+(?:\.\d+)?)\s*(?:INR|₹|Rs\.?|Rupees)?', re.IGNORECASE),
        # "Expected revenue contribution: 52,00,000 INR" 
        re.compile(r'([A-Z][A-Za-z\s]+?)\s+(?:at|of|is|=)\s*([\d,]+(?:\.\d+)?)\s*(?:INR|₹|Rs\.?|Rupees)?', re.IGNORECASE),
    ]
    
    extracted = {}
    for pattern in patterns:
        for match in pattern.finditer(text):
            label_raw = match.group(1).strip().rstrip(':').strip()
            value_raw = match.group(2).strip()
            
            # Skip very short labels or very small numbers
            if len(label_raw) < 3:
                continue
            
            try:
                value = float(value_raw.replace(',', ''))
            except ValueError:
                continue
            
            # Only keep meaningful financial figures (> 1000 to skip percentages etc.)
            if value < 1000:
                continue
            
            # Normalize label
            label = label_raw.strip()
            # Avoid duplicates — keep first occurrence
            if label not in extracted:
                extracted[label] = value
    
    if len(extracted) < 2:
        return None
    
    rows = list(extracted.items())
    df = pd.DataFrame(rows, columns=['Metric', 'Value'])
    print(f"  📊 Financial NL extracted: {dict(extracted)}")
    return df


def _docx_table_to_dataframe(table) -> pd.DataFrame:
    """
    Convert a python-docx Table object to a pandas DataFrame.
    Uses the first row as headers.
    """
    rows = table.rows
    if len(rows) < 2:
        return None
    
    # Extract header from first row
    headers = [cell.text.strip() for cell in rows[0].cells]
    
    # Check for valid headers
    if not headers or all(h == '' for h in headers):
        return None
    
    # Handle duplicate headers (add suffix)
    seen = {}
    unique_headers = []
    for h in headers:
        if h in seen:
            seen[h] += 1
            unique_headers.append(f"{h}_{seen[h]}")
        else:
            seen[h] = 0
            unique_headers.append(h)
    
    # Extract data rows
    data = []
    for row in rows[1:]:
        row_data = [cell.text.strip() for cell in row.cells]
        # Pad or truncate to match header length
        if len(row_data) < len(unique_headers):
            row_data.extend([''] * (len(unique_headers) - len(row_data)))
        elif len(row_data) > len(unique_headers):
            row_data = row_data[:len(unique_headers)]
        data.append(row_data)
    
    if not data:
        return None
    
    df = pd.DataFrame(data, columns=unique_headers)
    return df


# ════════════════════════════════════════════════════════════
#  SHARED UTILITIES
# ════════════════════════════════════════════════════════════

def _remove_repeated_headers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove rows that are actually repeated column headers.
    
    PDF page breaks often cause column headers to repeat in the data.
    These rows have column name strings as values (e.g., 'Sale_Date' in the 
    Sale_Date column). Detect and remove them.
    """
    if len(df) == 0:
        return df
    
    col_names_set = set(str(c).lower().strip() for c in df.columns)
    
    # Find string columns to check
    str_cols = [c for c in df.columns if df[c].dtype == 'object']
    if not str_cols:
        return df
    
    # A row is a repeated header if multiple string columns match column names
    def is_header_row(row):
        matches = 0
        for col in str_cols:
            val = str(row[col]).lower().strip()
            if val in col_names_set:
                matches += 1
        # If more than half of string columns match header names, it's a header row
        return matches >= len(str_cols) * 0.5
    
    mask = df.apply(is_header_row, axis=1)
    removed = mask.sum()
    if removed > 0:
        df = df[~mask].reset_index(drop=True)
        print(f"  🔧 Removed {removed} repeated header rows from PDF")
    
    return df

def _clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Post-process a DataFrame extracted from non-native formats:
    - Convert numeric-looking columns to numeric types
    - Clean whitespace from string columns
    - Drop completely empty rows/columns
    """
    # Drop fully empty rows and columns
    df = df.dropna(how='all').reset_index(drop=True)
    df = df.dropna(axis=1, how='all')
    
    # Clean string columns
    for col in df.columns:
        if df[col].dtype == 'object':
            df[col] = df[col].astype(str).str.strip()
    
    # Try to convert numeric columns
    for col in df.columns:
        if df[col].dtype == 'object':
            # Remove commas in numbers, try conversion
            cleaned = df[col].str.replace(',', '', regex=False)
            try:
                numeric_vals = pd.to_numeric(cleaned, errors='coerce')
                # If >70% of non-empty values are numeric, convert
                non_empty = (df[col] != '') & (df[col] != 'nan') & df[col].notna()
                if non_empty.sum() > 0:
                    numeric_ratio = numeric_vals.notna().sum() / non_empty.sum()
                    if numeric_ratio > 0.7:
                        df[col] = numeric_vals
            except Exception:
                pass
    
    return df


def extract_pdf_text(file_path: str) -> str:
    """Extract text from PDF file"""
    text = ""
    try:
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        text = f"Error extracting PDF: {str(e)}"
    return text


def extract_docx_text(file_path: str) -> str:
    """Extract text from DOCX file (legacy — paragraph text only)"""
    text = ""
    try:
        doc = Document(file_path)
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
    except Exception as e:
        text = f"Error extracting DOCX: {str(e)}"
    return text

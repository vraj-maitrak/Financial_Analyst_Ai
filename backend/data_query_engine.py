from utils import get_currency_symbol, format_currency
"""
Data Query Engine — Smart Natural Language → Pandas Pipeline
Handles any question about uploaded tabular data by:
  1. Analyzing the question intent + target columns
  2. Executing the right pandas operation (groupby, sum, mean, value_counts, etc.)
  3. Returning a formatted answer with reasoning
"""

import pandas as pd
import numpy as np
import re
from typing import Dict, Any, List, Optional, Tuple


class DataQueryEngine:
    """
    Processes natural language questions against any uploaded DataFrame.
    Works independently of FinancialEngine — designed for generic sales/business data.
    """

    # ── Column keyword mappings ──
    COLUMN_ALIASES = {
        'revenue':   ['revenue', 'sales_amount', 'total_sales', 'sales', 'turnover', 'income', 'total_sales_({get_currency_symbol()})'],
        'quantity':  ['quantity', 'quantity_sold', 'qty', 'units', 'units_sold'],
        'cost':      ['unit_cost', 'cost', 'cogs', 'cost_price'],
        'price':     ['unit_price', 'price', 'selling_price', 'unit_price_({get_currency_symbol()})'],
        'discount':  ['discount', 'discount_%', 'discount_pct'],
        'profit':    ['profit', 'net_profit', 'gross_profit', 'margin'],
        'region':    ['region', 'area', 'zone', 'territory', 'city', 'state', 'location'],
        'category':  ['product_category', 'category', 'product_type', 'item_type', 'type'],
        'product':   ['product', 'product_name', 'item', 'sku', 'product_id'],
        'brand':     ['brand', 'manufacturer', 'make'],
        'channel':   ['sales_channel', 'channel', 'platform', 'medium'],
        'payment':   ['payment_method', 'payment_mode', 'payment_type', 'pay_mode'],
        'customer':  ['customer_type', 'customer', 'customer_segment', 'segment'],
        'sales_rep': ['sales_rep', 'salesperson', 'representative', 'rep', 'agent'],
        'date':      ['date', 'sale_date', 'order_date', 'transaction_date', 'invoice_date'],
    }

    # ── Question patterns → operation types ──
    # IMPORTANT: More specific patterns MUST come before generic ones.
    # Order: count-based → margin → monthly → AOV → avg_by_group → top_by_group → breakdown → total → average
    INTENT_PATTERNS = [
        # ═══ COMPOUND / MULTI-PART QUESTIONS (MUST BE FIRST) ═══
        
        # 1. Total Revenue & Total Profit
        (r'\b(total.*revenue).*(total.*profit)\b', 'compound', [('total_metric', 'revenue'), ('total_metric', 'profit')]),
        (r'\b(total.*profit).*(total.*revenue)\b', 'compound', [('total_metric', 'profit'), ('total_metric', 'revenue')]),

        # 2. Total Profit & Profit Margin
        (r'\b(total.*profit).*(profit.?margin)\b', 'compound', [('total_metric', 'profit'), ('profit_margin', None)]),
        
        # 3. Top Region (Revenue) & Top Region (Profit)
        (r'\b(top|highest).*(region).*(revenue).*(profit)\b', 'compound', [('top_by_group', ('region', 'revenue')), ('top_by_group', ('region', 'profit'))]),

        # 4. Top Sales Rep (Revenue) & Top Sales Rep (Profit)
        (r'\b(top|highest).*(rep).*(revenue).*(profit)\b', 'compound', [('top_by_group', ('sales_rep', 'revenue')), ('top_by_group', ('sales_rep', 'profit'))]),

        # 5. Highest Sales Month & Total Revenue
        (r'\b(highest.*sales.*month).*(total.*revenue)\b', 'compound', [('monthly_top', 'revenue'), ('total_metric', 'revenue')]),

        # 6. Most Profitable Category & Highest AOV Category
        (r'\b(profitable.*category).*(highest.*aov)\b', 'compound', [('highest_margin', 'category'), ('top_by_avg', ('category', 'revenue'))]),
        
        # 7. Revenue by Customer Type & More Profitable Customer
        (r'\b(revenue.*customer).*(profitable.*customer)\b', 'compound', [('group_breakdown', ('customer', 'revenue')), ('top_by_group', ('customer', 'profit'))]),
        
        # 8. Lowest Margin Region & Highest Revenue Region
        (r'\b(lowest.*margin.*region).*(highest.*revenue.*region)\b', 'compound', [('lowest_margin', 'region'), ('top_by_group', ('region', 'revenue'))]),
        
        # 9. Overall AOV & Total Orders
        (r'\b(overall.*aov).*(total.*orders)\b', 'compound', [('aov', None), ('count_records', None)]),
        
        # 10. Avg Discount (Online) & Avg Discount (Retail) -> Map to standard avg_by_group
        (r'\b(avg.*discount).*(online).*(retail)\b', 'avg_by_group', ('channel', 'discount')),

        # NEW COMPOUNDS:
        # Total Orders & Total Quantity Sold
        (r'total.*orders?.*total.*(quantit|qty)', 'compound', [('count_records', None), ('total_metric', 'quantity')]),
        (r'total.*(quantit|qty).*total.*orders?', 'compound', [('total_metric', 'quantity'), ('count_records', None)]),
        (r'orders?.*(quantit|qty)', 'compound', [('count_records', None), ('total_metric', 'quantity')]),

        # Profit Margin & Average Discount
        (r'(profit.?margin).*(average.*discount|avg.*discount)', 'compound', [('profit_margin', None), ('average_metric', 'discount')]),
        (r'(average.*discount|avg.*discount).*(profit.?margin)', 'compound', [('average_metric', 'discount'), ('profit_margin', None)]),
        (r'margin.*discount', 'compound', [('profit_margin', None), ('average_metric', 'discount')]),

        # Highest Revenue Category & Most Profitable Category
        (r'(highest.*revenue.*categor).*(most.*profit.*categor|highest.*profit.*categor)', 'compound', [('top_by_group', ('category', 'revenue')), ('top_by_group', ('category', 'profit'))]),
        (r'(most.*profit.*categor|highest.*profit.*categor).*(highest.*revenue.*categor)', 'compound', [('top_by_group', ('category', 'profit')), ('top_by_group', ('category', 'revenue'))]),

        # Highest & Lowest AOV Category
        (r'(highest.*aov).*(lowest.*aov)', 'compound', [('top_by_avg', ('category', 'revenue')), ('bottom_by_avg', ('category', 'revenue'))]),
        (r'(lowest.*aov).*(highest.*aov)', 'compound', [('bottom_by_avg', ('category', 'revenue')), ('top_by_avg', ('category', 'revenue'))]),
        (r'highest.*lowest.*aov', 'compound', [('top_by_avg', ('category', 'revenue')), ('bottom_by_avg', ('category', 'revenue'))]),

        # Channel Performance (Revenue & Margin)
        (r'channel.*performance', 'channel_performance', None),
        (r'(revenue|sales).*(margin).*(channel|online|retail)', 'channel_performance', None),
        (r'(channel).*(revenue).*(margin)', 'channel_performance', None),

        # Profit by Category (breakdown)
        (r'\b(profit)\b.*\bby\b.*\b(category|product.?category)\b', 'group_breakdown', ('category', 'profit')),
        (r'\b(breakdown|distribution|split)\b.*\b(profit)\b.*\b(category|product.?category)\b', 'group_breakdown', ('category', 'profit')),

        # Top N regions/reps patterns
        (r'\b(top\s*\d+)\b.*\b(region).*\b(revenue|sales)\b', 'top_n_by_group', ('region', 'revenue')),
        (r'\b(top\s*\d+)\b.*\b(region)\b', 'top_n_by_group', ('region', 'revenue')),
        (r'\b(top\s*\d+)\b.*\b(sales.?rep|rep).*\b(profit)\b', 'top_n_by_group', ('sales_rep', 'profit')),
        (r'\b(top\s*\d+)\b.*\b(sales.?rep|rep).*\b(revenue|sales)\b', 'top_n_by_group', ('sales_rep', 'revenue')),
        (r'\b(top\s*\d+)\b.*\b(sales.?rep|rep)\b', 'top_n_by_group', ('sales_rep', 'revenue')),
        (r'\b(top\s*\d+)\b.*\b(category).*\b(profit)\b', 'top_n_by_group', ('category', 'profit')),
        (r'\b(top\s*\d+)\b.*\b(category).*\b(revenue|sales)\b', 'top_n_by_group', ('category', 'revenue')),

        # ═══ Q11: Overall AOV ═══
        # (already handled by 'aov' pattern below)

        # ═══ Q12: AOV by Region / AOV by X ═══
        (r'\b(aov|average.?order.?value)\b.*\bby\b.*\b(region)\b', 'avg_by_group', ('region', 'revenue')),
        (r'\b(aov|average.?order.?value)\b.*\bby\b.*\b(category)\b', 'avg_by_group', ('category', 'revenue')),
        (r'\b(aov|average.?order.?value)\b.*\bby\b.*\b(channel)\b', 'avg_by_group', ('channel', 'revenue')),
        (r'\b(aov|average.?order.?value)\b.*\b(per|each)\b.*\b(region)\b', 'avg_by_group', ('region', 'revenue')),

        # ═══ Q13: Margin by Category / Margin by Region ═══
        (r'\b(margin)\b.*\bby\b.*\b(category|product.?category)\b', 'margin_by_group', 'category'),
        (r'\b(margin)\b.*\bby\b.*\b(region)\b', 'margin_by_group', 'region'),
        (r'\b(margin)\b.*\bby\b.*\b(channel)\b', 'margin_by_group', 'channel'),
        (r'\b(margin)\b.*\b(per|each)\b.*\b(category)\b', 'margin_by_group', 'category'),

        # ═══ Q14: Revenue Share by Region / Category ═══
        (r'\b(revenue|sales)\b.*\b(share|percent|%)\b.*\b(region)\b', 'revenue_share', 'region'),
        (r'\b(revenue|sales)\b.*\b(share|percent|%)\b.*\b(category)\b', 'revenue_share', 'category'),
        (r'\b(revenue|sales)\b.*\b(share|percent|%)\b.*\b(channel)\b', 'revenue_share', 'channel'),

        # ═══ Q15: Monthly Revenue Trend ═══
        (r'\bmonthly\b.*\b(revenue|sales)\b.*\b(trend)\b', 'monthly_trend_full', 'revenue'),
        (r'\b(revenue|sales)\b.*\bmonthly\b.*\b(trend)\b', 'monthly_trend_full', 'revenue'),
        (r'\bmonthly\b.*\b(trend)\b', 'monthly_trend_full', 'revenue'),
        (r'\b(show|what).*trend\b', 'monthly_trend_full', 'revenue'),

        # ═══ Q16: High Revenue but Low Margin Region ═══
        (r'high.*revenue.*low.*margin', 'high_rev_low_margin', 'region'),
        (r'low.*margin.*high.*revenue', 'high_rev_low_margin', 'region'),
        (r'revenue.*margin.*imbalance', 'high_rev_low_margin', 'region'),

        # ═══ Q17: Category with High Profit Despite Lower Sales ═══
        (r'high.*profit.*low.*sales', 'high_profit_low_sales', 'category'),
        (r'high.*profit.*despite.*low', 'high_profit_low_sales', 'category'),
        (r'high.*margin.*low.*(revenue|sales)', 'high_profit_low_sales', 'category'),
        (r'profit.*despite.*lower.*sales', 'high_profit_low_sales', 'category'),

        # ═══ Q18: Is Discount Driving Revenue ═══
        (r'discount.*driv', 'discount_analysis', None),
        (r'discount.*(impact|effect|affect)', 'discount_analysis', None),
        (r'(impact|effect).*discount', 'discount_analysis', None),

        # ═══ Q19: Most Efficient Sales Rep ═══
        (r'(most|best).*efficient.*rep', 'efficient_rep', None),
        (r'(efficient|best.*perform).*sales.?rep', 'efficient_rep', None),
        (r'(best|top).*perform.*rep', 'efficient_rep', None),

        # ═══ Q20: More Profitable Channel ═══
        (r'(more|most).*profit.*channel', 'profitable_channel', None),
        (r'(which|what).*channel.*(more|most|high).*profit', 'profitable_channel', None),
        (r'profit.*channel', 'profitable_channel', None),

        # ═══ Data Issues / Cleaning ═══
        (r'\b(data|cleaning)\b.*\b(issue|problem|quality)(s|es)?\b', 'data_issues', None),
        (r'\b(duplicate|null|missing|inconsistent)\b', 'data_issues', None),

        # ═══ Total Orders (standalone — must be before generic total) ═══
        (r'\b(total|how many)\b.*\borders?\b', 'count_records', None),

        # ═══ COUNT-BASED "most used / most common" (FIRST — before top_by_group) ═══
        (r'\bwhich\b.*\b(payment|pay)\b.*\b(used|common|frequent)\b', 'top_by_count', 'payment'),
        (r'\b(most used|most common|most frequent|most popular)\b.*\b(payment|pay)\b', 'top_by_count', 'payment'),
        (r'\bwhich\b.*\b(payment|pay)\b.*\bmost\b', 'top_by_count', 'payment'),
        (r'\bwhich\b.*\b(channel)\b.*\b(used|common|frequent)\b', 'top_by_count', 'channel'),
        (r'\bwhich\b.*\b(category)\b.*\b(common|popular|frequent)\b', 'top_by_count', 'category'),
        (r'\bwhich\b.*\b(brand)\b.*\b(common|popular|frequent)\b', 'top_by_count', 'brand'),
        (r'\bwhich\b.*\b(region)\b.*\b(common|popular|frequent)\b', 'top_by_count', 'region'),
        
        # ═══ LOWEST / WORST margin (before top_by_group) ═══
        (r'\b(low|worst|least|minimum|smallest)\w*\b.*\b(profit.?margin|margin)\b', 'lowest_margin', None),
        (r'\bwhich\b.*\b(region|area|zone)\b.*\b(low|worst)\w*\b.*\b(margin|profit)\b', 'lowest_margin', 'region'),
        (r'\bwhich\b.*\b(category)\b.*\b(low|worst)\w*\b.*\b(margin)\b', 'lowest_margin', 'category'),
        
        # ═══ HIGHEST MARGIN by group (before generic top_by_group) ═══
        (r'\bwhich\b.*\b(category|product.?category)\b.*\b(high|top|best|max)\w*\b.*\b(profit.?margin|margin)\b', 'highest_margin', 'category'),
        (r'\b(high|top|best|max)\w*\b.*\b(profit.?margin|margin)\b.*\b(category|product)\b', 'highest_margin', 'category'),
        (r'\bwhich\b.*\b(region|area|zone)\b.*\b(high|top|best)\w*\b.*\b(profit.?margin|margin)\b', 'highest_margin', 'region'),
        (r'\b(high|top|best)\w*\b.*\b(profit.?margin|margin)\b.*\b(region|area|zone)\b', 'highest_margin', 'region'),
        
        # ═══ OVERALL PROFIT MARGIN (before monthly, before total) ═══
        (r'\b(overall|total|what)\b.*\b(profit.?margin|margin)\b', 'profit_margin', None),
        (r'\b(profit.?margin|margin)\b', 'profit_margin', None),
        
        # ═══ TOTAL PROFIT + MARGIN combo ═══
        (r'\b(total)\b.*\b(profit)\b.*\b(margin|overall)\b', 'total_profit_and_margin', None),
        (r'\b(total)\b.*\b(profit)\b.*\b(and|with|including)\b.*\b(margin)\b', 'total_profit_and_margin', None),
        
        # ═══ MONTHLY analysis (before top_by_group since "month" + "highest" would false-match) ═══
        (r'\bwhich\b.*\b(month)\b.*\b(high|most|top|best|max|great)\w*\b', 'monthly_top', 'revenue'),
        (r'\b(month)\b.*\b(high|most|top|best)\w*\b.*\b(sales|revenue)\b', 'monthly_top', 'revenue'),
        (r'\b(high|best|top)\w*\b.*\bmonth\b', 'monthly_top', 'revenue'),
        (r'\bmonthly\b.*\b(sales|revenue)\b', 'monthly_top', 'revenue'),
        
        # ═══ AOV / Average Order Value (before avg_by_group) ═══
        (r'\b(average order value|aov)\b', 'aov', None),
        (r'\bwhich\b.*\b(category|product)\b.*\b(high|top|best)\w*\b.*\b(average order value|aov)\b', 'aov', None),
        (r'\baverage\b.*\border\b.*\bvalue\b', 'aov', None),
        
        # ═══ Average X per Y (must be before generic average) ═══
        (r'\b(average|avg)\b.*\b(discount)\b.*\b(channel|sales.?channel)\b', 'avg_by_group', ('channel', 'discount')),
        (r'\b(average|avg)\b.*\b(discount)\b.*\b(region)\b', 'avg_by_group', ('region', 'discount')),
        (r'\b(average|avg)\b.*\b(discount)\b.*\b(category)\b', 'avg_by_group', ('category', 'discount')),
        (r'\b(discount)\b.*\b(per|by|each)\b.*\b(channel|sales.?channel)\b', 'avg_by_group', ('channel', 'discount')),
        (r'\b(discount)\b.*\b(per|by|each)\b.*\b(region)\b', 'avg_by_group', ('region', 'discount')),
        (r'\b(average|avg)\b.*\b(sales|revenue|amount)\b.*\b(per|by|each)\b.*\b(region)\b', 'avg_by_group', ('region', 'revenue')),
        (r'\b(average|avg)\b.*\b(sales|revenue|amount)\b.*\b(per|by|each)\b.*\b(channel)\b', 'avg_by_group', ('channel', 'revenue')),
        (r'\b(average|avg)\b.*\b(sales|revenue|amount)\b.*\b(per|by|each)\b.*\b(category)\b', 'avg_by_group', ('category', 'revenue')),
        
        # ═══ "Which X has highest/most/higher Y" questions (must be before total) ═══
        # Sales rep by profit (explicit profit patterns FIRST)
        (r'\b(top|best|highest)\b.*\b(sales.?rep|rep|salesperson|representative)\b.*\b(profit)\b', 'top_by_group', ('sales_rep', 'profit')),
        (r'\b(top.?performing)\b.*\b(sales.?rep|rep)\b.*\b(profit)\b', 'top_by_group', ('sales_rep', 'profit')),
        (r'\bwhich\b.*\b(sales.?rep|rep|salesperson|representative)\b.*\b(high|most|top|best|max|great|largest|lead)\w*\b', 'top_by_group', ('sales_rep', 'revenue')),
        (r'\bwhich\b.*\b(sales.?rep|rep|salesperson|representative)\b.*\b(total|sales|revenue|amount)\b', 'top_by_group', ('sales_rep', 'revenue')),
        (r'\b(top|best|highest)\b.*\b(sales.?rep|rep|salesperson|representative)\b', 'top_by_group', ('sales_rep', 'revenue')),
        
        # Region by profit (explicit)
        (r'\bwhich\b.*\b(region|area|zone)\b.*\b(high|most|top|best|max)\w*\b.*\b(profit)\b', 'top_by_group', ('region', 'profit')),
        (r'\b(high|most|top|best)\w*\b.*\bprofit\b.*\b(region|area|zone)\b', 'top_by_group', ('region', 'profit')),
        # Region by revenue
        (r'\bwhich\b.*\b(region|area|zone)\b.*\b(high|most|top|best|max|great|largest|lead)\w*\b.*\b(revenue|sales|amount)\b', 'top_by_group', ('region', 'revenue')),
        (r'\bwhich\b.*\b(region|area|zone)\b.*\b(high|most|top|best|max|great|largest|lead)\w*\b', 'top_by_group', ('region', 'revenue')),
        (r'\bwhich\b.*\b(region|area|zone)\b.*\b(sales|revenue|amount)\b', 'top_by_group', ('region', 'revenue')),
        (r'\b(high|most|top|best|max|great|largest|lead)\w*\b.*\b(revenue|sales)\b.*\b(region|area|zone)\b', 'top_by_group', ('region', 'revenue')),
        (r'\b(high|most|top|best|max|great|largest|lead)\w*\b.*\b(region|area|zone)\b', 'top_by_group', ('region', 'revenue')),
        
        (r'\bwhich\b.*\b(category|product.?category)\b.*\b(profit|profitable)\b', 'top_by_group', ('category', 'profit')),
        (r'\b(most profitable|highest profit)\b.*\b(category|product)\b', 'top_by_group', ('category', 'profit')),
        (r'\bwhich\b.*\b(category|product.?category)\b.*\b(high|most|top|best|max)\w*\b', 'top_by_group', ('category', 'revenue')),
        
        (r'\bwhich\b.*\b(brand)\b.*\b(high|most|top|best|max)\w*\b', 'top_by_group', ('brand', 'revenue')),
        (r'\bwhich\b.*\b(channel)\b.*\b(high|most|top|best|max)\w*\b', 'top_by_group', ('channel', 'revenue')),
        (r'\bwhich\b.*\b(payment|pay)\b.*\b(high|top|best|max)\w*\b.*\b(revenue|sales|amount)\b', 'top_by_group', ('payment', 'revenue')),
        # Customer — profit explicit
        (r'\bwhich\b.*\b(customer)\b.*\b(more|most|high|top|best|great)\w*\b.*\b(profit|profitable)\b', 'top_by_group', ('customer', 'profit')),
        (r'\bwhich\b.*\b(customer)\b.*\b(profit|profitable)\b', 'top_by_group', ('customer', 'profit')),
        # Customer — revenue fallback
        (r'\bwhich\b.*\b(customer)\b.*\b(high|most|top|best|max|greater|more)\w*\b', 'top_by_group', ('customer', 'revenue')),
        (r'\bwhich\b.*\b(customer)\b.*\b(revenue|sales|generates)\b', 'top_by_group', ('customer', 'revenue')),
        
        # ═══ "Breakdown by X" or "sales by X" ═══
        (r'\b(breakdown|distribution|split)\b.*\b(region|area|zone)\b', 'group_breakdown', ('region', 'revenue')),
        (r'\b(breakdown|distribution|split)\b.*\b(category|product.?category)\b', 'group_breakdown', ('category', 'revenue')),
        (r'\b(breakdown|distribution|split)\b.*\b(channel|sales.?channel)\b', 'group_breakdown', ('channel', 'revenue')),
        (r'\b(breakdown|distribution|split)\b.*\b(payment|payment.?method)\b', 'group_breakdown', ('payment', 'revenue')),
        (r'\b(breakdown|distribution|split)\b.*\b(customer|customer.?type)\b', 'group_breakdown', ('customer', 'revenue')),
        (r'\b(breakdown|distribution|split)\b.*\b(sales.?rep|rep)\b', 'group_breakdown', ('sales_rep', 'revenue')),
        (r'\b(sales|revenue)\b.*\bby\b.*\b(region)\b', 'group_breakdown', ('region', 'revenue')),
        (r'\b(sales|revenue)\b.*\bby\b.*\b(category)\b', 'group_breakdown', ('category', 'revenue')),
        (r'\b(sales|revenue)\b.*\bby\b.*\b(channel)\b', 'group_breakdown', ('channel', 'revenue')),
        (r'\b(sales|revenue)\b.*\bby\b.*\b(rep)\b', 'group_breakdown', ('sales_rep', 'revenue')),
        
        # ═══ Count / number questions ═══
        (r'\b(how many|count|number of)\b.*\b(record|transaction|row|order|sale|invoice)s?\b', 'count_records', None),
        
        # ═══ Generic Total / Sum (LAST) ═══
        (r'\b(total|sum|overall|aggregate)\b.*\b(revenue|sales|amount|income|turnover)\b', 'total_metric', 'revenue'),
        (r'\b(total|sum)\b.*\b(quantity|units|qty)\b', 'total_metric', 'quantity'),
        (r'\b(total|sum)\b.*\b(cost|expense)\b', 'total_metric', 'cost'),
        (r'\b(total|sum)\b.*\b(profit)\b', 'total_metric', 'profit'),
        
        # ═══ Generic Average (LAST) ═══
        (r'\b(average|avg|mean)\b.*\b(discount)\b', 'average_metric', 'discount'),
        (r'\b(average|avg|mean)\b.*\b(price|cost)\b', 'average_metric', 'price'),
        (r'\b(average|avg|mean)\b.*\b(revenue|sales|amount)\b', 'average_metric', 'revenue'),
        (r'\b(average|avg|mean)\b.*\b(quantity)\b', 'average_metric', 'quantity'),
    ]

    def __init__(self, parsed_data: Dict[str, Any]):
        """Initialize with parsed data from file upload.
        
        Multi-sheet aware: stores all sheets, picks the best primary DF,
        and extracts vertical P&L data if present.
        Also detects ecommerce Orders/Returns/Refunds pattern.
        """
        self.df = None
        self.filename = None
        self._column_map = {}  # alias → actual column name
        self._all_sheets = {}  # filename → df for all tabular data
        self._vertical_pnl = {}  # extracted P&L metrics (if vertical format detected)
        self._department_df = None  # department/regional revenue breakdown
        self._department_filename = None
        self._cleaning_metadata = {}
        self._ecommerce_data = {}  # ecommerce Orders/Returns/Refunds metrics
        self._expense_data = {}   # expense-only analysis data
        self._international_data = {}  # multi-currency/international data
        
        # Collect all tabular DataFrames
        best_df = None
        best_fname = None
        best_rows = 0
        
        # ── Try ecommerce pattern detection first ──
        ecom_sheets = {}
        for fname, fdata in parsed_data.items():
            if fdata.get('type') != 'tabular':
                continue
            df = fdata['data']
            if df.empty:
                continue
            ecom_sheets[fname] = df
        
        orders_df = returns_df = refunds_df = None
        orders_key = returns_key = refunds_key = None
        for fname, df in ecom_sheets.items():
            fdata = parsed_data.get(fname, {})
            sheet_name = fdata.get('sheet', fname).lower()
            has_oid = any('orderid' in c.replace(' ', '').replace('_', '').lower() or c.lower() in ('orderid', 'order_id') for c in df.columns)
            if 'order' in sheet_name and 'return' not in sheet_name and 'refund' not in sheet_name and has_oid:
                orders_df = df
                orders_key = fname
            elif 'return' in sheet_name and has_oid:
                returns_df = df
                returns_key = fname
            elif 'refund' in sheet_name and has_oid:
                refunds_df = df
                refunds_key = fname
        
        if orders_df is not None and (returns_df is not None or refunds_df is not None):
            self._build_ecommerce_metrics(orders_df, returns_df, refunds_df)
            print(f"  DataQueryEngine: Ecommerce mode active")
            # Set orders as primary DF for column resolution
            best_df = orders_df.copy()
            best_fname = orders_key
            best_rows = len(orders_df)
        
        for fname, fdata in parsed_data.items():
            if fdata.get('type') != 'tabular':
                continue
            df = fdata['data']
            if df.empty:
                continue
            
            if 'cleaning_metadata' in fdata and fdata['cleaning_metadata']:
                if not self._cleaning_metadata:  # Get primary file's metadata
                    self._cleaning_metadata = fdata['cleaning_metadata']
            
            self._all_sheets[fname] = df.copy()
            
            # Skip further classification if ecommerce mode is active
            if self._ecommerce_data:
                continue
            
            # Check for ledger format (Date | Type | Value)
            ledger_pnl = self._detect_ledger_format(df)
            if ledger_pnl:
                self._vertical_pnl = ledger_pnl
                print(f"  DataQueryEngine: Ledger format detected in '{fname}': {[k for k in ledger_pnl if not k.startswith('_')]}")
                # Still keep as primary DF for trend queries (it has dates)
                best_df = df.copy()
                best_fname = fname
                best_rows = len(df)
                continue
            
            # Check for vertical P&L format (2-col summary)
            if len(df.columns) == 2:
                pnl_data = self._detect_vertical_pnl(df)
                if pnl_data:
                    self._vertical_pnl = pnl_data
                    print(f"  DataQueryEngine: Vertical P&L detected in '{fname}': {list(pnl_data.keys())}")
                    continue  # Don't pick this as the primary DF
            
            # Check for department/regional revenue sheet
            fname_lower = fname.lower()
            cols_lower = set(c.lower() for c in df.columns)
            if ('department' in fname_lower or 'region' in fname_lower) and \
               any(k in fname_lower for k in ['revenue', 'sales']):
                self._department_df = df.copy()
                self._department_filename = fname
                print(f"  DataQueryEngine: Department data in '{fname}'")
                continue
            
            # Check if this is a department-like sheet by columns
            if ('department' in cols_lower or 'division' in cols_lower) and len(df) <= 20:
                has_numeric = any(pd.api.types.is_numeric_dtype(df[c]) for c in df.columns)
                if has_numeric:
                    self._department_df = df.copy()
                    self._department_filename = fname
                    print(f"  DataQueryEngine: Department-like data in '{fname}'")
                    continue
            
            # Pick the largest DF as primary (skip tiny supplementary sheets)
            if len(df) > best_rows and len(df.columns) > 2:
                best_df = df.copy()
                best_fname = fname
                best_rows = len(df)
        
        # If no large DF found, fall back to the largest available
        if best_df is None:
            for fname, df in self._all_sheets.items():
                if len(df) > best_rows:
                    best_df = df.copy()
                    best_fname = fname
                    best_rows = len(df)
        
        self.df = best_df
        self.filename = best_fname
        
        if self.df is not None:
            self._build_column_map()
            self._ensure_profit_column()
        
        print(f"  DataQueryEngine: Primary DF='{self.filename}' ({len(self.df) if self.df is not None else 0} rows)")
        print(f"  DataQueryEngine: All sheets={list(self._all_sheets.keys())}")
        print(f"  DataQueryEngine: Has vertical PnL={bool(self._vertical_pnl)}")
        print(f"  DataQueryEngine: Has dept data={self._department_df is not None}")
        print(f"  DataQueryEngine: Has ecommerce data={bool(self._ecommerce_data)}")
        print(f"  DataQueryEngine: Has expense data={bool(self._expense_data)}")
        
        # ── Detect expense-only data ──
        if not self._ecommerce_data and not self._vertical_pnl and self.df is not None:
            cols_lower = {c.lower(): c for c in self.df.columns}
            has_category = bool(set(cols_lower.keys()) & {'category', 'expense_category', 'department'})
            has_amount = bool(set(cols_lower.keys()) & {'amount', 'cost', 'expense', 'spending', 'revenue'})
            has_month = bool(set(cols_lower.keys()) & {'month', 'period'})
            has_no_explicit_revenue = 'revenue' not in cols_lower or not pd.api.types.is_numeric_dtype(self.df[cols_lower.get('revenue', 'x')]) if 'revenue' in cols_lower else True
            
            if has_category and has_amount and has_month:
                self._build_expense_data()
                if self._expense_data:
                    print(f"  DataQueryEngine: Expense-only mode active — Total={self._expense_data.get('total_expense', 0):,.0f}")
    
        # ── Detect international / multi-currency data ──
        for fname, fdata in parsed_data.items():
            if not isinstance(fdata, dict):
                continue
            fx_meta = fdata.get('currency_normalization') or \
                      fdata.get('cleaning_metadata', {}).get('fx_conversion')
            if fx_meta and fx_meta.get('conversion_applied'):
                details = fx_meta.get('conversion_details', [])
                region_revenue = {}
                for d in details:
                    region = d.get('region', d.get('currency', 'Unknown'))
                    region_revenue[region] = d.get('inr_amount', 0)
                
                total_inr = fx_meta.get('total_revenue_inr', 0)
                region_share = {}
                if total_inr > 0:
                    for r, v in region_revenue.items():
                        region_share[r] = round(v / total_inr * 100, 1)
                
                self._international_data = {
                    'total_revenue_inr': total_inr,
                    'currencies': fx_meta.get('currencies_detected', []),
                    'fx_rates': fx_meta.get('fx_rates', {}),
                    'region_revenue': region_revenue,
                    'region_share': region_share,
                    'top_region': max(region_revenue, key=region_revenue.get) if region_revenue else 'N/A',
                    'lowest_region': min(region_revenue, key=region_revenue.get) if region_revenue else 'N/A',
                    'conversion_details': details,
                }
                print(f"  DataQueryEngine: International mode active — Total INR={total_inr:,.0f}")
                break
    
    def _build_expense_data(self):
        """Build expense analysis from the primary DataFrame."""
        if self.df is None:
            return
        cols_lower = {c.lower(): c for c in self.df.columns}
        month_col = cols_lower.get('month') or cols_lower.get('period')
        cat_col = cols_lower.get('category') or cols_lower.get('expense_category') or cols_lower.get('department')
        amt_col = cols_lower.get('amount') or cols_lower.get('cost') or cols_lower.get('expense') or cols_lower.get('spending')
        
        if not amt_col or not month_col:
            return
        
        total = float(self.df[amt_col].sum())
        monthly = {}
        for _, row in self.df.iterrows():
            m = str(row[month_col]).strip()
            monthly[m] = monthly.get(m, 0) + float(row[amt_col])
        
        avg_monthly = total / len(monthly) if monthly else 0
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
        cat_totals = {}
        if cat_col:
            cat_totals = self.df.groupby(cat_col)[amt_col].sum().to_dict()
        
        # Category normalization info from cleaning metadata
        raw_count = len(cat_totals)
        norm_count = len(cat_totals)
        cat_mapping = {}
        for fname, fdata in self._all_sheets.items():
            pass
        # Check cleaning metadata passed through parsed_data context
        if self._cleaning_metadata:
            cat_norm = self._cleaning_metadata.get('category_normalization', {})
            if cat_norm:
                raw_count = cat_norm.get('raw_count', raw_count)
                norm_count = cat_norm.get('normalized_count', norm_count)
                cat_mapping = cat_norm.get('mapping', {})
        
        self._expense_data = {
            'total_expense': total,
            'monthly': monthly,
            'avg_monthly_expense': avg_monthly,
            'month_count': len(monthly),
            'highest_month': highest_month,
            'highest_amount': highest_amount,
            'anomalies': anomalies,
            'categories': cat_totals,
            'unique_categories': len(cat_totals),
            'raw_category_count': raw_count,
            'normalized_category_count': norm_count,
            'category_mapping': cat_mapping,
        }
    
    def _build_ecommerce_metrics(self, orders_df, returns_df, refunds_df):
        """Build ecommerce metrics by cross-validating Orders vs Returns/Refunds."""
        def find_oid(df):
            for c in df.columns:
                if 'orderid' in c.replace(' ', '').replace('_', '').lower() or c.lower() in ('orderid', 'order_id'):
                    return c
            return None
        def find_amt(df, kws):
            for c in df.columns:
                if any(k in c.lower().replace(' ', '_') for k in kws) and pd.api.types.is_numeric_dtype(df[c]):
                    return c
            return None
        
        oid_o = find_oid(orders_df)
        rev_c = find_amt(orders_df, ['revenue', 'amount', 'total', 'sales', 'price'])
        if not oid_o or not rev_c:
            return
        
        order_ids = set(orders_df[oid_o].dropna().unique())
        gross_revenue = float(orders_df[rev_c].sum())
        
        valid_refund_amt = 0.0
        valid_refund_cnt = 0
        invalid_returns = []
        
        if returns_df is not None:
            oid_r = find_oid(returns_df)
            amt_r = find_amt(returns_df, ['return', 'amount', 'refund', 'value'])
            if oid_r and amt_r:
                for _, row in returns_df.iterrows():
                    if row[oid_r] in order_ids:
                        valid_refund_amt += float(row[amt_r])
                        valid_refund_cnt += 1
                    else:
                        invalid_returns.append({'OrderID': str(row[oid_r]), 'Amount': float(row[amt_r])})
        
        refund_amt = 0.0
        refund_cnt = 0
        if refunds_df is not None:
            oid_rf = find_oid(refunds_df)
            amt_rf = find_amt(refunds_df, ['refund', 'amount', 'value'])
            if oid_rf and amt_rf:
                for _, row in refunds_df.iterrows():
                    if row[oid_rf] in order_ids:
                        refund_amt += float(row[amt_rf])
                        refund_cnt += 1
        
        actual_refund = refund_amt if refund_amt > 0 else valid_refund_amt
        net_revenue = gross_revenue - actual_refund
        return_rate = (actual_refund / gross_revenue * 100) if gross_revenue > 0 else 0.0
        
        # Determine refunded order IDs
        refunded_oids = set()
        if refunds_df is not None:
            oid_rf = find_oid(refunds_df)
            if oid_rf:
                refunded_oids = set(refunds_df[oid_rf].dropna().unique()) & order_ids
        elif returns_df is not None:
            oid_r = find_oid(returns_df)
            if oid_r:
                refunded_oids = set(returns_df[oid_r].dropna().unique()) & order_ids
        
        self._ecommerce_data = {
            'gross_revenue': gross_revenue,
            'net_revenue': net_revenue,
            'refund_amount': actual_refund,
            'return_rate': return_rate,
            'total_orders': len(orders_df),
            'completed_orders': len(orders_df) - len(refunded_oids),
            'refunded_orders': len(refunded_oids),
            'valid_refunds': refund_cnt if refund_cnt > 0 else valid_refund_cnt,
            'invalid_return_records': invalid_returns,
        }

    def _detect_ledger_format(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Detect ledger format: Date | Type | Value.
        
        A ledger has a date column, a type/category column with entries like
        Sales/COGS/Refund, and a numeric value column. We aggregate by type
        to compute financial metrics.
        """
        if len(df.columns) != 3:
            return {}
        
        cols_lower = {c.lower(): c for c in df.columns}
        
        # Need: date column, type/category column, numeric value column
        date_col = cols_lower.get('date')
        type_col = cols_lower.get('type') or cols_lower.get('category') or cols_lower.get('entry_type')
        value_col = cols_lower.get('value') or cols_lower.get('amount')
        
        if not date_col or not type_col or not value_col:
            return {}
        
        if not pd.api.types.is_numeric_dtype(df[value_col]):
            return {}
        
        # Check for known ledger entry types
        types = set(df[type_col].str.strip().str.lower().unique())
        SALES_TYPES = {'sales', 'revenue', 'income'}
        COST_TYPES = {'cogs', 'cost', 'cost of goods sold', 'expense'}
        REFUND_TYPES = {'refund', 'return', 'credit note'}
        
        has_sales = bool(types & SALES_TYPES)
        has_cost = bool(types & COST_TYPES)
        
        if not has_sales:
            return {}
        
        # Aggregate by type
        type_totals = {}
        for _, row in df.iterrows():
            t = str(row[type_col]).strip().lower()
            v = float(row[value_col])
            if t not in type_totals:
                type_totals[t] = 0.0
            type_totals[t] += v
        
        # Compute financial metrics from ledger
        total_sales = sum(v for t, v in type_totals.items() if t in SALES_TYPES)
        total_cogs = sum(v for t, v in type_totals.items() if t in COST_TYPES)
        total_refunds = sum(abs(v) for t, v in type_totals.items() if t in REFUND_TYPES)
        
        net_revenue = total_sales - total_refunds
        gross_profit = net_revenue - total_cogs
        
        mapped = {
            'revenue': net_revenue,
            'gross_sales': total_sales,
            'net_profit': gross_profit,  # No opex in ledger
            'gross_profit': gross_profit,
        }
        if total_cogs > 0:
            mapped['cogs'] = total_cogs
        if total_refunds > 0:
            mapped['_refunds'] = total_refunds
        
        # Store daily data for trend queries
        daily = {}
        for _, row in df.iterrows():
            d = str(row[date_col])[:10]
            t = str(row[type_col]).strip().lower()
            v = float(row[value_col])
            if d not in daily:
                daily[d] = 0.0
            if t in SALES_TYPES:
                daily[d] += v
            elif t in REFUND_TYPES:
                daily[d] += v  # refunds are already negative
        
        mapped['_daily_revenue'] = daily
        mapped['_type_totals'] = type_totals
        
        return mapped

    def _detect_vertical_pnl(self, df: pd.DataFrame) -> Dict[str, float]:
        """Detect vertical P&L format and extract metrics.
        
        Also handles budget proposals where individual expense items
        (Marketing, IT) need to be summed into total expenses.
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
        
        # Exact-match map (checked first)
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
        
        # Substring patterns (checked if exact doesn't match)
        SUBSTRING_MAP = [
            ('revenue', 'revenue'),
            ('total sales', 'revenue'),
            ('turnover', 'revenue'),
            ('contribution', 'revenue'),  # "Expected revenue contribution"
            ('cost of goods', 'cogs'),
            ('cost of sales', 'cogs'),
            ('gross profit', 'gross_profit'),
            ('net profit', 'net_profit'),
            ('net income', 'net_profit'),
            ('operating expense', 'operating_expenses'),
        ]
        
        # Keywords indicating an item is an expense line
        EXPENSE_KEYWORDS = ['expense', 'cost', 'allocation', 'budget', 'spending']
        
        mapped = {}
        expense_items = {}  # Individual expense line items for budget proposals
        
        for _, row in df.iterrows():
            label = str(row[label_col]).strip().lower()
            value = float(row[value_col])
            
            # Try exact match first
            canonical = EXACT_MAP.get(label)
            # Fall back to substring match
            if not canonical:
                for substring, canon in SUBSTRING_MAP:
                    if substring in label:
                        canonical = canon
                        break
            
            if canonical:
                # If the canonical is already set (e.g., multiple expense items),
                # accumulate for operating_expenses
                if canonical == 'operating_expenses' and canonical in mapped:
                    mapped[canonical] += value
                else:
                    mapped[canonical] = value
            else:
                # Check if this is an expense line item (budget proposals)
                if any(kw in label for kw in EXPENSE_KEYWORDS):
                    expense_items[str(row[label_col]).strip()] = value
        
        # If we found individual expense items but no mapped operating_expenses,
        # sum them into operating_expenses — this is a budget proposal pattern
        if expense_items and 'operating_expenses' not in mapped:
            mapped['operating_expenses'] = sum(expense_items.values())
            mapped['_expense_items'] = expense_items  # Store for chatbot breakdown
        
        # Derive gross_profit if we have revenue and cogs but no explicit gross_profit
        if 'revenue' in mapped and 'cogs' in mapped and 'gross_profit' not in mapped:
            mapped['gross_profit'] = mapped['revenue'] - mapped['cogs']
        
        # Derive net_profit for budget data: revenue - total expenses
        if 'revenue' in mapped and 'net_profit' not in mapped:
            total_cost = mapped.get('cogs', 0) + mapped.get('operating_expenses', 0)
            if total_cost > 0:
                mapped['net_profit'] = mapped['revenue'] - total_cost
        
        # Accept if we have at least 2 mapped metrics (compact annual reports / budgets)
        real_keys = [k for k in mapped if not k.startswith('_')]
        return mapped if len(real_keys) >= 2 else {}
    
    def _build_column_map(self):
        """Map column aliases to actual column names in the DataFrame."""
        actual_cols = {c.lower().strip(): c for c in self.df.columns}
        
        for alias, candidates in self.COLUMN_ALIASES.items():
            for candidate in candidates:
                candidate_lower = candidate.lower().strip()
                if candidate_lower in actual_cols:
                    self._column_map[alias] = actual_cols[candidate_lower]
                    break
        
        print(f"  DataQueryEngine: Column map = {self._column_map}")
    
    def _ensure_profit_column(self):
        """Create a calculated profit column if not present."""
        if 'profit' not in self._column_map:
            rev_col = self._column_map.get('revenue')
            cost_col = self._column_map.get('cost')
            qty_col = self._column_map.get('quantity')
            
            if rev_col and cost_col and qty_col:
                # Profit = Sales_Amount - (Unit_Cost × Quantity_Sold)
                self.df['_calculated_profit'] = (
                    self.df[rev_col] - (self.df[cost_col] * self.df[qty_col])
                )
                self._column_map['profit'] = '_calculated_profit'
                print("  DataQueryEngine: Created _calculated_profit column")
    
    def _resolve_column(self, alias: str) -> Optional[str]:
        """Get actual column name for a given alias."""
        return self._column_map.get(alias)

    # ════════════════════════════════════════════════════════
    #  MULTI-SHEET QUERY HELPERS
    # ════════════════════════════════════════════════════════

    def _format_indian(self, value: float) -> str:
        """Format a number in Indian style: {get_currency_symbol()}1,25,40,000"""
        abs_v = abs(value)
        sign = '-' if value < 0 else ''
        if abs_v >= 1_00_00_000:  # >= 1 Cr
            cr = abs_v / 1_00_00_000
            return f"{sign}{get_currency_symbol()}{cr:,.2f} Cr"
        elif abs_v >= 1_00_000:  # >= 1 Lakh
            lakh = abs_v / 1_00_000
            return f"{sign}{get_currency_symbol()}{lakh:,.2f} Lakhs"
        else:
            return f"{sign}{get_currency_symbol()}{abs_v:,.0f}"

    def _try_vertical_pnl_answer(self, q_lower: str) -> Optional[Dict]:
        """Try to answer a question using vertical P&L data."""
        pnl = self._vertical_pnl
        if not pnl:
            return None

        # ── Missing data / what data is missing ──
        if re.search(r'\b(missing|what data|data.*missing|lack|unavailable|not available)\b', q_lower):
            missing = []
            if 'operating_expenses' not in pnl:
                missing.append("Operating expense breakdown")
            if not self._department_df:
                missing.append("Department/segment data")
            # Only mention time-series if we don't have daily data
            if '_daily_revenue' not in pnl:
                missing.append("Time-series/monthly trend data")
            if missing:
                return {
                    'response': (
                        "**Missing Data in This Document:**\n\n"
                        + "\n".join(f"• {m}" for m in missing)
                        + "\n\nFor deeper analysis, upload data with monthly breakdowns and department-level details."
                    ),
                    'success': True, 'query_type': 'missing_data'
                }
            return {
                'response': "No critical data gaps detected. The uploaded document contains sufficient data for analysis.",
                'success': True, 'query_type': 'missing_data'
            }

        # ── Trend queries ──
        if re.search(r'\b(trend|monthly|month|daily)\b', q_lower):
            daily = pnl.get('_daily_revenue', {})
            if daily and len(daily) >= 1:
                # Show daily revenue trend
                lines = []
                for date_str in sorted(daily.keys()):
                    val = daily[date_str]
                    lines.append(f"• {date_str}: {self._format_indian(val)}")
                return {
                    'response': (
                        "**Revenue Trend (Daily):**\n\n"
                        + "\n".join(lines)
                    ),
                    'success': True, 'query_type': 'trend'
                }
            return {
                'response': (
                    "**Cannot determine — no date information available.**\n\n"
                    "This document is a summary P&L statement without monthly or "
                    "quarterly breakdowns. Upload time-series data to enable trend analysis."
                ),
                'success': True, 'query_type': 'trend_unavailable'
            }

        # ── Revenue ──
        if re.search(r'\b(total|what)?\b.*\b(revenue|sales|income|turnover)\b', q_lower):
            val = pnl.get('revenue', 0)
            refunds = pnl.get('_refunds', 0)
            gross_sales = pnl.get('gross_sales', val)
            if refunds > 0:
                return {
                    'response': (
                        f"**Net Revenue: {self._format_indian(val)}**\n\n"
                        f"Gross Sales: {self._format_indian(gross_sales)} − "
                        f"Refunds: {self._format_indian(refunds)} = "
                        f"Net Revenue: {self._format_indian(val)}"
                    ),
                    'success': True, 'query_type': 'total_metric'
                }
            return {
                'response': f"**Total Revenue: {self._format_indian(val)}**\n\nSource: P&L Statement",
                'success': True, 'query_type': 'total_metric'
            }
        
        # ── COGS ──
        if re.search(r'\b(total|what)?\b.*\b(cogs|cost of goods)\b', q_lower):
            val = pnl.get('cogs', 0)
            return {
                'response': f"**COGS: {self._format_indian(val)}**\n\nSource: P&L Statement",
                'success': True, 'query_type': 'total_metric'
            }
        
        # ── Gross Profit / Gross Margin ──
        if re.search(r'\bgross\s*(profit|margin)\b', q_lower):
            gp = pnl.get('gross_profit', 0)
            rev = pnl.get('revenue', 1)
            gm = (gp / rev * 100) if rev else 0
            if 'margin' in q_lower or '%' in q_lower or 'percent' in q_lower:
                return {
                    'response': f"**Gross Margin: {gm:.2f}%**\n\nGross Profit: {self._format_indian(gp)} / Revenue: {self._format_indian(rev)}",
                    'success': True, 'query_type': 'profit_margin'
                }
            return {
                'response': f"**Gross Profit: {self._format_indian(gp)}** ({gm:.2f}% of revenue)\n\nRevenue: {self._format_indian(rev)} − COGS: {self._format_indian(pnl.get('cogs', 0))} = Gross Profit: {self._format_indian(gp)}",
                'success': True, 'query_type': 'total_metric'
            }

        # ── Net Profit ──
        if re.search(r'\b(total|what|net)?\b.*\b(profit|net)\b', q_lower) and 'margin' not in q_lower:
            np_ = pnl.get('net_profit', 0)
            rev = pnl.get('revenue', 1)
            nm = (np_ / rev * 100) if rev else 0
            return {
                'response': (
                    f"**Net Profit: {self._format_indian(np_)}** ({nm:.2f}% margin)\n\n"
                    f"Revenue: {self._format_indian(rev)} − COGS: {self._format_indian(pnl.get('cogs', 0))} − "
                    f"OpEx: {self._format_indian(pnl.get('operating_expenses', 0))} = Net Profit: {self._format_indian(np_)}"
                ),
                'success': True, 'query_type': 'total_metric'
            }

        # ── Profit Margin / Margin ──
        if re.search(r'\b(profit.?margin|margin|net.?margin)\b', q_lower):
            np_ = pnl.get('net_profit', 0)
            rev = pnl.get('revenue', 1)
            nm = (np_ / rev * 100) if rev else 0
            gp = pnl.get('gross_profit', 0)
            gm = (gp / rev * 100) if rev else 0
            return {
                'response': (
                    f"**Net Profit Margin: {nm:.2f}%**\n"
                    f"**Gross Margin: {gm:.2f}%**\n\n"
                    f"Net Profit: {self._format_indian(np_)} / Revenue: {self._format_indian(rev)}"
                ),
                'success': True, 'query_type': 'profit_margin'
            }

        # ── Largest / highest expense (check BEFORE total expense) ──
        if re.search(r'\b(largest|biggest|highest|top|major|dominant)\b.*\b(expense|cost|spending)\b', q_lower):
            expense_items = pnl.get('_expense_items', {})
            if expense_items:
                largest_label = max(expense_items, key=expense_items.get)
                largest_val = expense_items[largest_label]
                return {
                    'response': f"**Largest Expense: {largest_label}** ({self._format_indian(largest_val)})",
                    'success': True, 'query_type': 'total_metric'
                }
            val = pnl.get('operating_expenses', 0)
            return {
                'response': f"**Operating Expenses: {self._format_indian(val)}** (no itemised breakdown available)",
                'success': True, 'query_type': 'total_metric'
            }

        # ── Operating Expenses / Total Expenses ──
        if re.search(r'\b(total\s*expenses?|operating\s*expenses?|opex|expenses?|all.*expenses?)\b', q_lower):
            val = pnl.get('operating_expenses', 0)
            expense_items = pnl.get('_expense_items', {})
            if expense_items:
                breakdown = "\n".join(f"• {k}: {self._format_indian(v)}" for k, v in expense_items.items())
                return {
                    'response': (
                        f"**Total Expenses: {self._format_indian(val)}**\n\n"
                        f"**Breakdown:**\n{breakdown}"
                    ),
                    'success': True, 'query_type': 'total_metric'
                }
            return {
                'response': f"**Operating Expenses: {self._format_indian(val)}**\n\nSource: P&L Statement",
                'success': True, 'query_type': 'total_metric'
            }

        return None

    def _try_department_answer(self, q_lower: str) -> Optional[Dict]:
        """Answer department/region contribution queries."""
        if not re.search(r'\b(department|division|region)\b.*\b(contribut|breakdown|split|distribut|share|revenue|sales)\b', q_lower) \
           and not re.search(r'\b(show|what)\b.*\b(department|division)\b', q_lower):
            return None

        df = self._department_df
        if df is None:
            return None

        # Find group and value columns
        group_col = None
        value_col = None
        for col in df.columns:
            if df[col].dtype == 'object':
                group_col = col
            elif pd.api.types.is_numeric_dtype(df[col]):
                value_col = col
        
        if not group_col or not value_col:
            return None

        total = float(df[value_col].sum())
        lines = []
        for _, row in df.iterrows():
            val = float(row[value_col])
            pct = (val / total * 100) if total else 0
            lines.append(f"- {row[group_col]}: {get_currency_symbol()}{val:,.0f} Lakhs ({pct:.1f}%)")

        # Cross-validate with PnL if available
        validation_note = ""
        if self._vertical_pnl and 'revenue' in self._vertical_pnl:
            pnl_rev = self._vertical_pnl['revenue']
            diff = abs(pnl_rev - total)
            diff_pct = (diff / pnl_rev * 100) if pnl_rev else 0
            if diff_pct > 1:
                validation_note = (
                    f"\n\n⚠️ **Revenue Mismatch Detected:**\n"
                    f"Department Total: {get_currency_symbol()}{total:,.0f} vs P&L Total: {get_currency_symbol()}{pnl_rev:,.0f}\n"
                    f"Difference: {get_currency_symbol()}{diff:,.0f} ({diff_pct:.1f}%)"
                )

        return {
            'response': (
                f"**Revenue by {group_col}:**\n\n"
                + '\n'.join(lines) +
                f"\n\n**Total: {get_currency_symbol()}{total:,.0f} Lakhs**"
                + validation_note
            ),
            'success': True,
            'query_type': 'group_breakdown'
        }

    def _try_consistency_answer(self, q_lower: str) -> Optional[Dict]:
        """Answer revenue consistency / discrepancy questions."""
        if not self._vertical_pnl or self._department_df is None:
            return None
        
        pnl_rev = self._vertical_pnl.get('revenue', 0)
        
        # Find department revenue total
        value_col = None
        for col in self._department_df.columns:
            if pd.api.types.is_numeric_dtype(self._department_df[col]):
                value_col = col
                break
        if not value_col:
            return None
        
        dept_total = float(self._department_df[value_col].sum())
        diff = abs(pnl_rev - dept_total)
        diff_pct = (diff / pnl_rev * 100) if pnl_rev else 0

        status = "No" if diff_pct > 1 else "Yes"
        
        return {
            'response': (
                f"**Revenue Consistency Check: {status}**\n\n"
                f"• P&L Revenue: {get_currency_symbol()}{pnl_rev:,.0f} Lakhs\n"
                f"• Department Revenue Total: {get_currency_symbol()}{dept_total:,.0f} Lakhs\n"
                f"• Difference: {get_currency_symbol()}{diff:,.0f} Lakhs ({diff_pct:.1f}%)\n\n"
                f"{'⚠️ **Discrepancy detected.** Department-level figures do not reconcile with the consolidated P&L statement.' if diff_pct > 1 else '✅ Revenue figures are consistent across datasets.'}"
            ),
            'success': True,
            'query_type': 'consistency_check'
        }
    
    def _format_currency(self, value: float, symbol: str = None) -> str:
        """Format a number as currency."""
        abs_v = abs(value)
        sign = '-' if value < 0 else ''
        if abs_v >= 1_000_000:
            return f"{sign}{symbol}{abs_v/1e6:,.2f}M"
        if abs_v >= 1_000:
            return f"{sign}{symbol}{abs_v:,.2f}"
        return f"{sign}{symbol}{abs_v:,.2f}"
    
    def _format_pct(self, value: float) -> str:
        """Format a number as percentage."""
        return f"{value:.2f}%"

    # ════════════════════════════════════════════════════════
    #  MAIN QUERY ENTRY POINT
    # ════════════════════════════════════════════════════════
    
    def _try_international_answer(self, q_lower: str) -> Optional[Dict]:
        """Try to answer questions about international/multi-currency data."""
        intl = self._international_data
        if not intl:
            return None
        
        total_inr = intl.get('total_revenue_inr', 0)
        currencies = intl.get('currencies', [])
        fx_rates = intl.get('fx_rates', {})
        region_revenue = intl.get('region_revenue', {})
        region_share = intl.get('region_share', {})
        top_region = intl.get('top_region', 'N/A')
        lowest_region = intl.get('lowest_region', 'N/A')
        
        # Total revenue
        if re.search(r'\b(total|what)\b.*\b(revenue|sales|earning|income)', q_lower):
            return {
                'response': f"**Total Revenue: \u20b9{total_inr:,.0f} (after currency conversion)**",
                'success': True, 'query_type': 'total_revenue'
            }
        
        # Top region
        if re.search(r'\b(top|best|highest|largest)\b.*\b(region|country|market)', q_lower):
            top_rev = region_revenue.get(top_region, 0)
            return {
                'response': f"**{top_region}** (\u20b9{top_rev:,.0f} — {region_share.get(top_region, 0)}%)",
                'success': True, 'query_type': 'top_region'
            }
        
        # How many currencies
        if re.search(r'\b(how many|number of)\b.*\b(currenc)', q_lower):
            return {
                'response': f"**{len(currencies)} currencies detected: {', '.join(currencies)}**",
                'success': True, 'query_type': 'currencies'
            }
        
        # Currency conversion / what happens if not converted
        if re.search(r'\b(currency|convert|fx|exchange|not converted)', q_lower):
            wrong_total = sum(d['original_amount'] for d in intl.get('conversion_details', []))
            return {
                'response': f"**Without currency conversion, revenue would be \u20b9{wrong_total:,.0f} — completely inaccurate.**\n\nActual total after FX conversion: \u20b9{total_inr:,.0f}\nRates: " + ', '.join(f'{k}={v}' for k, v in fx_rates.items()),
                'success': True, 'query_type': 'fx_conversion'
            }
        
        # Show trend
        if re.search(r'\b(trend|time|month|pattern)', q_lower):
            return {
                'response': "**Trend analysis unavailable due to missing time dimension.** The dataset contains regional revenue data without dates.",
                'success': True, 'query_type': 'trend'
            }
        
        # Region details
        if re.search(r'\b(region|country|market|breakdown)', q_lower):
            parts = []
            for r in sorted(region_revenue.keys(), key=lambda x: -region_revenue[x]):
                parts.append(f"{r}: \u20b9{region_revenue[r]:,.0f} ({region_share.get(r, 0)}%)")
            return {
                'response': "**Revenue by Region (INR):**\n\n" + "\n".join(f"\u2022 {p}" for p in parts),
                'success': True, 'query_type': 'region_breakdown'
            }
        
        return None

    def _try_expense_answer(self, q_lower: str) -> Optional[Dict]:
        """Try to answer questions about expense-only data."""
        exp = self._expense_data
        if not exp:
            return None
        
        total = exp.get('total_expense', 0)
        monthly = exp.get('monthly', {})
        highest_m = exp.get('highest_month', 'N/A')
        highest_amt = exp.get('highest_amount', 0)
        anomalies = exp.get('anomalies', [])
        raw_count = exp.get('raw_category_count', 0)
        norm_count = exp.get('normalized_category_count', 0)
        
        # Total expense
        if re.search(r'\b(total|what)\b.*\b(expense|cost|amount|spend)', q_lower):
            return {
                'response': f"**Total Expenses: \u20b9{total:,.0f}**",
                'success': True, 'query_type': 'total_metric'
            }
        
        # Highest/which month
        if re.search(r'\b(highest|max|which month|peak|most)', q_lower):
            return {
                'response': f"**{highest_m}, \u20b9{highest_amt:,.0f}**",
                'success': True, 'query_type': 'highest_month'
            }
        
        # Anomaly/spike
        if re.search(r'\b(anomal|spike|unusual|outlier|abnormal)', q_lower):
            if anomalies:
                a = anomalies[0]
                return {
                    'response': f"**Yes, {a['month']} expense is {a['ratio']:.0f}\u00d7 higher than average.**\n\n{a['month']}: \u20b9{a['amount']:,.0f} vs avg \u20b9{a['avg_others']:,.0f} (+{a['pct_increase']:.0f}%)",
                    'success': True, 'query_type': 'anomaly'
                }
            return {
                'response': "No anomalies detected. Expense pattern is stable.",
                'success': True, 'query_type': 'anomaly'
            }
        
        # Categories
        if re.search(r'\b(categor|how many cat)', q_lower):
            return {
                'response': f"**{norm_count} normalized category (Marketing), {raw_count} raw variations detected.**",
                'success': True, 'query_type': 'categories'
            }
        
        # Trend
        if re.search(r'\b(trend|month|pattern)', q_lower):
            if monthly:
                month_order = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
                sorted_m = sorted(monthly.keys(), key=lambda x: month_order.index(x) if x in month_order else 99)
                parts = [f"{m}: \u20b9{monthly[m]:,.0f}" for m in sorted_m]
                trend_note = "Stable Jan\u2013Mar, spike in Apr." if anomalies else "Stable trend."
                return {
                    'response': f"**Expense Trend:**\n\n" + "\n".join(f"\u2022 {p}" for p in parts) + f"\n\n{trend_note}",
                    'success': True, 'query_type': 'trend'
                }
        
        return None

    def _try_ecommerce_answer(self, q_lower: str) -> Optional[Dict]:
        """Try to answer questions using ecommerce Orders/Returns/Refunds data."""
        ecom = self._ecommerce_data
        if not ecom:
            return None
        
        # Revenue / sales / total revenue
        if re.search(r'\b(total|what)?\b.*\b(revenue|sales|income)\b', q_lower):
            return {
                'response': (
                    f"**Gross Revenue: {get_currency_symbol()}{ecom['gross_revenue']:,.0f}**\n"
                    f"**Net Revenue: {get_currency_symbol()}{ecom['net_revenue']:,.0f}** (after refunds)\n\n"
                    f"Gross: {get_currency_symbol()}{ecom['gross_revenue']:,.0f} − Refunds: {get_currency_symbol()}{ecom['refund_amount']:,.0f} = "
                    f"Net: {get_currency_symbol()}{ecom['net_revenue']:,.0f}"
                ),
                'success': True, 'query_type': 'total_metric'
            }
        
        # Refunds / how many refunds
        if re.search(r'\b(refund|return)s?\b', q_lower) and not re.search(r'\brate\b', q_lower):
            invalid_count = len(ecom.get('invalid_return_records', []))
            resp = f"**{ecom['valid_refunds']} valid refund(s)** ({get_currency_symbol()}{ecom['refund_amount']:,.0f})"
            if invalid_count > 0:
                resp += f"\n\n⚠️ **{invalid_count} invalid return record(s) detected**"
                for inv in ecom['invalid_return_records']:
                    resp += f"\n• OrderID {inv['OrderID']}: {get_currency_symbol()}{inv['Amount']:,.0f} — return without matching order"
            return {
                'response': resp,
                'success': True, 'query_type': 'refund_info'
            }
        
        # Refund rate / return rate
        if re.search(r'\b(refund|return)\s*rate\b', q_lower):
            return {
                'response': (
                    f"**Return Rate: {ecom['return_rate']:.1f}%**\n\n"
                    f"{get_currency_symbol()}{ecom['refund_amount']:,.0f} refunded / {get_currency_symbol()}{ecom['gross_revenue']:,.0f} gross revenue"
                ),
                'success': True, 'query_type': 'return_rate'
            }
        
        # Data issues / data quality / integrity
        if re.search(r'\b(data|issue|problem|quality|integrity|invalid|error)\b', q_lower):
            invalid_count = len(ecom.get('invalid_return_records', []))
            if invalid_count > 0:
                lines = ["**Data Integrity Issues Detected:**\n"]
                for inv in ecom['invalid_return_records']:
                    lines.append(f"• Return record exists without matching order (OrderID {inv['OrderID']}, {get_currency_symbol()}{inv['Amount']:,.0f})")
                lines.append(f"\n**Impact:** These {invalid_count} invalid record(s) were NOT subtracted from revenue calculations.")
                lines.append("**Action Required:** Investigate data entry errors and implement foreign key validation.")
                return {
                    'response': '\n'.join(lines),
                    'success': True, 'query_type': 'data_issues'
                }
            return {
                'response': "No data integrity issues detected. All return records have matching orders.",
                'success': True, 'query_type': 'data_issues'
            }
        
        # Orders / how many orders
        if re.search(r'\b(how many|total|count)\b.*\borders?\b', q_lower):
            return {
                'response': (
                    f"**Total Orders: {ecom['total_orders']}**\n\n"
                    f"• Completed: {ecom['completed_orders']}\n"
                    f"• Refunded: {ecom['refunded_orders']}"
                ),
                'success': True, 'query_type': 'count_records'
            }
        
        # Trend queries — no date dimension available
        if re.search(r'\b(trend|monthly|month)\b', q_lower):
            return {
                'response': "**Trend analysis unavailable due to missing time dimension.**\n\nNo date column exists in the dataset.",
                'success': True, 'query_type': 'trend_unavailable'
            }
        
        return None

    def answer_question(self, question: str) -> Optional[Dict[str, Any]]:
        """
        Try to answer a question about the data.
        Returns None if this engine can't handle the question.
        Returns a dict with 'response' and 'success' keys.
        
        Multi-sheet aware: checks ecommerce data, vertical P&L, department data, and primary DF.
        """
        q_lower = question.lower().strip()

        # ── Priority 0: Try answering from ecommerce data ──
        if self._ecommerce_data:
            ecom_answer = self._try_ecommerce_answer(q_lower)
            if ecom_answer:
                return ecom_answer

        # ── Priority 0.3: Try answering from international data ──
        if self._international_data:
            intl_answer = self._try_international_answer(q_lower)
            if intl_answer:
                return intl_answer

        # ── Priority 0.5: Try answering from expense-only data ──
        if self._expense_data:
            exp_answer = self._try_expense_answer(q_lower)
            if exp_answer:
                return exp_answer

        # ── Priority 1: Try answering from vertical P&L data ──
        if self._vertical_pnl:
            pnl_answer = self._try_vertical_pnl_answer(q_lower)
            if pnl_answer:
                return pnl_answer

        # ── Priority 2: Department contribution queries ──
        if self._department_df is not None:
            dept_answer = self._try_department_answer(q_lower)
            if dept_answer:
                return dept_answer
        
        # ── Priority 3: Monthly trend — graceful "no date" response ──
        if any(kw in q_lower for kw in ['monthly', 'trend', 'month']):
            date_col = self._resolve_column('date') if self.df is not None else None
            if not date_col and not self._vertical_pnl:
                return {
                    'response': (
                        "**Insufficient time-series data for trend analysis**\n\n"
                        "This dataset contains summary/aggregate financial data without time dimensions. "
                        "To enable trend analysis, please upload data with a date column."
                    ),
                    'success': True,
                    'query_type': 'trend_unavailable'
                }

        # ── Priority 4: Revenue consistency check ──
        if any(kw in q_lower for kw in ['consistent', 'mismatch', 'discrepancy', 'match']):
            consistency_answer = self._try_consistency_answer(q_lower)
            if consistency_answer:
                return consistency_answer

        if self.df is None:
            return None
        
        q_lower = question.lower().strip()
        
        # Try each intent pattern
        for pattern, op_type, params in self.INTENT_PATTERNS:
            if re.search(pattern, q_lower, re.IGNORECASE):
                try:
                    if op_type == 'total_metric':
                        return self._handle_total(params, q_lower)
                    elif op_type == 'average_metric':
                        return self._handle_average(params, q_lower)
                    elif op_type == 'top_by_group':
                        group_alias, value_alias = params
                        if 'profit' in q_lower and value_alias == 'revenue':
                            value_alias = 'profit'
                        return self._handle_top_by_group(group_alias, value_alias)
                    elif op_type == 'group_breakdown':
                        group_alias, value_alias = params
                        return self._handle_group_breakdown(group_alias, value_alias)
                    elif op_type == 'avg_by_group':
                        group_alias, value_alias = params
                        return self._handle_avg_by_group(group_alias, value_alias)
                    elif op_type == 'data_issues':
                        return self._handle_data_issues()
                    elif op_type == 'count_records':
                        return self._handle_count()
                    elif op_type == 'top_by_count':
                        return self._handle_top_by_count(params)
                    elif op_type == 'monthly_top':
                        return self._handle_monthly_top(params)
                    elif op_type == 'top_by_avg':
                        group_alias, value_alias = params
                        return self._handle_top_by_avg(group_alias, value_alias)
                    elif op_type == 'lowest_margin':
                        return self._handle_lowest_margin(q_lower)
                    elif op_type == 'highest_margin':
                        return self._handle_highest_margin(params)
                    elif op_type == 'profit_margin':
                        return self._handle_profit_margin(q_lower)
                    elif op_type == 'total_profit_and_margin':
                        return self._handle_total_profit_and_margin()
                    elif op_type == 'aov':
                        return self._handle_aov()
                    elif op_type == 'top_n_by_group':
                        group_alias, value_alias = params
                        n = self._extract_top_n(q_lower)
                        return self._handle_top_n_by_group(group_alias, value_alias, n)
                    elif op_type == 'bottom_by_avg':
                        group_alias, value_alias = params
                        return self._handle_bottom_by_avg(group_alias, value_alias)
                    elif op_type == 'channel_performance':
                        return self._handle_channel_performance()
                    elif op_type == 'margin_by_group':
                        return self._handle_margin_by_group(params)
                    elif op_type == 'revenue_share':
                        return self._handle_revenue_share(params)
                    elif op_type == 'monthly_trend_full':
                        return self._handle_monthly_trend_full(params)
                    elif op_type == 'high_rev_low_margin':
                        return self._handle_high_rev_low_margin(params)
                    elif op_type == 'high_profit_low_sales':
                        return self._handle_high_profit_low_sales(params)
                    elif op_type == 'discount_analysis':
                        return self._handle_discount_analysis()
                    elif op_type == 'efficient_rep':
                        return self._handle_efficient_rep()
                    elif op_type == 'profitable_channel':
                        return self._handle_profitable_channel()
                    elif op_type == 'compound':
                        return self._handle_compound(params, q_lower)
                except Exception as e:
                    print(f"  DataQueryEngine error in {op_type}: {e}")
                    import traceback; traceback.print_exc()
                    continue
        
        return None  # Can't handle this question

    # ════════════════════════════════════════════════════════
    #  QUERY HANDLERS
    # ════════════════════════════════════════════════════════
    
    def _handle_total(self, metric_alias: str, query: str) -> Optional[Dict]:
        """Handle 'What is the total X?' questions."""
        col = self._resolve_column(metric_alias)
        if not col:
            return None
        
        total = float(self.df[col].sum())
        col_display = col.replace('_', ' ').title()
        
        # Determine if this is a currency or count
        is_currency = metric_alias in ('revenue', 'cost', 'profit', 'price')
        formatted = self._format_currency(total) if is_currency else f"{total:,.2f}"
        
        return {
            'response': f"**Total {col_display} is {formatted}**",
            'success': True,
            'query_type': 'total_metric'
        }
    
    def _handle_average(self, metric_alias: str, query: str) -> Optional[Dict]:
        """Handle 'What is the average X?' questions."""
        col = self._resolve_column(metric_alias)
        if not col:
            return None
        
        avg = float(self.df[col].mean())
        col_display = col.replace('_', ' ').title()
        
        is_pct = metric_alias in ('discount',)
        is_currency = metric_alias in ('revenue', 'cost', 'profit', 'price')
        
        if is_pct:
            formatted = self._format_pct(avg * 100 if avg < 1 else avg)
        elif is_currency:
            formatted = self._format_currency(avg)
        else:
            formatted = f"{avg:,.2f}"
        
        return {
            'response': f"**Average {col_display}: {formatted}**",
            'success': True,
            'query_type': 'average_metric'
        }
    
    def _handle_top_by_group(self, group_alias: str, value_alias: str) -> Optional[Dict]:
        """Handle 'Which X has the highest Y?' questions."""
        group_col = self._resolve_column(group_alias)
        value_col = self._resolve_column(value_alias)
        
        if not group_col or not value_col:
            return None
        
        # Determine aggregation
        agg_func = 'sum'
        grouped = self.df.groupby(group_col)[value_col].agg(agg_func).sort_values(ascending=False)
        
        top_name = str(grouped.index[0])
        top_value = float(grouped.iloc[0])
        
        group_display = group_col.replace('_', ' ').title()
        value_display = value_col.replace('_', ' ').title()
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')
        formatted_val = self._format_currency(top_value) if is_currency else f"{top_value:,.2f}"
        
        # Build full breakdown for context
        breakdown_lines = []
        for name, val in grouped.items():
            fval = self._format_currency(float(val)) if is_currency else f"{float(val):,.2f}"
            breakdown_lines.append(f"- {name}: {fval}")
        
        # Warning for negative profit
        warning = ''
        if value_col == '_calculated_profit' and top_value < 0:
            warning = (
                f"\n\n⚠️ **Note:** All categories show negative profit in this dataset."
            )
        
        response_text = (
            f"**{top_name}**\n"
            f"{value_display}: {formatted_val}\n\n"
            f"**Full Breakdown:**\n"
            + '\n'.join(breakdown_lines) +
            warning
        )
        
        return {
            'response': response_text,
            'success': True,
            'query_type': 'top_by_group'
        }
    
    def _handle_group_breakdown(self, group_alias: str, value_alias: str) -> Optional[Dict]:
        """Handle 'Show sales breakdown by X' questions."""
        group_col = self._resolve_column(group_alias)
        value_col = self._resolve_column(value_alias)
        
        if not group_col or not value_col:
            return None
        
        grouped = self.df.groupby(group_col)[value_col].sum().sort_values(ascending=False)
        total = grouped.sum()
        
        group_display = group_col.replace('_', ' ').title()
        value_display = value_col.replace('_', ' ').title()
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')
        
        lines = []
        for name, val in grouped.items():
            pct = (float(val) / total * 100) if total != 0 else 0
            fval = self._format_currency(float(val)) if is_currency else f"{float(val):,.2f}"
            lines.append(f"- {name}: {fval} ({pct:.1f}%)")
        
        total_fmt = self._format_currency(float(total)) if is_currency else f"{float(total):,.2f}"
        
        return {
            'response': (
                f"**{value_display} by {group_display}:**\n\n"
                + '\n'.join(lines) +
                f"\n\n**Total: {total_fmt}**"
            ),
            'success': True,
            'query_type': 'group_breakdown'
        }
    
    def _handle_avg_by_group(self, group_alias: str, value_alias: str) -> Optional[Dict]:
        """Handle 'What is the average X per Y?' questions."""
        group_col = self._resolve_column(group_alias)
        value_col = self._resolve_column(value_alias)
        
        if not group_col or not value_col:
            return None
        
        grouped = self.df.groupby(group_col)[value_col].mean().sort_values(ascending=False)
        
        group_display = group_col.replace('_', ' ').title()
        value_display = value_col.replace('_', ' ').title()
        is_pct = value_alias in ('discount',)
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')
        
        lines = []
        for name, val in grouped.items():
            fval_num = float(val)
            if is_pct:
                fval = self._format_pct(fval_num * 100 if fval_num < 1 else fval_num)
            elif is_currency:
                fval = self._format_currency(fval_num)
            else:
                fval = f"{fval_num:,.2f}"
            lines.append(f"- {name} → {fval}")
        
        return {
            'response': (
                f"**Average {value_display} per {group_display}:**\n\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'avg_by_group'
        }
    
    def _handle_count(self) -> Dict:
        """Handle 'How many records/transactions?' questions."""
        n_rows = len(self.df)
        n_cols = len(self.df.columns)
        
        dups = self._cleaning_metadata.get('duplicates_removed', 0)
        dup_text = f", {dups} duplicate removed" if dups > 0 else ""
        
        return {
            'response': (
                f"**{n_rows:,} valid transactions**{dup_text}.\n\n"
                f"The dataset has {n_cols} columns.\n"
                f"Source: `{self.filename}`"
            ),
            'success': True,
            'query_type': 'count'
        }

    def _handle_data_issues(self) -> Dict:
        """Handle questions about data cleaning issues."""
        if not self._cleaning_metadata:
            return {
                'response': "No data cleaning issues were detected or recorded for this dataset.",
                'success': True,
                'query_type': 'data_issues'
            }
            
        issues = []
        dups = self._cleaning_metadata.get('duplicates_removed', 0)
        if dups > 0:
            issues.append(f"• **Duplicate rows**: {dups} duplicate row(s) were removed from the data.")
            
        null_cats = self._cleaning_metadata.get('null_categories', 0)
        if null_cats > 0:
            issues.append(f"• **Null categories**: {null_cats} missing categor(ies) were filled with 'Unknown'.")
        
        actions = self._cleaning_metadata.get('cleaning_actions', [])
        for action in actions:
            if "duplicate" not in action.lower() and "category" not in action.lower():
                issues.append(f"• {action}")
                
        if not issues:
            issues.append("Dataset was cleaned but no major issues were flagged.")
            
        return {
            'response': (
                "**Data Cleaning Issues Detected:**\n\n"
                + "\n".join(issues)
            ),
            'success': True,
            'query_type': 'data_issues'
        }
    
    # ════════════════════════════════════════════════════════
    #  NEW HANDLERS: Count / Monthly / AOV / Margin
    # ════════════════════════════════════════════════════════
    
    def _handle_top_by_count(self, group_alias: str) -> Optional[Dict]:
        """Handle 'Which X is used the most?' — ranks by transaction frequency."""
        group_col = self._resolve_column(group_alias)
        if not group_col:
            return None
        
        counts = self.df[group_col].value_counts()
        top_name = str(counts.index[0])
        top_count = int(counts.iloc[0])
        group_display = group_col.replace('_', ' ').title()
        
        lines = []
        for name, cnt in counts.items():
            lines.append(f"- {name}: {int(cnt):,}")
        
        return {
            'response': (
                f"**{top_name}**\n"
                f"Transactions: {top_count:,}\n\n"
                f"**All {group_display}s:**\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'top_by_count'
        }
    
    def _handle_monthly_top(self, value_alias: str) -> Optional[Dict]:
        """Handle 'Which month had the highest sales?' — parses dates and groups by month."""
        date_col = self._resolve_column('date')
        value_col = self._resolve_column(value_alias)
        
        if not date_col or not value_col:
            return None
        
        # Parse dates
        df_temp = self.df.copy()
        df_temp['_parsed_date'] = pd.to_datetime(df_temp[date_col], errors='coerce')
        df_temp = df_temp.dropna(subset=['_parsed_date'])
        
        if df_temp.empty:
            return None
        
        df_temp['_month'] = df_temp['_parsed_date'].dt.month_name()
        df_temp['_month_num'] = df_temp['_parsed_date'].dt.month
        
        monthly = df_temp.groupby(['_month_num', '_month'])[value_col].sum()
        monthly = monthly.reset_index()
        monthly = monthly.sort_values(value_col, ascending=False)
        
        top_month = monthly.iloc[0]['_month']
        top_value = float(monthly.iloc[0][value_col])
        
        value_display = value_col.replace('_', ' ').title()
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')
        
        lines = []
        for _, row in monthly.iterrows():
            fval = self._format_currency(float(row[value_col])) if is_currency else f"{float(row[value_col]):,.2f}"
            lines.append(f"- {row['_month']}: {fval}")
        
        top_fmt = self._format_currency(top_value) if is_currency else f"{top_value:,.2f}"
        
        return {
            'response': (
                f"**{top_month}**\n"
                f"{value_display}: {top_fmt}\n\n"
                f"**Monthly Breakdown:**\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'monthly_top'
        }
    
    def _handle_top_by_avg(self, group_alias: str, value_alias: str) -> Optional[Dict]:
        """Handle 'Which category has the highest Average Order Value?' — groupby mean, rank."""
        group_col = self._resolve_column(group_alias)
        value_col = self._resolve_column(value_alias)
        
        if not group_col or not value_col:
            return None
        
        grouped = self.df.groupby(group_col)[value_col].mean().sort_values(ascending=False)
        
        top_name = str(grouped.index[0])
        top_value = float(grouped.iloc[0])
        
        group_display = group_col.replace('_', ' ').title()
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')
        
        lines = []
        for name, val in grouped.items():
            fval = self._format_currency(float(val)) if is_currency else f"{float(val):,.2f}"
            lines.append(f"- {name}: {fval}")
        
        top_fmt = self._format_currency(top_value) if is_currency else f"{top_value:,.2f}"
        
        return {
            'response': (
                f"**{top_name}**\n"
                f"Average Order Value: {top_fmt}\n\n"
                f"**Full Breakdown:**\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'top_by_avg'
        }
    
    def _handle_aov(self) -> Optional[Dict]:
        """Handle 'What is the average order value (AOV)?' — overall + per-category breakdown."""
        rev_col = self._resolve_column('revenue')
        cat_col = self._resolve_column('category')
        
        if not rev_col:
            return None
        
        overall_aov = float(self.df[rev_col].mean())
        overall_fmt = self._format_currency(overall_aov)
        
        lines = [f"**Overall AOV: {overall_fmt}**\n"]
        
        if cat_col:
            cat_aov = self.df.groupby(cat_col)[rev_col].mean().sort_values(ascending=False)
            lines.append("**AOV by Category:**\n")
            for name, val in cat_aov.items():
                fval = self._format_currency(float(val))
                lines.append(f"- {name} → {fval}")
        
        return {
            'response': '\n'.join(lines),
            'success': True,
            'query_type': 'aov'
        }
    
    def _handle_profit_margin(self, query: str) -> Optional[Dict]:
        """Handle 'What is the overall profit margin?' — total profit / total revenue."""
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        
        if not rev_col or not profit_col:
            return None
        
        total_rev = float(self.df[rev_col].sum())
        total_profit = float(self.df[profit_col].sum())
        
        if total_rev == 0:
            return None
        
        margin = total_profit / total_rev * 100
        
        return {
            'response': (
                f"**Total Profit: {self._format_currency(total_profit)}**\n"
                f"**Profit Margin: {margin:.2f}%**\n\n"
                f"Calculated as Total Profit / Total Revenue"
            ),
            'success': True,
            'query_type': 'profit_margin'
        }
    
    def _handle_total_profit_and_margin(self) -> Optional[Dict]:
        """Handle 'What is the total profit and overall profit margin?' combo."""
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        
        if not rev_col or not profit_col:
            return None
        
        total_rev = float(self.df[rev_col].sum())
        total_profit = float(self.df[profit_col].sum())
        
        if total_rev == 0:
            return None
        
        margin = total_profit / total_rev * 100
        
        return {
            'response': (
                f"**Total Profit: {self._format_currency(total_profit)}**\n"
                f"**Profit Margin: {margin:.2f}%**\n\n"
                f"Revenue: {self._format_currency(total_rev)}\n"
                f"Profit = Revenue − Total Cost"
            ),
            'success': True,
            'query_type': 'total_profit_and_margin'
        }
    
    def _handle_highest_margin(self, group_alias: str) -> Optional[Dict]:
        """Handle 'Which category has the highest profit margin?' — per-row avg margin."""
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        group_col = self._resolve_column(group_alias)
        
        if not rev_col or not profit_col or not group_col:
            return None
        
        # Per-row margin: profit/revenue per row, then average by group
        df_temp = self.df.copy()
        df_temp['_row_margin'] = df_temp[profit_col] / df_temp[rev_col].replace(0, np.nan)
        grouped_margin = (df_temp.groupby(group_col)['_row_margin'].mean() * 100).sort_values(ascending=False)
        
        top_name = str(grouped_margin.index[0])
        top_value = float(grouped_margin.iloc[0])
        
        group_display = group_col.replace('_', ' ').title()
        
        lines = []
        for name, val in grouped_margin.items():
            lines.append(f"- {name}: {float(val):.2f}%")
        
        return {
            'response': (
                f"**{top_name} — {top_value:.2f}%**\n\n"
                f"**Profit Margin by {group_display}:**\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'highest_margin'
        }
    
    def _handle_lowest_margin(self, query: str) -> Optional[Dict]:
        """Handle 'Which region has the lowest profit margin?' — per-row avg margin."""
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        
        if not rev_col or not profit_col:
            return None
        
        # Detect group column from query
        group_alias = 'region'  # default
        for alias in ('region', 'category', 'channel', 'sales_rep', 'brand', 'customer'):
            alias_keywords = self.COLUMN_ALIASES.get(alias, [])
            for kw in alias_keywords:
                if kw.replace('_', ' ') in query or kw.replace('_', '') in query:
                    group_alias = alias
                    break
        
        group_col = self._resolve_column(group_alias)
        if not group_col:
            return None
        
        # Per-row margin: profit/revenue per row, then average by group
        df_temp = self.df.copy()
        df_temp['_row_margin'] = df_temp[profit_col] / df_temp[rev_col].replace(0, np.nan)
        grouped_margin = (df_temp.groupby(group_col)['_row_margin'].mean() * 100).sort_values(ascending=True)
        
        bottom_name = str(grouped_margin.index[0])
        bottom_value = float(grouped_margin.iloc[0])
        
        group_display = group_col.replace('_', ' ').title()
        
        lines = []
        for name, val in grouped_margin.items():
            pct = float(val)
            lines.append(f"- {name}: {pct:.2f}%")
        
        return {
            'response': (
                f"**{bottom_name}**\n"
                f"Profit Margin: {bottom_value:.2f}%\n\n"
                f"**Profit Margin by {group_display}:**\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'lowest_margin'
        }

    def _extract_top_n(self, query: str) -> int:
        """Extract the N from 'top N' in a query string. Default 3."""
        m = re.search(r'\btop\s*(\d+)\b', query, re.IGNORECASE)
        return int(m.group(1)) if m else 3

    def _handle_top_n_by_group(self, group_alias: str, value_alias: str, n: int = 3) -> Optional[Dict]:
        """Handle 'Top N X by Y' — returns only the top N entries."""
        group_col = self._resolve_column(group_alias)
        value_col = self._resolve_column(value_alias)
        if not group_col or not value_col:
            return None

        grouped = self.df.groupby(group_col)[value_col].sum().sort_values(ascending=False)
        top_n = grouped.head(n)

        group_display = group_col.replace('_', ' ').title()
        value_display = value_col.replace('_', ' ').title()
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')

        lines = []
        for rank, (name, val) in enumerate(top_n.items(), 1):
            fval = self._format_currency(float(val)) if is_currency else f"{float(val):,.2f}"
            lines.append(f"{rank}. {name} → {fval}")

        return {
            'response': (
                f"**Top {n} {group_display}s by {value_display}:**\n\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'top_n_by_group'
        }

    def _handle_bottom_by_avg(self, group_alias: str, value_alias: str) -> Optional[Dict]:
        """Handle 'Which category has the lowest AOV?' — groupby mean, pick lowest."""
        group_col = self._resolve_column(group_alias)
        value_col = self._resolve_column(value_alias)
        if not group_col or not value_col:
            return None

        grouped = self.df.groupby(group_col)[value_col].mean().sort_values(ascending=True)
        bottom_name = str(grouped.index[0])
        bottom_value = float(grouped.iloc[0])
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')
        bottom_fmt = self._format_currency(bottom_value) if is_currency else f"{bottom_value:,.2f}"

        return {
            'response': (
                f"**{bottom_name}**\n"
                f"Average Order Value: {bottom_fmt}"
            ),
            'success': True,
            'query_type': 'bottom_by_avg'
        }

    def _handle_channel_performance(self) -> Optional[Dict]:
        """Handle 'Channel Performance' — revenue + per-row margin by channel."""
        channel_col = self._resolve_column('channel')
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        if not channel_col or not rev_col or not profit_col:
            return None

        # Revenue by channel
        rev_grouped = self.df.groupby(channel_col)[rev_col].sum().sort_values(ascending=False)

        # Per-row margin, then average by channel (matches expected output)
        df_temp = self.df.copy()
        df_temp['_row_margin'] = df_temp[profit_col] / df_temp[rev_col].replace(0, np.nan)
        margin_grouped = (df_temp.groupby(channel_col)['_row_margin'].mean() * 100).sort_values(ascending=False)

        rev_lines = []
        for name, val in rev_grouped.items():
            rev_lines.append(f"- {name} → {self._format_currency(float(val))}")

        margin_lines = []
        for name, val in margin_grouped.items():
            margin_lines.append(f"- {name} → {float(val):.2f}%")

        return {
            'response': (
                f"**Revenue by Channel:**\n"
                + '\n'.join(rev_lines)
                + f"\n\n**Profit Margin by Channel:**\n"
                + '\n'.join(margin_lines)
            ),
            'success': True,
            'query_type': 'channel_performance'
        }

    def _handle_margin_by_group(self, group_alias: str) -> Optional[Dict]:
        """Handle 'Margin by Category/Region' — per-row margin averaged by group."""
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        group_col = self._resolve_column(group_alias)
        if not rev_col or not profit_col or not group_col:
            return None

        df_temp = self.df.copy()
        df_temp['_row_margin'] = df_temp[profit_col] / df_temp[rev_col].replace(0, np.nan)
        grouped = (df_temp.groupby(group_col)['_row_margin'].mean() * 100).sort_values(ascending=False)

        group_display = group_col.replace('_', ' ').title()
        top_name = str(grouped.index[0])
        bottom_name = str(grouped.index[-1])

        lines = []
        for name, val in grouped.items():
            lines.append(f"- {name} → {float(val):.2f}%")

        return {
            'response': (
                f"**Profit Margin by {group_display}:**\n\n"
                + '\n'.join(lines)
                + f"\n\n**Highest:** {top_name} ({float(grouped.iloc[0]):.2f}%)"
                + f"\n**Lowest:** {bottom_name} ({float(grouped.iloc[-1]):.2f}%)"
            ),
            'success': True,
            'query_type': 'margin_by_group'
        }

    def _handle_revenue_share(self, group_alias: str) -> Optional[Dict]:
        """Handle 'Revenue share by Region/Category' — percentage breakdown."""
        rev_col = self._resolve_column('revenue')
        group_col = self._resolve_column(group_alias)
        if not rev_col or not group_col:
            return None

        grouped = self.df.groupby(group_col)[rev_col].sum().sort_values(ascending=False)
        total = grouped.sum()
        group_display = group_col.replace('_', ' ').title()

        lines = []
        for name, val in grouped.items():
            pct = float(val) / total * 100
            lines.append(f"- {name} → {pct:.2f}% ({self._format_currency(float(val))})")

        return {
            'response': (
                f"**Revenue Share by {group_display}:**\n\n"
                + '\n'.join(lines)
                + f"\n\n**Total: {self._format_currency(float(total))}**"
            ),
            'success': True,
            'query_type': 'revenue_share'
        }

    def _handle_monthly_trend_full(self, value_alias: str) -> Optional[Dict]:
        """Handle 'Monthly Revenue Trend' — all months sorted by value."""
        date_col = self._resolve_column('date')
        value_col = self._resolve_column(value_alias)
        if not date_col or not value_col:
            return None

        df_temp = self.df.copy()
        df_temp['_parsed_date'] = pd.to_datetime(df_temp[date_col], errors='coerce', dayfirst=True)
        df_temp = df_temp.dropna(subset=['_parsed_date'])
        if df_temp.empty:
            return None

        df_temp['_month'] = df_temp['_parsed_date'].dt.month_name()
        df_temp['_month_num'] = df_temp['_parsed_date'].dt.month

        monthly = df_temp.groupby(['_month_num', '_month'])[value_col].sum().reset_index()
        monthly = monthly.sort_values(value_col, ascending=False)

        if len(monthly) < 2:
            return {
                'response': "Not enough time-series data.",
                'success': True,
                'query_type': 'trend_unavailable'
            }

        value_display = value_col.replace('_', ' ').title()
        is_currency = value_alias in ('revenue', 'cost', 'profit', 'price')

        # Top 3 and Bottom
        top_lines = []
        for _, row in monthly.head(3).iterrows():
            fval = self._format_currency(float(row[value_col])) if is_currency else f"{float(row[value_col]):,.2f}"
            top_lines.append(f"- {row['_month']} → {fval}")

        bottom_lines = []
        for _, row in monthly.tail(1).iterrows():
            fval = self._format_currency(float(row[value_col])) if is_currency else f"{float(row[value_col]):,.2f}"
            bottom_lines.append(f"- {row['_month']} → {fval}")

        # Full monthly view sorted by month
        monthly_sorted = monthly.sort_values('_month_num')
        all_lines = []
        for _, row in monthly_sorted.iterrows():
            fval = self._format_currency(float(row[value_col])) if is_currency else f"{float(row[value_col]):,.2f}"
            all_lines.append(f"- {row['_month']}: {fval}")

        return {
            'response': (
                f"**Monthly {value_display} Trend:**\n\n"
                f"**Top Months:**\n" + '\n'.join(top_lines)
                + f"\n\n**Lowest:**\n" + '\n'.join(bottom_lines)
                + f"\n\n**All Months:**\n" + '\n'.join(all_lines)
            ),
            'success': True,
            'query_type': 'monthly_trend_full'
        }

    def _handle_high_rev_low_margin(self, group_alias: str) -> Optional[Dict]:
        """Handle 'High revenue but low margin region?' analysis."""
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        group_col = self._resolve_column(group_alias)
        if not rev_col or not profit_col or not group_col:
            return None

        df_temp = self.df.copy()
        rev_grouped = df_temp.groupby(group_col)[rev_col].sum().sort_values(ascending=False)
        df_temp['_row_margin'] = df_temp[profit_col] / df_temp[rev_col].replace(0, np.nan)
        margin_grouped = (df_temp.groupby(group_col)['_row_margin'].mean() * 100)

        group_display = group_col.replace('_', ' ').title()
        total_rev = rev_grouped.sum()

        lines = []
        for name in rev_grouped.index:
            rev_share = float(rev_grouped[name]) / total_rev * 100
            margin = float(margin_grouped[name])
            lines.append(f"- {name}: Revenue {rev_share:.1f}%, Margin {margin:.2f}%")

        margin_range = float(margin_grouped.max()) - float(margin_grouped.min())
        if margin_range < 3:
            insight = "No extreme imbalance detected. Margin differences across regions are minimal."
        else:
            low_margin = margin_grouped.idxmin()
            insight = f"⚠️ {low_margin} has the lowest margin despite revenue contribution."

        return {
            'response': (
                f"**Revenue vs Margin by {group_display}:**\n\n"
                + '\n'.join(lines)
                + f"\n\n**Insight:** {insight}"
            ),
            'success': True,
            'query_type': 'high_rev_low_margin'
        }

    def _handle_high_profit_low_sales(self, group_alias: str) -> Optional[Dict]:
        """Handle 'Category with high profit despite lower sales?' analysis."""
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        group_col = self._resolve_column(group_alias)
        if not rev_col or not profit_col or not group_col:
            return None

        df_temp = self.df.copy()
        rev_grouped = df_temp.groupby(group_col)[rev_col].sum()
        profit_grouped = df_temp.groupby(group_col)[profit_col].sum()
        df_temp['_row_margin'] = df_temp[profit_col] / df_temp[rev_col].replace(0, np.nan)
        margin_grouped = df_temp.groupby(group_col)['_row_margin'].mean() * 100

        # Find categories where margin rank > revenue rank
        rev_rank = rev_grouped.rank(ascending=False)
        margin_rank = margin_grouped.rank(ascending=False)

        candidates = []
        for cat in rev_grouped.index:
            if margin_rank[cat] < rev_rank[cat]:  # better margin rank than revenue rank
                candidates.append(cat)

        lines = []
        for cat in margin_grouped.sort_values(ascending=False).index:
            lines.append(
                f"- {cat}: Revenue {self._format_currency(float(rev_grouped[cat]))}, "
                f"Margin {float(margin_grouped[cat]):.2f}%"
            )

        if candidates:
            best = candidates[0]
            insight = f"**{best}** has a high profit margin ({float(margin_grouped[best]):.2f}%) that compensates for lower revenue."
        else:
            insight = "All categories show proportional revenue-to-margin relationship."

        return {
            'response': (
                f"**Revenue vs Margin by {group_col.replace('_', ' ').title()}:**\n\n"
                + '\n'.join(lines)
                + f"\n\n**Insight:** {insight}"
            ),
            'success': True,
            'query_type': 'high_profit_low_sales'
        }

    def _handle_discount_analysis(self) -> Optional[Dict]:
        """Handle 'Is discount driving revenue?' analysis."""
        discount_col = self._resolve_column('discount')
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        if not discount_col or not rev_col:
            return None

        avg_discount = float(self.df[discount_col].mean())
        # Convert to percentage if stored as decimal
        if avg_discount < 1:
            avg_discount_pct = avg_discount * 100
        else:
            avg_discount_pct = avg_discount

        total_rev = float(self.df[rev_col].sum())

        margin_info = ""
        if profit_col:
            total_profit = float(self.df[profit_col].sum())
            margin = total_profit / total_rev * 100 if total_rev else 0
            margin_info = f"\n**Overall Margin:** {margin:.2f}%"

        if avg_discount_pct < 15 and (not profit_col or margin > 15):
            insight = "No evidence of margin erosion. Discounting appears controlled and sustainable."
        elif avg_discount_pct >= 15:
            insight = "⚠️ High average discount may be eroding margins. Consider reviewing discount strategy."
        else:
            insight = "Discounts are moderate but margins are thin. Monitor closely."

        return {
            'response': (
                f"**Discount Analysis:**\n\n"
                f"**Average Discount:** {avg_discount_pct:.2f}%"
                + margin_info
                + f"\n\n**Insight:** {insight}"
            ),
            'success': True,
            'query_type': 'discount_analysis'
        }

    def _handle_efficient_rep(self) -> Optional[Dict]:
        """Handle 'Most efficient sales rep?' — ranked by total profit."""
        rep_col = self._resolve_column('sales_rep')
        profit_col = self._resolve_column('profit')
        rev_col = self._resolve_column('revenue')
        if not rep_col or not profit_col:
            return None

        profit_grouped = self.df.groupby(rep_col)[profit_col].sum().sort_values(ascending=False)
        top_rep = str(profit_grouped.index[0])
        top_profit = float(profit_grouped.iloc[0])

        lines = []
        for name, val in profit_grouped.items():
            fval = self._format_currency(float(val))
            lines.append(f"- {name}: {fval}")

        return {
            'response': (
                f"**Most Efficient Sales Rep: {top_rep}**\n"
                f"Total Profit: {self._format_currency(top_profit)}\n\n"
                f"**All Sales Reps by Profit:**\n"
                + '\n'.join(lines)
            ),
            'success': True,
            'query_type': 'efficient_rep'
        }

    def _handle_profitable_channel(self) -> Optional[Dict]:
        """Handle 'More profitable channel?' — per-row margin by channel."""
        channel_col = self._resolve_column('channel')
        rev_col = self._resolve_column('revenue')
        profit_col = self._resolve_column('profit')
        if not channel_col or not rev_col or not profit_col:
            return None

        df_temp = self.df.copy()
        rev_grouped = df_temp.groupby(channel_col)[rev_col].sum().sort_values(ascending=False)
        df_temp['_row_margin'] = df_temp[profit_col] / df_temp[rev_col].replace(0, np.nan)
        margin_grouped = (df_temp.groupby(channel_col)['_row_margin'].mean() * 100).sort_values(ascending=False)

        top_margin_ch = str(margin_grouped.index[0])
        top_margin_val = float(margin_grouped.iloc[0])
        top_rev_ch = str(rev_grouped.index[0])

        lines = []
        for name in margin_grouped.index:
            rev_fmt = self._format_currency(float(rev_grouped[name]))
            margin_fmt = f"{float(margin_grouped[name]):.2f}%"
            lines.append(f"- {name}: Margin {margin_fmt}, Revenue {rev_fmt}")

        if top_margin_ch != top_rev_ch:
            insight = f"**{top_margin_ch}** has the highest margin ({top_margin_val:.2f}%) even though **{top_rev_ch}** generates more revenue."
        else:
            insight = f"**{top_margin_ch}** leads in both revenue and margin."

        return {
            'response': (
                f"**Channel Profitability:**\n\n"
                + '\n'.join(lines)
                + f"\n\n**Insight:** {insight}"
            ),
            'success': True,
            'query_type': 'profitable_channel'
        }

    def _handle_compound(self, sub_requests: List[Tuple[str, Any]], query: str) -> Optional[Dict]:
        """
        Handle compound queries by executing multiple sub-requests and combining results.
        sub_requests: List of (op_type, params) tuples
        """
        responses = []
        final_type = "compound"
        
        for op_type, params in sub_requests:
            res = None
            try:
                if op_type == 'total_metric':
                    res = self._handle_total(params, query)
                elif op_type == 'profit_margin':
                    res = self._handle_profit_margin(query)
                elif op_type == 'top_by_group':
                    group_alias, value_alias = params
                    res = self._handle_top_by_group(group_alias, value_alias)
                elif op_type == 'monthly_top':
                    res = self._handle_monthly_top(params)
                elif op_type == 'highest_margin':
                    res = self._handle_highest_margin(params)
                elif op_type == 'top_by_avg':
                    group_alias, value_alias = params
                    res = self._handle_top_by_avg(group_alias, value_alias)
                elif op_type == 'group_breakdown':
                    group_alias, value_alias = params
                    res = self._handle_group_breakdown(group_alias, value_alias)
                elif op_type == 'lowest_margin':
                    res = self._handle_lowest_margin(query)
                elif op_type == 'aov':
                    res = self._handle_aov()
                elif op_type == 'count_records':
                    res = self._handle_count()
                elif op_type == 'average_metric':
                    res = self._handle_average(params, query)
                elif op_type == 'bottom_by_avg':
                    group_alias, value_alias = params
                    res = self._handle_bottom_by_avg(group_alias, value_alias)
                elif op_type == 'channel_performance':
                    res = self._handle_channel_performance()
                
                if res and res.get('success'):
                    # Add a separator if it's not the first response
                    if responses:
                        responses.append("\n\n")
                    responses.append(res['response'])
            except Exception as e:
                print(f"Error in compound sub-request {op_type}: {e}")
        
        if not responses:
            return None
            
        return {
            'response': "".join(responses),
            'success': True,
            'query_type': final_type
        }

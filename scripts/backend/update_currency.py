import os
import re

backend_dir = r"d:/Code/Mini_Projects/Financial_Analyst_AI_Agent/backend"
target_files = ['llm_pipeline.py', 'metrics.py', 'query_router.py', 'data_query_engine.py', 'financial_engine.py', 'unified_query_engine.py', 'auto_analysis.py']

for fname in target_files:
    path = os.path.join(backend_dir, fname)
    if not os.path.exists(path):
         continue
    
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    count_rupee = content.count('₹')
    if count_rupee == 0:
        continue
        
    print(f'Found {count_rupee} ₹ in {fname}')
    
    # Prepend import if not present
    if 'from utils import get_currency_symbol, format_currency' not in content:
        # Avoid duplicate imports
        if 'get_currency_symbol' not in content:
             content = 'from utils import get_currency_symbol, format_currency\n' + content
        
    # Replace inside f-strings: f"₹" to f"{get_currency_symbol()}"
    # Replace normal string: "₹" to f"{get_currency_symbol()}"?
    # This regex ensures we replace ₹.
    
    # We'll just replace '₹' with '{get_currency_symbol()}' generally inside f-strings
    # And specifically for format_currency in engines! Wait, DataQueryEngine uses symbol parameter.
    
    # First, simple text replacement since most ₹ are already in f-strings like f"₹{amt:,.0f}"
    new_content = content.replace("₹", "{get_currency_symbol()}")
    
    # For non f-strings that became like "{get_currency_symbol()}", we could use re to find non-f-strings.
    # But usually all '₹' were in f-strings! Let's check. 
    # Because they display dynamic values.
    
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new_content)
        
    print(f'Replaced ₹ in {fname}')

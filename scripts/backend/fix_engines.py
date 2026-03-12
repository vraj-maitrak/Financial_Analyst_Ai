import os
import re

backend_dir = r"d:/Code/Mini_Projects/Financial_Analyst_AI_Agent/backend"
target_files = ['metrics.py', 'query_router.py', 'data_query_engine.py', 'financial_engine.py', 'unified_query_engine.py', 'auto_analysis.py']

for fname in target_files:
    file_path = os.path.join(backend_dir, fname)
    if not os.path.exists(file_path): continue
    
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Revert if I already did it wrong (just in case), though I didn't get to save it yet.
    count_rupee = content.count('₹')
    if count_rupee == 0: continue
    
    if 'from utils import get_currency_symbol' not in content:
        content = 'from utils import get_currency_symbol, format_currency\n' + content
    
    # Replace ₹ with {get_currency_symbol()} for f-strings
    content = content.replace('₹', '{get_currency_symbol()}')
    
    # Clean up static strings that got blindly replaced
    content = content.replace('"({\\get_currency_symbol()})"', 'f"({get_currency_symbol()})"')
    content = content.replace('"{get_currency_symbol()}"', 'f"{get_currency_symbol()}"')
    content = content.replace("'{get_currency_symbol()}'", "f'{get_currency_symbol()}'")
    content = content.replace("({get_currency_symbol()})", "({get_currency_symbol()})")
    
    # Check specifically data_query_engine parameter 'symbol'
    # def _format_currency(self, value: float, symbol: str = '{get_currency_symbol()}') -> str:
    # -> It needs to call get_currency_symbol() instead of string
    content = content.replace("symbol: str = f'{get_currency_symbol()}'", "symbol: str = None")
    content = content.replace("symbol: str = '{get_currency_symbol()}'", "symbol: str = None")
    content = content.replace("symbol: str = f\"{get_currency_symbol()}\"", "symbol: str = None")
    content = content.replace("symbol: str = \"{get_currency_symbol()}\"", "symbol: str = None")
    
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)

    print(f'{fname} processed')

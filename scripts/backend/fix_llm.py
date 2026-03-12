import os
import re

file_path = r'd:/Code/Mini_Projects/Financial_Analyst_AI_Agent/backend/llm_pipeline.py'

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

if 'from utils import get_currency_symbol' not in content:
    content = 'from utils import get_currency_symbol, format_currency\n' + content

# Replace ₹ with {get_currency_symbol()} for f-strings
content = content.replace('₹', '{get_currency_symbol()}')

# Quick fix for hardcoded instances that broke because they weren't f-strings
content = content.replace('"({\\get_currency_symbol()})"', 'f"({get_currency_symbol()})"')
content = content.replace('"{get_currency_symbol()}"', 'f"{get_currency_symbol()}"')
content = content.replace("'{get_currency_symbol()}'", "f'{get_currency_symbol()}'")
content = content.replace("({get_currency_symbol()})", "({get_currency_symbol()})")
content = content.replace('"(₹)"', 'f"({get_currency_symbol()})"') # if any left

# For safe execution, replace literal replace("{get_currency_symbol()}", "{get_currency_symbol()}")
# let's write back
with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated llm_pipeline.py successfully")

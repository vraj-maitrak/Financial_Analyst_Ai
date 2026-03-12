import os

file_path = 'backend/llm_pipeline.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

target = "llm_output = result.get('response', '{}')"
replacement = "llm_output = result.get('response', '{}')\n            print(f\"DEBUG: LLM Option Output: {llm_output}\")"

content = content.replace(target, replacement)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

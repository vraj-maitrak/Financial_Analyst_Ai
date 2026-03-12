import os

file_path = 'backend/llm_pipeline.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace "format": "json" with the one including options
target = '"format": "json"'
replacement = """\"format\": \"json\",
            \"options\": {
                \"num_ctx\": 4096,
                \"temperature\": 0.2,
                \"num_gpu\": 20
            }"""

# Since there are multiple occurrences, we can replace all
content = content.replace(target, replacement)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Successfully updated ollama options in llm_pipeline.py")

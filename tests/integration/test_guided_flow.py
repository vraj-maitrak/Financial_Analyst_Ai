import requests
import os
import json

BASE_URL = "http://localhost:8000"

def test_guided_flow():
    # 1. Prepare sample data
    csv_content = """Date,Revenue,Cost
2023-01-01,1000,800
2023-02-01,1200,850
2023-03-01,1100,900
2023-04-01,1500,950
2023-05-01,1800,1000
2023-06-01,1700,1100
"""
    with open("test_sales.csv", "w") as f:
        f.write(csv_content)

    print("\n--- STEP 1: UPLOAD & AUTO-ANALYSIS ---")
    files = {'files': ('test_sales.csv', open('test_sales.csv', 'rb'), 'text/csv')}
    response = requests.post(f"{BASE_URL}/analyze", files=files)
    
    if response.status_code != 200:
        print(f"Error in analysis: {response.text}")
        return

    result = response.json()
    session_id = result['session_id']
    options = result['options']
    
    print(f"Session ID: {session_id}")
    print(f"Top KPIs: {json.dumps(result['top_kpis'], indent=2)}")
    print(f"Exploration Options: {len(options)} found")
    for opt in options:
        print(f" - [{opt['type']}] {opt['title']} (Confidence: {opt['confidence']})")
    
    if not options:
        print("No options generated.")
        return

    # 2. Select first option
    selected_opt = options[0]
    print(f"\n--- STEP 2: GENERATE CONTENT FOR {selected_opt['title']} ---")
    
    payload = {
        "session_id": session_id,
        "option_id": selected_opt['id']
    }
    response = requests.post(f"{BASE_URL}/generate-content", json=payload)
    
    if response.status_code == 200:
        content_result = response.json()
        print(f"Response Type: {content_result['response_type']}")
        print(f"Confidence: {content_result['confidence']}")
        print(f"Content: {content_result['content'][:200]}...")
        if content_result['chart_spec']:
            print(f"Chart Spec: {json.dumps(content_result['chart_spec'], indent=2)}")
    else:
        print(f"Error in content generation: {response.text}")

    # 3. Chatbot pipeline
    print("\n--- STEP 3: INDEPENDENT CHATBOT ---")
    chat_payload = {
        "message": "Hi, what did we just look at?",
        "analysis_context": {},
        "session_id": session_id
    }
    response = requests.post(f"{BASE_URL}/chat", json=chat_payload)
    
    if response.status_code == 200:
        chat_result = response.json()
        print(f"Assistant: {chat_result['message']}")
        print(f"Suggestions: {chat_result['suggested_questions']}")
    else:
        print(f"Error in chat: {response.text}")

    # Cleanup
    os.remove("test_sales.csv")

if __name__ == "__main__":
    test_guided_flow()

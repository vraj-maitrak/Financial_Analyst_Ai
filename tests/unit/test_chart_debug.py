import requests
import json
import os

BASE_URL = "http://localhost:8000"
DATASET_DIR = "../Dataset"

def get_session():
    files = [
        ('files', ('expenses_data.csv', open(os.path.join(DATASET_DIR, 'expenses_data.csv'), 'rb'), 'text/csv')),
        ('files', ('pnl_data.csv', open(os.path.join(DATASET_DIR, 'pnl_data.csv'), 'rb'), 'text/csv')),
        ('files', ('sales_data.csv', open(os.path.join(DATASET_DIR, 'sales_data.csv'), 'rb'), 'text/csv'))
    ]
    try:
        response = requests.post(f"{BASE_URL}/analyze", files=files)
        if response.status_code == 200:
            return response.json().get("session_id")
    except Exception as e:
        print(f"Error: {e}")
    return None

def test_query(sid, query):
    print(f"\nQ: {query}")
    payload = {"session_id": sid, "message": query}
    try:
        r = requests.post(f"{BASE_URL}/chat", json=payload)
        print(f"Status: {r.status_code}")
        print(f"Response: {r.text}")
    except Exception as e:
        print(f"Request Error: {e}")

if __name__ == "__main__":
    sid = get_session()
    if sid:
        print(f"Session: {sid}")
        test_query(sid, "What is the total profit?")
        test_query(sid, "show me a chart of monthly revenue")

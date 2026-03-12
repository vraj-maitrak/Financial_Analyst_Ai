import requests
import json
import os
import sys

BASE_URL = "http://localhost:8000"
DATASET_DIR = "../Dataset"

def get_session():
    """Initialize session with all datasets"""
    files = [
        ('files', ('expenses_data.csv', open(os.path.join(DATASET_DIR, 'expenses_data.csv'), 'rb'), 'text/csv')),
        ('files', ('pnl_data.csv', open(os.path.join(DATASET_DIR, 'pnl_data.csv'), 'rb'), 'text/csv')),
        ('files', ('sales_data.csv', open(os.path.join(DATASET_DIR, 'sales_data.csv'), 'rb'), 'text/csv'))
    ]
    
    print("\n[INFO] Uploading files for session initialization...")
    try:
        response = requests.post(f"{BASE_URL}/analyze", files=files)
        if response.status_code == 200:
            data = response.json()
            session_id = data.get("session_id")
            print(f"[SUCCESS] Session ID: {session_id}")
            return session_id
        else:
            print(f"[ERROR] Upload failed: {response.text}")
            return None
    except Exception as e:
        print(f"[ERROR] Connection failed: {e}")
        return None

def test_query(sid, query):
    print(f"\nQ: {query}")
    payload = {"session_id": sid, "message": query}
    try:
        r = requests.post(f"{BASE_URL}/chat", json=payload)
        if r.status_code == 200:
            ans = r.json().get("response", "No response text")
            print(f"A: {ans}")
            return r.json()
        else:
            print(f"Error: {r.text}")
            return None
    except Exception as e:
        print(f"Request Error: {e}")
        return None

if __name__ == "__main__":
    sid = get_session()
    if sid:
        # Test 1: Financial Query (Should pass)
        test_query(sid, "What is the total profit?")
        
        # Test 2: Chart Request (Should trigger visualization)
        res = test_query(sid, "show me a chart of monthly revenue")
        
        # We can't see the internal 'response_type' in the public /chat response (it returns formatted string).
        # However, the formatted response might not show the chart JSON.
        # But if the server didn't crash, good.

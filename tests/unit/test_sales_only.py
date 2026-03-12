import requests
import json
import os
import time

BASE_URL = "http://localhost:8000"
DATASET_DIR = "../Dataset"

def get_sales_session():
    # Only Sales Data
    files = [
        ('files', ('sales_data.csv', open(os.path.join(DATASET_DIR, 'sales_data.csv'), 'rb'), 'text/csv'))
    ]
    try:
        response = requests.post(f"{BASE_URL}/analyze", files=files)
        if response.status_code == 200:
            return response.json().get("session_id")
        else:
            print(f"Analyze failed: {response.text}")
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
    sid = get_sales_session()
    if sid:
        print(f"Sales Only Session: {sid}")
        
        # Test 1: Allowed query
        test_query(sid, "What is total revenue?")
        
        # Test 2: Disallowed query
        test_query(sid, "What is total profit?")
        test_query(sid, "Show profit margin")

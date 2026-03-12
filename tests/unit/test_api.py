import requests
import os
import json

BASE_URL = "http://localhost:8000"
DATASET_DIR = "../Dataset"

def test_analyze():
    print(f"Testing /analyze endpoint...")
    
    files = [
        ('files', ('expenses_data.csv', open(os.path.join(DATASET_DIR, 'expenses_data.csv'), 'rb'), 'text/csv')),
        ('files', ('pnl_data.csv', open(os.path.join(DATASET_DIR, 'pnl_data.csv'), 'rb'), 'text/csv')),
        ('files', ('sales_data.csv', open(os.path.join(DATASET_DIR, 'sales_data.csv'), 'rb'), 'text/csv'))
    ]
    
    try:
        response = requests.post(f"{BASE_URL}/analyze", files=files)
        
        if response.status_code == 200:
            data = response.json()
            session_id = data.get("session_id")
            print(f"✅ /analyze successful. Session ID: {session_id}")
            return session_id, data
        else:
            print(f"❌ /analyze failed: {response.status_code}")
            print(response.text)
            return None, None
            
    except Exception as e:
        print(f"❌ Error connecting to backend: {e}")
        return None, None

def test_chat(session_id, question):
    print(f"\nTesting /chat with question: '{question}'...")
    
    payload = {
        "message": question,
        "session_id": session_id
    }
    
    try:
        response = requests.post(f"{BASE_URL}/chat", json=payload)
        
        if response.status_code == 200:
            data = response.json()
            message = data.get("message")
            suggested = data.get("suggested_questions")
            print(f"✅ Response received:")
            print(f"   Message: {message}")
            print(f"   Suggested: {suggested}")
            return True
        else:
            print(f"❌ /chat failed: {response.status_code}")
            print(response.text)
            return False
            
    except Exception as e:
        print(f"❌ Error connecting to backend: {e}")
        return False

if __name__ == "__main__":
    session_id, analysis_data = test_analyze()
    
    if session_id:
        # Test 1: Total Revenue (Intent: TOTAL_REVENUE)
        test_chat(session_id, "What is the total revenue?")
        
        # Test 2: Profitability (Intent: PROFITABILITY_STATUS)
        test_chat(session_id, "Are we profitable?")
        
        # Test 3: Daily trend (Intent: TREND_ANALYSIS or MONTHLY_REVENUE)
        test_chat(session_id, "Show monthly revenue")
        
        # Test 4: Unknown intent
        test_chat(session_id, "What is the capital of France?")

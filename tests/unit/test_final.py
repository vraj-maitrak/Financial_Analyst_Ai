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
    response = requests.post(f"{BASE_URL}/analyze", files=files)
    return response.json().get("session_id")

def ask(session_id, question):
    payload = {"message": question, "session_id": session_id}
    response = requests.post(f"{BASE_URL}/chat", json=payload)
    msg = response.json().get("message", "")
    print(f"\nQ: {question}")
    print(f"A: {msg}")
    return msg

if __name__ == "__main__":
    print("="*60)
    print("COMPREHENSIVE TEST - SMART MERGE + GREETINGS")
    print("="*60)
    
    sid = get_session()
    if sid:
        # Test 1: Greeting
        ask(sid, "Hello!")
        
        # Test 2: Revenue (should be ~$2.1M, NOT $4.3M)
        ask(sid, "What is the total revenue?")
        
        # Test 3: Profit Margin
        ask(sid, "What is the profit margin?")
        
        # Test 4: Monthly breakdown
        ask(sid, "Show monthly profit")
        
        # Test 5: Year filtering
        ask(sid, "What was the revenue in 2024?")

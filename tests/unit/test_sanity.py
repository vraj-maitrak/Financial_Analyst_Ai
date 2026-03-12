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
    print(f"A: {msg}\n")
    return msg

if __name__ == "__main__":
    print("="*60)
    print("QUICK SANITY TEST - UPGRADED ENGINE")
    print("="*60)
    
    sid = get_session()
    if sid:
        # Test greeting
        ask(sid, "Hello!")
        
        # Test basic query
        ask(sid, "What is the total revenue?")
        
        # Test expression
        ask(sid, "What is revenue minus cost?")
        
        # Test conditional
        ask(sid, "What is the highest revenue month?")
        
        # Test year comparison
        ask(sid, "Compare 2023 vs 2024 revenue")
        
        print("="*60)
        print("✅ SANITY TEST COMPLETE")
        print("="*60)

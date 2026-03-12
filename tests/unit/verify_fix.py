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
    print(f"\nQUESTION: {question}")
    print(f"RESPONSE: {json.dumps(response.json(), indent=2)}")

if __name__ == "__main__":
    sid = get_session()
    if sid:
        # Verify Year Filtering
        ask(sid, "What is the average profit margin for 2024?")
        # Verify Percentage Formatting in Time Series
        ask(sid, "What is the revenue growth month over month?")
        # Verify NaN removal in Time Series
        ask(sid, "Show monthly revenue difference")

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
    msg = response.json().get("message")
    print(f"MESSAGE: {msg}")

if __name__ == "__main__":
    sid = get_session()
    if sid:
        ask(sid, "What is the revenue growth month over month?")

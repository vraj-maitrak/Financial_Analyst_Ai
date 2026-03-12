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
    response = requests.post(f"{BASE_URL}/analyze", files=files)
    return response.json().get("session_id")

def ask(session_id, question, file_handle):
    payload = {"message": question, "session_id": session_id}
    response = requests.post(f"{BASE_URL}/chat", json=payload)
    msg = response.json().get("message", "")
    
    output = f"\nQ: {question}\nA: {msg}\n{'-'*60}\n"
    print(output)
    file_handle.write(output)

if __name__ == "__main__":
    with open("verification_results.txt", "w", encoding="utf-8") as f:
        f.write("VERIFICATION RESULTS\n" + "="*60 + "\n")
        
        sid = get_session()
        if not sid:
            print("❌ Failed to create session")
            exit(1)
        
        questions = [
            "What is the total profit?",
            "Is total profit equal to revenue minus cost?",
            "Show monthly profit margin.",
            "What is cost as a percentage of revenue?",
            "Are any months loss-making?",
            "Which month had the lowest profit?",
            "What is operating margin?",
            "What is gross margin?",
            "What is profit per unit?",
            "What is revenue per unit?",
            "What is yearly profit growth?",
            "What is year-over-year revenue growth?",
            "Is profitability improving over time?",
            "What is month-over-month profit growth?",
            "Compare 2023 vs 2024 profit."
        ]

        for q in questions:
            ask(sid, q, f)
            
    print("Verification complete. Results saved to verification_results.txt")

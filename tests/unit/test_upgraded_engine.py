"""
Comprehensive Test Suite for Upgraded UnifiedQueryEngine
Tests all 6 capabilities
"""
import requests
import json
import os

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

def ask(session_id, question, test_name=""):
    """Ask a question and display result"""
    payload = {"message": question, "session_id": session_id}
    response = requests.post(f"{BASE_URL}/chat", json=payload)
    msg = response.json().get("message", "")
    
    print(f"\n{'='*60}")
    if test_name:
        print(f"TEST: {test_name}")
    print(f"Q: {question}")
    print(f"A: {msg}")
    print('='*60)
    
    return msg

if __name__ == "__main__":
    print("\n" + "🚀"*30)
    print("UPGRADED QUERY ENGINE - COMPREHENSIVE TEST SUITE")
    print("🚀"*30 + "\n")
    
    sid = get_session()
    if not sid:
        print("❌ Failed to create session")
        exit(1)
    
    print("\n✅ Session created successfully\n")
    
    # ========================================
    # 1️⃣ EXPRESSION ENGINE TESTS
    # ========================================
    print("\n" + "="*60)
    print("1️⃣ EXPRESSION ENGINE TESTS")
    print("="*60)
    
    ask(sid, "What is revenue minus cost?", "Expression: Subtraction")
    ask(sid, "Show monthly revenue minus cost", "Expression: Monthly Subtraction")
    ask(sid, "What is cost as percentage of revenue?", "Expression: Ratio")
    ask(sid, "Show profit per unit", "Expression: Division (per unit)")
    
    # ========================================
    # 2️⃣ CONDITIONAL QUERY TESTS
    # ========================================
    print("\n" + "="*60)
    print("2️⃣ CONDITIONAL QUERY TESTS")
    print("="*60)
    
    ask(sid, "What is the highest revenue month?", "Conditional: Highest")
    ask(sid, "What is the lowest profit month?", "Conditional: Lowest")
    ask(sid, "Show loss making months", "Conditional: Negative/Loss")
    ask(sid, "What is the maximum revenue?", "Conditional: Max")
    
    # ========================================
    # 3️⃣ TIME SEGMENTATION TESTS
    # ========================================
    print("\n" + "="*60)
    print("3️⃣ TIME SEGMENTATION TESTS")
    print("="*60)
    
    ask(sid, "Show yearly revenue", "Time: Yearly Aggregation")
    ask(sid, "Show yearly profit", "Time: Yearly Profit")
    ask(sid, "Compare 2023 vs 2024 revenue", "Time: Year Comparison")
    ask(sid, "Compare 2023 vs 2024 profit", "Time: Year Comparison Profit")
    
    # ========================================
    # 4️⃣ GROWTH ENGINE TESTS
    # ========================================
    print("\n" + "="*60)
    print("4️⃣ GROWTH ENGINE TESTS")
    print("="*60)
    
    ask(sid, "Show revenue growth month over month", "Growth: MoM")
    ask(sid, "What is the MoM profit growth?", "Growth: MoM Profit")
    ask(sid, "Show year over year revenue growth", "Growth: YoY")
    
    # ========================================
    # 5️⃣ RATIO ENGINE TESTS
    # ========================================
    print("\n" + "="*60)
    print("5️⃣ RATIO ENGINE TESTS")
    print("="*60)
    
    ask(sid, "What is the profit margin?", "Ratio: Profit Margin")
    ask(sid, "Show monthly profit margin", "Ratio: Monthly Margin")
    
    # ========================================
    # 6️⃣ CLEAN DATA SOURCE TESTS
    # ========================================
    print("\n" + "="*60)
    print("6️⃣ CLEAN DATA SOURCE TESTS")
    print("="*60)
    
    ask(sid, "What is the total revenue?", "Clean Source: Revenue (should be ~$2.1M)")
    ask(sid, "What is the total cost?", "Clean Source: Cost (P&L only, NOT expenses)")
    ask(sid, "What is the total profit?", "Clean Source: Profit")
    
    # ========================================
    # COMBINED TESTS
    # ========================================
    print("\n" + "="*60)
    print("🔥 COMBINED CAPABILITY TESTS")
    print("="*60)
    
    ask(sid, "What was the highest revenue month in 2024?", "Combined: Conditional + Year Filter")
    ask(sid, "Show 2024 revenue growth month over month", "Combined: Year Filter + Growth")
    ask(sid, "Compare 2023 vs 2024 profit margin", "Combined: Year Comparison + Ratio")
    
    print("\n" + "🎉"*30)
    print("TEST SUITE COMPLETE!")
    print("🎉"*30 + "\n")

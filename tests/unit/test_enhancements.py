"""
Test Script for Enhanced Query Engine
Tests all 6 enhancements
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
    
    # Validation checks
    if test_name:
        if "1️⃣" in test_name and "Profit Margin" in test_name:
            if "profit_margin / profit * 100" in msg.lower():
                print("❌ FAIL: Formula string detected!")
            elif "%" in msg:
                print("✅ PASS: Clean percentage format")
        
        elif "2️⃣" in test_name and "Loss" in test_name:
            if "loss" in msg.lower() or "negative" in msg.lower():
                print("✅ PASS: Loss-making query handled")
            else:
                print("⚠️  CHECK: Verify loss-making logic")
        
        elif "4️⃣" in test_name and "Growth" in test_name:
            if "undefined" in msg.lower():
                print("✅ PASS: Safe growth handling detected")
            elif "inf" in msg.lower() or "nan" in msg.lower():
                print("❌ FAIL: Unsafe growth calculation!")
        
        elif "6️⃣" in test_name and "Guard" in test_name:
            if "could not interpret" in msg.lower():
                print("✅ PASS: Semantic guard working")
            else:
                print("⚠️  CHECK: Verify semantic guard")
    
    print('='*60)
    return msg

if __name__ == "__main__":
    print("\n" + "🧪"*30)
    print("ENHANCED QUERY ENGINE - TEST SUITE")
    print("🧪"*30 + "\n")
    
    sid = get_session()
    if not sid:
        print("❌ Failed to create session")
        exit(1)
    
    print("\n✅ Session created successfully\n")
    
    # ========================================
    # 1️⃣ RATIO ENGINE TESTS
    # ========================================
    print("\n" + "="*60)
    print("1️⃣ RATIO ENGINE TESTS (Fixed Mappings & Formatting)")
    print("="*60)
    
    ask(sid, "What is the profit margin?", "1️⃣ Profit Margin - Should show clean name, no formula")
    ask(sid, "Show cost percentage", "1️⃣ Cost Percentage - Should calculate cost/revenue*100")
    ask(sid, "What is cost as percentage of revenue?", "1️⃣ Cost Percentage (alt) - Same as above")
    ask(sid, "Show monthly profit margin", "1️⃣ Monthly Profit Margin - Time series")
    
    # ========================================
    # 2️⃣ LOSS-MAKING QUERY TESTS
    # ========================================
    print("\n" + "="*60)
    print("2️⃣ LOSS-MAKING QUERY TESTS")
    print("="*60)
    
    ask(sid, "Show loss making months", "2️⃣ Loss Making - Should list months with negative profit")
    ask(sid, "Which months had negative profit?", "2️⃣ Negative Profit - Same as above")
    ask(sid, "Show any losses", "2️⃣ Any Losses - Should detect loss keyword")
    
    # ========================================
    # 3️⃣ BOOLEAN COMPARISON TESTS
    # ========================================
    print("\n" + "="*60)
    print("3️⃣ BOOLEAN COMPARISON TESTS")
    print("="*60)
    
    ask(sid, "Is profit equal to revenue minus cost?", "3️⃣ Boolean - Should return TRUE/FALSE with values")
    
    # ========================================
    # 4️⃣ SAFE GROWTH LOGIC TESTS
    # ========================================
    print("\n" + "="*60)
    print("4️⃣ SAFE GROWTH LOGIC TESTS")
    print("="*60)
    
    ask(sid, "Show monthly revenue growth", "4️⃣ Growth - Should handle zero previous values safely")
    ask(sid, "What is the MoM profit growth?", "4️⃣ MoM Growth - Check for 'Undefined' if prev=0")
    
    # ========================================
    # 5️⃣ FORMATTING TESTS
    # ========================================
    print("\n" + "="*60)
    print("5️⃣ FORMATTING TESTS (1 Decimal Place)")
    print("="*60)
    
    ask(sid, "What is the profit margin?", "5️⃣ Format - Should show 'XX.X%' not formula")
    ask(sid, "Show cost percentage", "5️⃣ Format - Should be rounded to 1 decimal")
    
    # ========================================
    # 6️⃣ SEMANTIC GUARD TESTS
    # ========================================
    print("\n" + "="*60)
    print("6️⃣ SEMANTIC GUARD TESTS")
    print("="*60)
    
    ask(sid, "Show me the best", "6️⃣ Guard - Unclear query, should return helpful error")
    ask(sid, "What is the thing?", "6️⃣ Guard - No metric specified")
    
    # ========================================
    # COMBINED TESTS
    # ========================================
    print("\n" + "="*60)
    print("🔥 COMBINED CAPABILITY TESTS")
    print("="*60)
    
    ask(sid, "What was the profit margin in 2024?", "Combined: Year Filter + Ratio")
    ask(sid, "Show 2024 loss making months", "Combined: Year Filter + Loss Detection")
    
    print("\n" + "🎉"*30)
    print("TEST SUITE COMPLETE!")
    print("🎉"*30 + "\n")
    
    print("\n📋 SUMMARY:")
    print("="*60)
    print("Review the output above for:")
    print("✅ PASS - Feature working correctly")
    print("❌ FAIL - Feature needs attention")
    print("⚠️  CHECK - Manual verification needed")
    print("="*60)

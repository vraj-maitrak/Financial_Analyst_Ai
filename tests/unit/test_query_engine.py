"""
Quick diagnostic script to test the query engine
Run this to see if the query engine is working correctly
"""

# Simulate the data structures
parsed_data = {
    "test_file.csv": {
        "type": "tabular",
        "data": None  # This will be empty in your case
    }
}

financial_metrics = {
    "has_financials": True,
    "total_revenue": 500000.0,
    "total_cost": 450000.0,
    "total_profit": 50000.0,
    "profit_margin_pct": 10.0,
    "is_loss_making": False,
    "revenue_col": "revenue",
    "cost_col": "COGS"
}

# Test the query engine
from query_engine import IntentClassifier, QueryExecutor, format_query_result

# Test 1: Intent Classification
print("=" * 60)
print("TEST 1: Intent Classification")
print("=" * 60)

test_questions = [
    "What is total revenue?",
    "Are we profitable?",
    "Show profit margin",
    "What is total cost?"
]

for question in test_questions:
    intent = IntentClassifier.classify(question)
    print(f"Q: {question}")
    print(f"Intent: {intent.value}\n")

# Test 2: Query Execution
print("=" * 60)
print("TEST 2: Query Execution")
print("=" * 60)

executor = QueryExecutor(parsed_data, financial_metrics)

for question in test_questions:
    intent = IntentClassifier.classify(question)
    result = executor.execute(intent)
    print(f"\nQ: {question}")
    print(f"Success: {result.get('success')}")
    if result.get('success'):
        print(f"Data: {result.get('data')}")
        formatted = format_query_result(result)
        print(f"Formatted: {formatted}")
    else:
        print(f"Error: {result.get('message', result.get('error'))}")

print("\n" + "=" * 60)
print("DIAGNOSTIC COMPLETE")
print("=" * 60)

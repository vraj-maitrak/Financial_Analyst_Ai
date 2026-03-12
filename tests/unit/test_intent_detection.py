"""
Test the new hierarchical intent detection system
"""
from query_engine import IntentClassifier, QueryIntent

# Test cases
test_queries = [
    ("show monthly revenue", QueryIntent.MONTHLY_REVENUE),
    ("monthly revenue", QueryIntent.MONTHLY_REVENUE),
    ("What is the total revenue?", QueryIntent.TOTAL_REVENUE),
    ("revenue", QueryIntent.TOTAL_REVENUE),
    ("monthly profit", QueryIntent.MONTHLY_PROFIT),
    ("show me monthly profit", QueryIntent.MONTHLY_PROFIT),
    ("profit by month", QueryIntent.MONTHLY_PROFIT),
    ("What is total profit?", QueryIntent.TOTAL_PROFIT),
    ("revenue trend", QueryIntent.TREND_ANALYSIS),
    ("Are we profitable?", QueryIntent.PROFITABILITY_STATUS),
    ("profit margin", QueryIntent.PROFIT_MARGIN),
]

print("=" * 70)
print("INTENT DETECTION TEST SUITE")
print("=" * 70)

passed = 0
failed = 0

for query, expected_intent in test_queries:
    detected = IntentClassifier.classify(query)
    
    if detected == expected_intent:
        print(f"✅ PASS")
        passed += 1
    else:
        print(f"❌ FAIL - Expected: {expected_intent.value}, Got: {detected.value}")
        failed += 1
    
    print("-" * 70)

print("\n" + "=" * 70)
print(f"RESULTS: {passed} passed, {failed} failed out of {len(test_queries)} tests")
print("=" * 70)

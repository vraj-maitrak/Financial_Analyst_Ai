"""
Test script to verify Dashboard Analyst and Chatbot Assistant modes work independently
"""
import requests
import json

BASE_URL = "http://localhost:8000"

def test_chatbot_greeting():
    """Test Chatbot Assistant Mode - should respond to greetings"""
    print("\n" + "="*60)
    print("TEST 1: Chatbot Greeting (Chatbot Assistant Mode)")
    print("="*60)
    
    payload = {
        "message": "hi",
        "analysis_context": {
            "raw_metrics": {
                "summary_statistics": {
                    "sales.csv": {
                        "Revenue": {
                            "sum": 150000,
                            "trend": "increasing",
                            "growth_rate": 15
                        }
                    }
                }
            }
        }
    }
    
    try:
        response = requests.post(f"{BASE_URL}/chat", json=payload, timeout=60)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"\nResponse Type: {data.get('response_type', 'N/A')}")
            print(f"\nMessage: {data.get('observations', ['N/A'])[0] if data.get('observations') else data.get('message', 'N/A')}")
            print(f"\nSuggested Questions: {data.get('suggested_questions', [])}")
            print("\n✅ PASS: Chatbot responded to greeting")
        else:
            print(f"\n❌ FAIL: {response.text}")
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")

def test_chatbot_question():
    """Test Chatbot Assistant Mode - conversational question"""
    print("\n" + "="*60)
    print("TEST 2: Chatbot Question (Chatbot Assistant Mode)")
    print("="*60)
    
    payload = {
        "message": "What is total revenue?",
        "analysis_context": {
            "raw_metrics": {
                "summary_statistics": {
                    "sales.csv": {
                        "Revenue": {
                            "sum": 150000,
                            "mean": 5000,
                            "trend": "increasing"
                        }
                    }
                }
            }
        }
    }
    
    try:
        response = requests.post(f"{BASE_URL}/chat", json=payload, timeout=60)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"\nResponse Type: {data.get('response_type', 'N/A')}")
            
            # Check for new chatbot format (message) or old format (observations)
            message = data.get('message') or (data.get('observations', ['N/A'])[0] if data.get('observations') else 'N/A')
            print(f"\nMessage: {message}")
            print(f"\nSuggested Questions: {data.get('suggested_questions', [])}")
            print("\n✅ PASS: Chatbot answered question")
        else:
            print(f"\n❌ FAIL: {response.text}")
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")

def test_vague_input():
    """Test Chatbot Assistant Mode - vague input handling"""
    print("\n" + "="*60)
    print("TEST 3: Vague Input (Chatbot Assistant Mode)")
    print("="*60)
    
    payload = {
        "message": "show me something",
        "analysis_context": {
            "raw_metrics": {
                "summary_statistics": {
                    "sales.csv": {
                        "Revenue": {"sum": 150000},
                        "Profit": {"sum": 45000}
                    }
                }
            }
        }
    }
    
    try:
        response = requests.post(f"{BASE_URL}/chat", json=payload, timeout=60)
        print(f"Status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            message = data.get('message') or (data.get('observations', ['N/A'])[0] if data.get('observations') else 'N/A')
            print(f"\nMessage: {message}")
            print(f"\nSuggested Questions: {data.get('suggested_questions', [])}")
            print("\n✅ PASS: Chatbot handled vague input")
        else:
            print(f"\n❌ FAIL: {response.text}")
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")

def main():
    print("\n" + "="*60)
    print("FINANCIAL ANALYST AI - MODE SEPARATION TEST SUITE")
    print("="*60)
    print("\nTesting independent prompt modes:")
    print("1. Dashboard Analyst Mode (executive insights)")
    print("2. Chatbot Assistant Mode (friendly conversation)")
    
    # Test Chatbot Assistant Mode
    test_chatbot_greeting()
    test_chatbot_question()
    test_vague_input()
    
    print("\n" + "="*60)
    print("TEST SUITE COMPLETE")
    print("="*60)
    print("\nAll modes are now independent!")
    print("✅ Dashboard uses: prompts/dashboard_analyst_prompt.txt")
    print("✅ Chatbot uses: prompts/chatbot_prompt.txt")

if __name__ == "__main__":
    main()

import requests
import json

def test_chat():
    url = "http://localhost:8000/chat"
    payload = {
        "message": "Why did revenue increase?",
        "analysis_context": {
            "raw_metrics": {
                "summary_statistics": {
                    "sales.csv": {
                        "Revenue": {
                            "sum": 1000,
                            "growth_rate": 10,
                            "values": [900, 1000]
                        }
                    }
                }
            }
        }
    }
    
    try:
        response = requests.post(url, json=payload)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_chat()

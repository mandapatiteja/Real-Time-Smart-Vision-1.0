
import requests
import json

def test_api():
    base_url = "http://localhost:5000/api"
    
    # Test translate
    print("Testing /translate...")
    try:
        response = requests.post(f"{base_url}/translate", json={
            "text": "Hello world",
            "languages": ["hi", "te"]
        })
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    except Exception as e:
        print(f"Error: {e}")

    # Test speak
    print("\nTesting /speak...")
    try:
        response = requests.post(f"{base_url}/speak", json={
            "text": "नमस्ते दुनिया",
            "language": "hi"
        })
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_api()

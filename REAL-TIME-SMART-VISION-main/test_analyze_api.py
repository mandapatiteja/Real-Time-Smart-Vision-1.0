
import requests
import json
import os

url = "http://localhost:5001/api/analyze"
filepath = "uploads/0b6fcb81-d34c-4b7f-a924-b142d307b72a_elon_musk_royal_society.jpg"

payload = {
    "filepath": filepath
}

headers = {
    "Content-Type": "application/json"
}

try:
    print(f"Sending request to {url} with filepath: {filepath}")
    response = requests.post(url, data=json.dumps(payload), headers=headers, timeout=180)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        result = response.json()
        print("Analysis Result:")
        # Print a summary of the result
        print(f"Success: {result.get('success')}")
        print(f"Description: {result.get('description')}")
        print(f"Objects detected: {len(result.get('objects', []))}")
        print(f"Faces detected: {len(result.get('faces', []))}")
        print(f"Places detected: {len(result.get('places', []))}")
        
        # Check for specific fields the user might be looking for
        if result.get('faces'):
            for face in result['faces']:
                print(f"  - Face: {face.get('name')} (Score: {face.get('score')})")
        
        if result.get('objects'):
            for obj in result['objects']:
                print(f"  - Object: {obj.get('label')} (Conf: {obj.get('confidence')})")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Exception: {e}")

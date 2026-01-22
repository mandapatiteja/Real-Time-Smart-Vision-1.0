
import requests
import json
import os

url = "http://localhost:5000/api/analyze"
filepath = os.path.abspath("app/models/face_db/Aamir_Khan/1.jpg")

payload = {
    "filepath": filepath
}

print(f"Sending analysis request for: {filepath}")
try:
    response = requests.post(url, json=payload, timeout=60)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        result = response.json()
        print("Analysis successful!")
        print(f"Detected objects: {len(result.get('objects', []))}")
        print(f"Detected faces: {len(result.get('faces', []))}")
        for face in result.get('faces', []):
            print(f"  - Name: {face.get('celebrity_name')}, Confidence: {face.get('celebrity_confidence')}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Request failed: {e}")


import pickle
import os

FAISS_DIR = os.path.join("app", "models")
FACE_ENCODINGS_PATH = os.path.join(FAISS_DIR, "faces_encodings.pkl")

if os.path.exists(FACE_ENCODINGS_PATH):
    with open(FACE_ENCODINGS_PATH, 'rb') as f:
        metadata = pickle.load(f)
    
    print(f"Total identities in face index: {len(metadata)}")
    
    found = False
    for item in metadata:
        if "virat" in item['name'].lower():
            print(f"Found: {item}")
            found = True
    
    if not found:
        print("Virat Kohli NOT found in face index metadata!")
else:
    print("Face encodings file not found!")

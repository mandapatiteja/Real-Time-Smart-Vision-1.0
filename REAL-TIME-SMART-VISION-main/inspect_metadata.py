
import pickle
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FACE_ENCODINGS_PATH = os.path.join(BASE_DIR, "app", "models", "face_encodings.pkl")

if os.path.exists(FACE_ENCODINGS_PATH):
    try:
        with open(FACE_ENCODINGS_PATH, 'rb') as f:
            metadata = pickle.load(f)
        print(f"Total identities in metadata: {len(metadata)}")
        if len(metadata) > 0:
            print("First 10 identities:")
            for i, m in enumerate(metadata[:10]):
                print(f"{i+1}. {m.get('name')} - {m.get('path')}")
    except Exception as e:
        print(f"Error reading metadata: {e}")
else:
    print(f"Metadata file not found at {FACE_ENCODINGS_PATH}")

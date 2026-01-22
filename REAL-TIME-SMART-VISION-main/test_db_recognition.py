
import os
import sys
import numpy as np
import cv2

# Add project root to path
sys.path.append(os.getcwd())

from app.models.faiss_face_recognition import get_face_embedding, search_faces_faiss, build_faiss_index

def test_recognition():
    print("Testing recognition for a database person...")
    
    # Path to a known person in database
    test_path = os.path.join("app", "models", "face_db", "ms_dhoni", "1.jpg")
    
    if not os.path.exists(test_path):
        print(f"Test image not found at {test_path}")
        return

    # 1. Get embedding using the 'high accuracy' settings (used during analysis)
    print(f"Extracting embedding for {test_path}...")
    query_emb = get_face_embedding(test_path, detector_backend='retinaface', enforce_detection=True)
    
    if query_emb is None:
        print("Failed to get embedding for test image.")
        return
        
    # 2. Search in current index
    print("Searching in FAISS index...")
    matches, search_time = search_faces_faiss(query_emb, top_k=5, distance_threshold=0.22)
    
    if matches:
        print(f"Found {len(matches)} matches:")
        for m in matches:
            print(f" - {m['name']} (Score: {m['score']:.4f}, Confidence: {m['confidence']})")
    else:
        print("No matches found in database!")

if __name__ == "__main__":
    test_recognition()

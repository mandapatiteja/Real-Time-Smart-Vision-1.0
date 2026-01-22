
import os
import sys
import time

# Add project root to path
sys.path.append(os.getcwd())

from app.models.faiss_face_recognition import recognize_faces_faiss

def test_face_recognition():
    # Find an image in face_db
    face_db = os.path.join("app", "models", "face_db")
    if not os.path.exists(face_db):
        print("face_db not found")
        return
        
    image_to_test = None
    for root, dirs, files in os.walk(face_db):
        for f in files:
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                image_to_test = os.path.join(root, f)
                break
        if image_to_test: break
        
    if not image_to_test:
        print("No image found in face_db for testing")
        return
        
    print(f"Testing face recognition on: {image_to_test}")
    start = time.time()
    try:
        results = recognize_faces_faiss(image_to_test)
        print(f"Results: {results}")
    except Exception as e:
        print(f"Error: {e}")
    print(f"Time taken: {time.time() - start:.2f}s")

if __name__ == "__main__":
    test_face_recognition()

import os
import sys
import cv2
import numpy as np
import time
from deepface import DeepFace

# Add project root to path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)

from app.models.faiss_face_recognition import recognize_faces_faiss, build_faiss_index

def debug_sridevi():
    # 1. Find a Sridevi image in the database to test
    face_db = os.path.join(BASE_DIR, "app", "models", "face_db", "Sridevi")
    if not os.path.exists(face_db):
        print(f"Error: {face_db} not found")
        return
        
    test_img = None
    for f in os.listdir(face_db):
        if f.lower().endswith(('.jpg', '.jpeg', '.png')):
            test_img = os.path.join(face_db, f)
            break
            
    if not test_img:
        print("No images found in Sridevi folder")
        return
        
    print(f"Testing with image: {test_img}")
    
    # 2. Test detection with different backends
    backends = ['yolov8', 'retinaface', 'mtcnn']
    for backend in backends:
        start = time.time()
        try:
            objs = DeepFace.represent(img_path=test_img, detector_backend=backend, enforce_detection=False)
            print(f"Backend {backend}: Found {len(objs)} faces in {time.time()-start:.2f}s")
            for i, obj in enumerate(objs):
                area = obj.get('facial_area', {})
                print(f"  Face {i}: Area {area}")
        except Exception as e:
            print(f"Backend {backend} error: {e}")

    # 3. Test full recognition
    print("\nTesting full recognition...")
    results = recognize_faces_faiss(test_img)
    if not results:
        print("No faces recognized at all.")
    else:
        for face in results:
            print(f"Recognized: {face.get('celebrity_name')} (Confidence: {face.get('celebrity_confidence')})")
            if not face.get('is_celebrity'):
                print(f"  Details: Age={face.get('age')}, Gender={face.get('gender')}")

if __name__ == "__main__":
    debug_sridevi()

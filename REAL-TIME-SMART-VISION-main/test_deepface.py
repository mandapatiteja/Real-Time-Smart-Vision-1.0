
import os
import sys
import time

# Add project root to path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.append(BASE_DIR)

from deepface import DeepFace

def test_deepface():
    # Find an image in face_db
    face_db = os.path.join(BASE_DIR, "app", "models", "face_db")
    img_path = None
    for root, dirs, files in os.walk(face_db):
        for f in files:
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                img_path = os.path.join(root, f)
                break
        if img_path: break
            
    if not img_path:
        print(f"No images found in {face_db}")
        return

    print(f"Testing DeepFace with retinaface on: {img_path}")
    start = time.time()
    try:
        # Test represent
        print("Testing represent...")
        objs = DeepFace.represent(img_path=img_path, model_name='Facenet512', detector_backend='retinaface', enforce_detection=False)
        print(f"Success! Found {len(objs)} faces.")
        
        # Test analyze
        print("Testing analyze...")
        analysis = DeepFace.analyze(img_path=img_path, actions=['age', 'gender'], detector_backend='retinaface', enforce_detection=False, silent=True)
        print(f"Success! Analysis: {analysis}")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    print(f"Total Time: {time.time() - start:.2f}s")

if __name__ == "__main__":
    test_deepface()

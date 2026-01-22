
import os
import sys
# Add project root to path
sys.path.append(os.getcwd())

from app.models.faiss_face_recognition import build_faiss_index

if __name__ == "__main__":
    print("Forcing FAISS index rebuild with retinaface detector...")
    success = build_faiss_index(force_rebuild=True)
    if success:
        print("FAISS index rebuilt successfully.")
    else:
        print("FAISS index rebuild failed.")


import os
import sys

# Add current directory to path
sys.path.append(os.getcwd())

from app.models.faiss_face_recognition import build_faiss_index

print("Forcing full FAISS index rebuild...")
success = build_faiss_index(force_rebuild=True)

if success:
    print("✓ FAISS index rebuild successful!")
else:
    print("✗ FAISS index rebuild failed.")

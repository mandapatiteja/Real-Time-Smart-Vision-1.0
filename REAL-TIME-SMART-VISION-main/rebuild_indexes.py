
import os
import sys
import time
import pickle

# Add root to path
sys.path.append(os.getcwd())

def rebuild():
    print("Starting complete index rebuild...")
    
    try:
        from ai_init import initialize_all_models
        initialize_all_models()
        
        from app.models.faiss_face_recognition import build_faiss_index, FACE_ENCODINGS_PATH
        print("\n--- REBUILDING FACE INDEX ---")
        success = build_faiss_index(force_rebuild=True)
        if success:
            with open(FACE_ENCODINGS_PATH, 'rb') as f:
                meta = pickle.load(f)
            print(f"✓ Face Index Rebuilt: {len(meta)} identities indexed.")
        else:
            print("✗ Face Index Rebuild Failed.")

        from app.models.landmark_recognition import build_places_faiss_index, PLACES_METADATA_PATH
        print("\n--- REBUILDING PLACES INDEX ---")
        success = build_places_faiss_index(force_rebuild=True)
        if success:
            with open(PLACES_METADATA_PATH, 'rb') as f:
                meta = pickle.load(f)
            print(f"✓ Places Index Rebuilt: {len(meta)} places indexed.")
        else:
            print("✗ Places Index Rebuild Failed.")
            
    except Exception as e:
        print(f"CRITICAL ERROR during rebuild: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    rebuild()

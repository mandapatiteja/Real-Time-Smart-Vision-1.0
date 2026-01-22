
import sys
import os

# Add root to path
sys.path.append(os.getcwd())

try:
    from ai_init import initialize_all_models, MODELS
    print("Starting AI module diagnostics...")
    initialize_all_models()
    
    print("\n--- Diagnostic Results ---")
    for key, info in MODELS.items():
        status = "READY" if info.get("ready") else "FAILED"
        error = info.get("error", "None")
        print(f"{key.upper()}: {status} (Error: {error})")
        
    from app.models.faiss_face_recognition import build_faiss_index, face_metadata
    print("\nForce building FAISS Face Index...")
    face_build_success = build_faiss_index(force_rebuild=True)
    print(f"Face Index Build Success: {face_build_success}")
    print(f"FAISS Metadata Count: {len(face_metadata) if face_metadata else 0}")
    
    from app.models.landmark_recognition import build_places_faiss_index, places_metadata
    print("\nForce building Places/Entities Index...")
    places_build_success = build_places_faiss_index(force_rebuild=True)
    print(f"Places Index Build Success: {places_build_success}")
    print(f"Places Metadata Count: {len(places_metadata) if places_metadata else 0}")

except Exception as e:
    print(f"DIAGNOSTIC CRASHED: {e}")
    import traceback
    traceback.print_exc()

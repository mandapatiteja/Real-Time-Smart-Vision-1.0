import os
import logging

# Import compatibility fix for Python 3.8
try:
    import compatibility_fix
except ImportError:
    pass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_init")

# Global variables for models
DEVICE = None

def get_device():
    global DEVICE
    if DEVICE is not None:
        return DEVICE
    
    try:
        import torch
        if torch.cuda.is_available():
            torch.backends.cudnn.benchmark = True
            DEVICE = "cuda"
        else:
            DEVICE = "cpu"
    except ImportError:
        DEVICE = "cpu"
    return DEVICE

# The MODELS dictionary remains global but ready flags start as False
MODELS = {
    "yolo": {"model": None, "ready": False, "error": None},
    "deepface": {"model": None, "ready": False, "error": None},
    "faiss": {"index": None, "ready": False, "error": None},
    "blip": {"model": None, "processor": None, "ready": False, "error": None},
    "clip": {"model": None, "processor": None, "ready": False, "error": None},
    "ris": {"model": None, "processor": None, "ready": False, "error": None},
    "owl": {"model": None, "processor": None, "ready": False, "error": None},
    "ocr": {"reader": None, "ready": False, "error": None},
}

def load_yolo():
    device = get_device()
    try:
        from ultralytics import YOLO
        weights_path = os.path.abspath("weights/yolov8n.pt")
        if not os.path.exists(weights_path):
            weights_path = "yolov8n.pt"
            
        model = YOLO(weights_path)
        model.to(device)
        MODELS["yolo"]["model"] = model
        MODELS["yolo"]["ready"] = True
        logger.info("✓ YOLO loaded on %s", device)
    except Exception as e:
        MODELS["yolo"]["error"] = str(e)
        logger.warning("✗ YOLO failed to load: %s", e)


def load_deepface():
    try:
        from deepface import DeepFace
        model = DeepFace.build_model("Facenet512")
        MODELS["deepface"]["model"] = model
        MODELS["deepface"]["ready"] = True
        logger.info("✓ DeepFace model built (Facenet512)")
    except Exception as e:
        MODELS["deepface"]["error"] = str(e)
        logger.warning("✗ DeepFace failed to load: %s", e)


def load_faiss():
    try:
        from app.models import faiss_face_recognition as faiss_rec
        from app.models import landmark_recognition as place_rec
    except Exception as e:
        MODELS["faiss"]["error"] = "FAISS modules import failed: %s" % e
        logger.warning("✗ FAISS modules failed to import: %s", e)
        return

    try:
        logger.info("Background: Pre-building FAISS indexes...")
        # Build face index
        faiss_rec.build_faiss_index(force_rebuild=False)
        # Build places index
        place_rec.build_places_faiss_index(force_rebuild=False)
        
        MODELS["faiss"]["ready"] = True
        MODELS["faiss"]["error"] = None
        logger.info("✓ FAISS indexes built and ready")
    except Exception as e:
        MODELS["faiss"]["error"] = str(e)
        logger.warning("✗ FAISS initialization failed: %s", e)


def load_blip():
    device = get_device()
    try:
        from transformers import BlipProcessor, BlipForConditionalGeneration
    except Exception as e:
        MODELS["blip"]["error"] = "transformers/BLIP not importable: %s" % e
        logger.warning("✗ BLIP imports failed: %s", e)
        return

    model_dir = os.path.abspath("models/blip")
    try:
        if os.path.exists(model_dir):
            logger.info("Loading BLIP from local directory: %s", model_dir)
            processor = BlipProcessor.from_pretrained(model_dir, local_files_only=True)
            model = BlipForConditionalGeneration.from_pretrained(model_dir, local_files_only=True)
        else:
            logger.info("BLIP local folder not found. Attempting to load from HuggingFace...")
            processor = BlipProcessor.from_pretrained("Salesforce/blip-image-captioning-base")
            model = BlipForConditionalGeneration.from_pretrained("Salesforce/blip-image-captioning-base")
            
        model.to(device)
        if device == "cuda":
            model = model.half() # Use FP16 for 2x speedup on GPU
        MODELS["blip"]["processor"] = processor
        MODELS["blip"]["model"] = model
        MODELS["blip"]["ready"] = True
        logger.info("✓ BLIP model active on %s", device)
    except Exception as e:
        MODELS["blip"]["error"] = str(e)
        logger.warning("✗ BLIP failed to load: %s", e)


def load_clip():
    device = get_device()
    try:
        from transformers import CLIPProcessor, CLIPModel
    except Exception as e:
        MODELS["clip"]["error"] = "transformers/CLIP not importable: %s" % e
        logger.warning("✗ CLIP imports failed: %s", e)
        return

    model_dir = os.path.abspath("models/clip")
    try:
        if os.path.exists(model_dir):
            logger.info("Loading CLIP from local directory: %s", model_dir)
            processor = CLIPProcessor.from_pretrained(model_dir, local_files_only=True)
            model = CLIPModel.from_pretrained(model_dir, local_files_only=True)
        else:
            logger.info("CLIP local folder not found. Attempting to load from HuggingFace...")
            processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
            model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
            
        model.to(device)
        if device == "cuda":
            model = model.half() # Optimization: FP16
        MODELS["clip"]["processor"] = processor
        MODELS["clip"]["model"] = model
        MODELS["clip"]["ready"] = True
        logger.info("✓ CLIP model active on %s", device)
    except Exception as e:
        MODELS["clip"]["error"] = str(e)
        logger.warning("✗ CLIP failed to load: %s", e)


def load_ris():
    device = get_device()
    try:
        from transformers import AutoProcessor, AutoModelForSemanticSegmentation
    except Exception as e:
        MODELS["ris"]["error"] = "transformers/RIS not importable: %s" % e
        logger.warning("✗ RIS imports failed: %s", e)
        return

    model_dir = os.path.abspath("models/ris")
    try:
        if os.path.exists(model_dir):
            logger.info("Loading RIS from local directory: %s", model_dir)
            processor = AutoProcessor.from_pretrained(model_dir, local_files_only=True)
            model = AutoModelForSemanticSegmentation.from_pretrained(model_dir, local_files_only=True)
        else:
            logger.info("RIS local folder not found. Attempting to load from HuggingFace...")
            # Use a popular semantic segmentation model as fallback
            model_id = "nvidia/segformer-b0-finetuned-ade-512-512"
            processor = AutoProcessor.from_pretrained(model_id)
            model = AutoModelForSemanticSegmentation.from_pretrained(model_id)
            
        model.to(device)
        if device == "cuda":
            model = model.half() # Optimization: FP16
        MODELS["ris"]["processor"] = processor
        MODELS["ris"]["model"] = model
        MODELS["ris"]["ready"] = True
        logger.info("✓ RIS model active on %s", device)
    except Exception as e:
        MODELS["ris"]["error"] = str(e)
        logger.warning("✗ RIS failed to load: %s", e)


def load_owl():
    try:
        from app.models.open_world_detection import load_owl_vit
        processor, model = load_owl_vit()
        if model and processor:
            MODELS["owl"]["processor"] = processor
            MODELS["owl"]["model"] = model
            MODELS["owl"]["ready"] = True
            logger.info("✓ OWL-ViT model active (Open-World Detection)")
        else:
            MODELS["owl"]["error"] = "Initialization returned None"
    except Exception as e:
        MODELS["owl"]["error"] = str(e)
        logger.warning("✗ OWL-ViT failed to load: %s", e)


def load_ocr():
    try:
        from app.models.open_world_detection import load_easyocr
        reader = load_easyocr()
        if reader:
            MODELS["ocr"]["reader"] = reader
            MODELS["ocr"]["ready"] = True
            logger.info("✓ EasyOCR active (Text Recognition)")
        else:
            MODELS["ocr"]["error"] = "Initialization returned None"
    except Exception as e:
        MODELS["ocr"]["error"] = str(e)
        logger.warning("✗ EasyOCR failed to load: %s", e)


def log_model_status():
    logger.info("Model readiness verification (YOLO, DeepFace, FAISS, BLIP, CLIP, RIS, OWL, OCR):")
    ordered = [
        ("yolo", "YOLO"),
        ("deepface", "DeepFace"),
        ("faiss", "FAISS"),
        ("blip", "BLIP"),
        ("clip", "CLIP"),
        ("ris", "RIS"),
        ("owl", "OWL-ViT"),
        ("ocr", "EasyOCR"),
    ]
    for key, label in ordered:
        info = MODELS.get(key, {})
        ready = info.get("ready")
        error = info.get("error")
        if ready:
            if key == "yolo":
                logger.info("  %s: READY (scanning uploaded images for objects)", label)
            elif key == "deepface":
                logger.info("  %s: READY (analyzing faces in uploaded images)", label)
            elif key == "faiss":
                logger.info("  %s: READY (index builds on first face analysis)", label)
            elif key == "blip":
                logger.info("  %s: READY (captioning and verifying uploaded scenes)", label)
            elif key == "clip":
                logger.info("  %s: READY (scene similarity verification for uploads)", label)
            elif key == "ris":
                logger.info("  %s: READY (segmenting and scanning image regions)", label)
            elif key == "owl":
                logger.info("  %s: READY (open-world object recognition active)", label)
            elif key == "ocr":
                logger.info("  %s: READY (extracting text from real-world objects)", label)
            else:
                logger.info("  %s: READY", label)
        else:
            logger.warning("  %s: FAILED (%s)", label, error)


def initialize_all_models():
    logger.info("Initializing AI modules (Fast Startup Mode)...")
    # To truly fix the "login page not showing" issue, we should NOT block create_app.
    # We'll load everything, including YOLO, in a background thread.
    import threading
    def load_all_models_bg():
        logger.info("Background: Loading AI models...")
        load_yolo() # Moved into background
        load_deepface()
        load_faiss()
        load_blip()
        load_clip()
        load_ris()
        load_owl()
        load_ocr()
        logger.info("Background: All models loaded.")
        log_model_status()
    
    threading.Thread(target=load_all_models_bg, daemon=True).start()
    logger.info("✓ Server startup prioritized. AI models loading in background.")


if __name__ == "__main__":
    initialize_all_models()

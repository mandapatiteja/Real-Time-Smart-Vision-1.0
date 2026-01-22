
import os
import sys
import logging
# Add project root to path
sys.path.append(os.getcwd())

from app.models.faiss_face_recognition import build_faiss_index

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("rebuild_index.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("rebuild_index")

if __name__ == "__main__":
    logger.info("Forcing FAISS index rebuild with retinaface detector...")
    try:
        success = build_faiss_index(force_rebuild=True)
        if success:
            logger.info("FAISS index rebuilt successfully.")
        else:
            logger.error("FAISS index rebuild failed.")
    except Exception as e:
        logger.error(f"Critical error during rebuild: {e}", exc_info=True)

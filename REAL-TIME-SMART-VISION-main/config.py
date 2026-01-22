"""Configuration file"""
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    UPLOAD_FOLDER = 'uploads'
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'}
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    FIREBASE_CREDENTIALS = os.environ.get('FIREBASE_CREDENTIALS', 'firebase/serviceAccountKey.json')
    YOLO_MODEL_PATH = 'weights/yolov8n.pt'
    
    # Google Vision API Key for Lens-style search
    GOOGLE_VISION_API_KEY = os.environ.get('GOOGLE_VISION_API_KEY')
    
    # OpenAI API Key for fallback identification
    OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY')
    
    LANGUAGES = {
        'te': 'Telugu', 'hi': 'Hindi', 'en': 'English',
        'es': 'Spanish', 'de': 'German', 'fr': 'French',
        'it': 'Italian', 'ja': 'Japanese', 'ko': 'Korean',
        'zh-cn': 'Chinese (Simplified)', 'ar': 'Arabic',
        'bn': 'Bengali', 'pt': 'Portuguese', 'ru': 'Russian',
        'ur': 'Urdu'
    }

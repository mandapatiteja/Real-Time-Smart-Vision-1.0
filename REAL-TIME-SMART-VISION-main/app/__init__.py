"""
Flask Application Factory
"""
# Import compatibility fix first (before other imports)
try:
    import compatibility_fix
except ImportError:
    pass  # Compatibility fix not found, continue anyway

from flask import Flask
from config import Config
import os
import warnings

# Suppress Python version warnings
warnings.filterwarnings('ignore', category=FutureWarning, module='google.api_core')

def create_app(config_class=Config):
    # Use absolute paths for templates and static files to avoid issues on Windows
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    template_dir = os.path.join(base_dir, 'templates')
    static_dir = os.path.join(base_dir, 'static')
    
    app = Flask(__name__, 
                template_folder=template_dir,
                static_folder=static_dir)
    
    app.config.from_object(config_class)
    
    print(f"DEBUG: App starting. Templates: {template_dir}")
    
    # Initialize Firebase in a way that doesn't block startup
    try:
        from firebase.firebase_admin_setup import initialize_firebase
        initialize_firebase()
    except Exception as e:
        print(f"DEBUG: Firebase init warning: {e}")
    
    # Create necessary directories
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs('static/audio', exist_ok=True)
    os.makedirs('weights', exist_ok=True)
    
    # Initialize core AI modules
    try:
        from ai_init import initialize_all_models
        initialize_all_models()
    except Exception as e:
        app.logger.warning("AI module initialization failed: %s", e)

    # Register blueprints
    from app.api import main_routes, vision_routes, auth_routes
    app.register_blueprint(main_routes.bp)
    app.register_blueprint(vision_routes.bp, url_prefix='/api')
    app.register_blueprint(auth_routes.bp)
    # Register optional FAISS/vision blueprint for on-demand celebrity checks
    try:
        # faiss_integration_snippet.py lives at project root and defines `bp = Blueprint('vision_faiss', __name__)`
        import faiss_integration_snippet
        if hasattr(faiss_integration_snippet, 'bp'):
            app.register_blueprint(faiss_integration_snippet.bp, url_prefix='/api/vision')
    except Exception:
        # Fail silently; the app works without this optional blueprint
        app.logger.debug('vision_faiss blueprint not available or failed to register')
    
    return app

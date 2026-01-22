"""
Real-Time Vision Explainer: Main Application Entry Point
"""
## --- OpenMP / threading compatibility shim (must run BEFORE importing numpy/FAISS/PyTorch/OpenCV) ---
import os
try:
    # Allow duplicate OpenMP runtimes to load (unsafe but prevents immediate crash on Windows builds)
    # Set to 'True' only if not already set; this is a pragmatic workaround for mixed C runtime builds.
    os.environ.setdefault('KMP_DUPLICATE_LIB_OK', 'True')
    # Limit thread counts to avoid oversubscription and reduce risk of OpenMP-related deadlocks.
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    os.environ.setdefault('MKL_NUM_THREADS', '1')
    os.environ.setdefault('NUMEXPR_NUM_THREADS', '1')
except Exception:
    # Fail silently per safety requirement
    pass

# Import compatibility fix first (before other imports)
try:
    import compatibility_fix
except ImportError:
    pass  # Compatibility fix not found, continue anyway

import sys
import warnings

# Suppress Python version warnings (we'll handle compatibility)
warnings.filterwarnings('ignore', category=FutureWarning, module='google.api_core')

from flask import Flask
from flask_cors import CORS
from app import create_app
import os

try:
    app = create_app()
    CORS(app)
    
    if __name__ == '__main__':
        port = int(os.environ.get('PORT', 5000))
        print(f"\n{'='*60}")
        print("🚀 Real-Time Smart Vision - Starting Server...")
        print(f"{'='*60}")
        print(f"📡 Server running on http://0.0.0.0:{port}")
        print(f"🌐 Open http://localhost:{port} in your browser")
        print(f"{'='*60}\n")
        
        # WinError 10038 fix: On Windows with Python 3.8, the reloader often causes 
        # socket selection errors. Disabling the reloader while keeping debug mode 
        # provides stability while still showing detailed error pages.
        app.run(host='0.0.0.0', port=port, debug=True, use_reloader=False, threaded=True)
except Exception as e:
    error_msg = str(e)
    if 'packages_distributions' in error_msg:
        print("\n⚠️  Compatibility Warning:")
        print("   Python 3.8 detected. Some features may have limited compatibility.")
        print("   Recommendation: Upgrade to Python 3.10+ for best experience.")
        print(f"\n   Error details: {error_msg}\n")
        print("   Attempting to continue anyway...\n")
        # Try to continue - the app might still work
        try:
            app = create_app()
            CORS(app)
            if __name__ == '__main__':
                port = int(os.environ.get('PORT', 5000))
                app.run(host='0.0.0.0', port=port, debug=True, use_reloader=False, threaded=True)
        except Exception as e2:
            print(f"\n❌ Failed to start application: {e2}")
            sys.exit(1)
    else:
        print(f"\n❌ Error starting application: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

"""
Compatibility fix for Python 3.8 - importlib.metadata.packages_distributions
This file should be imported before any other imports that might use importlib.metadata
"""
import sys

# Fix for Python 3.8 compatibility - patch importlib.metadata before it's used
try:
    import importlib.metadata
    
    # Check if packages_distributions exists (Python 3.10+)
    if not hasattr(importlib.metadata, 'packages_distributions'):
        # Add a fallback implementation for Python 3.8
        def _packages_distributions():
            """Fallback implementation for packages_distributions in Python 3.8"""
            # Return empty dict - this is used by some packages for introspection
            # but not critical for functionality
            return {}
        
        # Monkey patch the function
        importlib.metadata.packages_distributions = _packages_distributions
        print("✓ Applied Python 3.8 compatibility fix for importlib.metadata")
except Exception as e:
    # If we can't patch it, that's okay - we'll handle errors elsewhere
    pass


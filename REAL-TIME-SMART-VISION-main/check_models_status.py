
import os
import sys

# Add root to path
sys.path.append(os.getcwd())

from ai_init import MODELS, initialize_all_models

def check_models():
    print("Checking AI model status...")
    # Try to initialize if not already done
    initialize_all_models()
    
    for name, info in MODELS.items():
        ready = info.get('ready', False)
        error = info.get('error', 'None')
        print(f"Model: {name}")
        print(f"  Ready: {ready}")
        print(f"  Error: {error}")
        print("-" * 20)

if __name__ == "__main__":
    check_models()

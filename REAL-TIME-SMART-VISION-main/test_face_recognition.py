"""
Test script to verify face recognition gallery loading
"""
import os
import sys

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.face_recognition import get_gallery

print("=" * 60)
print("Testing Face Recognition Gallery Loading")
print("=" * 60)

gallery = get_gallery()

if gallery:
    print(f"\n[OK] Successfully loaded {len(gallery)} images")
    print("\nGallery contents:")
    for i, item in enumerate(gallery[:10], 1):  # Show first 10
        print(f"  {i}. {item['name']}: {item['path']}")
        print(f"     File exists: {os.path.exists(item['path'])}")
    if len(gallery) > 10:
        print(f"  ... and {len(gallery) - 10} more")
    
    # Group by celebrity
    from collections import defaultdict
    by_name = defaultdict(list)
    for item in gallery:
        by_name[item['name']].append(item['path'])
    
    print(f"\n[OK] Found {len(by_name)} unique celebrities:")
    for name, paths in sorted(by_name.items()):
        print(f"  - {name}: {len(paths)} image(s)")
else:
    print("\n[ERROR] No images found in gallery!")
    print("\nTroubleshooting:")
    print(f"  1. Check if face_db exists: {os.path.exists('app/models/face_db')}")
    print(f"  2. Check absolute path: {os.path.abspath('app/models/face_db')}")
    if os.path.exists('app/models/face_db'):
        items = os.listdir('app/models/face_db')
        print(f"  3. Items in face_db: {items[:5]}...")

print("\n" + "=" * 60)


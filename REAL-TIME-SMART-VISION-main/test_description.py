
import os
import sys
import json

# Add project root to path
sys.path.append(os.getcwd())

from app.models.scene_description import generate_detailed_scene_description

def test_description():
    # Mock data based on the Aamir Khan test result
    detected_objects = [
        {'class': 'person', 'confidence': 0.95, 'bbox': [257, 75, 399, 277]}
    ]
    
    recognized_faces = [{
        'age': 34, 
        'gender': 'Man', 
        'emotion': 'neutral', 
        'celebrity_name': 'Aamir Khan', 
        'is_celebrity': True, 
        'celebrity_category': 'Actor', 
        'celebrity_confidence': 'Very High',
        'celebrity_info': {
            'summary': 'Aamir Hussain Khan is an Indian actor, filmmaker, and television personality who works in Hindi films. Referred to as "Mr. Perfectionist" in the media.',
            'url': 'https://en.wikipedia.org/wiki/Aamir_Khan'
        }
    }]
    
    image_path = "app/models/face_db/Aamir_Khan/1.jpg"
    
    # Mock precomputed data to avoid running heavy models in test
    precomputed_caption = "A portrait of Aamir Khan looking at the camera"
    precomputed_clip = {'label': 'an indoor room', 'score': 0.85}
    precomputed_ris = ['wall', 'person', 'hair']
    
    print("Generating description...")
    result = generate_detailed_scene_description(
        detected_objects, 
        recognized_faces, 
        image_path,
        precomputed_caption=precomputed_caption,
        precomputed_clip=precomputed_clip,
        precomputed_ris=precomputed_ris
    )
    
    print("\n--- FULL DESCRIPTION ---")
    print(result['full_description'])
    print("\n--- MOOD ---")
    print(result['mood'])
    print("\n--- RECOMMENDATIONS ---")
    print(result['recommendations'])

if __name__ == "__main__":
    test_description()

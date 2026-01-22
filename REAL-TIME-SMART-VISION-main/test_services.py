
from app.models.translation import translate_text
from app.models.speech import generate_speech
import os

def test():
    text = "Hello, this is a test of the translation and speech system."
    print(f"Original: {text}")
    
    # Test Translation
    try:
        translated = translate_text(text, target_lang='hi')
        print(f"Translated (Hindi): {translated}")
        if translated == text:
            print("WARNING: Translation returned original text. deep-translator might be failing.")
    except Exception as e:
        print(f"Translation Error: {e}")
        
    # Test Speech
    try:
        audio_file = generate_speech(text, language='en')
        print(f"Audio File: {audio_file}")
        if audio_file and os.path.exists(os.path.join('static', 'audio', audio_file)):
            print("✓ Speech generation successful")
        else:
            print("✗ Speech generation failed")
    except Exception as e:
        print(f"Speech Error: {e}")

if __name__ == "__main__":
    # Mock Config for test
    from config import Config
    test()

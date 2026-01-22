"""
Vision API Routes - Complete Version with Fixed Audio
"""
import time
from flask import Blueprint, request, jsonify, send_from_directory, send_file, make_response
from werkzeug.utils import secure_filename
import os
import uuid
import json
import numpy as np
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from app.models.object_detection import detect_objects
from app.models.face_recognition import recognize_faces
from app.models.faiss_face_recognition import (
    recognize_faces_faiss, 
    get_gallery as faiss_get_gallery, 
    build_faiss_index, 
    add_face_to_index,
    get_local_person_metadata
)
from app.models.landmark_recognition import recognize_place_faiss, build_places_faiss_index, recognize_landmark_by_caption, classify_image_clip, add_place_to_index, _get_clip_embedding
from app.models.translation import translate_text
from app.models.speech import generate_speech
from config import Config
from ai_init import MODELS
import requests
import base64
import cv2

bp = Blueprint('vision', __name__)

from app.models.verification_utils import verify_classification_clip, get_verification_candidates
import shutil
from PIL import Image

@bp.route('/add_to_db', methods=['POST'])
def add_to_db():
    """Add a detected object/face/place to the local database for 'training'."""
    try:
        data = request.get_json()
        image_path = data.get('image_path')
        label = data.get('label')
        detection_type = data.get('type')  # 'face' or 'place'
        bbox = data.get('bbox')  # Optional: [x1, y1, x2, y2]
        metadata = data.get('metadata')  # Optional dictionary of details
        
        if not image_path or not label or not detection_type:
            return jsonify({'error': 'Missing required fields'}), 400
            
        if not os.path.exists(image_path):
            # Try to resolve relative path
            image_path = os.path.join(Config.BASE_DIR, image_path)
            if not os.path.exists(image_path):
                return jsonify({'error': f'Image file not found: {image_path}'}), 404

        # Determine target directory
        if detection_type == 'face':
            target_dir = os.path.join(Config.BASE_DIR, "app", "models", "face_db", label.replace(' ', '_'))
        elif detection_type == 'place':
            target_dir = os.path.join(Config.BASE_DIR, "app", "models", "place_db", label.replace(' ', '_'))
        elif detection_type == 'entity':
            target_dir = os.path.join(Config.BASE_DIR, "app", "models", "entity_db", label.replace(' ', '_'))
        else:
            return jsonify({'error': 'Invalid detection type'}), 400

        os.makedirs(target_dir, exist_ok=True)
        
        # QUALITY CHECK: Before saving, check image quality (Resolution and Blur)
        try:
            # Load image to check quality
            temp_img = cv2.imread(image_path)
            if temp_img is None:
                # Fallback if cv2 fails (maybe path issue)
                with Image.open(image_path) as pil_img:
                    import numpy as np
                    temp_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

            if temp_img is not None:
                h, w = temp_img.shape[:2]
                
                # Check resolution of the crop area if bbox exists
                if bbox:
                    bx1, by1, bx2, by2 = bbox
                    bw = bx2 - bx1
                    bh = by2 - by1
                else:
                    bw, bh = w, h

                # 1. Resolution Check (too small = poor training data)
                min_dim = 40 if detection_type == 'face' else 100 # Lowered from 60/150
                if bw < min_dim or bh < min_dim:
                    return jsonify({
                        'success': False, 
                        'error': f'Image resolution too low ({bw}x{bh}). Minimum required: {min_dim}x{min_dim} for {detection_type} training.',
                        'quality_failed': True
                    }), 200

                # 2. Blur Detection (using Variance of Laplacian)
                gray = cv2.cvtColor(temp_img, cv2.COLOR_BGR2GRAY)
                if bbox:
                    # Only check blur in the bbox area
                    bx1, by1, bx2, by2 = map(int, [max(0, bx1), max(0, by1), min(w, bx2), min(h, by2)])
                    gray_crop = gray[by1:by2, bx1:bx2]
                    if gray_crop.size > 0:
                        blur_score = cv2.Laplacian(gray_crop, cv2.CV_64F).var()
                    else:
                        blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
                else:
                    blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
                
                # Threshold for blur (higher = sharper, 100 is usually a good baseline)
                if blur_score < 25: # Lowered from 40 for better flexibility
                    return jsonify({
                        'success': False, 
                        'error': f'Image is too blurry (quality score: {blur_score:.1f}). Please use a clearer image for training.',
                        'quality_failed': True
                    }), 200
                
                # 3. FACE SPECIFIC: Pose/Angle Check
                if detection_type == 'face':
                    try:
                        from deepface import DeepFace
                        # Check if face is front-facing (simple check: if DeepFace can find landmarks)
                        # UPGRADED: Use yolov8 for faster and more reliable check during DB addition
                        objs = DeepFace.analyze(temp_img, actions=['emotion'], enforce_detection=True, detector_backend='yolov8', silent=True)
                        if not objs:
                            return jsonify({
                                'success': False,
                                'error': 'Face detection failed for training. Ensure the face is clear and front-facing.',
                                'quality_failed': True
                            }), 200
                        print(f"Training Face Check: PASSED (Front-facing detected)")
                    except Exception as fe:
                        print(f"Face quality analysis warning: {fe}")

                print(f"Training Quality Check: PASSED (Size: {bw}x{bh}, Sharpness: {blur_score:.1f})")
        except Exception as qe:
            print(f"Quality check warning: {qe}")

        # Generate unique filename
        filename = f"{uuid.uuid4()}_{os.path.basename(image_path)}"
        target_path = os.path.join(target_dir, filename)

        if bbox:
            # Crop image if bbox provided
            try:
                with Image.open(image_path) as img:
                    # DeepFace/YOLO bboxes are often [x, y, w, h] or [x1, y1, x2, y2]
                    # Let's assume [x1, y1, x2, y2] for now as per common practice
                    left, top, right, bottom = bbox
                    # Ensure bbox is within image bounds
                    width, height = img.size
                    left = max(0, left)
                    top = max(0, top)
                    right = min(width, right)
                    bottom = min(height, bottom)
                    
                    if right > left and bottom > top:
                        cropped_img = img.crop((left, top, right, bottom))
                        cropped_img.save(target_path)
                    else:
                        shutil.copy(image_path, target_path)
            except Exception as e:
                print(f"Crop error: {e}, falling back to full image copy")
                shutil.copy(image_path, target_path)
        else:
            shutil.copy(image_path, target_path)

        # Automatic incremental indexing disabled as per user request.
        # try:
        #     if detection_type == 'face':
        #         add_face_to_index(label, target_path)
        #     elif detection_type == 'place' or detection_type == 'entity':
        #         add_place_to_index(label, target_path)
        # except Exception as re:
        #     print(f"Incremental indexing error: {re}")
        
        # SAVE METADATA: If metadata provided, save it to metadata.json in target_dir
        if metadata:
            metadata_path = os.path.join(target_dir, "metadata.json")
            existing_meta = {}
            if os.path.exists(metadata_path):
                try:
                    with open(metadata_path, 'r') as f:
                        existing_meta = json.load(f)
                except: pass
            
            # Merge metadata
            existing_meta.update(metadata)
            try:
                with open(metadata_path, 'w') as f:
                    json.dump(existing_meta, f, indent=4)
            except Exception as me:
                print(f"Metadata save error: {me}")
        
        return jsonify({
            'success': True, 
            'message': f'Added to {detection_type} database as "{label}"',
            'reindex_required': True
        }), 200

    except Exception as e:
        print(f"Add to DB error: {e}")
        return jsonify({'error': str(e)}), 500

@bp.route('/uploads/<filename>')
def serve_upload(filename):
    """Serve uploaded images."""
    return send_from_directory(os.path.join(Config.BASE_DIR, 'uploads'), filename)

@bp.route('/indexing_status', methods=['GET'])
def get_indexing_status():
    """Get the current status of face/place indexing with caching."""
    # Use a small cache for counts to avoid walking the disk every time
    cache_file = os.path.join(Config.BASE_DIR, "app", "models", "counts_cache.json")
    
    face_count = 0
    place_count = 0
    
    # Check if cache is valid (less than 1 minute old)
    use_cache = False
    if os.path.exists(cache_file):
        try:
            with open(cache_file, 'r') as f:
                cache_data = json.load(f)
                if time.time() - cache_data.get('timestamp', 0) < 60:
                    face_count = cache_data.get('face_count', 0)
                    place_count = cache_data.get('place_count', 0)
                    use_cache = True
        except:
            pass

    if not use_cache:
        # Get database counts
        face_db_path = os.path.join(Config.BASE_DIR, "app", "models", "face_db")
        place_db_path = os.path.join(Config.BASE_DIR, "app", "models", "place_db")
        entity_db_path = os.path.join(Config.BASE_DIR, "app", "models", "entity_db")
        
        if os.path.exists(face_db_path):
            for entry in os.scandir(face_db_path):
                if entry.is_dir():
                    face_count += len([f for f in os.listdir(entry.path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
                
        if os.path.exists(place_db_path):
            for entry in os.scandir(place_db_path):
                if entry.is_dir():
                    place_count += len([f for f in os.listdir(entry.path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])

        if os.path.exists(entity_db_path):
            for entry in os.scandir(entity_db_path):
                if entry.is_dir():
                    place_count += len([f for f in os.listdir(entry.path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
        
        # Save to cache
        try:
            with open(cache_file, 'w') as f:
                json.dump({'face_count': face_count, 'place_count': place_count, 'timestamp': time.time()}, f)
        except:
            pass

    status_data = {
        "faces": {"status": "ready", "progress": 100, "message": f"{face_count} images in face_db"},
        "places": {"status": "ready", "progress": 100, "message": f"{place_count} images in place_db"}
    }

    status_path = os.path.join(Config.BASE_DIR, "app", "models", "indexing_status.json")
    if os.path.exists(status_path):
        try:
            with open(status_path, 'r') as f:
                disk_status = json.load(f)
                status_data.update(disk_status)
        except:
            pass
            
    return jsonify(status_data)

@bp.route('/save_config', methods=['POST'])
def save_config():
    """Save configuration (like API keys) to .env file."""
    try:
        data = request.get_json()
        google_api_key = data.get('google_vision_api_key')
        
        if not google_api_key:
            return jsonify({'success': False, 'error': 'No API key provided'}), 400
            
        # Path to .env file
        env_path = os.path.join(Config.BASE_DIR, '.env')
        
        # Read existing .env or create new
        lines = []
        if os.path.exists(env_path):
            with open(env_path, 'r') as f:
                lines = f.readlines()
        
        # Update or add GOOGLE_VISION_API_KEY
        key_found = False
        new_lines = []
        for line in lines:
            if line.startswith('GOOGLE_VISION_API_KEY='):
                new_lines.append(f'GOOGLE_VISION_API_KEY={google_api_key}\n')
                key_found = True
            else:
                new_lines.append(line)
        
        if not key_found:
            new_lines.append(f'GOOGLE_VISION_API_KEY={google_api_key}\n')
            
        # Write back to .env
        with open(env_path, 'w') as f:
            f.writelines(new_lines)
            
        # Update environment variable in current process too
        os.environ['GOOGLE_VISION_API_KEY'] = google_api_key
        # Also update Config if it's imported
        Config.GOOGLE_VISION_API_KEY = google_api_key
        
        return jsonify({'success': True, 'message': 'API Key saved successfully. Please refresh or re-run analysis.'}), 200
        
    except Exception as e:
        print(f"Error saving config: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/db/list', methods=['GET'])
def list_db_entities():
    """List all entities currently in the local databases."""
    try:
        faces = []
        face_db_path = os.path.join(Config.BASE_DIR, "app", "models", "face_db")
        if os.path.exists(face_db_path):
            for entry in os.scandir(face_db_path):
                if entry.is_dir():
                    name = entry.name.replace('_', ' ').title()
                    count = len([f for f in os.listdir(entry.path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
                    faces.append({'name': name, 'count': count, 'type': 'face', 'id': entry.name})
        
        places = []
        place_db_path = os.path.join(Config.BASE_DIR, "app", "models", "place_db")
        if os.path.exists(place_db_path):
            for entry in os.scandir(place_db_path):
                if entry.is_dir():
                    name = entry.name.replace('_', ' ').title()
                    count = len([f for f in os.listdir(entry.path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
                    places.append({'name': name, 'count': count, 'type': 'place', 'id': entry.name})

        entities = []
        entity_db_path = os.path.join(Config.BASE_DIR, "app", "models", "entity_db")
        if os.path.exists(entity_db_path):
            for entry in os.scandir(entity_db_path):
                if entry.is_dir():
                    name = entry.name.replace('_', ' ').title()
                    count = len([f for f in os.listdir(entry.path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
                    entities.append({'name': name, 'count': count, 'type': 'entity', 'id': entry.name})

        return jsonify({
            'success': True,
            'faces': faces,
            'places': places,
            'entities': entities
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/db/delete', methods=['POST'])
def delete_db_entity():
    """Delete an entity from the local database."""
    try:
        data = request.get_json()
        entity_id = data.get('id')
        entity_type = data.get('type')
        
        if not entity_id or not entity_type:
            return jsonify({'success': False, 'error': 'Missing id or type'}), 400
            
        if entity_type == 'face':
            target_dir = os.path.join(Config.BASE_DIR, "app", "models", "face_db", entity_id)
        elif entity_type == 'place':
            target_dir = os.path.join(Config.BASE_DIR, "app", "models", "place_db", entity_id)
        elif entity_type == 'entity':
            target_dir = os.path.join(Config.BASE_DIR, "app", "models", "entity_db", entity_id)
        else:
            return jsonify({'success': False, 'error': 'Invalid type'}), 400
            
        if os.path.exists(target_dir):
            import shutil
            shutil.rmtree(target_dir)
            
            # Automatic background reindexing disabled as per user request.
            # User must manually trigger reindexing.
            # if entity_type == 'face':
            #    from app.models.faiss_face_recognition import build_faiss_index
            #    import threading
            #    threading.Thread(target=build_faiss_index, kwargs={'force_rebuild': True}).start()
            # else:
            #    from app.models.landmark_recognition import build_places_faiss_index
            #    import threading
            #    threading.Thread(target=build_places_faiss_index, kwargs={'force_rebuild': True}).start()
                
            return jsonify({'success': True, 'message': f'Deleted {entity_id} successfully'})
        else:
            return jsonify({'success': False, 'error': 'Entity not found'}), 404
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/upload', methods=['POST'])
def upload_image():
    '''Handle image upload'''
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file:
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4()}_{filename}"
            filepath = os.path.join('uploads', unique_filename)
            file.save(filepath)
            
            return jsonify({
                'success': True,
                'filename': unique_filename,
                'filepath': filepath
            }), 200
        
        return jsonify({'error': 'Invalid file type'}), 400
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/db_image/<type>/<path:filename>')
def serve_db_image(type, filename):
    """Serve images from the face or place database."""
    try:
        from config import Config
        if type == 'face':
            db_path = os.path.join(Config.BASE_DIR, "app", "models", "face_db")
        elif type == 'place':
            db_path = os.path.join(Config.BASE_DIR, "app", "models", "place_db")
        else:
            return jsonify({'error': 'Invalid database type'}), 400
        return send_from_directory(db_path, filename)
    except Exception as e:
        return jsonify({'error': str(e)}), 404

def get_web_identities(image_source):
    """
    Identify people and entities using Google Vision Web Detection.
    """
    try:
        from app.api.vision_routes import Config
        api_key = os.environ.get('GOOGLE_VISION_API_KEY') or Config.GOOGLE_VISION_API_KEY
        if not api_key or api_key == 'your_google_vision_api_key_here':
            return []

        # Prepare image payload
        if isinstance(image_source, str):
            with open(image_source, 'rb') as f:
                b = f.read()
        else:
            # image_source is a numpy array
            _, buffer = cv2.imencode('.jpg', image_source)
            b = buffer.tobytes()
        
        image_payload = { 'content': base64.b64encode(b).decode('utf-8') }

        req_body = {
            'requests': [
                {
                    'image': image_payload,
                    'features': [
                        { 'type': 'WEB_DETECTION', 'maxResults': 15 }
                    ]
                }
            ]
        }

        url = f'https://vision.googleapis.com/v1/images:annotate?key={api_key}'
        resp = requests.post(url, json=req_body, timeout=10)
        resp.raise_for_status()
        j = resp.json()
        
        resp0 = j.get('responses', [{}])[0]
        web = resp0.get('webDetection', {})
        web_entities = web.get('webEntities', [])
        
        identities = []
        for entity in web_entities:
            desc = entity.get('description', '')
            score = entity.get('score', 0)
            # Filter for potential person names (usually 2+ words, high score)
            if desc and len(desc.split()) >= 2 and score > 0.4:
                identities.append({
                    'name': desc,
                    'score': score
                })
        
        return identities
    except Exception as e:
        print(f"Web identity search error: {e}")
        return []

@bp.route('/analyze', methods=['POST'])
def analyze_image():
    '''Analyze uploaded image - IMPROVED ACCURACY VERSION with FAISS and timing'''
    import time
    try:
        data = request.get_json()
        filepath = data.get('filepath')
        faiss_reindex_flag = bool(data.get('faiss_reindex')) if data else False
        places_reindex_flag = bool(data.get('places_reindex')) if data else False
        
        # Handle reindex-only request
        if not filepath:
            import threading
            from app.models.faiss_face_recognition import build_faiss_index
            from app.models.landmark_recognition import build_places_faiss_index
            
            def run_reindex():
                if faiss_reindex_flag:
                    build_faiss_index(force_rebuild=True)
                if places_reindex_flag:
                    build_places_faiss_index(force_rebuild=True)
            
            threading.Thread(target=run_reindex).start()
            return jsonify({
                'success': True,
                'message': 'Reindexing started in background'
            }), 200

        if not os.path.exists(filepath):
            # Try to resolve relative path
            filepath = os.path.join(Config.BASE_DIR, filepath)
            if not os.path.exists(filepath):
                return jsonify({'error': 'Image file not found'}), 404
        
        print(f"Starting analysis for: {filepath}")
        
        # Optimization: Resize and Enhance image to speed up and improve analysis
        img_array = None
        try:
            img_array = cv2.imread(filepath)
            if img_array is not None:
                changed = False
                # 1. Resize if too large
                height, width = img_array.shape[:2]
                max_size = 1024
                if max(height, width) > max_size:
                    scale = max_size / max(height, width)
                    new_size = (int(width * scale), int(height * scale))
                    img_array = cv2.resize(img_array, new_size, interpolation=cv2.INTER_AREA)
                    print(f"Resized image from {width}x{height} to {new_size[0]}x{new_size[1]}")
                    changed = True
                
                # 2. Quality-based Enhancement
                gray = cv2.cvtColor(img_array, cv2.COLOR_BGR2GRAY)
                laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
                std_dev = np.std(gray)
                mean_brightness = np.mean(gray)
                
                # ENHANCEMENT 1: Denoising for grainy images (especially in low light)
                if laplacian_var > 500: # High variance often means noise in uniform areas
                    img_array = cv2.fastNlMeansDenoisingColored(img_array, None, 10, 10, 7, 21)
                    print(f"Applied denoising (Laplacian variance: {laplacian_var:.1f})")
                    changed = True

                # ENHANCEMENT 2: Gamma Correction for poor exposure
                if mean_brightness < 80 or mean_brightness > 180:
                    gamma = 1.5 if mean_brightness < 80 else 0.7
                    invGamma = 1.0 / gamma
                    table = np.array([((i / 255.0) ** invGamma) * 255 for i in np.arange(0, 256)]).astype("uint8")
                    img_array = cv2.LUT(img_array, table)
                    print(f"Applied gamma correction (Mean brightness: {mean_brightness:.1f}, Gamma: {gamma})")
                    changed = True

                # ENHANCEMENT 3: Contrast Enhancement (CLAHE) for low contrast images
                if std_dev < 40:
                    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8,8))
                    if len(img_array.shape) == 3:
                        lab = cv2.cvtColor(img_array, cv2.COLOR_BGR2LAB)
                        l, a, b = cv2.split(lab)
                        l2 = clahe.apply(l)
                        lab = cv2.merge((l2, a, b))
                        img_array = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
                    else:
                        img_array = clahe.apply(img_array)
                    print(f"Applied CLAHE contrast enhancement (Std Dev: {std_dev:.1f})")
                    changed = True

                # ENHANCEMENT 4: Intelligent sharpening
                if laplacian_var < 150:
                    sharpen_kernel = np.array([
                        [-0.1, -0.2, -0.1], 
                        [-0.2,  2.2, -0.2], 
                        [-0.1, -0.2, -0.1]
                    ])
                    img_array = cv2.filter2D(img_array, -1, sharpen_kernel)
                    print(f"Applied advanced sharpening (Laplacian variance: {laplacian_var:.1f})")
                    changed = True
                
                # Only save back to disk if we actually changed the image
                if changed:
                    cv2.imwrite(filepath, img_array)
                else:
                    print("Image quality and size are optimal, skipping enhancement save.")
        except Exception as e:
            print(f"Image enhancement warning: {e}")

        # If enhancement failed to load image, try loading it now
        if img_array is None:
            try:
                img_array = cv2.imread(filepath)
            except:
                pass

        try:
            print("Model status before analysis:")
            for key in ["faiss", "blip", "clip", "ris"]:
                info = MODELS.get(key, {})
                print(f"  {key.upper()}: ready={info.get('ready')} error={info.get('error')}")
        except Exception as e:
            print(f"Model status check failed: {e}")
        if faiss_reindex_flag:
            try:
                print("FAISS: UI requested reindex for faces; rebuilding face index now...")
                build_faiss_index(force_rebuild=True)
                print("FAISS: Face index rebuilt successfully.")
            except Exception as e:
                print(f"FAISS face reindex error: {e}")
                
        if places_reindex_flag:
            try:
                print("FAISS: UI requested reindex for places; rebuilding places index now...")
                build_places_faiss_index(force_rebuild=True)
                print("FAISS: Places index rebuilt successfully.")
            except Exception as e:
                print(f"FAISS places reindex error: {e}")
        analysis_start_time = time.time()
        timing_info = {}
        related_data = {} # Initialize to avoid NameError
        shopping_data = {} # Initialize to avoid NameError
        recognized_faces = [] # Initialize to avoid NameError
        recognized_place = None # Initialize to avoid NameError
        annotated_image_path = None # Initialize to avoid NameError
        detailed_description = {"full_description": "Analyzing scene...", "line_count": 0, "description_lines": []} # Initialize to avoid NameError
        
        # Parallelize all primary tasks
        print(f"Vision API: Starting parallel analysis tasks...")
        face_recognition_start = time.time()
        
        # Initialize task variables to None to avoid NameError
        detection_task = None
        face_task = None
        place_task = None
        owl_task = None
        # shopping_task = None - DISABLED
        annotation_task = None
        
        detected_objects = []
        
        # Decide whether to use filepath or img_array (prefer array for speed)
        analysis_input = img_array if img_array is not None else filepath

        # NEW: Early check for "Empty" or "Blank" images to save time
        if img_array is not None:
            # Check if image is mostly black or white (e.g. lens cap on or overexposed)
            std_dev = np.std(img_array)
            if std_dev < 10: # Very low contrast = likely blank
                print(f"Vision API: Image contrast too low ({std_dev:.1f}). Returning early.")
                return jsonify({
                    'objects': [],
                    'faces': [],
                    'person_detected': False,
                    'detailed_description': {
                        'full_description': "The image appears to be blank or too dark to analyze. Please ensure there is enough light and the camera lens is clear.",
                        'line_count': 1,
                        'description_lines': ["The image appears to be blank or too dark to analyze."]
                    },
                    'timing': {'total': (time.time() - analysis_start_time) * 1000},
                    'timestamp': datetime.now().isoformat()
                }), 200

        with ThreadPoolExecutor(max_workers=12) as executor:
            # Task 1: Object Detection (Standard YOLO) - Increased confidence to 0.45 to avoid false positives
            detection_task = executor.submit(detect_objects, analysis_input, confidence=0.45)
            
            # Task 2: Face Recognition - Increased threshold in faiss_face_recognition.py to 0.45
            face_task = executor.submit(recognize_faces_faiss, analysis_input)
            
            # Task 8: Web Identity Refinement (for identifying celebrities not in local DB)
            web_identity_task = executor.submit(get_web_identities, analysis_input)
            
            # Task 7: Scene Description Pre-computation (BLIP/CLIP/RIS)
            # Start these early as they are heavy
            from app.models.scene_description import generate_caption, _clip_scene_label, _ris_segments
            cap_task = executor.submit(generate_caption, analysis_input)
            clip_scene_task = executor.submit(_clip_scene_label, analysis_input)
            ris_task = executor.submit(_ris_segments, analysis_input)
            clip_emb_task = executor.submit(_get_clip_embedding, analysis_input)
            
            # Task 3: Place Recognition (Wrapper to use precomputed data)
            def place_rec_wrapper(img):
                try:
                    # Wait for precomputed data to be ready (with timeout)
                    emb = clip_emb_task.result(timeout=10)
                    clip_data = clip_scene_task.result(timeout=10)
                    return recognize_place_faiss(img, precomputed_embedding=emb, precomputed_clip=clip_data)
                except Exception as e:
                    print(f"Place recognition wrapper error: {e}")
                    return recognize_place_faiss(img)
            
            place_task = executor.submit(place_rec_wrapper, analysis_input)

            # Task 4: Open-World Detection (OWL-ViT)
            try:
                from app.models.open_world_detection import detect_any_objects
                owl_task = executor.submit(detect_any_objects, analysis_input)
            except ImportError:
                print("OWL-ViT module not found, skipping Task 4")
                owl_task = None
            
            detected_objects = []
            final_objects = []
            
            # Wait for Detection and Open-World first as others depend on it
            try:
                # We need detected_objects to start shopping and annotation tasks
                # Optimized: Increased timeout to ensure results on slower systems
                detected_objects = detection_task.result(timeout=20)
                if owl_task:
                    try:
                        # Optimized: Increased timeout for OWL-ViT as it's a heavy model
                        owl_objects = owl_task.result(timeout=15)
                        if owl_objects:
                            # HELPER: Calculate IOU to avoid redundant boxes
                            def calculate_iou(boxA, boxB):
                                xA = max(boxA[0], boxB[0])
                                yA = max(boxA[1], boxB[1])
                                xB = min(boxA[2], boxB[2])
                                yB = min(boxA[3], boxB[3])
                                interArea = max(0, xB - xA + 1) * max(0, yB - yA + 1)
                                boxAArea = (boxA[2] - boxA[0] + 1) * (boxA[3] - boxA[1] + 1)
                                boxBArea = (boxB[2] - boxB[0] + 1) * (boxB[3] - boxB[1] + 1)
                                return interArea / float(boxAArea + boxBArea - interArea)

                            new_objects = []
                            for owl_obj in owl_objects:
                                if owl_obj.get('confidence', 0) > 0.35:
                                    # Check if this overlaps with any YOLO detection
                                    is_duplicate = False
                                    for yolo_obj in detected_objects:
                                        if calculate_iou(owl_obj['bbox'], yolo_obj['bbox']) > 0.4:
                                            is_duplicate = True
                                            break
                                    if not is_duplicate:
                                        new_objects.append(owl_obj)
                            
                            detected_objects.extend(new_objects)
                            print(f"Added {len(new_objects)} unique open-world objects from OWL-ViT.")
                    except Exception as oe:
                        print(f"OWL-ViT detection failed/timeout: {oe}")
                
                # STRICT OBJECT PROCESSING RULES:
                # 1. Ignore low-confidence detections below 50%
                # 2. Deduplicate: One unique entry per class, but track COUNT
                # 3. Sport-specific naming (baseball bat -> cricket bat if context is cricket)
                
                raw_objects = [obj for obj in detected_objects if obj.get('confidence', 0) >= 0.50]
                unique_objects = {}
                object_counts = {}
                
                # Check for cricket context (if we see "cricket" in labels or place)
                is_cricket_context = False
                if any(obj.get('class', '').lower() in ['cricket', 'wicket'] for obj in raw_objects):
                    is_cricket_context = True

                for obj in raw_objects:
                    obj_class = obj.get('class', '').lower()
                    
                    # Rule 3: Sport-specific naming
                    if is_cricket_context and obj_class == 'baseball bat':
                        obj_class = 'cricket bat'
                        obj['class'] = 'cricket bat'
                    
                    # Track count for rule 3 of Task
                    object_counts[obj_class] = object_counts.get(obj_class, 0) + 1
                    
                    # Rule 1 & 2: Deduplicate and merge (keep highest confidence)
                    if obj_class not in unique_objects or obj.get('confidence', 0) > unique_objects[obj_class].get('confidence', 0):
                        unique_objects[obj_class] = obj
                
                # Convert back to list, remove 'person', and add COUNT
                final_objects = []
                for cls, obj in unique_objects.items():
                    if cls != 'person':
                        obj['count'] = object_counts[cls]
                        final_objects.append(obj)
                
                # Get unique descriptions for these objects
                if final_objects:
                    from app.models.openai_utils import generate_unique_object_descriptions
                    descriptions = generate_unique_object_descriptions(final_objects)
                    for obj in final_objects:
                        obj['description'] = descriptions.get(obj['class'], f"A {obj['class']} identified in the image.")
                
                # Filter persons separately for the face task
                detected_objects = [obj for obj in raw_objects if obj.get('class', '').lower() == 'person']
                
                timing_info['object_detection'] = (time.time() - analysis_start_time) * 1000
                print(f"Total detected persons: {len(detected_objects)}. Unique objects: {len(final_objects)}")
            except Exception as e:
                print(f"Primary object detection wait error: {e}")

            # Start dependent tasks if we have some objects (even if incomplete)
            # OR if detection failed quickly.
            # Task 5: Shopping Links - DISABLED for Person/Place only mode
            shopping_task = None

            # Multi-Model Refinement
            try:
                if detected_objects:
                    # 1. CLIP Verification (Parallelized)
                    classes_to_verify = [
                        "person", "tie", "cup", "car", "bird", "laptop", "potted plant", "cell phone", "earring",
                        "bottle", "backpack", "umbrella", "handbag", "suitcase", "frisbee",
                        "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove",
                        "skateboard", "surfboard", "tennis racket", "wine glass", "fork", "knife",
                        "spoon", "bowl", "banana", "apple", "sandwich", "orange", "broccoli",
                        "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
                        "bed", "dining table", "toilet", "tv", "mouse", "remote", "keyboard",
                        "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock",
                        "vase", "scissors", "teddy bear", "hair drier", "toothbrush", "train", "bus", "truck"
                    ]
                    # Optimization: Only verify top 5 low-confidence objects to save time
                    objs_to_verify_indices = sorted(
                        [i for i, obj in enumerate(detected_objects) if obj.get('class') in classes_to_verify and obj.get('confidence', 0) < 0.7],
                        key=lambda i: detected_objects[i].get('confidence', 0),
                        reverse=True
                    )[:5]
                    
                # 2. Trained Entity Refinement (Parallelized) - DISABLED for Person/Place only mode
                
                # 3. OCR ENHANCEMENT (Parallelized) - DISABLED for Person/Place only mode
            except Exception as e:
                print(f"Refinement error: {e}")

            # Task 6: Annotation (NOW AFTER FACES ARE READY)
            try:
                # Collect results from face/place tasks first
                try:
                    recognized_faces = face_task.result(timeout=25) if face_task else []
                except Exception as e:
                    print(f"Face recognition timeout/error: {e}")
                    recognized_faces = []
                
                # Skip biography generation as per strict local rules
                pass
                
                try:
                    recognized_place = place_task.result(timeout=20) if place_task else None
                except Exception as e:
                    print(f"Place recognition timeout/error: {e}")
                    recognized_place = None
                    
                shopping_data = {}

                # MERGE: Update detected_objects with recognized face names for better labels
                if recognized_faces and detected_objects:
                    for face in recognized_faces:
                        if face.get('celebrity_name') and face.get('bbox'):
                            f_bbox = face['bbox']
                            for obj in detected_objects:
                                if obj['class'].lower() == 'person':
                                    # Fix: Set category type for person
                                    obj['type'] = 'Person'
                                    
                                    o_bbox = obj['bbox']
                                    f_center = ((f_bbox[0]+f_bbox[2])/2, (f_bbox[1]+f_bbox[3])/2)
                                    if (o_bbox[0] <= f_center[0] <= o_bbox[2] and 
                                        o_bbox[1] <= f_center[1] <= o_bbox[3]):
                                        # Use local display_name if available
                                        if face.get('local_metadata') and face['local_metadata'].get('display_name'):
                                            obj['display_name'] = face['local_metadata']['display_name']
                                        else:
                                            obj['display_name'] = face['celebrity_name']
                                        break
                
                # Ensure all other persons have 'Person' type even if not recognized
                for obj in detected_objects:
                    if obj['class'].lower() == 'person':
                        obj['type'] = 'Person'
                    elif obj['class'].lower() in ['apple', 'banana', 'orange', 'broccoli', 'carrot', 'strawberry', 'grape', 'mango', 'pineapple']:
                        obj['type'] = 'Fruit'
                    elif obj['class'].lower() in ['car', 'bus', 'truck', 'motorcycle', 'bicycle', 'airplane', 'train', 'boat']:
                        obj['type'] = 'Vehicle'
                    elif obj['class'].lower() in ['dog', 'cat', 'bird', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe']:
                        obj['type'] = 'Animal'
                    elif not obj.get('type'):
                        obj['type'] = 'Object'

                from app.models.image_annotator import draw_bounding_boxes
                annotated_image_path = draw_bounding_boxes(analysis_input, detected_objects)
            except Exception as e:
                print(f"Annotation error: {e}")
                annotated_image_path = None

            # Only consider a person detected if confidence is above 0.35 to avoid hallucinations
            person_detected = any(obj.get('class', '').lower() == 'person' and obj.get('confidence', 0) > 0.35 for obj in detected_objects)
            
            known_faces_data = []
            try:
                gallery = faiss_get_gallery()
                known_celebrities = list(set([item['name'] for item in gallery]))
                known_faces_data = {
                    'total_images': len(gallery),
                    'celebrities': known_celebrities,
                    'count': len(known_celebrities)
                }
            except Exception as e:
                print(f"Error loading known faces: {e}")

            # FALLBACK: If YOLO detected a person but DeepFace didn't find any faces,
            # OR if DeepFace found faces but none matched our database,
            # use OpenAI Vision API if available for identification.
            
            # Check for faces that were found but didn't match
            has_unknown_matches = any(not f.get('is_celebrity', False) for f in recognized_faces)
            
            # --- TASK: COMPREHENSIVE FACE DESCRIPTION GENERATION ---
            print("Vision: Generating descriptions for all detected faces...")
            
            # 1. Retrieve web identities for potential candidates
            web_identities = []
            try:
                if web_identity_task:
                    web_identities = web_identity_task.result(timeout=10)
                    print(f"Vision: Found {len(web_identities)} potential web identities.")
            except Exception as e:
                print(f"Web identity retrieval error: {e}")

            from app.models.openai_utils import generate_face_description
            
            used_web_names = set()
            for face in recognized_faces:
                is_local = face.get('is_celebrity', False)
                
                # Recognition Status
                face['recognition_status'] = "Recognized" if is_local else "Not Found in Database"
                
                # Prepare info for AI generation
                face_info = {
                    'is_celebrity': is_local,
                    'celebrity_name': face.get('celebrity_name'),
                    'emotion': face.get('emotion'),
                    'age': face.get('age'),
                    'gender': face.get('gender'),
                    'clothing': face.get('clothing')
                }
                
                # If not local, try to find a web identity
                if not is_local:
                    for web_id in web_identities:
                        name = web_id.get('name')
                        if name and name not in used_web_names:
                            face_info['web_identity'] = name
                            used_web_names.add(name)
                            # Update face result for UI
                            face['celebrity_name'] = name
                            break
                
                # Generate description
                desc = generate_face_description(face_info)
                
                if desc:
                    face['brief_description'] = desc
                    if not is_local:
                        face['disclaimer'] = "This description is generated using AI and public information and may not be verified."
                    
                    # Update summary for backward compatibility/audio
                    face['summary'] = desc
                
                # NEW: Add detailed local metadata for "Recognized" persons to display full biographies
                if is_local and face.get('celebrity_name'):
                    local_meta = get_local_person_metadata(face['celebrity_name'])
                    if local_meta:
                        face['local_metadata'] = local_meta
                        # Combine biography/summary fields if they exist for the frontend's fullBiography variable
                        detailed_bio = local_meta.get('biography') or local_meta.get('summary')
                        if detailed_bio:
                            face['detailed_biography'] = detailed_bio
                        
                        # Add Wikipedia URL if available
                        if local_meta.get('wikipedia_url'):
                            face['wiki_url'] = local_meta.get('wikipedia_url')
            # --- END COMPREHENSIVE FACE DESCRIPTION ---

            # Sum up timings from individual face results
            total_scan_time = sum([f.get('database_scan_time', 0) for f in recognized_faces])
            total_recognition_time = sum([f.get('recognition_time', 0) for f in recognized_faces])
            timing_info['face_recognition'] = (time.time() - face_recognition_start) * 1000
            timing_info['database_scan'] = total_scan_time
            timing_info['face_analysis'] = total_recognition_time
            
            # Shopping timing
            shopping_start = time.time() # Initialize shopping_start
            
            if recognized_faces:
                print(f"Face recognition: {len(recognized_faces)} faces found in {timing_info['face_recognition']:.1f}ms")
                
            # Places Recognition (Additional Global Logic)
            place_recognition_start = time.time()
            
            # Optimized: Retrieve pre-computed scene results early to use in landmark recognition
            blip_caption, clip_scene, ris_labels, clip_embedding = None, None, None, None
            
            try:
                if cap_task:
                    try: blip_caption = cap_task.result(timeout=10)
                    except Exception as e: print(f"BLIP caption retrieval failed: {e}")
                    
                if clip_scene_task:
                    try: clip_scene = clip_scene_task.result(timeout=5)
                    except Exception as e: print(f"CLIP scene retrieval failed: {e}")
                    
                if ris_task:
                    try: ris_labels = ris_task.result(timeout=10)
                    except Exception as e: print(f"RIS labels retrieval failed: {e}")
                    
                if clip_emb_task:
                    try: clip_embedding = clip_emb_task.result(timeout=5)
                    except Exception as e: print(f"CLIP embedding retrieval failed: {e}")
            except Exception as e:
                print(f"Pre-computed scene data retrieval warning: {e}")

            from ai_init import MODELS
            clip_ready = MODELS.get("clip", {}).get("ready", False)
            print(f"Places Analysis: CLIP model ready: {clip_ready}")
            
            related_data = None
            try:
                # 2. If no local match, try global landmark recognition (Wikipedia/Captioning)
                if not recognized_place:
                    print("Places Analysis: No local match. Attempting global landmark recognition...")
                    from app.models.landmark_recognition import recognize_landmark_by_caption
                    global_landmark = recognize_landmark_by_caption(
                        analysis_input, 
                        precomputed_caption=blip_caption,
                        precomputed_clip=clip_scene,
                        precomputed_ris=ris_labels,
                        precomputed_embedding=clip_embedding
                    )
                    if global_landmark:
                        # NO SUPPRESSION: Show landmark even if person is detected
                        landmark_score = global_landmark.get("score", 0)
                        recognized_place = {
                            "name": global_landmark.get("title"),
                            "score": landmark_score,
                            "wiki_url": global_landmark.get("url"),
                            "summary": global_landmark.get("summary", ""),
                            "blip_caption": global_landmark.get("blip_caption"),
                            "clip_scene": global_landmark.get("clip_scene"),
                            "ris_labels": global_landmark.get("ris_labels"),
                            "is_global": True
                        }
                        print(f"Places Analysis: Found global landmark '{recognized_place.get('name')}'")
                else:
                    # NO SUPPRESSION: Show local place even if person is detected
                    local_score = recognized_place.get("score", 0)
                    print(f"Places Analysis: Found local place '{recognized_place.get('name')}'")
                
                if not recognized_place:
                    # REMOVED: ChatGPT-style fallback for places to avoid hallucinations as per user request
                    print("Places Analysis: No local or global match found.")
                else:
                    # If we have a recognized place, ensure we have its scene info
                    if not related_data and (blip_caption or clip_scene or ris_labels):
                        related_data = {
                            "caption": blip_caption,
                            "scene_type": clip_scene,
                            "labels": ris_labels
                        }
            except Exception as e:
                print(f"Place recognition warning: {e}")
            timing_info['place_recognition'] = (time.time() - place_recognition_start) * 1000
            
            # --- GOOGLE INFO ENHANCEMENT ---
            # Identify and fetch info for objects, places, things, fruits, etc.
            try:
                print("Google Info: Fetching descriptive information for detected entities...")
                from app.models.search_utils import fetch_info_parallel
                
                entities_to_search = []
                
                # 1. Add Place
                if recognized_place and recognized_place.get('name'):
                    entities_to_search.append({'name': recognized_place['name'], 'category': 'place'})
                
                # 2. Add unique objects (Fruits, Things, etc.)
                fruits = ['apple', 'banana', 'orange', 'broccoli', 'carrot', 'strawberry', 'grape', 'mango', 'pineapple']
                unique_objects = list(set([obj['class'] for obj in detected_objects if obj.get('confidence', 0) > 0.3]))
                for obj_name in unique_objects[:5]: # Limit to top 5 unique objects to avoid long delays
                    category = 'fruit' if obj_name.lower() in fruits else 'object'
                    entities_to_search.append({'name': obj_name, 'category': category})
                
                if entities_to_search:
                    google_results = fetch_info_parallel(entities_to_search)
                    
                    if google_results:
                        # Map info back to objects
                        for i, obj in enumerate(detected_objects):
                            if obj['class'] in google_results:
                                info = google_results[obj['class']]
                                if info:
                                    detected_objects[i]['google_info'] = info
                        
                        # Map info back to place
                        if recognized_place and recognized_place.get('name') in google_results:
                            info = google_results[recognized_place['name']]
                            if info:
                                recognized_place['summary'] = info['summary']
                                recognized_place['google_url'] = info['url']
                                recognized_place['source'] = info['source']
                            
                    print(f"Google Info: Successfully enriched {len(entities_to_search)} entities.")
            except Exception as ge:
                print(f"Google Info Enhancement error: {ge}")
            # --- END GOOGLE INFO ENHANCEMENT ---

            # --- PLACE INSIGHTS ENHANCEMENT ---
            if recognized_place and recognized_place.get('name') and not recognized_place.get('structured_insights'):
                from app.models.openai_utils import generate_place_insights
                try:
                    print(f"FAISS: Generating structured insights for place {recognized_place['name']}...")
                    place_type = recognized_place.get('type') or ('Global Landmark' if recognized_place.get('is_global') else 'Local Landmark')
                    place_insights = generate_place_insights(recognized_place['name'], place_type)
                    if place_insights:
                        recognized_place['structured_insights'] = place_insights
                except Exception as pe:
                    print(f"Error generating place insights: {pe}")
            # --- END PLACE INSIGHTS ENHANCEMENT ---

            print(f"Scene Description: Starting analysis for {filepath}...")
            # Skip biography enhancement as per strict local rules
            pass

            description_start = time.time()
            timing_info['scene_description'] = (time.time() - description_start) * 1000  # ms
            timing_info['shopping_links'] = (time.time() - shopping_start) * 1000  # ms

        total_time = time.time() - analysis_start_time
        timing_info['total'] = total_time * 1000  # ms
        
        # --- FINAL RESULTS CONSTRUCTION (Strict Classification Rules) ---
        # --- UNIQUE OBJECTS ENHANCEMENT ---
        if final_objects:
            from app.models.entity_utils import get_local_entity_metadata
            from app.models.openai_utils import generate_unique_object_descriptions
            
            # First, check local DB for metadata
            objects_to_describe_ai = []
            for obj in final_objects:
                obj_name = obj.get('class')
                local_meta = get_local_entity_metadata(obj_name)
                if local_meta:
                    print(f"Vision: Found local metadata for {obj_name}")
                    obj['local_metadata'] = local_meta
                    obj['description'] = local_meta.get('description', '')
                else:
                    objects_to_describe_ai.append(obj)
            
            # Then, use AI for remaining objects
            if objects_to_describe_ai:
                try:
                    print(f"Vision: Generating unique descriptions for {len(objects_to_describe_ai)} objects...")
                    descriptions = generate_unique_object_descriptions(objects_to_describe_ai)
                    for obj in objects_to_describe_ai:
                        obj_name = obj.get('class')
                        if obj_name in descriptions:
                            obj['description'] = descriptions[obj_name]
                except Exception as oe:
                    print(f"Error generating unique object descriptions: {oe}")
        # --- END UNIQUE OBJECTS ENHANCEMENT ---

        # Determine classification: Person, Place, or Both
        has_person = len(recognized_faces) > 0 or person_detected
        has_place = recognized_place is not None and bool(recognized_place.get('name'))
        
        classification = "Both" if (has_person and has_place) else ("Person" if has_person else ("Place" if has_place else "Other"))
        
        # Task 5: Shopping Links
        shopping_data = {}
        try:
            from app.models.shopping import get_shopping_links_with_description
            shopping_data = get_shopping_links_with_description(final_objects)
            print(f"Shopping: Generated links for {len(shopping_data)} object types.")
        except Exception as e:
            print(f"Shopping links error: {e}")

        # Combine results following strict output rules
        results = {
            'classification': classification,
            'faces': recognized_faces if has_person else [],
            'place': recognized_place if has_place else None,
            'objects': final_objects,
            'shopping': shopping_data,
            'original_image': filepath,
            'annotated_image': annotated_image_path,
            'timestamp': datetime.now().isoformat(),
            'timing': timing_info,
            'person_detected': person_detected
        }
        
        # Minimal metadata - no extra object/scene analysis as per strict rules
        if classification == "Other":
            # Very basic fallback for when no person or place is found
            results['message'] = "No specific person or place recognized in this image."
        
        print(f"✓ Analysis completed. Classification: {classification}")
        
        return jsonify(results), 200

    except Exception as e:
        print(f"Analysis error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@bp.route('/translate', methods=['POST'])
def translate():
    '''Translate text to multiple languages'''
    try:
        data = request.get_json()
        if not data:
            print("Translation: No JSON data provided")
            return jsonify({'error': 'No JSON data provided'}), 400
            
        text = data.get('text')
        target_languages = data.get('languages', ['te', 'hi', 'es'])
        
        if not text:
            print("Translation: No text provided")
            return jsonify({'error': 'No text provided'}), 400
        
        print(f"Translation: Received text ({len(text)} chars). Target languages: {target_languages}")
        
        from app.models.translation import translate_text
        translations = {}
        for lang in target_languages:
            try:
                translated = translate_text(text, target_lang=lang)
                translations[lang] = translated
                print(f"✓ {lang}: {translated[:50]}...")
            except Exception as e:
                print(f"Translation error for {lang}: {e}")
                translations[lang] = text
        
        return jsonify({
            'original': text,
            'translations': translations
        }), 200
    
    except Exception as e:
        print(f"Translation error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@bp.route('/speak', methods=['POST'])
def speak():
    '''Generate speech from text'''
    try:
        data = request.get_json()
        if not data:
            print("Speech: No JSON data provided")
            return jsonify({'success': False, 'error': 'No JSON data provided'}), 400
            
        text = data.get('text')
        language = data.get('language', 'en')
        
        if not text:
            print(f"Speech: No text provided for language {language}")
            return jsonify({'success': False, 'error': 'No text provided'}), 400
        
        print(f"Speech: Generating audio for {language} ({len(text)} chars)...")
        
        audio_file = generate_speech(text, language)
        
        if audio_file:
            print(f"Speech: ✓ Audio generated: {audio_file}")
            return jsonify({
                'success': True,
                'audio_file': audio_file
            }), 200
        else:
            print(f"Speech: ✗ Audio generation failed for {language}")
            return jsonify({
                'success': False,
                'error': 'Failed to generate audio'
            }), 500
    
    except Exception as e:
        print(f"Speech error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

@bp.route('/audio/<filename>')
def serve_audio(filename):
    '''Serve audio file with proper headers - FIXED VERSION'''
    try:
        # Construct full path
        audio_path = os.path.join('static', 'audio', filename)
        
        print(f"Audio request: {filename}")
        print(f"Absolute path: {os.path.abspath(audio_path)}")
        print(f"File exists: {os.path.exists(audio_path)}")
        
        # Check if file exists
        if not os.path.exists(audio_path):
            print(f"✗ File not found: {audio_path}")
            # List available files for debugging
            audio_dir = os.path.join('static', 'audio')
            if os.path.exists(audio_dir):
                available = os.listdir(audio_dir)
                print(f"Available files: {available[:5]}")
            return jsonify({'error': 'Audio file not found'}), 404
        
        # Get file size
        file_size = os.path.getsize(audio_path)
        print(f"✓ Serving: {audio_path} ({file_size} bytes)")
        
        # Send file directly with proper headers
        return send_file(
            audio_path,
            mimetype='audio/mpeg',
            as_attachment=False,
            download_name=filename
        )
        
    except Exception as e:
        print(f"✗ Audio serve error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@bp.route('/shopping', methods=['POST'])
def get_shopping():
    '''Get shopping links for objects'''
    try:
        from app.models.shopping import get_shopping_links
        
        data = request.get_json()
        objects = data.get('objects', [])
        
        links = get_shopping_links(objects)
        
        return jsonify(links), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@bp.route('/save', methods=['POST'])
def save_analysis():
    '''Save analysis result to Firebase'''
    try:
        from firebase.firestore_service import save_result
        
        data = request.get_json()
        result_id = save_result(data)
        
        return jsonify({'success': True, 'id': result_id}), 200
    except Exception as e:
        print(f"Save error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp.route('/lens_search', methods=['POST'])
def lens_search():
    """Call Google Vision Web Detection (webDetection) to approximate a Lens result.

    Expects JSON: { image_url: <public-url-or-uploads-path>, api_key: <optional> }
    If `api_key` is not provided it will use env var `GOOGLE_VISION_API_KEY`.
    """
    try:
        data = request.get_json() or {}
        image_url = data.get('image_url')
        api_key = data.get('api_key') or os.environ.get('GOOGLE_VISION_API_KEY') or Config.GOOGLE_VISION_API_KEY
        
        # Check if key is actually set and not the placeholder
        is_key_configured = api_key and api_key != 'your_google_vision_api_key_here'

        if not image_url:
            return jsonify({'success': False, 'error': 'No image_url provided'}), 200

        # We always want to provide an external link as a fallback
        # Google Lens upload URL format (only works if image is public, but still a good fallback)
        lens_external_url = f"https://lens.google.com/uploadbyurl?url={image_url}" if str(image_url).startswith('http') else None

        if not is_key_configured:
            return jsonify({
                'success': False, 
                'error': 'Google Vision API Key is not configured. Please set a valid key in your .env file.',
                'fallback_url': lens_external_url
            }), 200

        # Prepare image content: if image_url looks like a web URL, use imageUri, otherwise load and base64-encode local file
        image_payload = {}
        if str(image_url).lower().startswith('http'):
            image_payload = { 'source': { 'imageUri': image_url } }
        else:
            # treat as local path (uploads/...) - read and base64 encode
            if not os.path.exists(image_url):
                # try relative uploads path
                alt = os.path.join(os.getcwd(), image_url)
                if os.path.exists(alt):
                    image_path = alt
                else:
                    return jsonify({'success': False, 'error': f'Local image not found: {image_url}'}), 200
            else:
                image_path = image_url

            with open(image_path, 'rb') as f:
                b = f.read()
            image_payload = { 'content': base64.b64encode(b).decode('utf-8') }

        req_body = {
            'requests': [
                {
                    'image': image_payload,
                    'features': [
                        { 'type': 'WEB_DETECTION', 'maxResults': 15 },
                        { 'type': 'LABEL_DETECTION', 'maxResults': 10 },
                        { 'type': 'LANDMARK_DETECTION', 'maxResults': 5 },
                        { 'type': 'LOGO_DETECTION', 'maxResults': 5 }
                    ]
                }
            ]
        }

        url = f'https://vision.googleapis.com/v1/images:annotate?key={api_key}'
        resp = requests.post(url, json=req_body, timeout=15)
        resp.raise_for_status()
        j = resp.json()

        # Extract all relevant Vision API results
        resp0 = j.get('responses', [{}])[0]
        web = resp0.get('webDetection', {})
        labels = resp0.get('labelAnnotations', [])
        landmarks = resp0.get('landmarkAnnotations', [])
        logos = resp0.get('logoAnnotations', [])

        result = {
            'best_guess_labels': web.get('bestGuessLabels', []),
            'web_entities': web.get('webEntities', []),
            'pages_with_matching_images': web.get('pagesWithMatchingImages', []),
            'visually_similar_images': web.get('visuallySimilarImages', []),
            'labels': [l.get('description') for l in labels],
            'landmarks': [lm.get('description') for lm in landmarks],
            'logos': [lg.get('description') for lg in logos]
        }

        # ENHANCED LENS: Identify potential person or object in web entities and fetch Wikipedia info
        entity_info = None
        web_entities = result.get('web_entities', [])
        best_guesses = result.get('best_guess_labels', [])
        
        # 0. Check for LANDMARKS or LOGOS first as they are highly specific
        if landmarks:
            target = landmarks[0].get('description')
            try:
                from app.models.faiss_face_recognition import get_wiki_info
                wiki = get_wiki_info(target)
                if wiki and wiki.get('url'):
                    entity_info = {
                        'name': target,
                        'summary': wiki.get('summary'),
                        'usage': wiki.get('usage', ''),
                        'location': wiki.get('location', ''),
                        'url': wiki.get('url'),
                        'is_search': False,
                        'type': 'landmark',
                        'score': 1.0
                    }
                    print(f"Lens: Identified landmark '{target}' with Wiki info.")
            except Exception: pass
            
        if not entity_info and logos:
            target = logos[0].get('description')
            try:
                from app.models.faiss_face_recognition import get_wiki_info
                wiki = get_wiki_info(target)
                if wiki and wiki.get('url'):
                    entity_info = {
                        'name': target,
                        'summary': wiki.get('summary'),
                        'usage': wiki.get('usage', ''),
                        'location': wiki.get('location', ''),
                        'url': wiki.get('url'),
                        'is_search': False,
                        'type': 'logo',
                        'score': 1.0
                    }
                    print(f"Lens: Identified logo/brand '{target}' with Wiki info.")
            except Exception: pass

        # 1. Try to find a PERSON next (heuristic: 2+ words, high score)
        if not entity_info:
            for entity in web_entities[:5]:
                desc = entity.get('description', '')
                score = entity.get('score', 0)
                
                if desc and len(desc.split()) >= 2 and score > 0.5:
                    try:
                        from app.models.faiss_face_recognition import get_wiki_info
                        wiki = get_wiki_info(desc)
                        if wiki and wiki.get('url'):
                            entity_info = {
                                'name': desc,
                                'summary': wiki.get('summary'),
                                'url': wiki.get('url'),
                                'is_search': 'Special:Search' in wiki.get('url'),
                                'type': 'person',
                                'score': score
                            }
                            print(f"Lens: Identified person '{desc}' with Wiki info.")
                            break
                    except Exception: pass

        # 2. If no person/landmark/logo, try to get info for the BEST GUESS or TOP ENTITY (Object/Place)
        if not entity_info:
            target_label = None
            if best_guesses:
                target_label = best_guesses[0].get('label') if isinstance(best_guesses[0], dict) else best_guesses[0]
            elif web_entities:
                target_label = web_entities[0].get('description')
            elif labels:
                target_label = labels[0].get('description')
            
            if target_label:
                try:
                    from app.models.faiss_face_recognition import get_wiki_info
                    wiki = get_wiki_info(target_label)
                    if wiki and wiki.get('url') and 'Special:Search' not in wiki.get('url'):
                        entity_info = {
                            'name': target_label,
                            'summary': wiki.get('summary'),
                            'usage': wiki.get('usage', ''),
                            'location': wiki.get('location', ''),
                            'url': wiki.get('url'),
                            'is_search': False,
                            'type': 'object',
                            'score': 1.0
                        }
                        print(f"Lens: Identified object '{target_label}' with Wiki info.")
                except Exception: pass

        result['entity_info'] = entity_info
        # For backward compatibility with results.js if needed (though we'll update it)
        result['person_info'] = entity_info if entity_info and entity_info['type'] == 'person' else None

        return jsonify({'success': True, 'lens': result}), 200

    except requests.HTTPError as he:
        print(f"Lens HTTP error: {he}")
        return jsonify({'success': False, 'error': str(he)}), 200
    except Exception as e:
        print(f"Lens error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 200

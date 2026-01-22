"""
Flask integration snippet for using FaissFaceSearcher in a route.

Drop this pattern into your Flask app (e.g. in `app/api/vision_routes.py`
or an app factory). It shows startup loading and an upload POST handler.
"""

from flask import Blueprint, request, jsonify, render_template, url_for, current_app
from PIL import Image
from io import BytesIO
import logging
import os
import uuid
from werkzeug.utils import secure_filename

from faiss_search import FaissFaceSearcher

bp = Blueprint('vision_faiss', __name__)

# Initialize once at server startup
# Adjust data_dir and model to match your environment and precomputed files
searcher = FaissFaceSearcher(data_dir='app/models', model='deepface')


@bp.route('/recognize/upload', methods=['POST'])
def recognize_upload():
    """Handle upload: perform FACE DETECTION only and render the results page.

    Heavy FAISS search is only executed when the user clicks the "Check Celebrity Database" button,
    which calls the `/recognize/check` AJAX endpoint with the temporary image id.
    """
    if 'file' not in request.files:
        return jsonify({'error': 'file missing'}), 400

    f = request.files['file']
    try:
        img = Image.open(BytesIO(f.read())).convert('RGB')
    except Exception:
        return jsonify({'error': 'invalid image'}), 400

    # Save temporary image under static/uploads so templates can access it
    uploads_dir = os.path.join(current_app.static_folder, 'uploads')
    os.makedirs(uploads_dir, exist_ok=True)
    filename = secure_filename(f"{uuid.uuid4().hex}.jpg")
    saved_path = os.path.join(uploads_dir, filename)
    img.save(saved_path)

    # Quick face detection: try face_recognition first, fallback to DeepFace if unavailable
    face_detected = False
    try:
        import numpy as _np
        import face_recognition
        np_img = _np.array(img)
        locations = face_recognition.face_locations(np_img)
        face_detected = bool(locations)
    except Exception:
        try:
            from deepface import DeepFace
            reps = DeepFace.detectFace(saved_path, detector_backend='opencv')
            # DeepFace.detectFace may return an array even if face found; treat exceptions as no-face
            face_detected = True if reps is not None else False
        except Exception:
            # If detection libraries aren't available, assume face detected to allow manual check
            face_detected = True

    image_url = url_for('static', filename=f'uploads/{filename}')
    return render_template('results.html', image_url=image_url, face_detected=face_detected, temp_id=filename)


@bp.route('/recognize/check', methods=['POST'])
def recognize_check():
    """AJAX endpoint: run FAISS search on the previously uploaded image (identified by `temp_id`).

    Expects JSON: {"temp_id": "<filename>"}
    Returns JSON: {name, distance, timings}
    """
    data = request.get_json() or request.form
    temp_id = data.get('temp_id')
    if not temp_id:
        return jsonify({'error': 'temp_id required'}), 400

    img_path = os.path.join(current_app.static_folder, 'uploads', secure_filename(temp_id))
    if not os.path.exists(img_path):
        return jsonify({'error': 'image not found'}), 404

    try:
        img = Image.open(img_path).convert('RGB')
    except Exception:
        return jsonify({'error': 'failed to open image'}), 500

    # Build FAISS index on-demand if not yet built. This avoids building the index for every upload.
    build_time = 0.0
    try:
        # If embeddings not loaded or index not built, this will prepare/load them and build index.
        if not getattr(searcher, 'index_built', False) and getattr(searcher, 'embeddings', None) is None:
            # Load embeddings first (fast), then build index if FAISS is available
            try:
                searcher.load_embeddings()
            except FileNotFoundError:
                pass
        if not getattr(searcher, 'index_built', False):
            # Attempt to build index; if FAISS missing this is a no-op
            build_time = searcher.build_index()
    except Exception:
        logging.exception('Failed during on-demand index build')

    name, distance, timings = searcher.search_from_pil(img)
    # Include build_time in timings for visibility
    timings['index_build_time'] = build_time
    result = {'name': name, 'distance': distance, 'timings': timings}
    logging.info('AJAX recognition result: %s', result)
    return jsonify(result)

# To register blueprint in your app factory:
# app.register_blueprint(vision_faiss.bp, url_prefix='/api/vision')

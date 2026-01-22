#!/usr/bin/env python3
"""
build_faiss_index.py

Scans a face database directory, computes embeddings using either DeepFace (Facenet512)
or face_recognition (dlib, 128-dim), saves embeddings and labels and builds a FAISS IndexFlatL2.

Usage:
    python build_faiss_index.py --db-dir app/models/face_db --out-dir app/models --model deepface

Requirements:
    - Python 3.8
    - numpy, Pillow, faiss-cpu (optional), deepface (optional), face_recognition (optional)

The script falls back to skipping FAISS index write if faiss is not installed but will
still write embeddings.npy and labels.npy for the fallback linear search.
"""

import os
import sys
import argparse
import logging
import numpy as np
from PIL import Image
import time

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")


def iter_images(db_dir):
    """Yield (label, image_path) for images under db_dir where each subfolder is a label."""
    for root, dirs, files in os.walk(db_dir):
        # skip the root itself
        if root == db_dir:
            continue
        label = os.path.basename(root)
        for fname in files:
            if fname.lower().endswith(('.jpg', '.jpeg', '.png')):
                yield label, os.path.join(root, fname)


def load_image_as_rgb(path):
    with Image.open(path) as im:
        return np.array(im.convert('RGB'))


def compute_embedding_deepface(img_path):
    # Local import to avoid hard dependency when not using deepface
        from deepface import DeepFace
        # Use explicit detector backend and enforce_detection per requirements
        reps = DeepFace.represent(img_path=img_path, model_name='Facenet512', detector_backend='opencv', enforce_detection=False)
        # Expect reps to be a list of dicts: [{"embedding": [...], ...}, ...]
        if not reps:
            return None
        # Take first result and extract 'embedding' safely
        first = reps[0]
        if isinstance(first, dict) and 'embedding' in first:
            emb = first['embedding']
        else:
            # Unexpected format: try to coerce
            try:
                emb = list(first.values())[0]
            except Exception:
                return None
        return np.asarray(emb, dtype=np.float32)


def compute_embedding_face_recognition(numpy_img):
    # local import
    import face_recognition
    encs = face_recognition.face_encodings(numpy_img)
    if not encs:
        return None
    return np.asarray(encs[0], dtype=np.float32)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db-dir', default='app/models/face_db', help='Root folder with subfolders per person')
    parser.add_argument('--out-dir', default='app/models', help='Directory to write embeddings.npy, labels.npy, faiss_index.index')
    parser.add_argument('--model', choices=['deepface', 'face_recognition'], default='deepface')
    args = parser.parse_args()

    imgs = list(iter_images(args.db_dir))
    logging.info('Found %d images in %s', len(imgs), args.db_dir)
    if not imgs:
        logging.error('No images found. Exiting.')
        sys.exit(1)

    embeddings = []
    labels = []
    t0 = time.perf_counter()
    for i, (label, path) in enumerate(imgs, 1):
        try:
            if args.model == 'deepface':
                emb = compute_embedding_deepface(path)
            else:
                img = load_image_as_rgb(path)
                emb = compute_embedding_face_recognition(img)

            if emb is None:
                logging.warning('No face found in %s; skipping', path)
                continue

            embeddings.append(emb)
            labels.append(label)
            if i % 100 == 0:
                logging.info(f"Processed {i}/{len(imgs)} images")
        except Exception as ex:
            logging.exception('Failed to process %s: %s', path, ex)

    if not embeddings:
        logging.error('No embeddings were produced. Exiting.')
        sys.exit(1)

    embeddings = np.vstack(embeddings).astype('float32')
    labels = np.array(labels, dtype=object)
    elapsed = time.perf_counter() - t0
    logging.info('Computed embeddings for %d images in %.2fs', len(labels), elapsed)

    os.makedirs(args.out_dir, exist_ok=True)
    emb_path = os.path.join(args.out_dir, 'embeddings.npy')
    labels_path = os.path.join(args.out_dir, 'labels.npy')
    np.save(emb_path, embeddings)
    np.save(labels_path, labels)
    logging.info('Saved embeddings -> %s', emb_path)
    logging.info('Saved labels -> %s', labels_path)

    # Try to build FAISS index
    try:
        import faiss
        dim = embeddings.shape[1]
        index = faiss.IndexFlatL2(dim)
        index.add(embeddings)
        faiss_path = os.path.join(args.out_dir, 'faiss_index.index')
        faiss.write_index(index, faiss_path)
        logging.info('Built FAISS index and saved -> %s', faiss_path)
    except Exception:
        logging.exception('FAISS not available or failed to build index. Skipping FAISS write.')


if __name__ == '__main__':
    main()

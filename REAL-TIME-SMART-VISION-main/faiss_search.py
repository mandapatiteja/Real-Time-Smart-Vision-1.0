"""
faiss_search.py

Provides `FaissFaceSearcher` which loads precomputed embeddings and labels,
loads (or builds) a FAISS IndexFlatL2 when available, and exposes `search()` that
accepts an uploaded image and returns the best-match label and distance.

Features:
- Supports DeepFace (Facenet512) or face_recognition (dlib) embeddings.
- Falls back to a vectorized NumPy linear search if FAISS is not installed.
- Logs timings for detection, embedding, and search.

Usage (example):
    searcher = FaissFaceSearcher(data_dir='app/models', model='deepface')
    name, distance, timings = searcher.search_from_pil(pil_image)
"""

import os
import time
import logging
import numpy as np
from PIL import Image

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')

# Optional FAISS import
try:
    import faiss
    HAS_FAISS = True
except Exception:
    faiss = None
    HAS_FAISS = False

# Optional hnswlib import (fallback if FAISS unavailable)
try:
    import hnswlib
    HAS_HNSW = True
except Exception:
    hnswlib = None
    HAS_HNSW = False


class FaissFaceSearcher:
    """Loads embeddings/labels and FAISS index when available.

    Attributes:
        data_dir: folder containing `embeddings.npy` and `labels.npy` (and optional `faiss_index.index`).
        model: 'deepface' or 'face_recognition'
    """

    def __init__(self, data_dir='app/models', model='deepface'):
        self.data_dir = data_dir
        self.model = model
        self.embeddings = None
        self.labels = None
        self.index = None
        self.dim = None
        self.index_built = False

    def load_embeddings(self):
        """Load embeddings and labels from disk if not already loaded.

        This does not build a FAISS index; building is done on-demand via `build_index()`.
        """
        if self.embeddings is not None and self.labels is not None:
            return
        emb_path = os.path.join(self.data_dir, 'embeddings.npy')
        labels_path = os.path.join(self.data_dir, 'labels.npy')
        if not os.path.exists(emb_path) or not os.path.exists(labels_path):
            raise FileNotFoundError('embeddings.npy and labels.npy required in %s' % self.data_dir)
        self.embeddings = np.load(emb_path).astype('float32')
        self.labels = np.load(labels_path, allow_pickle=True)
        self.dim = self.embeddings.shape[1]
        logging.info('Loaded %d embeddings (dim=%d) from %s', len(self.embeddings), self.dim, self.data_dir)

    def build_index(self, save_path=None):
        """Build a FAISS IndexFlatL2 from loaded embeddings and save it.

        Returns: build_time_seconds (float). If FAISS is unavailable, does nothing and returns 0.0.
        """
        # Ensure embeddings are loaded
        self.load_embeddings()
        # If FAISS available, build FAISS index first
        if HAS_FAISS:
            try:
                t0 = time.perf_counter()
                import faiss
                self.index = faiss.IndexFlatL2(self.dim)
                self.index.add(self.embeddings)
                t = time.perf_counter() - t0
                if save_path is None:
                    save_path = os.path.join(self.data_dir, 'faiss.index')
                try:
                    faiss.write_index(self.index, save_path)
                    logging.info('Built and saved FAISS index -> %s (build_time=%.3fs)', save_path, t)
                except Exception:
                    logging.exception('Built FAISS index but failed to save to disk')
                self.index_built = True
                return t
            except Exception:
                logging.exception('Failed to build FAISS index; will try HNSW/NumPy fallback')
                self.index = None

        # If FAISS not available but hnswlib is present, build HNSW
        if HAS_HNSW:
            try:
                from app.models.hnsw_face_index import HNSWIndex
                t0 = time.perf_counter()
                self.hnsw_index = HNSWIndex(dim=self.dim)
                self.hnsw_index.build(self.embeddings)
                # save hnsw index file
                if save_path is None:
                    save_path = os.path.join(self.data_dir, 'hnsw_index.bin')
                try:
                    self.hnsw_index.save(save_path)
                    logging.info('Built and saved HNSW index -> %s (build_time=%.3fs)', save_path, time.perf_counter() - t0)
                except Exception:
                    logging.exception('Built HNSW index but failed to save to disk')
                self.index_built = True
                return time.perf_counter() - t0
            except Exception:
                logging.exception('Failed to build HNSW index; falling back to NumPy')
                self.hnsw_index = None

        logging.info('No approximate index library available: using NumPy linear search')
        return 0.0
        try:
            t0 = time.perf_counter()
            import faiss
            self.index = faiss.IndexFlatL2(self.dim)
            # Add in a single batch; embeddings already float32
            self.index.add(self.embeddings)
            t = time.perf_counter() - t0
            # Save index file
            if save_path is None:
                save_path = os.path.join(self.data_dir, 'faiss.index')
            try:
                faiss.write_index(self.index, save_path)
                logging.info('Built and saved FAISS index -> %s (build_time=%.3fs)', save_path, t)
            except Exception:
                logging.exception('Built FAISS index but failed to save to disk')
            self.index_built = True
            return t
        except Exception:
            logging.exception('Failed to build FAISS index; falling back to NumPy search')
            self.index = None
            return 0.0

    def _load_data(self):
        emb_path = os.path.join(self.data_dir, 'embeddings.npy')
        labels_path = os.path.join(self.data_dir, 'labels.npy')
        faiss_path = os.path.join(self.data_dir, 'faiss_index.index')
        hnsw_path = os.path.join(self.data_dir, 'hnsw_index.bin')

        if not os.path.exists(emb_path) or not os.path.exists(labels_path):
            raise FileNotFoundError('embeddings.npy and labels.npy required in %s' % self.data_dir)

        self.embeddings = np.load(emb_path).astype('float32')
        self.labels = np.load(labels_path, allow_pickle=True)
        self.dim = self.embeddings.shape[1]
        logging.info('Loaded %d embeddings (dim=%d) from %s', len(self.embeddings), self.dim, self.data_dir)

        # Load FAISS index if it exists
        if HAS_FAISS and os.path.exists(faiss_path):
            try:
                self.index = faiss.read_index(faiss_path)
                logging.info('Loaded FAISS index from %s', faiss_path)
                return
            except Exception:
                logging.exception('Failed to read FAISS index; will try other indexes')

        # Load HNSW index if present and hnswlib available
        if HAS_HNSW and os.path.exists(hnsw_path):
            try:
                from app.models.hnsw_face_index import HNSWIndex
                self.hnsw_index = HNSWIndex.load(hnsw_path, dim=self.dim)
                logging.info('Loaded HNSW index from %s', hnsw_path)
                return
            except Exception:
                logging.exception('Failed to load HNSW index; will try to build from embeddings')

        # If FAISS available, build in-memory
        if HAS_FAISS:
            try:
                self.index = faiss.IndexFlatL2(self.dim)
                self.index.add(self.embeddings)
                logging.info('Built FAISS IndexFlatL2 in-memory')
                return
            except Exception:
                logging.exception('Failed to build FAISS index; falling back to other options')

        # If HNSW available, build in-memory
        if HAS_HNSW:
            try:
                from app.models.hnsw_face_index import HNSWIndex
                self.hnsw_index = HNSWIndex(dim=self.dim)
                self.hnsw_index.build(self.embeddings)
                logging.info('Built in-memory HNSW index')
                return
            except Exception:
                logging.exception('Failed to build HNSW index; falling back to NumPy')

        logging.info('No approximate index available: using NumPy linear search fallback')

    def _embed_with_deepface(self, pil_image):
        # Save temporarily because DeepFace.represent expects a file or a full array depending on version
        from deepface import DeepFace
        import tempfile
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as f:
                pil_image.save(f, format='JPEG')
                tmp = f.name
            # Use detector_backend='opencv' and enforce_detection=False per requirements
            reps = DeepFace.represent(img_path=tmp, model_name='Facenet512', detector_backend='opencv', enforce_detection=False)
            if not reps:
                return None
            first = reps[0]
            if isinstance(first, dict) and 'embedding' in first:
                emb = first['embedding']
            else:
                # fallback: try first value
                try:
                    emb = list(first.values())[0]
                except Exception:
                    return None
            return np.asarray(emb, dtype=np.float32)
        finally:
            try:
                if tmp and os.path.exists(tmp):
                    os.remove(tmp)
            except Exception:
                pass

    def _embed_with_face_recognition(self, pil_image):
        import face_recognition
        np_img = np.array(pil_image.convert('RGB'))
        encs = face_recognition.face_encodings(np_img)
        if not encs:
            return None
        return np.asarray(encs[0], dtype=np.float32)

    def _detect_and_embed(self, pil_image):
        """Detects face and returns embedding and detection time.

        Returns (embedding, detection_time, embedding_time)
        """
        # detection + embedding are intertwined depending on library
        t_det0 = time.perf_counter()
        embedding = None
        if self.model == 'deepface':
            # DeepFace will detect internally; measure overall embedding time
            t_det = time.perf_counter() - t_det0
            t_emb0 = time.perf_counter()
            embedding = self._embed_with_deepface(pil_image)
            t_emb = time.perf_counter() - t_emb0
            return embedding, t_det, t_emb
        else:
            # face_recognition: explicit detection then embedding
            try:
                import face_recognition
                t_load = time.perf_counter()
                np_img = np.array(pil_image.convert('RGB'))
                locations = face_recognition.face_locations(np_img)
                t_det = time.perf_counter() - t_det0
                if not locations:
                    return None, t_det, 0.0
                t_emb0 = time.perf_counter()
                encs = face_recognition.face_encodings(np_img, known_face_locations=locations)
                t_emb = time.perf_counter() - t_emb0
                if not encs:
                    return None, t_det, t_emb
                return np.asarray(encs[0], dtype=np.float32), t_det, t_emb
            except Exception:
                logging.exception('face_recognition not available or failed; trying DeepFace if present')
                # fallback to deepface if possible
                try:
                    t_det = time.perf_counter() - t_det0
                    t_emb0 = time.perf_counter()
                    embedding = self._embed_with_deepface(pil_image)
                    t_emb = time.perf_counter() - t_emb0
                    return embedding, t_det, t_emb
                except Exception:
                    return None, time.perf_counter() - t_det0, 0.0

    def _search_faiss(self, query_vec):
        t0 = time.perf_counter()
        # FAISS expects float32
        q = np.asarray(query_vec, dtype='float32').reshape(1, -1)
        D, I = self.index.search(q, 1)
        t = time.perf_counter() - t0
        return int(I[0][0]), float(D[0][0]), t

    def _search_hnsw(self, query_vec):
        t0 = time.perf_counter()
        q = np.asarray(query_vec, dtype='float32')
        labels, dists = self.hnsw_index.knn_query(q, k=1)
        t = time.perf_counter() - t0
        # hnswlib returns labels as array of shape (1,k), distances likewise
        idx = int(labels[0][0])
        dist = float(dists[0][0])
        return idx, dist, t

    def _search_numpy(self, query_vec):
        t0 = time.perf_counter()
        q = np.asarray(query_vec, dtype='float32')
        # compute squared L2 distances efficiently
        # (A - q)^2 = A^2 - 2Aq + q^2 ; but simpler: use vectorized difference
        diffs = self.embeddings - q
        dists = np.sum(diffs * diffs, axis=1)
        idx = int(np.argmin(dists))
        dist = float(dists[idx])
        t = time.perf_counter() - t0
        return idx, dist, t

    def search_from_pil(self, pil_image):
        """Search a PIL image (single image upload). Returns (label, distance, timings dict).

        timings: {detection: float, embedding: float, search: float}
        If no face found returns (None, None, timings)
        """
        emb, t_det, t_emb = self._detect_and_embed(pil_image)
        if emb is None:
            return None, None, {'detection': t_det, 'embedding': t_emb, 'search': 0.0}

        # Ensure embeddings loaded (for NumPy fallback) and dimension known
        try:
            self.load_embeddings()
        except FileNotFoundError:
            # If embeddings not present, we cannot search
            logging.error('embeddings.npy not found; cannot perform search')
            return None, None, {'detection': t_det, 'embedding': t_emb, 'search': 0.0}

        if emb.shape[0] != self.dim:
            raise ValueError('Embedding dimension %d does not match index dim %d' % (emb.shape[0], self.dim))

        if getattr(self, 'index', None) is not None:
            idx, dist, t_search = self._search_faiss(emb)
        elif getattr(self, 'hnsw_index', None) is not None:
            idx, dist, t_search = self._search_hnsw(emb)
        else:
            idx, dist, t_search = self._search_numpy(emb)

        label = None if idx < 0 or idx >= len(self.labels) else str(self.labels[idx])
        return label, dist, {'detection': t_det, 'embedding': t_emb, 'search': t_search}


if __name__ == '__main__':
    # Quick CLI sanity test (loads index/embeddings from app/models and runs on example.jpg)
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', default='app/models')
    parser.add_argument('--model', choices=['deepface', 'face_recognition'], default='deepface')
    parser.add_argument('--image', default=None)
    args = parser.parse_args()

    searcher = FaissFaceSearcher(data_dir=args.data_dir, model=args.model)
    if args.image:
        im = Image.open(args.image)
        name, dist, timings = searcher.search_from_pil(im)
        print('Result:', name, 'dist=', dist, 'timings=', timings)
    else:
        print('No image provided. Exiting.')

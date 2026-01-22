# Real-Time Vision Explainer: Project Documentation

## 📝 Abstract
Real-Time Vision Explainer: Object Recognition and Multilingual Voice Narration is a prototype system that takes a user image (uploaded or captured), detects objects and people in the image, generates natural-language descriptions in multiple languages (English, Hindi, Telugu, Spanish, German, etc.), speaks those descriptions with synthesized audio, and provides relevant shopping links for detected objects. For people detected in the image, the system attempts to match faces against a curated local celebrity database (public figures only) and, when matched, fetches short biographical details (e.g., from Wikipedia) and reads them aloud. The project is built entirely with free and open-source tools (YOLO family object detectors, face_recognition embeddings, googletrans/gTTS for translation and TTS, and Flask for the backend). The system prioritizes privacy (all face embeddings and processing kept local), usability (one-click image upload → audio description → shopping links), and multilingual accessibility for diverse users.

---

## 📚 Literature Summary
The system leverages state-of-the-art developments in computer vision and natural language processing:
- **YOLOv8 (You Only Look Once)**: Used for real-time object detection. YOLOv8 provides high accuracy and speed, making it suitable for interactive applications.
- **DeepFace**: A lightweight face recognition and facial attribute analysis framework. It provides embeddings for face matching and analysis of age, gender, and emotion.
- **FAISS (Facebook AI Similarity Search)**: Utilized for efficient similarity search and clustering of dense vectors, enabling fast matching of face and place embeddings against local databases.
- **BLIP (Bootstrapping Language-Image Pre-training)**: Employed for image captioning and visual question answering, providing the "Scene Summary" capability.
- **CLIP (Contrastive Language-Image Pre-training)**: Used for zero-shot scene classification and verification of suspicious object detections.
- **Googletrans & gTTS**: Open-source libraries for multilingual translation and high-quality speech synthesis without expensive API costs.

---

## 🔍 Comparison with Existing Solutions

| Feature | Google Lens | Microsoft Seeing AI | Proposed System |
|---------|-------------|---------------------|-----------------|
| **Privacy** | Cloud-based (Data sent to Google) | Cloud-based | **Local-First** (Processing kept local) |
| **Customization** | General purpose | Accessibility focus | **Custom Local DB Matching** |
| **Cost** | Free (with limits) | Free | **100% Free & Open Source** |
| **Multilingual** | Excellent | Limited | **Native Multilingual Integration** |
| **Local Database** | No | No | **Yes (Faces & Places)** |

---

## ✨ Advantages and Limitations

### Advantages
- **Privacy-Centric**: Face embeddings and image processing occur on the local server, minimizing data exposure.
- **Cost-Effective**: Uses open-source models and libraries, avoiding per-request API fees (except for optional Google Lens fallbacks).
- **Accessibility**: Built-in voice narration and multi-language support make the system usable for a wide range of users, including those with visual impairments.
- **Extensibility**: The local face and place databases can be easily expanded by the user through the UI.

### Limitations
- **Hardware Dependency**: Real-time performance is highly dependent on local CPU/GPU capabilities.
- **Model Size**: Loading multiple AI models (YOLO, DeepFace, BLIP, CLIP) requires significant RAM (8GB+ recommended).
- **Accuracy**: Detection accuracy can be affected by lighting, image quality, and camera angle.

---

## 📊 Database Schema

The system uses a hybrid approach: **Firestore** for cloud-synced history and **Local FAISS** for vector search.

### 1. Firestore Collections
- **`analysis_history`**:
  - `id` (String, UUID)
  - `timestamp` (DateTime)
  - `original_image` (String, Path)
  - `annotated_image` (String, Path)
  - `objects` (Array of Maps)
  - `faces` (Array of Maps)
  - `detailed_description` (Map)
- **`users`**:
  - `id` (String, UUID)
  - `email` (String)
  - `name` (String)
  - `password_hash` (String)
  - `created_at` (DateTime)
  - `last_login` (DateTime)

### 2. Local Vector Databases (FAISS)
- **Face Database**: Located in `app/models/face_db/`. Stores images and their 512-dimensional embeddings in `faces_faiss_index.pkl`.
- **Place Database**: Located in `app/models/place_db/`. Stores scene embeddings for landmark recognition in `places_faiss_index.pkl`.

---

## 💻 Hardware and Software Requirements

### Software Requirements
- **Operating System**: Windows, Linux, or macOS
- **Python**: version 3.8 or higher
- **Frameworks**: Flask (Backend), Streamlit/HTML5 (UI)
- **Key Libraries**: `ultralytics`, `deepface`, `faiss-cpu`, `googletrans==4.0.0-rc1`, `gTTS`, `firebase-admin`, `opencv-python`, `transformers`.

### Hardware Requirements (Minimum)
- **Processor**: Intel Core i5 or equivalent
- **RAM**: 8GB (16GB recommended for parallel model execution)
- **Storage**: 2GB for models and database
- **GPU (Optional)**: NVIDIA GPU with CUDA support for significantly faster inference.

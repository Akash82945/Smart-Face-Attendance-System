import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATASET_DIR = os.path.join(BASE_DIR, "data", "Dataset")
MODEL_DIR = os.path.join(BASE_DIR, "data", "Trained_Model")
ATTENDANCE_DIR = os.path.join(BASE_DIR, "data", "Attendance")
ATTENDANCE_FILE = os.path.join(ATTENDANCE_DIR, "Attendance_Log.csv")

# Deep learning face recognition (FaceNet + MTCNN)
EMBEDDINGS_DIR = os.path.join(BASE_DIR, "data", "embeddings")
EMBEDDINGS_SAMPLES_DIR = os.path.join(EMBEDDINGS_DIR, "samples")
EMBEDDINGS_DB_PATH = os.path.join(MODEL_DIR, "embeddings.sqlite3")  # legacy mirror; JSON is primary

SAMPLES_REQUIRED = 40

# Cosine similarity threshold (0..1). Recommended: 0.7
COSINE_SIMILARITY_THRESHOLD = 0.7

# Alias for legacy code paths that referenced CONFIDENCE_THRESHOLD (LBPH distance).
CONFIDENCE_THRESHOLD = COSINE_SIMILARITY_THRESHOLD

# MTCNN detection probability minimum (0..1)
MTCNN_MIN_FACE_PROB = 0.90

# Security hooks (disabled by default; enable when liveness/antispoof models are wired)
ENFORCE_LIVENESS = False
ENFORCE_ANTISPOOF = False

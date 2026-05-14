import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATASET_DIR = os.path.join(BASE_DIR, "data", "Dataset")
MODEL_DIR = os.path.join(BASE_DIR, "data", "Trained_Model")
ATTENDANCE_DIR = os.path.join(BASE_DIR, "data", "Attendance")

MODEL_PATH = os.path.join(MODEL_DIR, "LBPH_Model.yml")
ATTENDANCE_FILE = os.path.join(ATTENDANCE_DIR, "Attendance_Log.csv")

# LBPH: lower distance = better match. Raise this if valid faces are rejected (e.g. 78–85).
CONFIDENCE_THRESHOLD = 78
SAMPLES_REQUIRED = 40

# Deep face recognition (FaceNet embeddings + cosine similarity)
EMBEDDINGS_DB_PATH = os.path.join(MODEL_DIR, "embeddings.sqlite3")

# Cosine similarity threshold: higher = stricter matching (0..1). Typical range: 0.55–0.75.
COSINE_SIMILARITY_THRESHOLD = 0.65

# Only accept detections above this probability (0..1) from MTCNN.
MTCNN_MIN_FACE_PROB = 0.90
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_NAME = "VisionRoll Next Generation"
PROJECT_TAGLINE = "Smart Attendance System Using Face Recognition"
PROJECT_SHORT_NAME = "VisionRoll"

COLLEGE_NAME = "Khalsa College of Engineering and Technology"
DEFAULT_BRANCH = "Computer Science & Engineering"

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

# Backward-compatible alias (cosine similarity scale).
CONFIDENCE_THRESHOLD = COSINE_SIMILARITY_THRESHOLD

# Limit images used per student when building embeddings.
# Keeps Sync/Train fast on CPU-only machines.
MAX_TRAINING_SAMPLES_PER_STUDENT = 2

# MTCNN detection probability minimum (0..1)
MTCNN_MIN_FACE_PROB = 0.90

# Anti-proxy: change to True, restart server, hard-refresh browser (Ctrl+F5).
ENFORCE_LIVENESS = False
ENFORCE_ANTISPOOF = False

LIVENESS_MIN_FRAMES = 3
LIVENESS_MIN_FACE_SHIFT_PX = 4.0
LIVENESS_MAX_FACE_SHIFT_PX = 90.0
LIVENESS_MIN_FRAME_DIFF = 1.8
ANTISPOOF_MIN_SCORE = 0.30

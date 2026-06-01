"""Service layer package — deep face recognition (MTCNN + FaceNet)."""

from src.services.detection_service import MTCNNFaceDetector, FaceDetection
from src.services.facenet_service import FaceNetEncoder, batch_cosine_similarity
from src.services.embedding_service import EmbeddingStore, get_embedding_store
from src.services.recognition_service import FaceRecognitionService, recognize_from_image_bytes

__all__ = [
    "MTCNNFaceDetector",
    "FaceDetection",
    "FaceNetEncoder",
    "batch_cosine_similarity",
    "EmbeddingStore",
    "get_embedding_store",
    "FaceRecognitionService",
    "recognize_from_image_bytes",
]

"""FaceNet (InceptionResnetV1) embedding service — 512-D L2-normalized vectors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import numpy as np

from src.services.detection_service import FaceDetection, MTCNNFaceDetector


def l2_normalize(vector: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    """L2-normalize so cosine similarity equals dot product."""
    vec = np.asarray(vector, dtype=np.float32).reshape(-1)
    return (vec / (float(np.linalg.norm(vec)) + eps)).astype(np.float32, copy=False)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(l2_normalize(a), l2_normalize(b)))


def batch_cosine_similarity(query: np.ndarray, gallery: np.ndarray) -> np.ndarray:
    q = l2_normalize(query).reshape(1, -1)
    g = np.asarray(gallery, dtype=np.float32)
    norms = np.linalg.norm(g, axis=1, keepdims=True) + 1e-12
    return ((g / norms) @ q.T).reshape(-1)


@dataclass(frozen=True)
class EmbeddedFace:
    """Face detection with 512-D FaceNet embedding."""

    box: tuple
    probability: float
    embedding: np.ndarray


class FaceNetEncoder:
    """Generates FaceNet embeddings from BGR frames (MTCNN align + ResNet)."""

    _instance: Optional["FaceNetEncoder"] = None
    EMBEDDING_DIM = 512

    def __init__(self) -> None:
        self._resnet = None
        self._device: Optional[str] = None
        self._detector = MTCNNFaceDetector.shared()

    @classmethod
    def shared(cls) -> "FaceNetEncoder":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _ensure_loaded(self) -> None:
        if self._resnet is not None:
            return
        try:
            import torch
            from facenet_pytorch import InceptionResnetV1
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                "Install: pip install facenet-pytorch torch torchvision pillow"
            ) from exc

        self._device = self._detector.device
        self._resnet = InceptionResnetV1(pretrained="vggface2").eval().to(self._device)

    @property
    def device(self) -> str:
        self._ensure_loaded()
        return str(self._device)

    def embed_detections(self, frame_bgr: np.ndarray, detections: List[FaceDetection]) -> List[EmbeddedFace]:
        """Embed all detected faces in one forward pass."""
        self._ensure_loaded()
        if not detections:
            return []

        import torch

        tensors = self._detector.extract_tensors(frame_bgr, detections)
        if tensors is None:
            return []

        with torch.no_grad():
            tensors = tensors.to(self._device)
            vectors = self._resnet(tensors).detach().cpu().numpy().astype(np.float32, copy=False)

        out: List[EmbeddedFace] = []
        for det, vec in zip(detections, vectors):
            out.append(
                EmbeddedFace(
                    box=det.box,
                    probability=det.probability,
                    embedding=l2_normalize(vec),
                )
            )
        return out

    def embed_frame(self, frame_bgr: np.ndarray) -> List[EmbeddedFace]:
        detections = self._detector.detect(frame_bgr)
        return self.embed_detections(frame_bgr, detections)

    def embed_largest_face(self, frame_bgr: np.ndarray) -> Optional[EmbeddedFace]:
        detections = self._detector.detect(frame_bgr)
        target = self._detector.largest(detections)
        if target is None:
            return None
        embedded = self.embed_detections(frame_bgr, [target])
        return embedded[0] if embedded else None

    def extract_aligned_face_rgb(self, frame_bgr: np.ndarray) -> Optional[np.ndarray]:
        """Largest aligned 160x160 RGB crop for dataset enrollment."""
        detections = self._detector.detect(frame_bgr)
        target = self._detector.largest(detections)
        if target is None:
            return None
        return self._detector.extract_aligned_rgb(frame_bgr, target)

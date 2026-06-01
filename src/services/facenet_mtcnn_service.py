"""Backward-compatible facade over modular detection + FaceNet services."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

from src.services.detection_service import FaceDetection, MTCNNFaceDetector
from src.services.facenet_service import (
    EmbeddedFace,
    FaceNetEncoder,
    batch_cosine_similarity,
    cosine_similarity,
    l2_normalize,
)
@dataclass(frozen=True)
class DetectedFace:
    box: Tuple[int, int, int, int]
    prob: float
    embedding: np.ndarray


def _to_detected(face: EmbeddedFace) -> DetectedFace:
    return DetectedFace(box=face.box, prob=face.probability, embedding=face.embedding)


def detect_and_embed_bgr(frame_bgr: np.ndarray) -> List[DetectedFace]:
    encoder = FaceNetEncoder.shared()
    return [_to_detected(f) for f in encoder.embed_frame(frame_bgr)]


def embed_largest_face_bgr(frame_bgr: np.ndarray) -> Optional[DetectedFace]:
    face = FaceNetEncoder.shared().embed_largest_face(frame_bgr)
    return _to_detected(face) if face else None


def extract_largest_aligned_face_rgb(frame_bgr: np.ndarray) -> Optional[np.ndarray]:
    return FaceNetEncoder.shared().extract_aligned_face_rgb(frame_bgr)


# Re-export utilities used across the codebase
__all__ = [
    "DetectedFace",
    "detect_and_embed_bgr",
    "embed_largest_face_bgr",
    "extract_largest_aligned_face_rgb",
    "batch_cosine_similarity",
    "cosine_similarity",
    "l2_normalize",
    "FaceDetection",
    "MTCNNFaceDetector",
    "EmbeddedFace",
    "FaceNetEncoder",
]

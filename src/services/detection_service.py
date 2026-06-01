"""MTCNN face detection service.

Detects multiple faces, returns bounding boxes, and extracts aligned 160x160 crops.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

from config import MTCNN_MIN_FACE_PROB


@dataclass(frozen=True)
class FaceDetection:
    """Single face detection result."""

    box: Tuple[int, int, int, int]  # x1, y1, x2, y2
    probability: float


def _bgr_to_rgb(frame_bgr: np.ndarray) -> np.ndarray:
    if frame_bgr is None or frame_bgr.size == 0:
        raise ValueError("Empty frame.")
    return frame_bgr[:, :, ::-1]


class MTCNNFaceDetector:
    """MTCNN-based detector with GPU/CPU fallback."""

    _instance: Optional["MTCNNFaceDetector"] = None

    def __init__(self) -> None:
        self._mtcnn = None
        self._device: Optional[str] = None

    @classmethod
    def shared(cls) -> "MTCNNFaceDetector":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _ensure_loaded(self) -> None:
        if self._mtcnn is not None:
            return
        try:
            import torch
            from facenet_pytorch import MTCNN
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(
                "Install deep learning dependencies: pip install facenet-pytorch torch torchvision pillow"
            ) from exc

        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._mtcnn = MTCNN(
            image_size=160,
            margin=14,
            min_face_size=40,
            thresholds=[0.6, 0.7, 0.7],
            factor=0.709,
            post_process=True,
            device=self._device,
            keep_all=True,
        )

    @property
    def device(self) -> str:
        self._ensure_loaded()
        return str(self._device)

    def detect(self, frame_bgr: np.ndarray) -> List[FaceDetection]:
        """Detect all faces above the configured probability threshold."""
        self._ensure_loaded()
        from PIL import Image

        rgb = _bgr_to_rgb(frame_bgr)
        img = Image.fromarray(rgb)
        boxes, probs = self._mtcnn.detect(img)
        if boxes is None or probs is None:
            return []

        detections: List[FaceDetection] = []
        for box, prob in zip(boxes, probs):
            if prob is None or float(prob) < float(MTCNN_MIN_FACE_PROB):
                continue
            x1, y1, x2, y2 = [int(max(0, round(v))) for v in box.tolist()]
            detections.append(FaceDetection(box=(x1, y1, x2, y2), probability=float(prob)))
        return detections

    def largest(self, detections: List[FaceDetection]) -> Optional[FaceDetection]:
        if not detections:
            return None
        return max(detections, key=lambda d: (d.box[2] - d.box[0]) * (d.box[3] - d.box[1]))

    def extract_aligned_rgb(self, frame_bgr: np.ndarray, detection: FaceDetection) -> Optional[np.ndarray]:
        """Return 160x160 RGB uint8 aligned crop for enrollment storage."""
        self._ensure_loaded()
        from PIL import Image

        import torch

        rgb = _bgr_to_rgb(frame_bgr)
        img = Image.fromarray(rgb)
        box = np.array([detection.box], dtype=np.float32)
        face = self._mtcnn.extract(img, box, None)
        if face is None:
            return None

        tensor = face[0].detach().cpu()
        tensor = tensor.clamp(-1, 1)
        tensor = (tensor + 1.0) / 2.0
        return (tensor.numpy().transpose(1, 2, 0) * 255.0).round().astype(np.uint8)

    def extract_tensors(self, frame_bgr: np.ndarray, detections: List[FaceDetection]):
        """Return aligned face tensors (N, 3, 160, 160) for embedding."""
        if not detections:
            return None
        self._ensure_loaded()
        from PIL import Image

        rgb = _bgr_to_rgb(frame_bgr)
        img = Image.fromarray(rgb)
        boxes = np.array([d.box for d in detections], dtype=np.float32)
        return self._mtcnn.extract(img, boxes, None)

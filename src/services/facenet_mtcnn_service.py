"""MTCNN face detection + FaceNet embeddings (facenet-pytorch).

This module intentionally has no dependency on the rest of the app besides config.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

import numpy as np

from config import MTCNN_MIN_FACE_PROB


@dataclass(frozen=True)
class DetectedFace:
    box: Tuple[int, int, int, int]  # (x1, y1, x2, y2) in pixel coords
    prob: float
    embedding: np.ndarray  # shape: (512,), float32, L2-normalized


_MODELS = {"mtcnn": None, "resnet": None, "device": None}


def _lazy_load_models():
    if _MODELS["mtcnn"] is not None and _MODELS["resnet"] is not None:
        return _MODELS["mtcnn"], _MODELS["resnet"], _MODELS["device"]

    try:
        import torch
        from facenet_pytorch import InceptionResnetV1, MTCNN
    except Exception as e:  # pragma: no cover
        raise RuntimeError(
            "Deep face recognition dependencies missing. Install: facenet-pytorch, torch, torchvision, pillow"
        ) from e

    device = "cuda" if torch.cuda.is_available() else "cpu"
    mtcnn = MTCNN(
        image_size=160,
        margin=14,
        min_face_size=40,
        thresholds=[0.6, 0.7, 0.7],
        factor=0.709,
        post_process=True,
        device=device,
        keep_all=True,
    )
    resnet = InceptionResnetV1(pretrained="vggface2").eval().to(device)

    _MODELS["mtcnn"] = mtcnn
    _MODELS["resnet"] = resnet
    _MODELS["device"] = device
    return mtcnn, resnet, device


def _l2_normalize(v: np.ndarray, eps: float = 1e-12) -> np.ndarray:
    denom = float(np.linalg.norm(v) + eps)
    return (v / denom).astype(np.float32, copy=False)


def _to_rgb(frame_bgr: np.ndarray) -> np.ndarray:
    if frame_bgr is None or frame_bgr.size == 0:
        raise ValueError("Empty frame.")
    # OpenCV uses BGR
    return frame_bgr[:, :, ::-1]


def detect_and_embed_bgr(frame_bgr: np.ndarray) -> List[DetectedFace]:
    """Detect faces in a BGR frame and return embeddings for each face.

    Returns multiple faces (keep_all=True). Embeddings are L2-normalized so that
    cosine similarity reduces to dot product.
    """

    mtcnn, resnet, device = _lazy_load_models()

    rgb = _to_rgb(frame_bgr)
    # Lazy import to avoid hard dependency until needed.
    from PIL import Image

    img = Image.fromarray(rgb)
    boxes, probs = mtcnn.detect(img)

    if boxes is None or probs is None:
        return []

    # Filter by probability
    keep: List[int] = [i for i, p in enumerate(probs) if p is not None and float(p) >= float(MTCNN_MIN_FACE_PROB)]
    if not keep:
        return []

    # Extract aligned face tensors (N, 3, 160, 160)
    faces = mtcnn.extract(img, boxes[keep], None)
    if faces is None:
        return []

    import torch

    with torch.no_grad():
        faces = faces.to(device)
        emb = resnet(faces).detach().cpu().numpy().astype(np.float32, copy=False)

    out: List[DetectedFace] = []
    for j, i in enumerate(keep):
        b = boxes[i]
        x1, y1, x2, y2 = [int(max(0, round(v))) for v in b.tolist()]
        e = _l2_normalize(emb[j])
        out.append(DetectedFace(box=(x1, y1, x2, y2), prob=float(probs[i]), embedding=e))
    return out


def embed_largest_face_bgr(frame_bgr: np.ndarray) -> Optional[DetectedFace]:
    faces = detect_and_embed_bgr(frame_bgr)
    if not faces:
        return None
    return max(faces, key=lambda f: (f.box[2] - f.box[0]) * (f.box[3] - f.box[1]))


def extract_largest_aligned_face_rgb(frame_bgr: np.ndarray) -> Optional[np.ndarray]:
    """Return an aligned 160x160 RGB face crop (uint8) for enrollment storage."""

    mtcnn, _, _ = _lazy_load_models()
    rgb = _to_rgb(frame_bgr)
    from PIL import Image

    img = Image.fromarray(rgb)
    boxes, probs = mtcnn.detect(img)
    if boxes is None or probs is None:
        return None

    keep = [i for i, p in enumerate(probs) if p is not None and float(p) >= float(MTCNN_MIN_FACE_PROB)]
    if not keep:
        return None

    # pick largest
    largest_i = max(keep, key=lambda i: float((boxes[i][2] - boxes[i][0]) * (boxes[i][3] - boxes[i][1])))
    face = mtcnn.extract(img, boxes[[largest_i]], None)
    if face is None:
        return None

    # face is (1, 3, 160, 160) float tensor in range [-1, 1] after post_process
    import torch

    t = face[0].detach().cpu()
    if isinstance(t, torch.Tensor):
        t = t.clamp(-1, 1)
        t = (t + 1.0) / 2.0  # 0..1
        arr = (t.numpy().transpose(1, 2, 0) * 255.0).round().astype(np.uint8)
        return arr
    return None


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity for L2-normalized vectors."""

    a = np.asarray(a, dtype=np.float32)
    b = np.asarray(b, dtype=np.float32)
    return float(np.dot(a, b))


def batch_cosine_similarity(query: np.ndarray, gallery: np.ndarray) -> np.ndarray:
    """Compute cosine similarity between 1 query and NxD gallery (both L2-normalized)."""

    q = np.asarray(query, dtype=np.float32).reshape(1, -1)
    g = np.asarray(gallery, dtype=np.float32)
    return (g @ q.T).reshape(-1)


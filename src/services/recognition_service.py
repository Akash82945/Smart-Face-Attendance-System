"""Face recognition orchestration (MTCNN + FaceNet + cosine similarity)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from config import ANTISPOOF_MIN_SCORE, COSINE_SIMILARITY_THRESHOLD, EMBEDDINGS_DB_PATH, ENFORCE_ANTISPOOF, ENFORCE_LIVENESS
from src.services.attendance_service import mark_attendance
from src.services.embedding_service import EmbeddingGallery, get_embedding_store, invalidate_embedding_cache
from src.services.facenet_service import FaceNetEncoder, batch_cosine_similarity
from src.services.security_service import SecurityPipeline


@dataclass
class RecognitionMatch:
    student_id: str
    name: str
    confidence: float


@dataclass
class RecognitionResult:
    ok: bool
    message: str
    match: Optional[RecognitionMatch] = None
    face_count: int = 0
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "ok": self.ok,
            "message": self.message,
            "face_count": self.face_count,
        }
        if self.match:
            payload["roll_no"] = self.match.student_id
            payload["name"] = self.match.name
            payload["confidence"] = self.match.confidence
        if self.metadata:
            payload.update(self.metadata)
        return payload


class FaceRecognitionService:
    """Industry-style recognition engine with cached gallery and security hooks."""

    def __init__(
        self,
        threshold: float = COSINE_SIMILARITY_THRESHOLD,
        allow_multiple_faces: bool = False,
        security: Optional[SecurityPipeline] = None,
    ) -> None:
        self.threshold = float(threshold)
        self.allow_multiple_faces = allow_multiple_faces
        self.encoder = FaceNetEncoder.shared()
        self.store = get_embedding_store()
        self.security = security or SecurityPipeline()

    def _gallery(self, force_reload: bool = False) -> EmbeddingGallery:
        return self.store.load_gallery(force_reload=force_reload)

    def _best_match(self, embedding: np.ndarray, gallery: EmbeddingGallery) -> Tuple[Optional[str], Optional[str], float]:
        if gallery.embeddings.shape[0] == 0:
            return None, None, 0.0
        sims = batch_cosine_similarity(embedding, gallery.embeddings)
        idx = int(np.argmax(sims))
        return gallery.roll_nos[idx], gallery.names[idx], float(sims[idx])

    def recognize_bgr(
        self,
        frame_bgr: np.ndarray,
        expected_roll: Optional[str] = None,
    ) -> RecognitionResult:
        if frame_bgr is None or frame_bgr.size == 0:
            return RecognitionResult(ok=False, message="Invalid image data.")

        gallery = self._gallery()
        if gallery.embeddings.shape[0] == 0:
            return RecognitionResult(
                ok=False,
                message="No embeddings found. Build the embedding gallery (Train Model / generate-embedding).",
            )

        faces = self.encoder.embed_frame(frame_bgr)
        face_count = len(faces)

        if face_count == 0:
            return RecognitionResult(ok=False, message="No face detected. Face the camera and improve lighting.", face_count=0)

        if face_count > 1 and not self.allow_multiple_faces:
            return RecognitionResult(
                ok=False,
                message=f"Multiple faces detected ({face_count}). Only one person should be in frame.",
                face_count=face_count,
            )

        target = max(faces, key=lambda f: (f.box[2] - f.box[0]) * (f.box[3] - f.box[1]))
        sec = self.security.validate_frame(frame_bgr, target.box)
        meta = self.security.as_metadata(sec)
        if not sec.passed:
            return RecognitionResult(ok=False, message=f"Security check failed: {sec.reason}", face_count=face_count, metadata=meta)

        roll_no, name, sim = self._best_match(target.embedding, gallery)
        if roll_no is None:
            return RecognitionResult(ok=False, message="No enrolled students in embedding gallery.", face_count=face_count, metadata=meta)

        if sim < self.threshold:
            return RecognitionResult(
                ok=False,
                message=f"Face not recognized (similarity {sim:.3f}, need ≥ {self.threshold:.2f}).",
                face_count=face_count,
                metadata={**meta, "confidence": sim},
            )

        if expected_roll is not None and str(roll_no) != str(expected_roll):
            return RecognitionResult(
                ok=False,
                message="Face does not match logged-in student. Use your own face.",
                face_count=face_count,
                metadata={**meta, "roll_no": str(roll_no), "confidence": sim},
            )

        return RecognitionResult(
            ok=True,
            message="Face recognized.",
            match=RecognitionMatch(student_id=str(roll_no), name=name or "Unknown", confidence=sim),
            face_count=face_count,
            metadata=meta,
        )

    def recognize_bytes(self, image_bytes: bytes, expected_roll: Optional[str] = None) -> RecognitionResult:
        if not image_bytes:
            return RecognitionResult(ok=False, message="Empty image payload.")
        np_arr = np.frombuffer(image_bytes, dtype=np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None:
            return RecognitionResult(ok=False, message="Invalid image data.")
        return self.recognize_bgr(frame, expected_roll=expected_roll)

    def generate_embedding_from_bytes(self, image_bytes: bytes) -> Tuple[Optional[np.ndarray], str]:
        if not image_bytes:
            return None, "Empty image payload."
        np_arr = np.frombuffer(image_bytes, dtype=np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None:
            return None, "Invalid image data."
        embedded = self.encoder.embed_largest_face(frame)
        if embedded is None:
            return None, "No face detected."
        return embedded.embedding, "ok"


_SERVICE: Optional[FaceRecognitionService] = None


def get_recognition_service() -> FaceRecognitionService:
    global _SERVICE
    if _SERVICE is None:
        _SERVICE = FaceRecognitionService(
            security=SecurityPipeline(
                enforce_liveness=ENFORCE_LIVENESS,
                enforce_antispoof=ENFORCE_ANTISPOOF,
                antispoof_min_score=ANTISPOOF_MIN_SCORE,
            )
        )
    return _SERVICE


def _decode_bgr(image_bytes: bytes) -> Optional[np.ndarray]:
    if not image_bytes:
        return None
    np_arr = np.frombuffer(image_bytes, dtype=np.uint8)
    return cv2.imdecode(np_arr, cv2.IMREAD_COLOR)


def recognize_from_image_bytes(
    image_bytes: bytes,
    expected_roll=None,
    extra_image_bytes: Optional[List[bytes]] = None,
) -> Dict[str, Any]:
    """Backward-compatible API used by the web app."""
    service = get_recognition_service()
    frames: List[np.ndarray] = []
    for payload in [image_bytes, *(extra_image_bytes or [])]:
        if not payload:
            continue
        frame = _decode_bgr(payload)
        if frame is not None:
            frames.append(frame)

    if not frames:
        return RecognitionResult(ok=False, message="Invalid image data.").to_dict()

    liv = service.security.validate_liveness_sequence(frames)
    if not liv.passed:
        return RecognitionResult(
            ok=False,
            message=liv.reason,
            metadata=service.security.as_metadata(liv),
        ).to_dict()

    result = service.recognize_bgr(frames[-1], expected_roll=expected_roll)
    return result.to_dict()


def start_recognition(expected_roll=None, subject="General"):
    """CLI webcam loop for attendance marking."""
    service = get_recognition_service()
    gallery = service._gallery()
    if gallery.embeddings.shape[0] == 0:
        print("No embeddings found. Run Train Model or POST /api/generate-embedding.")
        return

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Camera not accessible.")
        return

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        faces = service.encoder.embed_frame(frame)
        if not faces:
            cv2.imshow("Smart Attendance", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
            continue

        target = max(faces, key=lambda f: (f.box[2] - f.box[0]) * (f.box[3] - f.box[1]))
        roll_no, name, sim = service._best_match(target.embedding, gallery)

        if roll_no is not None and sim >= service.threshold:
            if expected_roll is None or str(roll_no) == str(expected_roll):
                mark_attendance(str(roll_no), name or "Unknown", subject=subject, status="Pending")
                label = f"{name} ({roll_no}) {sim:.2f}"
            else:
                label = f"Not Authorized ({sim:.2f})"
        else:
            label = f"Unknown ({sim:.2f})"

        x1, y1, x2, y2 = target.box
        cv2.putText(frame, label, (x1, max(0, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)
        cv2.imshow("Smart Attendance", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()


def invalidate_gallery_cache() -> None:
    invalidate_embedding_cache()

"""Face recognition services (deep learning embeddings).

Pipeline:
- detect face using MTCNN
- generate FaceNet embedding
- compare against stored embeddings using cosine similarity
"""

from __future__ import annotations

import time
from typing import Optional, Tuple

import cv2
import numpy as np

from config import COSINE_SIMILARITY_THRESHOLD, EMBEDDINGS_DB_PATH
from src.services.attendance_service import mark_attendance
from src.services.embedding_db import load_student_gallery
from src.services.facenet_mtcnn_service import batch_cosine_similarity, embed_largest_face_bgr


_GALLERY_CACHE = {"loaded_at": 0.0, "ttl_s": 10.0, "gallery": None}


def _get_gallery_cached():
    now = time.time()
    if _GALLERY_CACHE["gallery"] is None or (now - float(_GALLERY_CACHE["loaded_at"])) > float(_GALLERY_CACHE["ttl_s"]):
        _GALLERY_CACHE["gallery"] = load_student_gallery(EMBEDDINGS_DB_PATH)
        _GALLERY_CACHE["loaded_at"] = now
    return _GALLERY_CACHE["gallery"]


def _best_match(embedding: np.ndarray) -> Tuple[Optional[str], Optional[str], float]:
    gallery = _get_gallery_cached()
    if gallery.embeddings.shape[0] == 0:
        return None, None, 0.0

    sims = batch_cosine_similarity(embedding, gallery.embeddings)
    best_idx = int(np.argmax(sims))
    best_sim = float(sims[best_idx])
    return gallery.roll_nos[best_idx], gallery.names[best_idx], best_sim


def recognize_from_image_bytes(image_bytes: bytes, expected_roll=None):
    gallery = _get_gallery_cached()
    if gallery.embeddings.shape[0] == 0:
        return {"ok": False, "message": "No embeddings found. Ask teacher to build the embedding gallery (Train Model)."}

    np_arr = np.frombuffer(image_bytes, dtype=np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        return {"ok": False, "message": "Invalid image data."}

    detected = embed_largest_face_bgr(frame)
    if detected is None:
        return {"ok": False, "message": "No face detected. Face the camera, improve lighting, and move closer."}

    roll_no, name, sim = _best_match(detected.embedding)
    if roll_no is None:
        return {"ok": False, "message": "No enrolled students found in embeddings database."}

    if sim < float(COSINE_SIMILARITY_THRESHOLD):
        return {
            "ok": False,
            "message": f"Face not recognized (cosine similarity {sim:.3f}, need ≥ {COSINE_SIMILARITY_THRESHOLD}).",
            "confidence": float(sim),
        }

    if expected_roll is not None and str(roll_no) != str(expected_roll):
        return {
            "ok": False,
            "message": "Face does not match logged-in student. Use your own face.",
            "roll_no": str(roll_no),
            "confidence": float(sim),
        }

    return {"ok": True, "roll_no": str(roll_no), "name": name or "Unknown", "confidence": float(sim)}


def start_recognition(expected_roll=None, subject="General"):
    gallery = _get_gallery_cached()
    if gallery.embeddings.shape[0] == 0:
        print("No embeddings found. Ask teacher to build the embedding gallery (Train Model).")
        return

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Camera not accessible.")
        return

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        detected = embed_largest_face_bgr(frame)
        if detected is None:
            cv2.imshow("Smart Attendance", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
            continue

        x1, y1, x2, y2 = detected.box
        roll_no, name, sim = _best_match(detected.embedding)

        if roll_no is not None and sim >= float(COSINE_SIMILARITY_THRESHOLD):
            if expected_roll is None or str(roll_no) == str(expected_roll):
                mark_attendance(str(roll_no), name or "Unknown", subject=subject, status="Pending")
                label = f"{name} ({roll_no}) {sim:.2f}"
            else:
                label = f"Not Authorized ({sim:.2f})"
        else:
            label = f"Unknown ({sim:.2f})"

        cv2.putText(frame, label, (x1, max(0, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)

        cv2.imshow("Smart Attendance", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()

"""FastAPI routes for deep face recognition (MTCNN + FaceNet)."""

from __future__ import annotations

import base64
import os
from typing import Optional

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse

from config import DATASET_DIR, EMBEDDINGS_DIR, SAMPLES_REQUIRED
from src.services.attendance_service import mark_attendance
from src.services.auth_service import load_users
from src.services.embedding_service import get_embedding_store
from src.services.facenet_mtcnn_service import extract_largest_aligned_face_rgb
from src.services.recognition_service import recognize_from_image_bytes
from src.services.training_service import train_model
import cv2
import numpy as np

face_router = APIRouter(tags=["face-recognition"])


def _decode_image(image_data: str = "", image_file: Optional[UploadFile] = None) -> tuple[bytes, Optional[str]]:
    if image_file is not None:
        return b"", "Use image_data or image_file, not both."
    if image_data:
        if "," in image_data:
            _, encoded = image_data.split(",", 1)
        else:
            encoded = image_data
        try:
            return base64.b64decode(encoded), None
        except Exception:
            return b"", "Invalid base64 image payload."
    return b"", "Image is required."


async def _read_upload(image_file: Optional[UploadFile]) -> tuple[bytes, Optional[str]]:
    if image_file is None:
        return b"", "Image file is required."
    data = await image_file.read()
    if not data:
        return b"", "Uploaded image is empty."
    return data, None


@face_router.post("/register-face")
async def register_face(
    request: Request,
    student_id: str = Form(...),
    name: str = Form(""),
    image_data: str = Form(""),
    image_file: UploadFile = File(None),
):
    """Register a student face sample into the dataset folder (aligned crop)."""
    if image_file is not None:
        img_bytes, err = await _read_upload(image_file)
    else:
        img_bytes, err = _decode_image(image_data)
    if err:
        return JSONResponse({"ok": False, "message": err}, status_code=400)

    np_arr = np.frombuffer(img_bytes, dtype=np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        return JSONResponse({"ok": False, "message": "Invalid image data."}, status_code=400)

    aligned = extract_largest_aligned_face_rgb(frame)
    if aligned is None:
        return JSONResponse({"ok": False, "message": "No face detected."}, status_code=400)

    sid = str(student_id).strip()
    display_name = name.strip() or load_users().get(sid, {}).get("name", sid)
    safe_name = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in display_name).strip().replace(" ", "_")
    folder = os.path.join(DATASET_DIR, f"{sid}_{safe_name}")
    os.makedirs(folder, exist_ok=True)
    count = len([f for f in os.listdir(folder) if f.lower().endswith(".jpg")]) + 1
    out_path = os.path.join(folder, f"{sid}_{count}.jpg")
    cv2.imwrite(out_path, aligned[:, :, ::-1])

    return {
        "ok": True,
        "message": "Face sample registered.",
        "student_id": sid,
        "path": out_path,
        "sample_count": count,
        "required_samples": SAMPLES_REQUIRED,
    }


@face_router.post("/generate-embedding")
async def generate_embedding(request: Request, rebuild_all: bool = Form(False)):
    """Build embeddings from dataset images into ``data/embeddings/``."""
    _ = rebuild_all
    stats = train_model()
    ready = get_embedding_store().gallery_ready()
    return {
        "ok": ready,
        "message": "Embeddings generated." if ready else "No embeddings built. Add face samples first.",
        "stats": stats,
        "embeddings_dir": EMBEDDINGS_DIR,
    }


@face_router.post("/recognize-face")
async def recognize_face(
    request: Request,
    image_data: str = Form(""),
    image_file: UploadFile = File(None),
    expected_roll: str = Form(""),
):
    if image_file:
        img_bytes, err = await _read_upload(image_file)
    else:
        img_bytes, err = _decode_image(image_data)
    if err:
        return JSONResponse({"ok": False, "message": err}, status_code=400)

    expected = expected_roll.strip() or None
    result = recognize_from_image_bytes(img_bytes, expected_roll=expected)
    status = 200 if result.get("ok") else 400
    return JSONResponse(result, status_code=status)


@face_router.post("/mark-attendance")
async def mark_attendance_api(
    request: Request,
    image_data: str = Form(""),
    image_data_2: str = Form(""),
    image_data_3: str = Form(""),
    image_file: UploadFile = File(None),
    subject: str = Form("General"),
    expected_roll: str = Form(""),
):
    """Recognize face and write a pending attendance row."""
    if image_file:
        img_bytes, err = await _read_upload(image_file)
    else:
        img_bytes, err = _decode_image(image_data)
    if err:
        return JSONResponse({"ok": False, "message": err}, status_code=400)

    extra_bytes: list[bytes] = []
    for extra_data in (image_data_2, image_data_3):
        if not extra_data:
            continue
        chunk, chunk_err = _decode_image(extra_data)
        if chunk_err:
            return JSONResponse({"ok": False, "message": chunk_err}, status_code=400)
        extra_bytes.append(chunk)

    expected = expected_roll.strip() or None
    result = recognize_from_image_bytes(
        img_bytes, expected_roll=expected, extra_image_bytes=extra_bytes or None
    )
    if not result.get("ok"):
        return JSONResponse(result, status_code=400)

    roll_key = str(result["roll_no"])
    users = load_users()
    display_name = users.get(roll_key, {}).get("name") or result.get("name") or roll_key
    marked = mark_attendance(roll_key, display_name, subject=subject.strip() or "General", status="Pending")
    if not marked:
        return JSONResponse({"ok": False, "message": "Duplicate attendance blocked for 1 hour in this subject."}, status_code=409)

    return {
        "ok": True,
        "message": f"Attendance marked for {display_name} (Pending confirmation).",
        "roll_no": roll_key,
        "name": display_name,
        "confidence": result.get("confidence"),
    }

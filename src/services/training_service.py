"""Embedding "training" services.

For deep recognition we don't train a classifier; we build a gallery of FaceNet embeddings
from each student's captured samples and store it in SQLite.
"""

from __future__ import annotations

import os
from typing import Dict, List, Tuple

import cv2
import numpy as np

from config import DATASET_DIR, EMBEDDINGS_DB_PATH
from src.services.embedding_db import init_db, insert_sample_embedding, upsert_student_embedding
from src.services.facenet_mtcnn_service import embed_largest_face_bgr


def _safe_parse_roll(folder_name: str) -> Tuple[str, str]:
    if "_" not in folder_name:
        return "", ""
    roll, name = folder_name.split("_", 1)
    roll = str(roll).strip()
    name = str(name).strip() or roll
    if not roll:
        return "", ""
    return roll, name


def train_model():
    """Build embedding gallery DB from `data/Dataset/<roll>_<name>/*.jpg`."""

    if not os.path.exists(DATASET_DIR):
        print("Dataset folder missing.")
        return

    init_db(EMBEDDINGS_DB_PATH)

    # Collect embeddings per student, then store centroid (mean) for fast matching.
    per_student: Dict[str, List[np.ndarray]] = {}
    per_student_name: Dict[str, str] = {}

    folders = [f for f in os.listdir(DATASET_DIR) if os.path.isdir(os.path.join(DATASET_DIR, f))]
    if not folders:
        print("No student folders found in dataset.")
        return

    total_samples = 0
    used_samples = 0

    for folder in folders:
        roll, name = _safe_parse_roll(folder)
        if not roll:
            continue
        folder_path = os.path.join(DATASET_DIR, folder)
        per_student_name[roll] = name

        for img_file in os.listdir(folder_path):
            if not img_file.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            img_path = os.path.join(folder_path, img_file)
            total_samples += 1
            frame = cv2.imread(img_path, cv2.IMREAD_COLOR)
            if frame is None:
                continue

            detected = embed_largest_face_bgr(frame)
            if detected is None:
                continue

            used_samples += 1
            per_student.setdefault(roll, []).append(detected.embedding)
            insert_sample_embedding(roll, name, detected.embedding, source_path=img_path, db_path=EMBEDDINGS_DB_PATH)

    if not per_student:
        print("No usable face samples found. Re-capture samples with clear face and lighting.")
        return

    for roll, embs in per_student.items():
        name = per_student_name.get(roll, roll)
        mat = np.vstack([e.reshape(1, -1) for e in embs]).astype(np.float32, copy=False)
        centroid = mat.mean(axis=0).astype(np.float32, copy=False)
        # Normalize so cosine similarity is stable
        centroid = centroid / (np.linalg.norm(centroid) + 1e-12)
        upsert_student_embedding(roll, name, centroid, db_path=EMBEDDINGS_DB_PATH)

    print(f"Embedding gallery built: {len(per_student)} students, {used_samples}/{total_samples} samples used.")

"""Build FaceNet embedding gallery from dataset face samples."""

from __future__ import annotations

import os
from typing import Dict, List, Tuple

import cv2
import numpy as np

from config import DATASET_DIR, EMBEDDINGS_DB_PATH, EMBEDDINGS_DIR, MAX_TRAINING_SAMPLES_PER_STUDENT
from src.services.embedding_db import init_db, insert_sample_embedding, upsert_student_embedding
from src.services.embedding_service import get_embedding_store, invalidate_embedding_cache
from src.services.facenet_service import FaceNetEncoder, l2_normalize
from src.services.recognition_service import invalidate_gallery_cache


def _safe_parse_roll(folder_name: str) -> Tuple[str, str]:
    if "_" not in folder_name:
        return "", ""
    roll, name = folder_name.split("_", 1)
    roll = str(roll).strip()
    name = str(name).strip() or roll
    return (roll, name) if roll else ("", "")


def train_model() -> Dict[str, int]:
    """Generate embeddings for every student image and persist to ``data/embeddings/``."""
    stats = {"students": 0, "total_samples": 0, "used_samples": 0}

    if not os.path.exists(DATASET_DIR):
        print("Dataset folder missing.")
        return stats

    store = get_embedding_store()
    migrated = store.migrate_from_sqlite(EMBEDDINGS_DB_PATH)
    if migrated:
        print(f"Migrated {migrated} legacy SQLite embeddings to {EMBEDDINGS_DIR}.")

    init_db(EMBEDDINGS_DB_PATH)
    encoder = FaceNetEncoder.shared()
    per_student: Dict[str, List[np.ndarray]] = {}
    per_student_name: Dict[str, str] = {}

    folders = [f for f in os.listdir(DATASET_DIR) if os.path.isdir(os.path.join(DATASET_DIR, f))]
    if not folders:
        print("No student folders found in dataset.")
        return stats

    for folder in folders:
        roll, name = _safe_parse_roll(folder)
        if not roll:
            continue
        folder_path = os.path.join(DATASET_DIR, folder)
        per_student_name[roll] = name
        used_for_student = 0

        for img_file in sorted(os.listdir(folder_path)):
            if not img_file.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            if used_for_student >= int(MAX_TRAINING_SAMPLES_PER_STUDENT):
                break
            img_path = os.path.join(folder_path, img_file)
            stats["total_samples"] += 1
            frame = cv2.imread(img_path, cv2.IMREAD_COLOR)
            if frame is None:
                continue

            embedded = encoder.embed_largest_face(frame)
            if embedded is None:
                continue

            stats["used_samples"] += 1
            used_for_student += 1
            per_student.setdefault(roll, []).append(embedded.embedding)
            store.save_sample(roll, name, embedded.embedding, source_path=img_path)
            insert_sample_embedding(roll, name, embedded.embedding, source_path=img_path, db_path=EMBEDDINGS_DB_PATH)

    if not per_student:
        print("No usable face samples found. Re-capture samples with clear face and lighting.")
        return stats

    for roll, embs in per_student.items():
        name = per_student_name.get(roll, roll)
        mat = np.vstack([e.reshape(1, -1) for e in embs]).astype(np.float32, copy=False)
        centroid = l2_normalize(mat.mean(axis=0))
        store.save_student(roll, name, centroid)
        upsert_student_embedding(roll, name, centroid, db_path=EMBEDDINGS_DB_PATH)
        stats["students"] += 1

    invalidate_embedding_cache()
    invalidate_gallery_cache()
    print(
        f"Embedding gallery built: {stats['students']} students, "
        f"{stats['used_samples']}/{stats['total_samples']} samples → {EMBEDDINGS_DIR}"
    )
    return stats

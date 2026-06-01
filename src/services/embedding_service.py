"""Embedding persistence in ``data/embeddings/`` (JSON) with in-memory cache."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

import numpy as np

from config import EMBEDDINGS_DIR, EMBEDDINGS_SAMPLES_DIR
from src.services.facenet_service import l2_normalize


@dataclass(frozen=True)
class StudentEmbeddingRecord:
    student_id: str
    name: str
    embedding: np.ndarray


@dataclass(frozen=True)
class EmbeddingGallery:
    """In-memory gallery for cosine matching."""

    roll_nos: List[str]
    names: List[str]
    embeddings: np.ndarray  # (N, 512)


class EmbeddingStore:
    """JSON-backed store: ``data/embeddings/<student_id>.json``."""

    def __init__(self, base_dir: str = EMBEDDINGS_DIR, samples_dir: str = EMBEDDINGS_SAMPLES_DIR) -> None:
        self.base_dir = base_dir
        self.samples_dir = samples_dir
        self._cache: Optional[EmbeddingGallery] = None
        self._cache_loaded_at: float = 0.0
        self.cache_ttl_s = 10.0
        os.makedirs(self.base_dir, exist_ok=True)
        os.makedirs(self.samples_dir, exist_ok=True)

    def _student_path(self, student_id: str) -> str:
        safe_id = "".join(c for c in str(student_id).strip() if c.isalnum() or c in ("-", "_"))
        return os.path.join(self.base_dir, f"{safe_id}.json")

    def _sample_path(self, student_id: str, sample_name: str) -> str:
        folder = os.path.join(self.samples_dir, str(student_id).strip())
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, sample_name)

    @staticmethod
    def _record_to_json(student_id: str, name: str, embedding: np.ndarray) -> dict:
        vec = l2_normalize(embedding)
        return {
            "student_id": str(student_id),
            "name": str(name),
            "embedding": vec.tolist(),
            "dim": int(vec.size),
            "updated_at": datetime.now().isoformat(timespec="seconds"),
        }

    @staticmethod
    def _json_to_record(payload: dict) -> Optional[StudentEmbeddingRecord]:
        try:
            student_id = str(payload.get("student_id", "")).strip()
            name = str(payload.get("name", student_id)).strip()
            raw = payload.get("embedding")
            if not student_id or raw is None:
                return None
            vec = np.asarray(raw, dtype=np.float32).reshape(-1)
            if vec.size == 0 or not np.isfinite(vec).all():
                return None
            return StudentEmbeddingRecord(
                student_id=student_id,
                name=name,
                embedding=l2_normalize(vec),
            )
        except (TypeError, ValueError):
            return None

    def save_student(self, student_id: str, name: str, embedding: np.ndarray) -> None:
        path = self._student_path(student_id)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self._record_to_json(student_id, name, embedding), fh, indent=2)
        self.invalidate_cache()

    def save_sample(self, student_id: str, name: str, embedding: np.ndarray, source_path: str = "") -> str:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        fname = f"{student_id}_{stamp}.json"
        path = self._sample_path(student_id, fname)
        payload = self._record_to_json(student_id, name, embedding)
        payload["source_path"] = source_path
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        return path

    def load_student(self, student_id: str) -> Optional[StudentEmbeddingRecord]:
        path = self._student_path(student_id)
        if not os.path.isfile(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return self._json_to_record(json.load(fh))
        except (json.JSONDecodeError, OSError):
            return None

    def delete_student(self, student_id: str) -> None:
        path = self._student_path(student_id)
        if os.path.isfile(path):
            os.remove(path)
        sample_folder = os.path.join(self.samples_dir, str(student_id).strip())
        if os.path.isdir(sample_folder):
            for fname in os.listdir(sample_folder):
                try:
                    os.remove(os.path.join(sample_folder, fname))
                except OSError:
                    pass
            try:
                os.rmdir(sample_folder)
            except OSError:
                pass
        self.invalidate_cache()

    def list_student_ids(self) -> List[str]:
        if not os.path.isdir(self.base_dir):
            return []
        ids: List[str] = []
        for fname in os.listdir(self.base_dir):
            if fname.endswith(".json") and fname != "index.json":
                ids.append(fname[:-5])
        return sorted(ids)

    def load_all_records(self) -> List[StudentEmbeddingRecord]:
        records: List[StudentEmbeddingRecord] = []
        for student_id in self.list_student_ids():
            rec = self.load_student(student_id)
            if rec is not None:
                records.append(rec)
        return records

    def load_gallery(self, force_reload: bool = False) -> EmbeddingGallery:
        now = time.time()
        if (
            not force_reload
            and self._cache is not None
            and (now - self._cache_loaded_at) < self.cache_ttl_s
        ):
            return self._cache

        records = self.load_all_records()
        if not records:
            gallery = EmbeddingGallery(roll_nos=[], names=[], embeddings=np.zeros((0, 512), dtype=np.float32))
        else:
            roll_nos = [r.student_id for r in records]
            names = [r.name for r in records]
            emb = np.vstack([r.embedding.reshape(1, -1) for r in records]).astype(np.float32, copy=False)
            gallery = EmbeddingGallery(roll_nos=roll_nos, names=names, embeddings=emb)

        self._cache = gallery
        self._cache_loaded_at = now
        return gallery

    def invalidate_cache(self) -> None:
        self._cache = None
        self._cache_loaded_at = 0.0

    def gallery_ready(self) -> bool:
        return self.load_gallery().embeddings.shape[0] > 0

    def migrate_from_sqlite(self, sqlite_path: str) -> int:
        """One-time import from legacy SQLite gallery."""
        if not os.path.isfile(sqlite_path):
            return 0
        try:
            from src.services.embedding_db import load_student_gallery as load_sqlite_gallery
        except ImportError:
            return 0

        gallery = load_sqlite_gallery(sqlite_path)
        if gallery.embeddings.shape[0] == 0:
            return 0

        count = 0
        for roll, name, vec in zip(gallery.roll_nos, gallery.names, gallery.embeddings):
            self.save_student(roll, name, vec)
            count += 1
        return count


_STORE: Optional[EmbeddingStore] = None


def get_embedding_store() -> EmbeddingStore:
    global _STORE
    if _STORE is None:
        _STORE = EmbeddingStore()
    return _STORE


def load_student_gallery(force_reload: bool = False) -> EmbeddingGallery:
    return get_embedding_store().load_gallery(force_reload=force_reload)


def invalidate_embedding_cache() -> None:
    get_embedding_store().invalidate_cache()

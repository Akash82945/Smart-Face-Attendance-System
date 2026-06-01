"""Legacy SQLite embedding store (mirrors JSON gallery for compatibility)."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

import numpy as np

from config import EMBEDDINGS_DB_PATH


def _connect(db_path: str = EMBEDDINGS_DB_PATH) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn


def init_db(db_path: str = EMBEDDINGS_DB_PATH) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS student_embeddings (
                roll_no TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                embedding BLOB NOT NULL,
                dim INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sample_embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT NOT NULL,
                name TEXT NOT NULL,
                embedding BLOB NOT NULL,
                dim INTEGER NOT NULL,
                source_path TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sample_roll ON sample_embeddings(roll_no);")


def _to_blob(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).reshape(-1).tobytes()


def _from_blob(blob: bytes, dim: int) -> np.ndarray:
    v = np.frombuffer(blob, dtype=np.float32)
    if dim and v.size != dim:
        v = v[:dim]
    return v.astype(np.float32, copy=False)


def upsert_student_embedding(
    roll_no: str,
    name: str,
    embedding: np.ndarray,
    db_path: str = EMBEDDINGS_DB_PATH,
) -> None:
    init_db(db_path)
    now = datetime.now().isoformat(timespec="seconds")
    emb = np.asarray(embedding, dtype=np.float32).reshape(-1)
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO student_embeddings(roll_no, name, embedding, dim, updated_at)
            VALUES(?, ?, ?, ?, ?)
            ON CONFLICT(roll_no) DO UPDATE SET
              name=excluded.name,
              embedding=excluded.embedding,
              dim=excluded.dim,
              updated_at=excluded.updated_at;
            """,
            (str(roll_no), str(name), _to_blob(emb), int(emb.size), now),
        )


def insert_sample_embedding(
    roll_no: str,
    name: str,
    embedding: np.ndarray,
    source_path: Optional[str] = None,
    db_path: str = EMBEDDINGS_DB_PATH,
) -> None:
    init_db(db_path)
    now = datetime.now().isoformat(timespec="seconds")
    emb = np.asarray(embedding, dtype=np.float32).reshape(-1)
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO sample_embeddings(roll_no, name, embedding, dim, source_path, created_at)
            VALUES(?, ?, ?, ?, ?, ?);
            """,
            (str(roll_no), str(name), _to_blob(emb), int(emb.size), source_path, now),
        )


@dataclass(frozen=True)
class EmbeddingGallery:
    roll_nos: List[str]
    names: List[str]
    embeddings: np.ndarray


def load_student_gallery(db_path: str = EMBEDDINGS_DB_PATH) -> EmbeddingGallery:
    """Load gallery from JSON store first, then SQLite fallback."""
    from src.services.embedding_service import get_embedding_store

    store = get_embedding_store()
    json_gallery = store.load_gallery()
    if json_gallery.embeddings.shape[0] > 0:
        return json_gallery

    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT roll_no, name, embedding, dim FROM student_embeddings ORDER BY roll_no ASC;"
        ).fetchall()

    roll_nos: List[str] = []
    names: List[str] = []
    vecs: List[np.ndarray] = []
    for roll_no, name, blob, dim in rows:
        roll_nos.append(str(roll_no))
        names.append(str(name))
        vecs.append(_from_blob(blob, int(dim)))

    if not vecs:
        return EmbeddingGallery(roll_nos=[], names=[], embeddings=np.zeros((0, 512), dtype=np.float32))

    dim = int(vecs[0].size)
    emb = np.vstack([v.reshape(1, dim) for v in vecs]).astype(np.float32, copy=False)
    return EmbeddingGallery(roll_nos=roll_nos, names=names, embeddings=emb)


def delete_student_embeddings(roll_no: str, db_path: str = EMBEDDINGS_DB_PATH) -> None:
    from src.services.embedding_service import get_embedding_store

    get_embedding_store().delete_student(roll_no)
    init_db(db_path)
    key = str(roll_no).strip()
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM student_embeddings WHERE roll_no = ?;", (key,))
        conn.execute("DELETE FROM sample_embeddings WHERE roll_no = ?;", (key,))

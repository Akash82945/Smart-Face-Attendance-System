from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import cv2
import numpy as np

from config import COSINE_SIMILARITY_THRESHOLD
from src.services.attendance_service import mark_attendance
from src.services.embedding_service import EmbeddingGallery, load_student_gallery
from src.services.facenet_mtcnn_service import batch_cosine_similarity, detect_and_embed_bgr


@dataclass
class TrackState:
    roll_no: str
    name: str
    sim: float
    last_seen_ts: float
    last_mark_ts: float
    last_mark_result: str  # "marked" | "duplicate" | "failed"


def _draw_label(
    frame: np.ndarray,
    box: Tuple[int, int, int, int],
    label: str,
    color: Tuple[int, int, int],
) -> None:
    x1, y1, x2, y2 = box
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
    y = max(0, y1 - 10)
    cv2.putText(frame, label, (x1, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)


def _best_match(gallery: EmbeddingGallery, embedding: np.ndarray) -> Tuple[Optional[str], Optional[str], float]:
    if gallery.embeddings.shape[0] == 0:
        return None, None, 0.0
    sims = batch_cosine_similarity(embedding, gallery.embeddings)
    best_idx = int(np.argmax(sims))
    best_sim = float(sims[best_idx])
    return gallery.roll_nos[best_idx], gallery.names[best_idx], best_sim


def _load_gallery_or_exit() -> EmbeddingGallery:
    gallery = load_student_gallery()
    if gallery.embeddings.shape[0] == 0:
        raise SystemExit(
            "No embeddings found. First build the embedding gallery (Train Model in admin/teacher)."
        )
    return gallery


def main() -> None:
    parser = argparse.ArgumentParser(description="Real-time camera attendance (OpenCV + MTCNN + FaceNet).")
    parser.add_argument("--camera", type=int, default=0, help="Webcam index (usually 0).")
    parser.add_argument("--subject", default="General", help="Subject name stored in attendance log.")
    parser.add_argument("--min-sim", type=float, default=float(COSINE_SIMILARITY_THRESHOLD), help="Min cosine similarity.")
    parser.add_argument("--every", type=int, default=2, help="Run face detection/embedding every N frames.")
    parser.add_argument(
        "--cooldown",
        type=int,
        default=20,
        help="Seconds to wait before attempting to mark the same student again (UI + spam control).",
    )
    parser.add_argument(
        "--reload-gallery",
        type=int,
        default=0,
        help="Reload embedding gallery every N seconds (0 disables). Useful after retraining.",
    )
    args = parser.parse_args()

    gallery = _load_gallery_or_exit()
    last_gallery_load = time.time()

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise SystemExit("Camera not accessible.")

    frame_i = 0
    tracks: Dict[str, TrackState] = {}  # roll_no -> state
    unknown_last_ts = 0.0

    # For small on-screen stats
    fps_t0 = time.time()
    fps_frames = 0
    fps = 0.0

    while True:
        ok, frame = cap.read()
        if not ok or frame is None:
            continue

        now = time.time()

        # Optional periodic reload (lets you retrain without restarting camera)
        if int(args.reload_gallery) > 0 and (now - last_gallery_load) >= float(args.reload_gallery):
            gallery = _load_gallery_or_exit()
            last_gallery_load = now

        faces = []
        if frame_i % max(1, int(args.every)) == 0:
            faces = detect_and_embed_bgr(frame)

        # Draw detections and mark attendance
        for f in faces:
            roll_no, name, sim = _best_match(gallery, f.embedding)
            x1, y1, x2, y2 = f.box

            if roll_no is None or name is None:
                _draw_label(frame, (x1, y1, x2, y2), "No gallery", (0, 0, 255))
                continue

            if sim >= float(args.min_sim):
                state = tracks.get(roll_no)
                if state is None:
                    state = TrackState(
                        roll_no=str(roll_no),
                        name=str(name),
                        sim=float(sim),
                        last_seen_ts=now,
                        last_mark_ts=0.0,
                        last_mark_result="failed",
                    )
                    tracks[roll_no] = state

                state.name = str(name)
                state.sim = float(sim)
                state.last_seen_ts = now

                # Try to mark attendance only if cooldown passed.
                mark_msg = ""
                if (now - float(state.last_mark_ts)) >= float(args.cooldown):
                    # mark_attendance() already prevents duplicates within 1 hour for same subject
                    did_mark = mark_attendance(str(roll_no), str(name), subject=args.subject, status="Pending")
                    state.last_mark_ts = now
                    if did_mark:
                        state.last_mark_result = "marked"
                        mark_msg = "Marked"
                    else:
                        state.last_mark_result = "duplicate"
                        mark_msg = "Duplicate"
                else:
                    if state.last_mark_result == "marked":
                        mark_msg = "Marked"
                    elif state.last_mark_result == "duplicate":
                        mark_msg = "Duplicate"

                color = (0, 255, 0) if state.last_mark_result == "marked" else (0, 200, 255)
                label = f"{name} ({roll_no})  sim={sim:.2f}"
                if mark_msg:
                    label = f"{label}  [{mark_msg}]"
                _draw_label(frame, (x1, y1, x2, y2), label, color)
            else:
                # Unknown face
                unknown_last_ts = now
                _draw_label(frame, (x1, y1, x2, y2), f"Unknown  sim={sim:.2f}", (0, 0, 255))

        # FPS counter
        fps_frames += 1
        if (now - fps_t0) >= 1.0:
            fps = fps_frames / max(1e-6, (now - fps_t0))
            fps_frames = 0
            fps_t0 = now

        # Header overlay
        header = f"Subject: {args.subject} | Students: {len(gallery.roll_nos)} | min-sim: {float(args.min_sim):.2f} | FPS: {fps:.1f}"
        cv2.putText(frame, header, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (30, 30, 30), 3, cv2.LINE_AA)
        cv2.putText(frame, header, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 1, cv2.LINE_AA)

        cv2.imshow("Attendance Camera (press q to quit)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

        frame_i += 1

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()


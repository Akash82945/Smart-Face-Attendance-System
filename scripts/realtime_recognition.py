from __future__ import annotations

import argparse
import time

import cv2
import numpy as np

from config import COSINE_SIMILARITY_THRESHOLD
from src.services.attendance_service import mark_attendance
from src.services.embedding_service import load_student_gallery
from src.services.facenet_mtcnn_service import batch_cosine_similarity, detect_and_embed_bgr


def main():
    parser = argparse.ArgumentParser(description="Real-time deep face recognition (MTCNN + FaceNet).")
    parser.add_argument("--subject", default="General")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--min-sim", type=float, default=float(COSINE_SIMILARITY_THRESHOLD))
    parser.add_argument("--every", type=int, default=2, help="Run embedding every N frames.")
    args = parser.parse_args()

    gallery = load_student_gallery()
    if gallery.embeddings.shape[0] == 0:
        raise SystemExit("No embeddings found. Run: python scripts/generate_embeddings.py")

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise SystemExit("Camera not accessible.")

    frame_i = 0
    last_seen = {}  # roll_no -> last_mark_ts
    cooldown_s = 20

    while True:
        ok, frame = cap.read()
        if not ok:
            continue

        faces = []
        if frame_i % max(1, int(args.every)) == 0:
            faces = detect_and_embed_bgr(frame)

        # Draw all detections (if any). For responsiveness, we only compute embeddings every N frames.
        for f in faces:
            sims = batch_cosine_similarity(f.embedding, gallery.embeddings)
            best_idx = int(np.argmax(sims))
            best_sim = float(sims[best_idx])
            roll_no = gallery.roll_nos[best_idx]
            name = gallery.names[best_idx]

            x1, y1, x2, y2 = f.box
            if best_sim >= float(args.min_sim):
                label = f"{name} ({roll_no}) {best_sim:.2f}"
                now = time.time()
                if (now - float(last_seen.get(roll_no, 0.0))) >= cooldown_s:
                    mark_attendance(str(roll_no), name, subject=args.subject, status="Pending")
                    last_seen[roll_no] = now
                color = (0, 255, 0)
            else:
                label = f"Unknown {best_sim:.2f}"
                color = (0, 0, 255)

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            cv2.putText(frame, label, (x1, max(0, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

        cv2.imshow("Real-time Face Recognition (q to quit)", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

        frame_i += 1

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()


"""Dataset collection services."""

import os

import cv2

from config import DATASET_DIR, SAMPLES_REQUIRED
from src.services.facenet_mtcnn_service import extract_largest_aligned_face_rgb


def collect_dataset(name, roll_no):
    os.makedirs(DATASET_DIR, exist_ok=True)
    student_folder = os.path.join(DATASET_DIR, f"{roll_no}_{name}")
    os.makedirs(student_folder, exist_ok=True)

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Camera not accessible.")
        return

    count = 0
    print("Press 'q' to stop early")

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        aligned = extract_largest_aligned_face_rgb(frame)
        if aligned is not None:
            count += 1
            # Save RGB crop as BGR JPG for OpenCV compatibility
            bgr = aligned[:, :, ::-1]
            cv2.imwrite(os.path.join(student_folder, f"{roll_no}_{count}.jpg"), bgr)

        cv2.imshow("Dataset Collection", frame)
        if cv2.waitKey(1) & 0xFF == ord("q") or count >= SAMPLES_REQUIRED:
            break

    cap.release()
    cv2.destroyAllWindows()
    print(f"Collected {count} samples.")

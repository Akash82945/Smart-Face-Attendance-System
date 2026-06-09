"""Liveness (multi-frame motion) and lightweight anti-spoof checks for attendance marking."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from config import (
    ANTISPOOF_MIN_SCORE,
    ENFORCE_ANTISPOOF,
    ENFORCE_LIVENESS,
    LIVENESS_MAX_FACE_SHIFT_PX,
    LIVENESS_MIN_FACE_SHIFT_PX,
    LIVENESS_MIN_FRAME_DIFF,
    LIVENESS_MIN_FRAMES,
)


@dataclass
class SecurityCheckResult:
    passed: bool
    score: float
    reason: str = ""


def _crop_face(frame_bgr: np.ndarray, face_box: Optional[tuple], padding: float = 0.12) -> np.ndarray:
    if frame_bgr is None or frame_bgr.size == 0:
        return frame_bgr
    h, w = frame_bgr.shape[:2]
    if not face_box:
        return frame_bgr
    x1, y1, x2, y2 = [int(v) for v in face_box]
    bw, bh = max(1, x2 - x1), max(1, y2 - y1)
    pad_x = int(bw * padding)
    pad_y = int(bh * padding)
    x1 = max(0, x1 - pad_x)
    y1 = max(0, y1 - pad_y)
    x2 = min(w, x2 + pad_x)
    y2 = min(h, y2 + pad_y)
    crop = frame_bgr[y1:y2, x1:x2]
    return crop if crop.size else frame_bgr


class AntiSpoofingGuard:
    """Texture / frequency heuristics on the face crop (blocks many flat photos on screens)."""

    def __init__(self, min_score: float = ANTISPOOF_MIN_SCORE) -> None:
        self.min_score = float(min_score)

    def score_face(self, face_bgr: np.ndarray) -> float:
        if face_bgr is None or face_bgr.size == 0:
            return 0.0
        gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, (128, 128), interpolation=cv2.INTER_AREA)

        lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        lap_score = min(1.0, lap_var / 100.0)

        spectrum = np.fft.fft2(gray.astype(np.float32))
        mag = np.abs(np.fft.fftshift(spectrum))
        hh, ww = gray.shape
        cy, cx = hh // 2, ww // 2
        yy, xx = np.ogrid[:hh, :ww]
        dist = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
        low_e = float(mag[dist <= 10].mean()) + 1e-6
        ring_e = float(mag[(dist > 10) & (dist <= min(cy, cx))].mean()) + 1e-6
        hf_score = min(1.0, max(0.0, (ring_e / low_e - 0.75) / 1.5))

        hsv = cv2.cvtColor(cv2.resize(face_bgr, (128, 128)), cv2.COLOR_BGR2HSV)
        sat_std = float(hsv[:, :, 1].std())
        sat_score = min(1.0, sat_std / 42.0)

        bright_ratio = float((hsv[:, :, 2] > 245).sum()) / hsv[:, :, 2].size
        glare_penalty = max(0.35, 1.0 - bright_ratio * 6.0)

        score = (0.38 * lap_score + 0.37 * hf_score + 0.25 * sat_score) * glare_penalty
        return float(np.clip(score, 0.0, 1.0))

    def verify(self, frame_bgr: np.ndarray, face_box: Optional[tuple] = None) -> SecurityCheckResult:
        face = _crop_face(frame_bgr, face_box)
        score = self.score_face(face)
        if score >= self.min_score:
            return SecurityCheckResult(passed=True, score=score, reason="antispoof_ok")
        return SecurityCheckResult(
            passed=False,
            score=score,
            reason=(
                f"Possible photo/screen detected (anti-spoof score {score:.2f} < {self.min_score:.2f}). "
                "Use your live face in good lighting, not a phone photo."
            ),
        )


class LivenessDetector:
    """Requires several frames with small natural head movement (not a static printed photo)."""

    def __init__(
        self,
        min_frames: int = LIVENESS_MIN_FRAMES,
        min_shift_px: float = LIVENESS_MIN_FACE_SHIFT_PX,
        max_shift_px: float = LIVENESS_MAX_FACE_SHIFT_PX,
        min_frame_diff: float = LIVENESS_MIN_FRAME_DIFF,
    ) -> None:
        self.min_frames = int(min_frames)
        self.min_shift_px = float(min_shift_px)
        self.max_shift_px = float(max_shift_px)
        self.min_frame_diff = float(min_frame_diff)
        self._cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )

    def _face_centroid(self, frame_bgr: np.ndarray) -> Optional[Tuple[float, float]]:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        faces = self._cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(72, 72))
        if len(faces) == 0:
            return None
        x, y, w, h = max(faces, key=lambda f: int(f[2]) * int(f[3]))
        return (float(x) + w / 2.0, float(y) + h / 2.0)

    @staticmethod
    def _frame_change(a_bgr: np.ndarray, b_bgr: np.ndarray) -> float:
        a = cv2.cvtColor(cv2.resize(a_bgr, (160, 120)), cv2.COLOR_BGR2GRAY)
        b = cv2.cvtColor(cv2.resize(b_bgr, (160, 120)), cv2.COLOR_BGR2GRAY)
        return float(cv2.absdiff(a, b).mean())

    def check_sequence(self, frames_bgr: Sequence[np.ndarray]) -> SecurityCheckResult:
        if len(frames_bgr) < self.min_frames:
            return SecurityCheckResult(
                passed=False,
                score=0.0,
                reason=(
                    f"Liveness needs {self.min_frames} live camera frames. "
                    "Update the page (Ctrl+F5) and mark attendance again."
                ),
            )

        centroids: List[Tuple[float, float]] = []
        for idx, frame in enumerate(frames_bgr):
            c = self._face_centroid(frame)
            if c is None:
                return SecurityCheckResult(
                    passed=False,
                    score=0.0,
                    reason=f"Face not visible in liveness frame {idx + 1}. Center your face and retry.",
                )
            centroids.append(c)

        max_pair_diff = 0.0
        for i in range(1, len(frames_bgr)):
            max_pair_diff = max(max_pair_diff, self._frame_change(frames_bgr[i - 1], frames_bgr[i]))
        if max_pair_diff < self.min_frame_diff:
            return SecurityCheckResult(
                passed=False,
                score=max_pair_diff,
                reason="No live motion detected. Do not use a still photo — look at the camera and blink slightly.",
            )

        shift = math.hypot(centroids[-1][0] - centroids[0][0], centroids[-1][1] - centroids[0][1])
        if shift < self.min_shift_px:
            return SecurityCheckResult(
                passed=False,
                score=shift,
                reason="Please move your head slightly left/right while marking (liveness check).",
            )
        if shift > self.max_shift_px:
            return SecurityCheckResult(
                passed=False,
                score=shift,
                reason="Too much movement. Hold your face steady in the frame and retry.",
            )

        motion_score = min(1.0, shift / max(self.min_shift_px * 3.0, 1.0))
        return SecurityCheckResult(passed=True, score=motion_score, reason="liveness_ok")

    def check(self, frame_bgr: np.ndarray, face_box: Optional[tuple] = None) -> SecurityCheckResult:
        _ = face_box
        return self.check_sequence([frame_bgr])


class SecurityPipeline:
    """Runs optional checks before accepting a recognition match."""

    def __init__(
        self,
        enforce_liveness: bool = ENFORCE_LIVENESS,
        enforce_antispoof: bool = ENFORCE_ANTISPOOF,
        antispoof_min_score: float = ANTISPOOF_MIN_SCORE,
    ) -> None:
        self.enforce_liveness = enforce_liveness
        self.enforce_antispoof = enforce_antispoof
        self.liveness = LivenessDetector()
        self.antispoof = AntiSpoofingGuard(min_score=antispoof_min_score)

    def validate_liveness_sequence(self, frames_bgr: Sequence[np.ndarray]) -> SecurityCheckResult:
        if not self.enforce_liveness:
            return SecurityCheckResult(passed=True, score=1.0, reason="liveness_not_enforced")
        return self.liveness.check_sequence(frames_bgr)

    def validate_frame(self, frame_bgr: np.ndarray, face_box: Optional[tuple] = None) -> SecurityCheckResult:
        if self.enforce_antispoof:
            result = self.antispoof.verify(frame_bgr, face_box)
            if not result.passed:
                return result
        return SecurityCheckResult(passed=True, score=1.0, reason="security_ok")

    def as_metadata(self, result: SecurityCheckResult) -> Dict[str, Any]:
        return {
            "security_passed": result.passed,
            "security_score": result.score,
            "security_reason": result.reason,
        }

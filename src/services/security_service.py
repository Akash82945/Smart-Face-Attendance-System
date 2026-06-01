"""Security hooks: liveness placeholder and anti-spoofing extension points."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import numpy as np


@dataclass
class SecurityCheckResult:
    passed: bool
    score: float
    reason: str = ""


class LivenessDetector:
    """Placeholder for future blink / motion / depth liveness checks."""

    def check(self, frame_bgr: np.ndarray, face_box: Optional[tuple] = None) -> SecurityCheckResult:
        # Hook: integrate challenge-response, IR camera, or ONNX anti-spoof model here.
        _ = frame_bgr, face_box
        return SecurityCheckResult(passed=True, score=1.0, reason="liveness_not_enforced")


class AntiSpoofingGuard:
    """Placeholder for texture / frequency anti-spoofing models."""

    def verify(self, frame_bgr: np.ndarray, face_box: Optional[tuple] = None) -> SecurityCheckResult:
        _ = frame_bgr, face_box
        return SecurityCheckResult(passed=True, score=1.0, reason="antispoof_not_enforced")


class SecurityPipeline:
    """Runs optional checks before accepting a recognition match."""

    def __init__(self, enforce_liveness: bool = False, enforce_antispoof: bool = False) -> None:
        self.enforce_liveness = enforce_liveness
        self.enforce_antispoof = enforce_antispoof
        self.liveness = LivenessDetector()
        self.antispoof = AntiSpoofingGuard()

    def validate_frame(self, frame_bgr: np.ndarray, face_box: Optional[tuple] = None) -> SecurityCheckResult:
        if self.enforce_liveness:
            result = self.liveness.check(frame_bgr, face_box)
            if not result.passed:
                return result
        if self.enforce_antispoof:
            result = self.antispoof.verify(frame_bgr, face_box)
            if not result.passed:
                return result
        return SecurityCheckResult(passed=True, score=1.0)

    def as_metadata(self, result: SecurityCheckResult) -> Dict[str, Any]:
        return {"security_passed": result.passed, "security_score": result.score, "security_reason": result.reason}

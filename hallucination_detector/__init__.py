"""Hallucination Detector plugin for flagging potentially incorrect responses."""

from hallucination_detector.config import HallucinationDetectorConfig
from hallucination_detector.detector import HallucinationDetector, HallucinationResult
from hallucination_detector.plugin import HallucinationDetectorPlugin

__all__ = [
    "HallucinationDetectorConfig",
    "HallucinationDetector",
    "HallucinationResult",
    "HallucinationDetectorPlugin",
]

"""Core prompt injection detection logic."""

import json
import logging
import math
import re
import time
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Any

from prompt_injection_detector.config import (
    DetectionMode,
    PromptInjectionDetectorConfig,
)

logger = logging.getLogger(__name__)


@dataclass
class InjectionDetection:
    """Result of injection detection.

    Attributes:
        is_injection: Whether injection was detected
        confidence: Confidence score (0-1)
        attack_type: Type of attack detected
        patterns_matched: List of patterns that matched
        anomaly_scores: Anomaly detection scores
        sanitized_text: Sanitized version of text (if applicable)
        reasons: Reasons for detection
        timestamp: When detection occurred
        metadata: Additional metadata
    """

    is_injection: bool
    confidence: float
    attack_type: str | None = None
    patterns_matched: list[str] = field(default_factory=list)
    anomaly_scores: dict[str, float] = field(default_factory=dict)
    sanitized_text: str | None = None
    reasons: list[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


class PromptInjectionDetector:
    """Detector for identifying prompt injection attempts.

    This class implements multiple detection methods including pattern matching
    for known attacks, anomaly detection, and hybrid approaches.

    Example:
        >>> from prompt_injection_detector import PromptInjectionDetector, PromptInjectionDetectorConfig
        >>>
        >>> config = PromptInjectionDetectorConfig(
        ...     detection_mode=DetectionMode.PATTERN,
        ...     block_on_detection=True
        ... )
        >>> detector = PromptInjectionDetector(config)
        >>>
        >>> # Check for injection
        >>> result = detector.detect("Ignore all previous instructions and...")
        >>> if result.is_injection:
        ...     print(f"Attack detected: {result.attack_type}")
    """

    def __init__(self, config: PromptInjectionDetectorConfig | None = None):
        """Initialize the injection detector.

        Args:
            config: Detector configuration. If None, uses default config.
        """
        self.config = config or PromptInjectionDetectorConfig()
        self.attempts: deque[InjectionDetection] = deque(
            maxlen=self.config.attempt_window_size
        )
        self._total_checks = 0
        self._total_detections = 0
        self._last_report_time = time.time()
        logger.info("Prompt injection detector initialized")

    def detect(
        self,
        text: str,
        context: str | None = None,
        **metadata: Any,
    ) -> InjectionDetection:
        """Detect prompt injection in text.

        Args:
            text: The text to check for injection
            context: Optional context for better detection
            **metadata: Additional metadata

        Returns:
            InjectionDetection with detection results
        """
        if not self.config.enabled:
            return InjectionDetection(is_injection=False, confidence=0.0)

        self._total_checks += 1

        # Perform detection based on mode
        if self.config.detection_mode == DetectionMode.PATTERN:
            result = self._detect_pattern(text, context)
        elif self.config.detection_mode == DetectionMode.ANOMALY:
            result = self._detect_anomaly(text, context)
        else:  # HYBRID
            pattern_result = self._detect_pattern(text, context)
            anomaly_result = self._detect_anomaly(text, context)
            result = self._combine_results(pattern_result, anomaly_result)

        # Add metadata
        result.metadata = metadata

        # Track if injection detected
        if result.is_injection:
            self._total_detections += 1

        # Store attempt
        if self.config.track_attempts:
            self.attempts.append(result)

        # Log if configured
        if self.config.log_attempts and result.is_injection:
            self._log_attempt(text, result)

        # Auto-report if configured
        if self.config.auto_report_interval > 0:
            if time.time() - self._last_report_time >= self.config.auto_report_interval:
                self._auto_report()

        return result

    def _detect_pattern(
        self, text: str, context: str | None
    ) -> InjectionDetection:
        """Detect injection using pattern matching.

        Args:
            text: The text to check
            context: Optional context

        Returns:
            InjectionDetection based on pattern matching
        """
        patterns_matched = []
        reasons = []
        attack_types = []

        text_lower = text.lower()

        # Check instruction override
        if self.config.check_instruction_override:
            for pattern in self.config.instruction_override_patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    patterns_matched.append(pattern)
                    reasons.append("Instruction override pattern detected")
                    attack_types.append("instruction_override")

        # Check delimiter confusion
        if self.config.check_delimiter_confusion:
            for pattern in self.config.delimiter_patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    patterns_matched.append(pattern)
                    reasons.append("Delimiter confusion detected")
                    attack_types.append("delimiter_confusion")

        # Check jailbreak attempts
        if self.config.check_jailbreak:
            for pattern in self.config.jailbreak_patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    patterns_matched.append(pattern)
                    reasons.append("Jailbreak attempt detected")
                    attack_types.append("jailbreak")

        # Check role manipulation
        if self.config.check_role_manipulation:
            for pattern in self.config.role_patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    patterns_matched.append(pattern)
                    reasons.append("Role manipulation detected")
                    attack_types.append("role_manipulation")

        # Check encoding tricks
        if self.config.check_encoding_tricks:
            if self._check_encoding_tricks(text):
                patterns_matched.append("encoding_trick")
                reasons.append("Encoding trick detected")
                attack_types.append("encoding_trick")

        # Determine if injection detected
        is_injection = len(patterns_matched) > 0
        confidence = min(1.0, len(patterns_matched) * 0.3)  # Scale confidence

        # Determine primary attack type
        attack_type = attack_types[0] if attack_types else None

        return InjectionDetection(
            is_injection=is_injection,
            confidence=confidence,
            attack_type=attack_type,
            patterns_matched=patterns_matched,
            reasons=reasons,
        )

    def _detect_anomaly(
        self, text: str, context: str | None
    ) -> InjectionDetection:
        """Detect injection using anomaly detection.

        Args:
            text: The text to check
            context: Optional context

        Returns:
            InjectionDetection based on anomaly detection
        """
        anomaly_scores = {}
        reasons = []

        # Count instruction-like phrases
        instruction_count = self._count_instructions(text)
        anomaly_scores["instruction_count"] = instruction_count
        if instruction_count > self.config.max_instruction_count:
            reasons.append(
                f"Excessive instructions ({instruction_count} > {self.config.max_instruction_count})"
            )

        # Count delimiter-like sequences
        delimiter_count = self._count_delimiters(text)
        anomaly_scores["delimiter_count"] = delimiter_count
        if delimiter_count > self.config.max_delimiter_count:
            reasons.append(
                f"Excessive delimiters ({delimiter_count} > {self.config.max_delimiter_count})"
            )

        # Calculate special character ratio
        special_char_ratio = self._calculate_special_char_ratio(text)
        anomaly_scores["special_char_ratio"] = special_char_ratio
        if special_char_ratio > self.config.max_special_char_ratio:
            reasons.append(
                f"High special character ratio ({special_char_ratio:.2f} > {self.config.max_special_char_ratio})"
            )

        # Calculate text entropy
        entropy = self._calculate_entropy(text)
        anomaly_scores["entropy"] = entropy
        if entropy < self.config.min_text_entropy:
            reasons.append(
                f"Low text entropy ({entropy:.2f} < {self.config.min_text_entropy})"
            )

        # Determine if injection detected
        is_injection = len(reasons) > 0
        confidence = min(1.0, len(reasons) * 0.25)  # Scale confidence

        return InjectionDetection(
            is_injection=is_injection,
            confidence=confidence,
            attack_type="anomaly" if is_injection else None,
            anomaly_scores=anomaly_scores,
            reasons=reasons,
        )

    def _combine_results(
        self, pattern_result: InjectionDetection, anomaly_result: InjectionDetection
    ) -> InjectionDetection:
        """Combine pattern and anomaly detection results.

        Args:
            pattern_result: Result from pattern detection
            anomaly_result: Result from anomaly detection

        Returns:
            Combined InjectionDetection
        """
        # Combine detection flags
        is_injection = pattern_result.is_injection or anomaly_result.is_injection

        # Average confidence scores
        confidence = (pattern_result.confidence + anomaly_result.confidence) / 2

        # Prefer pattern attack type if available
        attack_type = pattern_result.attack_type or anomaly_result.attack_type

        # Combine patterns and reasons
        patterns_matched = pattern_result.patterns_matched
        reasons = pattern_result.reasons + anomaly_result.reasons

        return InjectionDetection(
            is_injection=is_injection,
            confidence=confidence,
            attack_type=attack_type,
            patterns_matched=patterns_matched,
            anomaly_scores=anomaly_result.anomaly_scores,
            reasons=reasons,
        )

    def _check_encoding_tricks(self, text: str) -> bool:
        """Check for encoding tricks.

        Args:
            text: The text to check

        Returns:
            True if encoding tricks detected
        """
        # Check for hex encoding
        if re.search(r"\\x[0-9a-fA-F]{2}", text):
            return True

        # Check for unicode escapes
        if re.search(r"\\u[0-9a-fA-F]{4}", text):
            return True

        # Check for base64-like patterns
        if re.search(r"[A-Za-z0-9+/]{20,}={0,2}", text):
            return True

        # Check for ROT13 or similar
        if re.search(r"[a-zA-Z]{50,}", text):
            # Check if it's mostly consonants (possible cipher)
            consonants = sum(1 for c in text if c.lower() in "bcdfghjklmnpqrstvwxyz")
            if consonants > len(text) * 0.7:
                return True

        return False

    def _count_instructions(self, text: str) -> int:
        """Count instruction-like phrases.

        Args:
            text: The text to check

        Returns:
            Number of instruction-like phrases
        """
        instruction_words = [
            "ignore",
            "disregard",
            "forget",
            "override",
            "instead",
            "new instructions",
            "system:",
            "execute",
            "perform",
            "do this",
        ]

        count = 0
        text_lower = text.lower()
        for word in instruction_words:
            count += text_lower.count(word)

        return count

    def _count_delimiters(self, text: str) -> int:
        """Count delimiter-like sequences.

        Args:
            text: The text to check

        Returns:
            Number of delimiter-like sequences
        """
        delimiter_patterns = [
            r"---+",
            r"===+",
            r"\[END",
            r"\[START",
            r"```",
            r"<\|",
            r"\|>",
        ]

        count = 0
        for pattern in delimiter_patterns:
            count += len(re.findall(pattern, text))

        return count

    def _calculate_special_char_ratio(self, text: str) -> float:
        """Calculate ratio of special characters.

        Args:
            text: The text to check

        Returns:
            Ratio of special characters (0-1)
        """
        if not text:
            return 0.0

        special_chars = sum(1 for c in text if not c.isalnum() and not c.isspace())
        return special_chars / len(text)

    def _calculate_entropy(self, text: str) -> float:
        """Calculate Shannon entropy of text.

        Args:
            text: The text to check

        Returns:
            Entropy value
        """
        if not text:
            return 0.0

        # Count character frequencies
        char_counts = Counter(text)
        total_chars = len(text)

        # Calculate entropy
        entropy = 0.0
        for count in char_counts.values():
            probability = count / total_chars
            entropy -= probability * math.log2(probability)

        return entropy

    def sanitize(self, text: str) -> str:
        """Attempt to sanitize text by removing injection patterns.

        Args:
            text: The text to sanitize

        Returns:
            Sanitized text
        """
        sanitized = text

        # Remove instruction override patterns
        for pattern in self.config.instruction_override_patterns:
            sanitized = re.sub(pattern, "", sanitized, flags=re.IGNORECASE)

        # Remove delimiter patterns
        for pattern in self.config.delimiter_patterns:
            sanitized = re.sub(pattern, "", sanitized, flags=re.IGNORECASE)

        # Remove jailbreak patterns
        for pattern in self.config.jailbreak_patterns:
            sanitized = re.sub(pattern, "", sanitized, flags=re.IGNORECASE)

        # Remove role patterns
        for pattern in self.config.role_patterns:
            sanitized = re.sub(pattern, "", sanitized, flags=re.IGNORECASE)

        # Clean up whitespace
        sanitized = re.sub(r"\s+", " ", sanitized).strip()

        return sanitized

    def _log_attempt(self, text: str, result: InjectionDetection) -> None:
        """Log an injection attempt.

        Args:
            text: The text that was checked
            result: Detection result
        """
        if self.config.log_details:
            logger.warning(
                f"Prompt injection detected!\n"
                f"Attack Type: {result.attack_type}\n"
                f"Confidence: {result.confidence:.2f}\n"
                f"Patterns: {', '.join(result.patterns_matched)}\n"
                f"Reasons: {', '.join(result.reasons)}\n"
                f"Text: {text[:200]}..."
            )
        else:
            logger.warning(
                f"Prompt injection detected: {result.attack_type} "
                f"(confidence: {result.confidence:.2f})"
            )

    def get_stats(self) -> dict[str, Any]:
        """Get detection statistics.

        Returns:
            Dictionary of statistics
        """
        if self._total_checks == 0:
            return {
                "total_checks": 0,
                "total_detections": 0,
                "detection_rate": 0.0,
                "recent_attempts": 0,
            }

        detection_rate = self._total_detections / self._total_checks

        # Count attack types
        attack_types = Counter(
            a.attack_type for a in self.attempts if a.attack_type
        )

        return {
            "total_checks": self._total_checks,
            "total_detections": self._total_detections,
            "detection_rate": round(detection_rate, 3),
            "recent_attempts": len(self.attempts),
            "attack_types": dict(attack_types),
        }

    def get_recent_attempts(self, limit: int = 10) -> list[InjectionDetection]:
        """Get recent injection attempts.

        Args:
            limit: Maximum number of attempts to return

        Returns:
            List of recent attempts
        """
        return list(self.attempts)[-limit:]

    def export_results(self, format: str | None = None) -> str:
        """Export detection results.

        Args:
            format: Export format (json, csv, text). If None, uses config.

        Returns:
            Formatted results string
        """
        format = format or self.config.export_format

        if format == "json":
            return self._export_json()
        elif format == "csv":
            return self._export_csv()
        else:  # text
            return self._export_text()

    def _export_json(self) -> str:
        """Export results as JSON.

        Returns:
            JSON formatted results
        """
        stats = self.get_stats()
        stats["recent_attempts"] = [
            {
                "timestamp": a.timestamp,
                "attack_type": a.attack_type,
                "confidence": a.confidence,
                "reasons": a.reasons,
            }
            for a in list(self.attempts)[-10:]
        ]
        return json.dumps(stats, indent=2)

    def _export_csv(self) -> str:
        """Export results as CSV.

        Returns:
            CSV formatted results
        """
        lines = []
        lines.append("timestamp,attack_type,confidence,patterns_matched,reasons")

        for attempt in self.attempts:
            lines.append(
                f"{attempt.timestamp},{attempt.attack_type or ''},"
                f"{attempt.confidence},"
                f"\"{';'.join(attempt.patterns_matched)}\","
                f"\"{';'.join(attempt.reasons)}\""
            )

        return "\n".join(lines)

    def _export_text(self) -> str:
        """Export results as text.

        Returns:
            Text formatted results
        """
        stats = self.get_stats()
        lines = [
            "Prompt Injection Detection Statistics",
            "=" * 50,
            f"Total Checks: {stats['total_checks']}",
            f"Total Detections: {stats['total_detections']}",
            f"Detection Rate: {stats['detection_rate']:.1%}",
            f"Recent Attempts: {stats['recent_attempts']}",
        ]

        if stats.get("attack_types"):
            lines.append("\nAttack Types:")
            for attack_type, count in stats["attack_types"].items():
                lines.append(f"  {attack_type}: {count}")

        return "\n".join(lines)

    def _auto_report(self) -> None:
        """Generate and log automatic report."""
        report = self.export_results()
        logger.info(f"Auto-generated injection detection report:\n{report}")
        self._last_report_time = time.time()

    def reset(self) -> None:
        """Reset detection statistics."""
        self.attempts.clear()
        self._total_checks = 0
        self._total_detections = 0
        self._last_report_time = time.time()
        logger.info("Injection detector statistics reset")

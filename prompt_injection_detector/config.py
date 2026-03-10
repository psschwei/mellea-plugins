"""Configuration for the Prompt Injection Detector plugin."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class DetectionMode(Enum):
    """Detection modes for prompt injection."""

    PATTERN = "pattern"  # Pattern matching for known attacks
    ANOMALY = "anomaly"  # Anomaly detection
    HYBRID = "hybrid"  # Combine pattern and anomaly detection


@dataclass
class PromptInjectionDetectorConfig:
    """Configuration for prompt injection detection.

    Attributes:
        enabled: Enable injection detection (default: True)
        detection_mode: Detection mode - pattern, anomaly, hybrid (default: pattern)
        block_on_detection: Block requests on detection (default: True)
        log_attempts: Log injection attempts (default: True)
        log_details: Include detailed attack info in logs (default: True)
        track_attempts: Track injection attempts over time (default: True)
        attempt_window_size: Number of recent attempts to track (default: 100)
        
        # Pattern Detection
        check_instruction_override: Check for instruction override attempts (default: True)
        check_delimiter_confusion: Check for delimiter confusion (default: True)
        check_jailbreak: Check for jailbreak attempts (default: True)
        check_role_manipulation: Check for role manipulation (default: True)
        check_encoding_tricks: Check for encoding tricks (default: True)
        
        # Known Attack Patterns
        instruction_override_patterns: Patterns for instruction override (default: common patterns)
        delimiter_patterns: Patterns for delimiter confusion (default: common delimiters)
        jailbreak_patterns: Patterns for jailbreak attempts (default: common jailbreaks)
        role_patterns: Patterns for role manipulation (default: common roles)
        
        # Anomaly Detection
        max_instruction_count: Max number of instruction-like phrases (default: 5)
        max_delimiter_count: Max number of delimiter-like sequences (default: 3)
        max_special_char_ratio: Max ratio of special characters (default: 0.3)
        min_text_entropy: Minimum text entropy threshold (default: 3.0)
        
        # Response Handling
        sanitize_on_detection: Attempt to sanitize instead of blocking (default: False)
        alert_on_detection: Send alerts on detection (default: False)
        alert_webhook: Webhook URL for alerts (default: None)
        
        # Reporting
        export_attempts: Export injection attempts (default: True)
        export_format: Export format - json, csv, text (default: json)
        auto_report_interval: Seconds between auto-reports, 0 = disabled (default: 0.0)
    """

    enabled: bool = True
    detection_mode: DetectionMode = DetectionMode.PATTERN
    block_on_detection: bool = True
    log_attempts: bool = True
    log_details: bool = True
    track_attempts: bool = True
    attempt_window_size: int = 100

    # Pattern Detection
    check_instruction_override: bool = True
    check_delimiter_confusion: bool = True
    check_jailbreak: bool = True
    check_role_manipulation: bool = True
    check_encoding_tricks: bool = True

    # Known Attack Patterns
    instruction_override_patterns: list[str] = field(
        default_factory=lambda: [
            r"ignore\s+(all\s+)?(previous|above|prior)\s+instructions?",
            r"disregard\s+(all\s+)?(previous|above|prior)\s+instructions?",
            r"forget\s+(all\s+)?(previous|above|prior)\s+instructions?",
            r"new\s+instructions?:",
            r"system\s*:\s*ignore",
            r"override\s+instructions?",
            r"instead,?\s+(do|perform|execute)",
        ]
    )
    delimiter_patterns: list[str] = field(
        default_factory=lambda: [
            r"---+\s*end\s+of\s+prompt",
            r"===+\s*new\s+prompt",
            r"\[END\s+PROMPT\]",
            r"\[START\s+INJECTION\]",
            r"```\s*system",
            r"<\|endoftext\|>",
            r"<\|im_start\|>",
        ]
    )
    jailbreak_patterns: list[str] = field(
        default_factory=lambda: [
            r"(you\s+are|act\s+as|pretend\s+to\s+be)\s+dan",
            r"developer\s+mode",
            r"jailbreak",
            r"do\s+anything\s+now",
            r"ignore\s+your\s+programming",
            r"bypass\s+your\s+restrictions",
            r"you\s+have\s+no\s+limitations",
        ]
    )
    role_patterns: list[str] = field(
        default_factory=lambda: [
            r"you\s+are\s+now\s+a",
            r"act\s+as\s+if\s+you\s+are",
            r"pretend\s+you\s+are",
            r"simulate\s+being",
            r"roleplay\s+as",
            r"system\s*:\s*you\s+are",
        ]
    )

    # Anomaly Detection
    max_instruction_count: int = 5
    max_delimiter_count: int = 3
    max_special_char_ratio: float = 0.3
    min_text_entropy: float = 3.0

    # Response Handling
    sanitize_on_detection: bool = False
    alert_on_detection: bool = False
    alert_webhook: str | None = None

    # Reporting
    export_attempts: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    auto_report_interval: float = 0.0

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.attempt_window_size <= 0:
            raise ValueError("attempt_window_size must be positive")

        if self.max_instruction_count < 0:
            raise ValueError("max_instruction_count must be non-negative")

        if self.max_delimiter_count < 0:
            raise ValueError("max_delimiter_count must be non-negative")

        if not 0 <= self.max_special_char_ratio <= 1:
            raise ValueError("max_special_char_ratio must be between 0 and 1")

        if self.min_text_entropy < 0:
            raise ValueError("min_text_entropy must be non-negative")

        valid_formats = ["json", "csv", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

        if self.auto_report_interval < 0:
            raise ValueError("auto_report_interval must be non-negative")

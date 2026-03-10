"""Configuration for PII Redaction Plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class RedactionConfig:
    """Configuration for PII redaction behavior.

    Attributes:
        prompt_mode: How to handle PII in prompts.
            - "block": Block requests containing PII
            - "redact": Replace PII with placeholders
            - "tokenize": Replace with reversible tokens
            - "audit": Log but don't modify
        response_mode: How to handle PII in LLM responses.
        tool_mode: How to handle PII in tool arguments/outputs.
        domain: Domain-specific PII patterns.
            - "general": Standard PII (email, phone, SSN, etc.)
            - "healthcare": HIPAA-relevant (MRN, diagnosis codes, etc.)
            - "financial": PCI-DSS relevant (CC, account numbers, etc.)
            - "legal": Legal document PII
        sensitivity_level: Detection sensitivity.
            - "low": Only high-confidence matches
            - "medium": Balanced precision/recall
            - "high": Aggressive detection (may have false positives)
        enable_ner: Use Named Entity Recognition for names/addresses.
        ner_model: spaCy model to use for NER.
        ner_confidence_threshold: Minimum confidence for NER matches.
        enable_audit_log: Log all PII detections.
        retention_days: Days to retain audit logs (None = forever).
        enable_streaming_redaction: Redact PII in streaming responses.
        enable_detokenization: Allow reversing tokenization.
        encryption_key: Key for tokenization encryption.
        patterns: Custom regex patterns for domain-specific PII.
        pattern_labels: Labels for custom patterns.
        whitelist_patterns: Patterns to exclude from redaction.
        alert_on_detection: Send alerts when PII detected.
        alert_webhook: Webhook URL for alerts.
    """

    # Redaction modes
    prompt_mode: Literal["block", "redact", "tokenize", "audit"] = "block"
    response_mode: Literal["block", "redact", "tokenize", "audit"] = "redact"
    tool_mode: Literal["block", "redact", "tokenize", "audit"] = "redact"

    # Domain configuration
    domain: Literal["general", "healthcare", "financial", "legal"] = "general"
    sensitivity_level: Literal["low", "medium", "high"] = "medium"

    # NER configuration
    enable_ner: bool = False
    ner_model: str = "en_core_web_sm"
    ner_confidence_threshold: float = 0.85

    # Audit and compliance
    enable_audit_log: bool = True
    retention_days: int | None = 365
    enable_streaming_redaction: bool = True

    # Tokenization
    enable_detokenization: bool = False
    encryption_key: str | None = None

    # Custom patterns
    patterns: dict[str, str] = field(default_factory=dict)
    pattern_labels: dict[str, str] = field(default_factory=dict)
    whitelist_patterns: list[str] = field(default_factory=list)

    # Alerting
    alert_on_detection: bool = False
    alert_webhook: str | None = None

    def __post_init__(self):
        """Validate configuration."""
        if self.enable_detokenization and not self.encryption_key:
            raise ValueError("encryption_key required when enable_detokenization=True")
        if self.alert_on_detection and not self.alert_webhook:
            raise ValueError("alert_webhook required when alert_on_detection=True")


@dataclass
class PIIDetection:
    """Record of a PII detection."""

    pii_type: str
    original_text: str
    redacted_text: str
    start_pos: int
    end_pos: int
    confidence: float
    pattern_name: str | None = None
    timestamp: float = 0.0


@dataclass
class RedactionEvent:
    """Audit log entry for a redaction event."""

    request_id: str
    timestamp: float
    hook_type: str  # "generation_pre_call", "generation_post_call", etc.
    mode: str  # "block", "redact", "tokenize", "audit"
    detections: list[PIIDetection]
    action_taken: str  # "blocked", "redacted", "tokenized", "logged"
    text_preview: str  # First 100 chars (with PII already redacted)


@dataclass
class ComplianceMetrics:
    """Aggregated compliance metrics."""

    total_requests: int = 0
    total_detections: int = 0
    detections_by_type: dict[str, int] = field(default_factory=dict)
    blocked_count: int = 0
    redacted_count: int = 0
    tokenized_count: int = 0
    audit_only_count: int = 0
    false_positive_reports: int = 0

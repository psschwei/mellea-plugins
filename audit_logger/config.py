"""Configuration for audit logger plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class AuditLoggerConfig:
    """Configuration for audit logging.

    Attributes:
        enabled: Enable audit logging
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        output_format: Log output format (json, text, structured)
        log_file: Path to log file (None for stdout only)
        log_to_stdout: Also log to stdout
        include_timestamps: Include timestamps in logs
        include_correlation_ids: Include correlation IDs for request tracking
        redact_pii: Automatically redact PII from logs
        pii_patterns: Regex patterns for PII detection
        hooks_to_log: List of hook names to log (empty = all hooks)
        hooks_to_skip: List of hook names to skip logging
        log_inputs: Log input data
        log_outputs: Log output data
        log_errors: Log error details
        log_metadata: Log metadata (model_id, sampling params, etc.)
        max_input_length: Maximum length of input to log (0 = unlimited)
        max_output_length: Maximum length of output to log (0 = unlimited)
        truncate_marker: Marker to show truncated content
        include_stack_traces: Include stack traces for errors
        log_performance_metrics: Log performance metrics (latency, tokens)
        correlation_id_header: Header name for correlation ID
        structured_fields: Additional structured fields to include
    """

    enabled: bool = True
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    output_format: Literal["json", "text", "structured"] = "json"
    log_file: str | None = None
    log_to_stdout: bool = True
    include_timestamps: bool = True
    include_correlation_ids: bool = True
    redact_pii: bool = True
    pii_patterns: list[str] = field(
        default_factory=lambda: [
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
            r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",  # Credit card
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email
            r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",  # Phone number
        ]
    )
    hooks_to_log: list[str] = field(default_factory=list)
    hooks_to_skip: list[str] = field(default_factory=list)
    log_inputs: bool = True
    log_outputs: bool = True
    log_errors: bool = True
    log_metadata: bool = True
    max_input_length: int = 1000
    max_output_length: int = 1000
    truncate_marker: str = "... [truncated]"
    include_stack_traces: bool = True
    log_performance_metrics: bool = True
    correlation_id_header: str = "X-Correlation-ID"
    structured_fields: dict[str, str] = field(default_factory=dict)

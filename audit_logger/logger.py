"""Audit logger implementation."""

import json
import logging
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from audit_logger.config import AuditLoggerConfig

logger = logging.getLogger(__name__)


class AuditLogger:
    """Audit logger for comprehensive logging of LLM operations.

    This logger provides structured logging with PII redaction, correlation IDs,
    and configurable output formats for compliance and debugging.

    Example:
        >>> config = AuditLoggerConfig(
        ...     output_format="json",
        ...     log_file="audit.log",
        ...     redact_pii=True
        ... )
        >>> audit_logger = AuditLogger(config)
        >>> audit_logger.log_event("generation_pre_call", {"prompt": "Hello"})
    """

    def __init__(self, config: AuditLoggerConfig):
        """Initialize the audit logger.

        Args:
            config: Audit logger configuration
        """
        self.config = config
        self._correlation_ids: dict[str, str] = {}
        self._setup_logging()

    def _setup_logging(self) -> None:
        """Set up logging handlers and formatters."""
        self.logger = logging.getLogger("mellea.audit")
        self.logger.setLevel(getattr(logging, self.config.log_level))
        self.logger.handlers.clear()

        # File handler
        if self.config.log_file:
            log_path = Path(self.config.log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_path)
            file_handler.setLevel(getattr(logging, self.config.log_level))
            self.logger.addHandler(file_handler)

        # Stdout handler
        if self.config.log_to_stdout:
            stdout_handler = logging.StreamHandler()
            stdout_handler.setLevel(getattr(logging, self.config.log_level))
            self.logger.addHandler(stdout_handler)

    def _redact_pii(self, text: str) -> str:
        """Redact PII from text using configured patterns.

        Args:
            text: Text to redact

        Returns:
            Text with PII redacted
        """
        if not self.config.redact_pii:
            return text

        redacted = text
        for pattern in self.config.pii_patterns:
            redacted = re.sub(pattern, "[REDACTED]", redacted)

        return redacted

    def _truncate_text(self, text: str, max_length: int) -> str:
        """Truncate text to maximum length.

        Args:
            text: Text to truncate
            max_length: Maximum length (0 = no limit)

        Returns:
            Truncated text
        """
        if max_length == 0 or len(text) <= max_length:
            return text

        return text[:max_length] + self.config.truncate_marker

    def _get_correlation_id(self, request_id: str | None = None) -> str:
        """Get or create correlation ID for request tracking.

        Args:
            request_id: Optional request identifier

        Returns:
            Correlation ID
        """
        if not self.config.include_correlation_ids:
            return ""

        if request_id and request_id in self._correlation_ids:
            return self._correlation_ids[request_id]

        correlation_id = str(uuid.uuid4())
        if request_id:
            self._correlation_ids[request_id] = correlation_id

        return correlation_id

    def _format_log_entry(
        self,
        event_type: str,
        data: dict[str, Any],
        correlation_id: str,
        timestamp: float,
    ) -> str:
        """Format log entry based on configured format.

        Args:
            event_type: Type of event (hook name)
            data: Event data
            correlation_id: Correlation ID for request tracking
            timestamp: Event timestamp

        Returns:
            Formatted log entry
        """
        if self.config.output_format == "json":
            entry = {
                "event_type": event_type,
                "timestamp": datetime.fromtimestamp(timestamp).isoformat()
                if self.config.include_timestamps
                else None,
                "correlation_id": correlation_id
                if self.config.include_correlation_ids
                else None,
                "data": data,
                **self.config.structured_fields,
            }
            # Remove None values
            entry = {k: v for k, v in entry.items() if v is not None}
            return json.dumps(entry)

        elif self.config.output_format == "structured":
            parts = [f"[{event_type}]"]
            if self.config.include_timestamps:
                parts.append(
                    f"timestamp={datetime.fromtimestamp(timestamp).isoformat()}"
                )
            if self.config.include_correlation_ids:
                parts.append(f"correlation_id={correlation_id}")
            for key, value in data.items():
                parts.append(f"{key}={value}")
            return " ".join(parts)

        else:  # text format
            lines = [f"Event: {event_type}"]
            if self.config.include_timestamps:
                lines.append(
                    f"Timestamp: {datetime.fromtimestamp(timestamp).isoformat()}"
                )
            if self.config.include_correlation_ids:
                lines.append(f"Correlation ID: {correlation_id}")
            for key, value in data.items():
                lines.append(f"{key}: {value}")
            return "\n".join(lines)

    def _should_log_hook(self, hook_name: str) -> bool:
        """Determine if a hook should be logged.

        Args:
            hook_name: Name of the hook

        Returns:
            True if hook should be logged
        """
        if not self.config.enabled:
            return False

        # If hooks_to_log is specified, only log those
        if self.config.hooks_to_log:
            return hook_name in self.config.hooks_to_log

        # If hooks_to_skip is specified, skip those
        if self.config.hooks_to_skip:
            return hook_name not in self.config.hooks_to_skip

        # Otherwise log all hooks
        return True

    def log_event(
        self,
        event_type: str,
        data: dict[str, Any],
        request_id: str | None = None,
        error: Exception | None = None,
    ) -> None:
        """Log an audit event.

        Args:
            event_type: Type of event (hook name)
            data: Event data
            request_id: Optional request identifier for correlation
            error: Optional error that occurred
        """
        if not self._should_log_hook(event_type):
            return

        timestamp = time.time()
        correlation_id = self._get_correlation_id(request_id)

        # Process data based on configuration
        processed_data: dict[str, Any] = {}

        # Log inputs
        if self.config.log_inputs and "input" in data:
            input_text = str(data["input"])
            if self.config.redact_pii:
                input_text = self._redact_pii(input_text)
            input_text = self._truncate_text(input_text, self.config.max_input_length)
            processed_data["input"] = input_text

        # Log outputs
        if self.config.log_outputs and "output" in data:
            output_text = str(data["output"])
            if self.config.redact_pii:
                output_text = self._redact_pii(output_text)
            output_text = self._truncate_text(
                output_text, self.config.max_output_length
            )
            processed_data["output"] = output_text

        # Log metadata
        if self.config.log_metadata:
            for key in ["model_id", "sampling_params", "component_name", "tool_name"]:
                if key in data:
                    processed_data[key] = data[key]

        # Log performance metrics
        if self.config.log_performance_metrics:
            for key in ["latency", "tokens_used", "cost"]:
                if key in data:
                    processed_data[key] = data[key]

        # Log errors
        if error and self.config.log_errors:
            processed_data["error"] = {
                "type": type(error).__name__,
                "message": str(error),
            }
            if self.config.include_stack_traces:
                import traceback

                processed_data["error"]["stack_trace"] = traceback.format_exc()

        # Format and log
        log_entry = self._format_log_entry(
            event_type, processed_data, correlation_id, timestamp
        )

        # Log at appropriate level
        if error:
            self.logger.error(log_entry)
        else:
            self.logger.info(log_entry)

    def cleanup_correlation_id(self, request_id: str) -> None:
        """Clean up correlation ID for completed request.

        Args:
            request_id: Request identifier
        """
        self._correlation_ids.pop(request_id, None)

    def get_stats(self) -> dict[str, Any]:
        """Get audit logger statistics.

        Returns:
            Dictionary of statistics
        """
        return {
            "enabled": self.config.enabled,
            "log_level": self.config.log_level,
            "output_format": self.config.output_format,
            "log_file": self.config.log_file,
            "active_correlations": len(self._correlation_ids),
            "redact_pii": self.config.redact_pii,
        }

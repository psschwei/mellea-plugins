"""Audit logger plugin for Mellea.

This plugin provides comprehensive audit logging for LLM operations with
configurable detail levels, PII redaction, and structured output formats
for compliance and debugging.

Example:
    >>> from mellea import MelleaSession
    >>> from audit_logger import AuditLoggerPlugin, AuditLoggerConfig
    >>>
    >>> config = AuditLoggerConfig(
    ...     output_format="json",
    ...     log_file="audit.log",
    ...     redact_pii=True,
    ...     log_level="INFO"
    ... )
    >>> plugin = AuditLoggerPlugin(config)
    >>> session = MelleaSession(plugins=[plugin])
"""

from audit_logger.config import AuditLoggerConfig
from audit_logger.logger import AuditLogger
from audit_logger.plugin import AuditLoggerPlugin, audit_log

__all__ = ["AuditLogger", "AuditLoggerConfig", "AuditLoggerPlugin", "audit_log"]

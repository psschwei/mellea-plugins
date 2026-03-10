"""Configuration for input sanitization plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class InputSanitizationConfig:
    """Configuration for input sanitization.

    Attributes:
        strip_html: Remove HTML/XML tags from input
        prevent_sql_injection: Detect and block SQL injection patterns
        prevent_command_injection: Detect and block command injection patterns
        normalize_unicode: Normalize Unicode characters (NFC normalization)
        max_length: Maximum allowed input length (None for unlimited)
        truncate_on_exceed: If True, truncate to max_length; if False, raise error
        allowed_chars: Whitelist of allowed character sets (None for all)
        blocked_chars: Blacklist of blocked character sets
        strip_control_chars: Remove control characters (except newline/tab)
        mode: Enforcement mode - 'strict' raises errors, 'warn' logs warnings, 'silent' sanitizes quietly
    """

    strip_html: bool = True
    prevent_sql_injection: bool = True
    prevent_command_injection: bool = True
    normalize_unicode: bool = True
    max_length: int | None = 10000
    truncate_on_exceed: bool = True
    allowed_chars: set[str] | None = None
    blocked_chars: set[str] = field(default_factory=set)
    strip_control_chars: bool = True
    mode: Literal["strict", "warn", "silent"] = "warn"

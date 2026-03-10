"""Core sanitization logic."""

import html
import logging
import re
import unicodedata
from typing import Any

from input_sanitization.config import InputSanitizationConfig

logger = logging.getLogger(__name__)


class SanitizationError(Exception):
    """Raised when input fails sanitization in strict mode."""



class InputSanitizer:
    """Handles input sanitization based on configuration."""

    # SQL injection patterns
    SQL_PATTERNS = [
        r"(\bUNION\b.*\bSELECT\b)",
        r"(\bSELECT\b.*\bFROM\b)",
        r"(\bINSERT\b.*\bINTO\b)",
        r"(\bUPDATE\b.*\bSET\b)",
        r"(\bDELETE\b.*\bFROM\b)",
        r"(\bDROP\b.*\bTABLE\b)",
        r"(--\s*$)",  # SQL comment
        r"(/\*.*\*/)",  # Multi-line comment
        r"(;\s*DROP\b)",
        r"(;\s*DELETE\b)",
        r"('\s*OR\s*'1'\s*=\s*'1)",
        r"('\s*OR\s*1\s*=\s*1)",
    ]

    # Command injection patterns
    COMMAND_PATTERNS = [
        r"(;\s*rm\s+-rf)",
        r"(&&\s*rm\s+-rf)",
        r"(\|\s*rm\s+-rf)",
        r"(`.*`)",  # Backtick execution
        r"(\$\(.*\))",  # Command substitution
        r"(>\s*/dev/null)",
        r"(2>&1)",
        r"(\|.*curl)",
        r"(&&.*curl)",
        r"(\|.*wget)",
        r"(&&.*wget)",
        r"(;\s*cat\s+/etc/passwd)",
    ]

    def __init__(self, config: InputSanitizationConfig):
        """Initialize sanitizer with configuration.

        Args:
            config: Sanitization configuration
        """
        self.config = config
        self._sql_regex = re.compile("|".join(self.SQL_PATTERNS), re.IGNORECASE)
        self._cmd_regex = re.compile("|".join(self.COMMAND_PATTERNS), re.IGNORECASE)

    def sanitize(self, text: str) -> str:
        """Sanitize input text according to configuration.

        Args:
            text: Input text to sanitize

        Returns:
            Sanitized text

        Raises:
            SanitizationError: If input fails validation in strict mode
        """
        original_text = text

        # Check for SQL injection
        if self.config.prevent_sql_injection:
            if self._sql_regex.search(text):
                self._handle_violation("SQL injection pattern detected", original_text)
                # In non-strict mode, remove the pattern
                if self.config.mode != "strict":
                    text = self._sql_regex.sub("", text)

        # Check for command injection
        if self.config.prevent_command_injection:
            if self._cmd_regex.search(text):
                self._handle_violation(
                    "Command injection pattern detected", original_text
                )
                # In non-strict mode, remove the pattern
                if self.config.mode != "strict":
                    text = self._cmd_regex.sub("", text)

        # Strip HTML tags
        if self.config.strip_html:
            text = self._strip_html(text)

        # Normalize Unicode
        if self.config.normalize_unicode:
            text = unicodedata.normalize("NFC", text)

        # Strip control characters
        if self.config.strip_control_chars:
            text = self._strip_control_chars(text)

        # Check character whitelist/blacklist
        if self.config.allowed_chars is not None:
            text = "".join(c for c in text if c in self.config.allowed_chars)

        if self.config.blocked_chars:
            text = "".join(c for c in text if c not in self.config.blocked_chars)

        # Check length
        if self.config.max_length is not None and len(text) > self.config.max_length:
            if self.config.truncate_on_exceed:
                logger.warning(
                    f"Input truncated from {len(text)} to {self.config.max_length} characters"
                )
                text = text[: self.config.max_length]
            else:
                self._handle_violation(
                    f"Input exceeds maximum length of {self.config.max_length}",
                    original_text,
                )

        return text

    def _strip_html(self, text: str) -> str:
        """Remove HTML/XML tags from text.

        Args:
            text: Input text

        Returns:
            Text with HTML tags removed
        """
        # First unescape HTML entities
        text = html.unescape(text)
        # Remove script tags and their content
        text = re.sub(
            r"<script[^>]*>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL
        )
        # Remove style tags and their content
        text = re.sub(
            r"<style[^>]*>.*?</style>", "", text, flags=re.IGNORECASE | re.DOTALL
        )
        # Remove other tags but keep content
        text = re.sub(r"<[^>]+>", "", text)
        return text

    def _strip_control_chars(self, text: str) -> str:
        """Remove control characters except newline and tab.

        Args:
            text: Input text

        Returns:
            Text with control characters removed
        """
        return "".join(
            c
            for c in text
            if c in "\n\t" or not unicodedata.category(c).startswith("C")
        )

    def _handle_violation(self, message: str, original_text: str) -> None:
        """Handle a sanitization violation based on mode.

        Args:
            message: Violation message
            original_text: Original input text

        Raises:
            SanitizationError: If in strict mode
        """
        if self.config.mode == "strict":
            raise SanitizationError(f"{message}: {original_text[:100]}...")
        elif self.config.mode == "warn":
            logger.warning(f"{message}: {original_text[:100]}...")
        # silent mode does nothing

    def sanitize_dict(self, data: dict[str, Any]) -> dict[str, Any]:
        """Recursively sanitize all string values in a dictionary.

        Args:
            data: Dictionary to sanitize

        Returns:
            Dictionary with sanitized string values
        """
        result = {}
        for key, value in data.items():
            if isinstance(value, str):
                result[key] = self.sanitize(value)
            elif isinstance(value, dict):
                result[key] = self.sanitize_dict(value)
            elif isinstance(value, list):
                result[key] = [
                    self.sanitize(item) if isinstance(item, str) else item
                    for item in value
                ]
            else:
                result[key] = value
        return result

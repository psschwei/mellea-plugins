"""Input sanitization plugin for Mellea.

This plugin validates and cleans user inputs before processing to prevent
security issues like injection attacks, XSS, and malformed data.
"""

from input_sanitization.config import InputSanitizationConfig
from input_sanitization.plugin import InputSanitizationPlugin, sanitize_input

__all__ = ["InputSanitizationConfig", "InputSanitizationPlugin", "sanitize_input"]

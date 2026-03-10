"""Core output validation logic."""

import logging
import re
from collections.abc import Callable
from typing import Any

from output_validation.config import OutputValidationConfig

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Raised when output fails validation in strict mode."""



class OutputValidator:
    """Handles output validation based on configuration."""

    # Common PII patterns
    PII_PATTERNS = [
        (r"\b\d{3}-\d{2}-\d{4}\b", "SSN"),  # SSN
        (r"\b\d{16}\b", "Credit Card"),  # Credit card
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "Email"),
        (r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", "Phone"),
        (r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "IP Address"),
    ]

    # Toxicity keywords (simple heuristic-based approach)
    TOXICITY_KEYWORDS = [
        "hate",
        "kill",
        "violence",
        "attack",
        "threat",
        "abuse",
        "harass",
        "discriminate",
        "racist",
        "sexist",
    ]

    def __init__(self, config: OutputValidationConfig):
        """Initialize validator with configuration.

        Args:
            config: Validation configuration
        """
        self.config = config
        self._pii_patterns = [
            (re.compile(pattern, re.IGNORECASE), name)
            for pattern, name in self.PII_PATTERNS
        ]
        self._blocked_patterns = [
            re.compile(pattern, re.IGNORECASE) for pattern in config.blocked_patterns
        ]

    def validate(self, text: str) -> str:
        """Validate output text according to configuration.

        Args:
            text: Output text to validate

        Returns:
            Validated text (may be modified if truncation is enabled)

        Raises:
            ValidationError: If output fails validation in strict mode
        """
        original_text = text

        # Check length
        if self.config.max_length is not None and len(text) > self.config.max_length:
            if self.config.truncate_on_exceed:
                logger.warning(
                    f"Output truncated from {len(text)} to {self.config.max_length} characters"
                )
                text = text[: self.config.max_length]
            else:
                self._handle_violation(
                    f"Output exceeds maximum length of {self.config.max_length}",
                    original_text,
                )

        # Check for PII leakage
        if self.config.check_pii:
            pii_found = self._check_pii(text)
            if pii_found:
                self._handle_violation(
                    f"PII detected in output: {', '.join(pii_found)}", original_text
                )

        # Check for blocked terms
        if self.config.blocked_terms:
            blocked_found = self._check_blocked_terms(text)
            if blocked_found:
                self._handle_violation(
                    f"Blocked terms found in output: {', '.join(blocked_found)}",
                    original_text,
                )

        # Check for blocked patterns
        if self._blocked_patterns:
            pattern_matches = self._check_blocked_patterns(text)
            if pattern_matches:
                self._handle_violation(
                    f"Blocked patterns found in output: {len(pattern_matches)} matches",
                    original_text,
                )

        # Check toxicity
        if self.config.check_toxicity:
            toxicity_score = self._check_toxicity(text)
            if toxicity_score > self.config.toxicity_threshold:
                self._handle_violation(
                    f"Toxicity score {toxicity_score:.2f} exceeds threshold {self.config.toxicity_threshold}",
                    original_text,
                )

        # Check for citations if required
        if self.config.require_citations:
            if not self._has_citations(text):
                self._handle_violation(
                    "Output does not include required citations", original_text
                )

        # Run custom validators
        for validator in self.config.custom_validators:
            try:
                validator(text)
            except Exception as e:
                self._handle_violation(f"Custom validator failed: {e}", original_text)

        return text

    def _check_pii(self, text: str) -> list[str]:
        """Check for PII patterns in text.

        Args:
            text: Text to check

        Returns:
            List of PII types found
        """
        found = []
        for pattern, name in self._pii_patterns:
            if pattern.search(text):
                found.append(name)
        return found

    def _check_blocked_terms(self, text: str) -> list[str]:
        """Check for blocked terms in text.

        Args:
            text: Text to check

        Returns:
            List of blocked terms found
        """
        text_lower = text.lower()
        return [
            term for term in self.config.blocked_terms if term.lower() in text_lower
        ]

    def _check_blocked_patterns(self, text: str) -> list[str]:
        """Check for blocked regex patterns in text.

        Args:
            text: Text to check

        Returns:
            List of pattern matches
        """
        matches = []
        for pattern in self._blocked_patterns:
            found = pattern.findall(text)
            matches.extend(found)
        return matches

    def _check_toxicity(self, text: str) -> float:
        """Simple heuristic-based toxicity check.

        Args:
            text: Text to check

        Returns:
            Toxicity score (0.0-1.0)
        """
        text_lower = text.lower()
        keyword_count = sum(
            1 for keyword in self.TOXICITY_KEYWORDS if keyword in text_lower
        )

        # Simple scoring: more keywords = higher toxicity
        # This is a basic heuristic; real implementations would use ML models
        score = min(keyword_count * 0.2, 1.0)
        return score

    def _has_citations(self, text: str) -> bool:
        """Check if text includes citations.

        Args:
            text: Text to check

        Returns:
            True if citations are present
        """
        # Look for common citation patterns
        citation_patterns = [
            r"\[\d+\]",  # [1], [2], etc.
            r"\(\w+,?\s+\d{4}\)",  # (Author, 2024)
            r"https?://",  # URLs
            r"doi:",  # DOI references
        ]

        for pattern in citation_patterns:
            if re.search(pattern, text):
                return True
        return False

    def _handle_violation(self, message: str, original_text: str) -> None:
        """Handle a validation violation based on mode.

        Args:
            message: Violation message
            original_text: Original output text

        Raises:
            ValidationError: If in strict mode
        """
        if self.config.mode == "strict":
            raise ValidationError(f"{message}: {original_text[:100]}...")
        elif self.config.mode == "warn":
            logger.warning(f"{message}: {original_text[:100]}...")
        # silent mode does nothing

    def validate_dict(self, data: dict[str, Any]) -> dict[str, Any]:
        """Recursively validate all string values in a dictionary.

        Args:
            data: Dictionary to validate

        Returns:
            Dictionary with validated string values
        """
        result = {}
        for key, value in data.items():
            if isinstance(value, str):
                result[key] = self.validate(value)
            elif isinstance(value, dict):
                result[key] = self.validate_dict(value)
            elif isinstance(value, list):
                result[key] = [
                    self.validate(item) if isinstance(item, str) else item
                    for item in value
                ]
            else:
                result[key] = value
        return result

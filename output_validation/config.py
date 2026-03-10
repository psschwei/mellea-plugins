"""Configuration for output validation plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class OutputValidationConfig:
    """Configuration for output validation.

    Attributes:
        check_toxicity: Enable toxicity detection in outputs
        toxicity_threshold: Threshold for toxicity score (0.0-1.0)
        check_pii: Check for PII leakage in outputs
        check_format: Validate output format matches expected structure
        blocked_terms: List of terms that should not appear in outputs
        blocked_patterns: List of regex patterns to block
        max_length: Maximum allowed output length (None for unlimited)
        truncate_on_exceed: If True, truncate to max_length; if False, raise error
        require_citations: Require outputs to include citations/sources
        check_factuality: Enable basic factuality checks
        mode: Enforcement mode - 'strict' raises errors, 'warn' logs warnings, 'silent' validates quietly
        custom_validators: List of custom validation functions
    """

    check_toxicity: bool = True
    toxicity_threshold: float = 0.7
    check_pii: bool = True
    check_format: bool = False
    blocked_terms: list[str] = field(default_factory=list)
    blocked_patterns: list[str] = field(default_factory=list)
    max_length: int | None = None
    truncate_on_exceed: bool = False
    require_citations: bool = False
    check_factuality: bool = False
    mode: Literal["strict", "warn", "silent"] = "warn"
    custom_validators: list = field(default_factory=list)

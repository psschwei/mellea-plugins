"""Configuration for Content Policy Filter plugin."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class MatchType(str, Enum):
    """Type of pattern matching to use."""

    EXACT = "exact"  # Exact string match (case-insensitive)
    REGEX = "regex"  # Regular expression match
    FUZZY = "fuzzy"  # Fuzzy string matching (Levenshtein distance)
    CONTAINS = "contains"  # Substring match


class PolicyCategory(str, Enum):
    """Predefined policy categories."""

    VIOLENCE = "violence"
    HATE_SPEECH = "hate_speech"
    SEXUAL_CONTENT = "sexual_content"
    PROFANITY = "profanity"
    ILLEGAL_ACTIVITY = "illegal_activity"
    SELF_HARM = "self_harm"
    HARASSMENT = "harassment"
    MISINFORMATION = "misinformation"
    SPAM = "spam"
    CUSTOM = "custom"


class EnforcementMode(str, Enum):
    """How to handle policy violations."""

    BLOCK = "block"  # Block the request/response
    REDACT = "redact"  # Remove violating content
    WARN = "warn"  # Log warning but continue
    AUDIT = "audit"  # Only log for review


@dataclass
class PolicyRule:
    """A single content policy rule."""

    pattern: str  # The pattern to match
    category: PolicyCategory  # Category of the rule
    match_type: MatchType = MatchType.CONTAINS  # How to match
    severity: int = 5  # Severity level (1-10, 10 = most severe)
    description: str = ""  # Human-readable description
    case_sensitive: bool = False  # Whether matching is case-sensitive
    enabled: bool = True  # Whether rule is active


@dataclass
class PolicyViolation:
    """Details of a policy violation."""

    rule: PolicyRule  # The rule that was violated
    matched_text: str  # The text that matched
    start_pos: int  # Start position in text
    end_pos: int  # End position in text
    context: str = ""  # Surrounding context (for logging)
    confidence: float = 1.0  # Confidence score (for fuzzy matching)


@dataclass
class ContentPolicyConfig:
    """Configuration for content policy filtering.

    Attributes:
        enforcement_mode: How to handle violations (block/redact/warn/audit).
        input_mode: Enforcement mode for inputs (overrides enforcement_mode if set).
        output_mode: Enforcement mode for outputs (overrides enforcement_mode if set).
        custom_rules: List of custom policy rules.
        enable_default_rules: Whether to use built-in rule sets.
        enabled_categories: Which policy categories to enforce.
        fuzzy_threshold: Similarity threshold for fuzzy matching (0.0-1.0).
        max_violations_per_request: Max violations to report per request.
        enable_context_logging: Whether to log surrounding context.
        context_chars: Number of characters of context to log.
        enable_detailed_logging: Whether to log detailed violation info.
        block_on_severity: Block if any violation >= this severity.
        aggregate_severity: Whether to sum severities for blocking decision.
        severity_threshold: Total severity threshold for blocking.
        enable_allowlist: Whether to use allowlist (bypass filtering).
        allowlist_patterns: Patterns that bypass all filtering.
        enable_violation_tracking: Track violations over time.
        violation_window_seconds: Time window for violation tracking.
        max_violations_per_window: Max violations allowed in window.
        enable_progressive_enforcement: Escalate enforcement on repeat violations.
        redaction_placeholder: Text to use when redacting violations.
        enable_audit_log: Whether to maintain audit log.
        retention_days: How long to keep audit logs (None = forever).
    """

    enforcement_mode: EnforcementMode = EnforcementMode.BLOCK
    input_mode: EnforcementMode | None = None
    output_mode: EnforcementMode | None = None

    # Rules configuration
    custom_rules: list[PolicyRule] = field(default_factory=list)
    enable_default_rules: bool = True
    enabled_categories: set[PolicyCategory] = field(
        default_factory=lambda: {
            PolicyCategory.VIOLENCE,
            PolicyCategory.HATE_SPEECH,
            PolicyCategory.ILLEGAL_ACTIVITY,
            PolicyCategory.SELF_HARM,
        }
    )

    # Matching configuration
    fuzzy_threshold: float = 0.85  # 85% similarity required
    max_violations_per_request: int = 10

    # Logging configuration
    enable_context_logging: bool = True
    context_chars: int = 50
    enable_detailed_logging: bool = True

    # Severity-based enforcement
    block_on_severity: int | None = 8  # Block if any violation >= 8
    aggregate_severity: bool = False  # Sum all violation severities
    severity_threshold: int = 15  # Block if total severity >= 15

    # Allowlist
    enable_allowlist: bool = False
    allowlist_patterns: list[str] = field(default_factory=list)

    # Violation tracking
    enable_violation_tracking: bool = True
    violation_window_seconds: int = 3600  # 1 hour
    max_violations_per_window: int = 5
    enable_progressive_enforcement: bool = False

    # Redaction
    redaction_placeholder: str = "[CONTENT REMOVED]"

    # Audit log
    enable_audit_log: bool = True
    retention_days: int | None = 90


@dataclass
class PolicyMetrics:
    """Metrics for content policy enforcement."""

    total_requests: int = 0
    total_violations: int = 0
    violations_by_category: dict[str, int] = field(default_factory=dict)
    violations_by_severity: dict[int, int] = field(default_factory=dict)
    blocked_requests: int = 0
    redacted_requests: int = 0
    warned_requests: int = 0
    audit_only_requests: int = 0
    allowlist_bypasses: int = 0
    progressive_escalations: int = 0


@dataclass
class PolicyEvent:
    """A policy enforcement event for audit logging."""

    timestamp: float
    request_id: str
    hook_type: str  # component_pre_create, generation_post_call, etc.
    enforcement_mode: EnforcementMode
    violations: list[PolicyViolation]
    action_taken: str  # blocked, redacted, warned, logged
    text_preview: str  # Redacted preview of content
    user_id: str | None = None
    severity_total: int = 0


@dataclass
class PolicyStatus:
    """Current policy enforcement status."""

    total_violations: int
    violations_in_window: int
    window_start_time: float
    is_rate_limited: bool
    enforcement_level: EnforcementMode
    recent_violations: list[PolicyViolation]

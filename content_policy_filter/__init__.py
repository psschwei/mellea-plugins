"""Content Policy Filter plugin for Mellea.

This plugin enforces content policies on LLM inputs and outputs, blocking or
redacting content that violates configured rules.

Example:
    >>> from content_policy_filter import ContentPolicyFilter, ContentPolicyConfig
    >>> from mellea import Session
    >>>
    >>> config = ContentPolicyConfig(
    ...     enforcement_mode="block",
    ...     enabled_categories={"violence", "hate_speech"}
    ... )
    >>> session = Session("ollama/llama3.2:3b", plugins=[ContentPolicyFilter(config)])
"""

from .config import (
    ContentPolicyConfig,
    EnforcementMode,
    MatchType,
    PolicyCategory,
    PolicyEvent,
    PolicyMetrics,
    PolicyRule,
    PolicyStatus,
    PolicyViolation,
)
from .detector import ContentPolicyDetector, get_default_rules
from .plugin import ContentPolicyFilter, PolicyViolationError

__all__ = [
    "ContentPolicyFilter",
    "ContentPolicyConfig",
    "ContentPolicyDetector",
    "PolicyViolationError",
    "EnforcementMode",
    "MatchType",
    "PolicyCategory",
    "PolicyRule",
    "PolicyViolation",
    "PolicyEvent",
    "PolicyMetrics",
    "PolicyStatus",
    "get_default_rules",
]

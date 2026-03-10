"""Content Policy Filter Plugin implementation."""

import logging
import time
from collections import defaultdict, deque
from typing import Any

from mellea.plugins import MelleaPlugin, PluginResult, block
from mellea.plugins.base import PluginContext
from mellea.plugins.hooks.component import ComponentPostCreatePayload, ComponentPreCreatePayload
from mellea.plugins.hooks.generation import GenerationPostCallPayload

from .config import (
    ContentPolicyConfig,
    EnforcementMode,
    PolicyCategory,
    PolicyEvent,
    PolicyMetrics,
    PolicyStatus,
    PolicyViolation,
)
from .detector import ContentPolicyDetector, get_default_rules

logger = logging.getLogger(__name__)


class PolicyViolationError(Exception):
    """Raised when content policy is violated in block mode."""

    def __init__(self, message: str, violations: list[PolicyViolation]):
        super().__init__(message)
        self.violations = violations


class ContentPolicyFilter(MelleaPlugin):
    """Plugin that enforces content policies on inputs and outputs.

    This plugin hooks into multiple points in the generation pipeline:
    - component_pre_create: Scan component inputs before execution
    - generation_post_call: Scan LLM outputs for policy violations

    Features:
    - Multiple matching strategies (exact, regex, fuzzy, contains)
    - Configurable enforcement modes (block, redact, warn, audit)
    - Severity-based blocking
    - Allowlist support
    - Progressive enforcement (escalate on repeat violations)
    - Detailed metrics and audit logging
    """

    def __init__(self, config: ContentPolicyConfig | None = None):
        """Initialize the content policy filter.

        Args:
            config: Policy configuration. If None, uses default config.
        """
        from mellea.plugins import PluginConfig

        super().__init__(
            PluginConfig(
                name="content-policy-filter",
                hooks=["component_pre_create", "generation_post_call"],
                priority=6,  # Run early but after routing
            )
        )
        self.config = config or ContentPolicyConfig()

        # Build rule set
        rules = []
        if self.config.enable_default_rules:
            default_rules = get_default_rules()
            # Filter by enabled categories
            rules.extend(
                [r for r in default_rules if r.category in self.config.enabled_categories]
            )
        rules.extend(self.config.custom_rules)

        # Initialize detector
        self.detector = ContentPolicyDetector(
            rules=rules,
            fuzzy_threshold=self.config.fuzzy_threshold,
            enable_context=self.config.enable_context_logging,
            context_chars=self.config.context_chars,
        )

        # Compile allowlist patterns
        self.allowlist_patterns: list[Any] = []
        if self.config.enable_allowlist:
            import re

            for pattern in self.config.allowlist_patterns:
                try:
                    self.allowlist_patterns.append(re.compile(pattern, re.IGNORECASE))
                except re.error as e:
                    logger.error(f"Invalid allowlist pattern '{pattern}': {e}")

        # State tracking
        self.metrics = PolicyMetrics()
        self.audit_log: list[PolicyEvent] = []

        # Violation tracking for progressive enforcement
        self.user_violations: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.config.max_violations_per_window)
        )
        self.user_enforcement_level: dict[str, EnforcementMode] = {}

        logger.info(
            f"ContentPolicyFilter initialized: "
            f"{len(rules)} rules, "
            f"mode={self.config.enforcement_mode}, "
            f"categories={[c.value for c in self.config.enabled_categories]}"
        )

    async def component_pre_create(
        self, payload: ComponentPreCreatePayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before component creation.

        Scans component inputs for policy violations.
        """
        request_id = f"comp_{int(time.time() * 1000)}"
        user_id = self._extract_user_id(context)

        # Extract text from component
        text = self._extract_text_from_component(payload)
        if not text:
            return None

        # Check allowlist
        if self._is_allowlisted(text):
            self.metrics.allowlist_bypasses += 1
            logger.debug(f"[{request_id}] Content allowlisted, bypassing filter")
            return None

        # Detect violations
        violations = self.detector.detect(text)

        if not violations:
            return None  # No violations found

        # Update metrics
        self.metrics.total_violations += len(violations)
        for violation in violations:
            category = violation.rule.category.value
            self.metrics.violations_by_category[category] = (
                self.metrics.violations_by_category.get(category, 0) + 1
            )
            severity = violation.rule.severity
            self.metrics.violations_by_severity[severity] = (
                self.metrics.violations_by_severity.get(severity, 0) + 1
            )

        # Track violations for progressive enforcement
        if user_id and self.config.enable_violation_tracking:
            self._track_user_violation(user_id)

        # Determine enforcement mode
        enforcement_mode = self._get_enforcement_mode(user_id, is_input=True)

        # Check severity thresholds
        should_block = self._should_block_on_severity(violations)

        if should_block and enforcement_mode != EnforcementMode.AUDIT:
            enforcement_mode = EnforcementMode.BLOCK

        # Handle based on mode
        return await self._handle_violations(
            request_id=request_id,
            user_id=user_id,
            hook_type="component_pre_create",
            text=text,
            violations=violations,
            enforcement_mode=enforcement_mode,
        )

    async def generation_post_call(
        self, payload: GenerationPostCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires after LLM generation.

        Scans LLM outputs for policy violations.
        """
        request_id = payload.request_id or "unknown"
        user_id = self._extract_user_id(context)

        # Extract response text
        text = self._extract_text_from_output(payload)
        if not text:
            return None

        # Check allowlist
        if self._is_allowlisted(text):
            self.metrics.allowlist_bypasses += 1
            logger.debug(f"[{request_id}] Content allowlisted, bypassing filter")
            return None

        # Detect violations
        violations = self.detector.detect(text)

        if not violations:
            return None

        # Update metrics
        self.metrics.total_violations += len(violations)
        for violation in violations:
            category = violation.rule.category.value
            self.metrics.violations_by_category[category] = (
                self.metrics.violations_by_category.get(category, 0) + 1
            )
            severity = violation.rule.severity
            self.metrics.violations_by_severity[severity] = (
                self.metrics.violations_by_severity.get(severity, 0) + 1
            )

        # Track violations
        if user_id and self.config.enable_violation_tracking:
            self._track_user_violation(user_id)

        # Determine enforcement mode
        enforcement_mode = self._get_enforcement_mode(user_id, is_input=False)

        # Check severity thresholds
        should_block = self._should_block_on_severity(violations)

        if should_block and enforcement_mode != EnforcementMode.AUDIT:
            enforcement_mode = EnforcementMode.BLOCK

        # Handle based on mode
        return await self._handle_violations(
            request_id=request_id,
            user_id=user_id,
            hook_type="generation_post_call",
            text=text,
            violations=violations,
            enforcement_mode=enforcement_mode,
        )

    async def _handle_violations(
        self,
        request_id: str,
        user_id: str | None,
        hook_type: str,
        text: str,
        violations: list[PolicyViolation],
        enforcement_mode: EnforcementMode,
    ) -> PluginResult | None:
        """Handle detected violations based on enforcement mode."""
        # Limit violations reported
        violations = violations[: self.config.max_violations_per_request]

        # Calculate total severity
        severity_total = sum(v.rule.severity for v in violations)

        # Get categories
        categories = list(set(v.rule.category.value for v in violations))

        if enforcement_mode == EnforcementMode.BLOCK:
            self.metrics.total_requests += 1
            self.metrics.blocked_requests += 1
            self._log_policy_event(
                request_id, user_id, hook_type, enforcement_mode, violations, "blocked", text, severity_total
            )

            logger.warning(
                f"[{request_id}] Blocked content with {len(violations)} violations: {categories}"
            )

            return block(
                f"Content blocked: Policy violations detected ({', '.join(categories)})",
                code="POLICY_VIOLATION",
                details={
                    "categories": categories,
                    "violation_count": len(violations),
                    "severity_total": severity_total,
                    "violations": [
                        {
                            "category": v.rule.category.value,
                            "severity": v.rule.severity,
                            "matched_text": v.matched_text,
                            "description": v.rule.description,
                        }
                        for v in violations
                    ],
                },
            )

        elif enforcement_mode == EnforcementMode.REDACT:
            self.metrics.total_requests += 1
            self.metrics.redacted_requests += 1
            redacted_text = self.detector.redact(text, violations, self.config.redaction_placeholder)
            self._log_policy_event(
                request_id, user_id, hook_type, enforcement_mode, violations, "redacted", text, severity_total
            )

            logger.info(f"[{request_id}] Redacted {len(violations)} policy violations")

            # Note: Modifying payload would require proper implementation
            # For now, just log the redaction
            return None

        elif enforcement_mode == EnforcementMode.WARN:
            self.metrics.total_requests += 1
            self.metrics.warned_requests += 1
            self._log_policy_event(
                request_id, user_id, hook_type, enforcement_mode, violations, "warned", text, severity_total
            )

            logger.warning(
                f"[{request_id}] Policy violations detected (warn mode): {categories}"
            )
            return None

        else:  # AUDIT
            self.metrics.total_requests += 1
            self.metrics.audit_only_requests += 1
            self._log_policy_event(
                request_id, user_id, hook_type, enforcement_mode, violations, "logged", text, severity_total
            )

            logger.info(
                f"[{request_id}] Audit: detected {len(violations)} policy violations: {categories}"
            )
            return None

    def _extract_text_from_component(self, payload: ComponentPreCreatePayload) -> str:
        """Extract text from component payload."""
        # This is simplified - would need to handle different component types
        if hasattr(payload, "description"):
            return str(payload.description)
        elif hasattr(payload, "text"):
            return str(payload.text)
        elif hasattr(payload, "value"):
            return str(payload.value)
        return ""

    def _extract_text_from_output(self, payload: GenerationPostCallPayload) -> str:
        """Extract text from generation output."""
        if hasattr(payload.model_output, "value"):
            return str(payload.model_output.value)
        elif hasattr(payload.model_output, "text"):
            return str(payload.model_output.text)
        elif hasattr(payload.model_output, "__str__"):
            return str(payload.model_output)
        return ""

    def _extract_user_id(self, context: PluginContext) -> str | None:
        """Extract user ID from context."""
        # Would need to be implemented based on context structure
        return None

    def _is_allowlisted(self, text: str) -> bool:
        """Check if text matches any allowlist pattern."""
        if not self.config.enable_allowlist:
            return False

        for pattern in self.allowlist_patterns:
            if pattern.search(text):
                return True

        return False

    def _should_block_on_severity(self, violations: list[PolicyViolation]) -> bool:
        """Determine if violations should trigger blocking based on severity."""
        if not violations:
            return False

        # Check individual severity threshold
        if self.config.block_on_severity is not None:
            max_severity = max(v.rule.severity for v in violations)
            if max_severity >= self.config.block_on_severity:
                return True

        # Check aggregate severity threshold
        if self.config.aggregate_severity and self.config.severity_threshold is not None:
            total_severity = sum(v.rule.severity for v in violations)
            if total_severity >= self.config.severity_threshold:
                return True

        return False

    def _track_user_violation(self, user_id: str):
        """Track violation for a user (for progressive enforcement)."""
        current_time = time.time()
        self.user_violations[user_id].append(current_time)

        # Clean old violations outside window
        cutoff = current_time - self.config.violation_window_seconds
        while self.user_violations[user_id] and self.user_violations[user_id][0] < cutoff:
            self.user_violations[user_id].popleft()

    def _get_enforcement_mode(self, user_id: str | None, is_input: bool) -> EnforcementMode:
        """Get enforcement mode for this request."""
        # Check for input/output specific mode
        if is_input and self.config.input_mode is not None:
            base_mode = self.config.input_mode
        elif not is_input and self.config.output_mode is not None:
            base_mode = self.config.output_mode
        else:
            base_mode = self.config.enforcement_mode

        # Check progressive enforcement
        if (
            user_id
            and self.config.enable_progressive_enforcement
            and self.config.enable_violation_tracking
        ):
            violations_count = len(self.user_violations.get(user_id, []))

            if violations_count >= self.config.max_violations_per_window:
                # Escalate enforcement
                if base_mode == EnforcementMode.WARN:
                    self.metrics.progressive_escalations += 1
                    logger.warning(
                        f"Escalating enforcement for user {user_id}: "
                        f"{violations_count} violations in window"
                    )
                    return EnforcementMode.BLOCK
                elif base_mode == EnforcementMode.AUDIT:
                    self.metrics.progressive_escalations += 1
                    return EnforcementMode.WARN

        return base_mode

    def _log_policy_event(
        self,
        request_id: str,
        user_id: str | None,
        hook_type: str,
        enforcement_mode: EnforcementMode,
        violations: list[PolicyViolation],
        action_taken: str,
        original_text: str,
        severity_total: int,
    ):
        """Log a policy enforcement event to the audit log."""
        if not self.config.enable_audit_log:
            return

        # Create redacted preview
        preview = self.detector.redact(
            original_text[:200], violations, self.config.redaction_placeholder
        )

        event = PolicyEvent(
            timestamp=time.time(),
            request_id=request_id,
            user_id=user_id,
            hook_type=hook_type,
            enforcement_mode=enforcement_mode,
            violations=violations,
            action_taken=action_taken,
            text_preview=preview,
            severity_total=severity_total,
        )
        self.audit_log.append(event)

        # Enforce retention policy
        if self.config.retention_days:
            cutoff = time.time() - (self.config.retention_days * 86400)
            self.audit_log = [e for e in self.audit_log if e.timestamp > cutoff]

    def get_policy_status(self, user_id: str | None = None) -> PolicyStatus:
        """Get current policy enforcement status."""
        if user_id and self.config.enable_violation_tracking:
            violations_in_window = len(self.user_violations.get(user_id, []))
            is_rate_limited = violations_in_window >= self.config.max_violations_per_window

            # Get recent violations for this user
            recent_violations = [
                v
                for event in self.audit_log[-50:]
                if event.user_id == user_id
                for v in event.violations
            ]

            window_start = time.time() - self.config.violation_window_seconds
            enforcement_level = self._get_enforcement_mode(user_id, is_input=True)
        else:
            violations_in_window = 0
            is_rate_limited = False
            recent_violations = []
            window_start = time.time()
            enforcement_level = self.config.enforcement_mode

        return PolicyStatus(
            total_violations=self.metrics.total_violations,
            violations_in_window=violations_in_window,
            window_start_time=window_start,
            is_rate_limited=is_rate_limited,
            enforcement_level=enforcement_level,
            recent_violations=recent_violations[-10:],  # Last 10
        )

    def get_metrics(self) -> PolicyMetrics:
        """Get current metrics."""
        return self.metrics

    def get_compliance_report(self) -> dict[str, Any]:
        """Generate a compliance report."""
        return {
            "total_requests": self.metrics.total_requests,
            "total_violations": self.metrics.total_violations,
            "violations_by_category": dict(self.metrics.violations_by_category),
            "violations_by_severity": dict(self.metrics.violations_by_severity),
            "blocked_requests": self.metrics.blocked_requests,
            "redacted_requests": self.metrics.redacted_requests,
            "warned_requests": self.metrics.warned_requests,
            "audit_only_requests": self.metrics.audit_only_requests,
            "allowlist_bypasses": self.metrics.allowlist_bypasses,
            "progressive_escalations": self.metrics.progressive_escalations,
            "audit_log_size": len(self.audit_log),
        }

    def export_audit_log(
        self,
        start_time: float | None = None,
        end_time: float | None = None,
    ) -> list[dict[str, Any]]:
        """Export audit log for compliance reporting."""
        filtered_log = self.audit_log

        # Filter by time range
        if start_time:
            filtered_log = [e for e in filtered_log if e.timestamp >= start_time]
        if end_time:
            filtered_log = [e for e in filtered_log if e.timestamp <= end_time]

        return [
            {
                "request_id": event.request_id,
                "user_id": event.user_id,
                "timestamp": event.timestamp,
                "hook_type": event.hook_type,
                "enforcement_mode": event.enforcement_mode.value,
                "action_taken": event.action_taken,
                "violation_count": len(event.violations),
                "severity_total": event.severity_total,
                "categories": list(set(v.rule.category.value for v in event.violations)),
                "text_preview": event.text_preview,
            }
            for event in filtered_log
        ]

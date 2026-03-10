"""Token Budget Enforcement Plugin implementation."""

import logging
import time
from typing import Any

from mellea.plugins import MelleaPlugin, PluginResult, block
from mellea.plugins.base import PluginContext
from mellea.plugins.hooks.generation import GenerationPostCallPayload, GenerationPreCallPayload

from .config import BudgetConfig, BudgetMetrics, BudgetStatus, TokenUsage

logger = logging.getLogger(__name__)


class BudgetExceededError(Exception):
    """Raised when token budget is exceeded in strict mode."""

    def __init__(self, message: str, budget_status: BudgetStatus):
        super().__init__(message)
        self.budget_status = budget_status


class TokenBudgetEnforcer(MelleaPlugin):
    """Plugin that enforces token budget limits.

    This plugin hooks into the generation pipeline to:
    1. Estimate token usage before generation
    2. Check against configured budget limits
    3. Block or warn when limits are exceeded
    4. Track actual token usage after generation
    5. Send alerts when approaching limits
    """

    def __init__(self, config: BudgetConfig | None = None):
        """Initialize the token budget enforcer.

        Args:
            config: Budget configuration. If None, uses default config.
        """
        from mellea.plugins import PluginConfig

        super().__init__(
            PluginConfig(
                name="token-budget-enforcer",
                hooks=["generation_pre_call", "generation_post_call"],
                priority=8,  # Run early but after routing plugins
            )
        )
        self.config = config or BudgetConfig()

        # State tracking
        self.metrics = BudgetMetrics()
        self.usage_history: list[TokenUsage] = []
        self.session_tokens_used = 0
        self.user_daily_tokens: dict[str, int] = {}  # user_id -> tokens
        self.global_daily_tokens = 0
        self.alert_sent = False

        # Reset tracking
        self.last_daily_reset = time.time()
        self.last_monthly_reset = time.time()

        logger.info(
            f"TokenBudgetEnforcer initialized: "
            f"session_limit={self.config.session_token_limit}, "
            f"request_limit={self.config.request_token_limit}, "
            f"mode={self.config.enforcement_mode}"
        )

    async def generation_pre_call(
        self, payload: GenerationPreCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before LLM generation.

        Estimates token usage and checks against budget limits.
        """
        request_id = payload.request_id or f"req_{int(time.time() * 1000)}"
        user_id = self._extract_user_id(context)

        # Check if we need to reset budgets
        self._check_reset_periods()

        # Extract prompt text
        prompt = self._extract_prompt(payload)
        if not prompt:
            logger.warning(f"[{request_id}] Could not extract prompt from payload")
            return None

        # Estimate token usage
        estimated_input_tokens = self._estimate_tokens(prompt)
        estimated_output_tokens = self._estimate_output_tokens(estimated_input_tokens)
        estimated_system_tokens = self._estimate_system_tokens(payload)
        estimated_total = 0

        if self.config.count_input_tokens:
            estimated_total += estimated_input_tokens
        if self.config.count_output_tokens:
            estimated_total += estimated_output_tokens
        if self.config.count_system_tokens:
            estimated_total += estimated_system_tokens

        # Check request limit
        if self.config.request_token_limit is not None:
            if estimated_total > self.config.request_token_limit:
                self.metrics.blocked_requests += 1
                logger.warning(
                    f"[{request_id}] Request exceeds token limit: "
                    f"{estimated_total} > {self.config.request_token_limit}"
                )
                if self.config.enforcement_mode == "strict":
                    return block(
                        f"Request exceeds token limit ({estimated_total} > {self.config.request_token_limit})",
                        code="REQUEST_TOKEN_LIMIT_EXCEEDED",
                        details={
                            "estimated_tokens": estimated_total,
                            "limit": self.config.request_token_limit,
                        },
                    )
                elif self.config.enforcement_mode == "warn":
                    self.metrics.warned_requests += 1
                    logger.warning(f"[{request_id}] Proceeding despite token limit (warn mode)")

        # Check session limit
        if self.config.session_token_limit is not None:
            projected_total = self.session_tokens_used + estimated_total
            limit = self.config.session_token_limit

            if self.config.enforcement_mode == "soft":
                limit = int(limit * self.config.soft_limit_multiplier)

            if projected_total > limit:
                # Check grace period
                if projected_total > limit + self.config.grace_period_tokens:
                    self.metrics.blocked_requests += 1
                    self.metrics.budget_exhaustion_count += 1
                    logger.error(
                        f"[{request_id}] Session budget exhausted: "
                        f"{projected_total} > {limit}"
                    )
                    if self.config.enforcement_mode == "strict":
                        return block(
                            f"Session token budget exhausted ({self.session_tokens_used}/{self.config.session_token_limit})",
                            code="SESSION_BUDGET_EXCEEDED",
                            details={
                                "tokens_used": self.session_tokens_used,
                                "estimated_request_tokens": estimated_total,
                                "limit": self.config.session_token_limit,
                            },
                        )
                    elif self.config.enforcement_mode == "warn":
                        self.metrics.warned_requests += 1
                        logger.warning(f"[{request_id}] Proceeding despite budget exhaustion (warn mode)")
                else:
                    logger.info(f"[{request_id}] Using grace period tokens")

        # Check user daily limit
        if self.config.enable_per_user_tracking and self.config.user_daily_limit is not None:
            if user_id:
                user_tokens = self.user_daily_tokens.get(user_id, 0)
                if user_tokens + estimated_total > self.config.user_daily_limit:
                    self.metrics.blocked_requests += 1
                    logger.warning(
                        f"[{request_id}] User {user_id} daily limit exceeded: "
                        f"{user_tokens + estimated_total} > {self.config.user_daily_limit}"
                    )
                    if self.config.enforcement_mode == "strict":
                        return block(
                            f"User daily token limit exceeded ({user_tokens}/{self.config.user_daily_limit})",
                            code="USER_DAILY_LIMIT_EXCEEDED",
                            details={
                                "user_id": user_id,
                                "tokens_used": user_tokens,
                                "limit": self.config.user_daily_limit,
                            },
                        )

        # Check global daily limit
        if self.config.global_daily_limit is not None:
            if self.global_daily_tokens + estimated_total > self.config.global_daily_limit:
                self.metrics.blocked_requests += 1
                logger.warning(
                    f"[{request_id}] Global daily limit exceeded: "
                    f"{self.global_daily_tokens + estimated_total} > {self.config.global_daily_limit}"
                )
                if self.config.enforcement_mode == "strict":
                    return block(
                        f"Global daily token limit exceeded ({self.global_daily_tokens}/{self.config.global_daily_limit})",
                        code="GLOBAL_DAILY_LIMIT_EXCEEDED",
                        details={
                            "tokens_used": self.global_daily_tokens,
                            "limit": self.config.global_daily_limit,
                        },
                    )

        # Check for budget alerts
        if self.config.enable_budget_alerts and not self.alert_sent:
            if self.config.session_token_limit is not None:
                usage_pct = (self.session_tokens_used / self.config.session_token_limit) * 100
                if usage_pct >= self.config.alert_threshold_pct:
                    self._send_budget_alert(usage_pct)

        # Log detailed usage if enabled
        if self.config.enable_detailed_logging:
            logger.info(
                f"[{request_id}] Token estimate: "
                f"input={estimated_input_tokens}, "
                f"output={estimated_output_tokens}, "
                f"system={estimated_system_tokens}, "
                f"total={estimated_total}"
            )

        return None  # Allow request to proceed

    async def generation_post_call(
        self, payload: GenerationPostCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires after LLM generation.

        Tracks actual token usage and updates budgets.
        """
        request_id = payload.request_id or "unknown"
        user_id = self._extract_user_id(context)

        # Extract actual token usage from response
        actual_tokens = self._extract_actual_tokens(payload)
        if actual_tokens is None:
            # Fallback to estimation if backend doesn't provide token counts
            prompt = self._extract_prompt_from_context(context)
            response = self._extract_response(payload)
            actual_tokens = {
                "input_tokens": self._estimate_tokens(prompt) if prompt else 0,
                "output_tokens": self._estimate_tokens(response) if response else 0,
                "system_tokens": 0,
            }

        input_tokens = actual_tokens.get("input_tokens", 0)
        output_tokens = actual_tokens.get("output_tokens", 0)
        system_tokens = actual_tokens.get("system_tokens", 0)

        total_tokens = 0
        if self.config.count_input_tokens:
            total_tokens += input_tokens
        if self.config.count_output_tokens:
            total_tokens += output_tokens
        if self.config.count_system_tokens:
            total_tokens += system_tokens

        # Update budgets
        self.session_tokens_used += total_tokens
        if user_id and self.config.enable_per_user_tracking:
            self.user_daily_tokens[user_id] = self.user_daily_tokens.get(user_id, 0) + total_tokens
        self.global_daily_tokens += total_tokens

        # Calculate cost
        estimated_cost = 0.0
        if self.config.enable_cost_tracking:
            estimated_cost = (total_tokens / 1000) * self.config.cost_per_1k_tokens

        # Record usage
        model = self._extract_model(payload)
        usage = TokenUsage(
            request_id=request_id,
            user_id=user_id,
            timestamp=time.time(),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            system_tokens=system_tokens,
            total_tokens=total_tokens,
            estimated_cost_usd=estimated_cost,
            model=model,
        )
        self.usage_history.append(usage)

        # Update metrics
        self.metrics.total_requests += 1
        self.metrics.total_tokens_used += total_tokens
        self.metrics.total_input_tokens += input_tokens
        self.metrics.total_output_tokens += output_tokens
        self.metrics.total_system_tokens += system_tokens
        self.metrics.total_cost_usd += estimated_cost
        self.metrics.avg_tokens_per_request = (
            self.metrics.total_tokens_used / self.metrics.total_requests
        )
        self.metrics.peak_tokens_per_request = max(
            self.metrics.peak_tokens_per_request, total_tokens
        )

        # Track by user
        if user_id:
            self.metrics.tokens_by_user[user_id] = (
                self.metrics.tokens_by_user.get(user_id, 0) + total_tokens
            )

        # Track by model
        self.metrics.tokens_by_model[model] = (
            self.metrics.tokens_by_model.get(model, 0) + total_tokens
        )

        logger.debug(
            f"[{request_id}] Token usage: "
            f"input={input_tokens}, output={output_tokens}, total={total_tokens}, "
            f"session_total={self.session_tokens_used}"
        )

        return None

    def _extract_prompt(self, payload: GenerationPreCallPayload) -> str:
        """Extract prompt text from the payload."""
        if hasattr(payload.action, "description"):
            return str(payload.action.description)
        elif hasattr(payload.action, "text"):
            return str(payload.action.text)
        elif hasattr(payload.action, "__str__"):
            return str(payload.action)
        return ""

    def _extract_prompt_from_context(self, context: PluginContext) -> str:
        """Extract prompt from context (for post-call hook)."""
        # This is a simplified version - real implementation would need to
        # access the original prompt from the context
        return ""

    def _extract_response(self, payload: GenerationPostCallPayload) -> str:
        """Extract response text from the payload."""
        if hasattr(payload.model_output, "value"):
            return str(payload.model_output.value)
        elif hasattr(payload.model_output, "text"):
            return str(payload.model_output.text)
        elif hasattr(payload.model_output, "__str__"):
            return str(payload.model_output)
        return ""

    def _extract_user_id(self, context: PluginContext) -> str | None:
        """Extract user ID from context."""
        # This would need to be implemented based on how user IDs are stored
        # in the Mellea context. For now, return None.
        return None

    def _extract_model(self, payload: GenerationPostCallPayload) -> str:
        """Extract model name from payload."""
        if hasattr(payload, "model_options") and payload.model_options:
            return payload.model_options.get("model", "unknown")
        return "unknown"

    def _extract_actual_tokens(self, payload: GenerationPostCallPayload) -> dict[str, int] | None:
        """Extract actual token counts from backend response."""
        # This would need backend-specific implementation
        # For now, return None to trigger estimation fallback
        return None

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count for text."""
        if not text:
            return 0

        # Simple estimation: ~4 characters per token
        # Real implementation would use tiktoken or similar
        base_estimate = len(text) / 4

        # Apply estimation method multiplier
        if self.config.token_estimation_method == "conservative":
            return int(base_estimate * 1.5)
        elif self.config.token_estimation_method == "optimistic":
            return int(base_estimate * 0.8)
        else:  # accurate
            return int(base_estimate)

    def _estimate_output_tokens(self, input_tokens: int) -> int:
        """Estimate output tokens based on input tokens."""
        # Conservative estimate: output is typically similar to input
        return input_tokens

    def _estimate_system_tokens(self, payload: GenerationPreCallPayload) -> int:
        """Estimate system prompt tokens."""
        # Simplified - would need to extract actual system prompt
        return 50  # Typical system prompt size

    def _check_reset_periods(self):
        """Check if budgets need to be reset based on reset_period."""
        current_time = time.time()

        if self.config.reset_period == "daily":
            # Check if 24 hours have passed
            if current_time - self.last_daily_reset >= 86400:
                self._reset_daily_budgets()
                self.last_daily_reset = current_time

        elif self.config.reset_period == "monthly":
            # Simplified monthly reset - would need proper date handling
            if current_time - self.last_monthly_reset >= 2592000:  # ~30 days
                self._reset_monthly_budgets()
                self.last_monthly_reset = current_time

    def _reset_daily_budgets(self):
        """Reset daily budget counters."""
        logger.info("Resetting daily budgets")
        self.user_daily_tokens.clear()
        self.global_daily_tokens = 0
        self.alert_sent = False

    def _reset_monthly_budgets(self):
        """Reset monthly budget counters."""
        logger.info("Resetting monthly budgets")
        # Would implement monthly-specific resets here
        self._reset_daily_budgets()

    def _send_budget_alert(self, usage_pct: float):
        """Send budget alert when threshold is reached."""
        self.alert_sent = True
        self.metrics.alerts_sent += 1

        logger.warning(
            f"Budget alert: {usage_pct:.1f}% of session budget consumed "
            f"({self.session_tokens_used}/{self.config.session_token_limit} tokens)"
        )

        # In production, would send to webhook
        if self.config.alert_webhook:
            # Would implement webhook call here
            pass

    def get_budget_status(self) -> BudgetStatus:
        """Get current budget status."""
        session_remaining = None
        if self.config.session_token_limit is not None:
            session_remaining = self.config.session_token_limit - self.session_tokens_used

        user_daily_remaining = None
        if self.config.user_daily_limit is not None:
            # Would calculate for specific user
            user_daily_remaining = self.config.user_daily_limit

        global_daily_remaining = None
        if self.config.global_daily_limit is not None:
            global_daily_remaining = self.config.global_daily_limit - self.global_daily_tokens

        budget_exhausted = False
        if self.config.session_token_limit is not None:
            budget_exhausted = self.session_tokens_used >= self.config.session_token_limit

        return BudgetStatus(
            session_tokens_used=self.session_tokens_used,
            session_tokens_remaining=session_remaining,
            request_tokens_used=0,  # Would track current request
            user_daily_tokens_used=0,  # Would track for specific user
            user_daily_tokens_remaining=user_daily_remaining,
            global_daily_tokens_used=self.global_daily_tokens,
            global_daily_tokens_remaining=global_daily_remaining,
            total_cost_usd=self.metrics.total_cost_usd,
            alert_triggered=self.alert_sent,
            budget_exhausted=budget_exhausted,
        )

    def get_usage_report(self) -> dict[str, Any]:
        """Get detailed usage report."""
        return {
            "metrics": {
                "total_requests": self.metrics.total_requests,
                "total_tokens_used": self.metrics.total_tokens_used,
                "total_input_tokens": self.metrics.total_input_tokens,
                "total_output_tokens": self.metrics.total_output_tokens,
                "total_system_tokens": self.metrics.total_system_tokens,
                "avg_tokens_per_request": round(self.metrics.avg_tokens_per_request, 1),
                "peak_tokens_per_request": self.metrics.peak_tokens_per_request,
                "total_cost_usd": round(self.metrics.total_cost_usd, 4),
                "blocked_requests": self.metrics.blocked_requests,
                "warned_requests": self.metrics.warned_requests,
                "alerts_sent": self.metrics.alerts_sent,
            },
            "budget": {
                "session_limit": self.config.session_token_limit,
                "session_used": self.session_tokens_used,
                "session_remaining": (
                    self.config.session_token_limit - self.session_tokens_used
                    if self.config.session_token_limit is not None
                    else None
                ),
                "utilization_pct": (
                    round(100 * self.session_tokens_used / self.config.session_token_limit, 1)
                    if self.config.session_token_limit is not None
                    else 0
                ),
            },
            "by_user": dict(self.metrics.tokens_by_user),
            "by_model": dict(self.metrics.tokens_by_model),
            "recent_usage": [
                {
                    "request_id": u.request_id,
                    "timestamp": u.timestamp,
                    "total_tokens": u.total_tokens,
                    "model": u.model,
                    "cost_usd": round(u.estimated_cost_usd, 4),
                }
                for u in self.usage_history[-10:]  # Last 10 requests
            ],
        }

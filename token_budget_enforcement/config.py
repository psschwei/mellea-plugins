"""Configuration for Token Budget Enforcement Plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class BudgetConfig:
    """Configuration for token budget enforcement.

    Attributes:
        session_token_limit: Maximum tokens allowed per session (None = unlimited).
        request_token_limit: Maximum tokens allowed per request (None = unlimited).
        user_daily_limit: Maximum tokens per user per day (None = unlimited).
        user_monthly_limit: Maximum tokens per user per month (None = unlimited).
        global_daily_limit: Maximum tokens across all users per day (None = unlimited).
        enforcement_mode: How to handle budget exhaustion.
            - "strict": Block requests when budget exceeded
            - "warn": Log warning but continue
            - "soft": Allow small overages (up to soft_limit_multiplier)
        soft_limit_multiplier: Allow up to this multiple of limit in soft mode (e.g., 1.1 = 10% overage).
        token_estimation_method: How to estimate tokens before generation.
            - "conservative": Overestimate to be safe (1.5x actual)
            - "accurate": Use tiktoken or similar for precise estimation
            - "optimistic": Underestimate to allow more requests (0.8x actual)
        count_input_tokens: Include input tokens in budget.
        count_output_tokens: Include output tokens in budget.
        count_system_tokens: Include system prompt tokens in budget.
        enable_token_tracking: Track actual token usage (requires backend support).
        enable_budget_alerts: Send alerts when approaching limits.
        alert_threshold_pct: Send alert when this % of budget is consumed (e.g., 80).
        alert_webhook: Webhook URL for budget alerts.
        enable_per_user_tracking: Track budgets per user ID.
        enable_cost_tracking: Also track estimated costs alongside tokens.
        cost_per_1k_tokens: Cost per 1K tokens for cost estimation (USD).
        reset_period: How often to reset budgets.
            - "session": Reset per session (default)
            - "daily": Reset at midnight UTC
            - "monthly": Reset on 1st of month
            - "never": Never reset (cumulative)
        grace_period_tokens: Allow this many tokens even after limit reached (for graceful degradation).
        enable_detailed_logging: Log every token usage event.
    """

    # Budget limits
    session_token_limit: int | None = 10000
    request_token_limit: int | None = 2000
    user_daily_limit: int | None = None
    user_monthly_limit: int | None = None
    global_daily_limit: int | None = None

    # Enforcement
    enforcement_mode: Literal["strict", "warn", "soft"] = "strict"
    soft_limit_multiplier: float = 1.1
    grace_period_tokens: int = 100

    # Token estimation
    token_estimation_method: Literal["conservative", "accurate", "optimistic"] = "conservative"
    count_input_tokens: bool = True
    count_output_tokens: bool = True
    count_system_tokens: bool = True
    enable_token_tracking: bool = True

    # Alerting
    enable_budget_alerts: bool = False
    alert_threshold_pct: float = 80.0
    alert_webhook: str | None = None

    # Advanced features
    enable_per_user_tracking: bool = False
    enable_cost_tracking: bool = False
    cost_per_1k_tokens: float = 0.002
    reset_period: Literal["session", "daily", "monthly", "never"] = "session"
    enable_detailed_logging: bool = False

    def __post_init__(self):
        """Validate configuration."""
        if self.soft_limit_multiplier < 1.0:
            raise ValueError("soft_limit_multiplier must be >= 1.0")
        if not (0.0 <= self.alert_threshold_pct <= 100.0):
            raise ValueError("alert_threshold_pct must be between 0 and 100")
        if self.enable_budget_alerts and not self.alert_webhook:
            raise ValueError("alert_webhook required when enable_budget_alerts=True")
        if self.enable_cost_tracking and self.cost_per_1k_tokens <= 0:
            raise ValueError("cost_per_1k_tokens must be positive when enable_cost_tracking=True")


@dataclass
class TokenUsage:
    """Record of token usage for a single request."""

    request_id: str
    user_id: str | None
    timestamp: float
    input_tokens: int
    output_tokens: int
    system_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    model: str
    was_blocked: bool = False
    block_reason: str | None = None


@dataclass
class BudgetStatus:
    """Current budget status."""

    session_tokens_used: int
    session_tokens_remaining: int | None
    request_tokens_used: int
    user_daily_tokens_used: int
    user_daily_tokens_remaining: int | None
    global_daily_tokens_used: int
    global_daily_tokens_remaining: int | None
    total_cost_usd: float
    alert_triggered: bool
    budget_exhausted: bool


@dataclass
class BudgetMetrics:
    """Aggregated budget metrics."""

    total_requests: int = 0
    total_tokens_used: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_system_tokens: int = 0
    total_cost_usd: float = 0.0
    blocked_requests: int = 0
    warned_requests: int = 0
    alerts_sent: int = 0
    avg_tokens_per_request: float = 0.0
    peak_tokens_per_request: int = 0
    budget_exhaustion_count: int = 0
    tokens_by_user: dict[str, int] = field(default_factory=dict)
    tokens_by_model: dict[str, int] = field(default_factory=dict)

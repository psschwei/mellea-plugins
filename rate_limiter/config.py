"""Configuration for Rate Limiter Plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting.

    Attributes:
        requests_per_minute: Maximum requests per minute (None = unlimited).
        requests_per_hour: Maximum requests per hour (None = unlimited).
        requests_per_day: Maximum requests per day (None = unlimited).
        tokens_per_minute: Maximum tokens per minute (None = unlimited).
        tokens_per_hour: Maximum tokens per hour (None = unlimited).
        tokens_per_day: Maximum tokens per day (None = unlimited).
        per_user_limits: Enable per-user rate limiting.
        per_model_limits: Enable per-model rate limiting.
        per_backend_limits: Enable per-backend rate limiting.
        user_requests_per_minute: Per-user request limit per minute.
        user_tokens_per_minute: Per-user token limit per minute.
        model_requests_per_minute: Per-model request limit per minute.
        backend_requests_per_minute: Per-backend request limit per minute.
        algorithm: Rate limiting algorithm.
            - "token_bucket": Token bucket algorithm (default, allows bursts)
            - "sliding_window": Sliding window algorithm (more accurate)
            - "fixed_window": Fixed window algorithm (simple, less accurate)
        burst_multiplier: Allow bursts up to this multiple of rate (token bucket only).
        enforcement_mode: How to handle rate limit exhaustion.
            - "block": Block requests immediately (default)
            - "queue": Queue requests and process when capacity available
            - "downgrade": Downgrade to slower/cheaper models
            - "warn": Log warning but continue
        queue_max_size: Maximum queue size when enforcement_mode="queue".
        queue_timeout_seconds: Maximum time to wait in queue before rejecting.
        enable_distributed: Use distributed rate limiting (requires Redis).
        redis_url: Redis URL for distributed rate limiting.
        redis_key_prefix: Prefix for Redis keys.
        enable_burst_allowance: Allow temporary bursts above limit.
        burst_window_seconds: Time window for burst allowance.
        enable_rate_limit_headers: Add rate limit info to response headers.
        enable_retry_after: Include Retry-After header when rate limited.
        enable_detailed_logging: Log every rate limit check.
        enable_metrics: Collect detailed rate limiting metrics.
    """

    # Global rate limits
    requests_per_minute: int | None = 60
    requests_per_hour: int | None = None
    requests_per_day: int | None = None
    tokens_per_minute: int | None = None
    tokens_per_hour: int | None = None
    tokens_per_day: int | None = None

    # Per-entity limits
    per_user_limits: bool = False
    per_model_limits: bool = False
    per_backend_limits: bool = False
    user_requests_per_minute: int | None = 10
    user_tokens_per_minute: int | None = 10000
    model_requests_per_minute: int | None = 30
    backend_requests_per_minute: int | None = 50

    # Algorithm configuration
    algorithm: Literal["token_bucket", "sliding_window", "fixed_window"] = "token_bucket"
    burst_multiplier: float = 1.5
    enable_burst_allowance: bool = True
    burst_window_seconds: int = 10

    # Enforcement
    enforcement_mode: Literal["block", "queue", "downgrade", "warn"] = "block"
    queue_max_size: int = 100
    queue_timeout_seconds: int = 30

    # Distributed rate limiting
    enable_distributed: bool = False
    redis_url: str | None = None
    redis_key_prefix: str = "mellea:ratelimit:"

    # Response headers
    enable_rate_limit_headers: bool = True
    enable_retry_after: bool = True

    # Observability
    enable_detailed_logging: bool = False
    enable_metrics: bool = True

    def __post_init__(self):
        """Validate configuration."""
        if self.burst_multiplier < 1.0:
            raise ValueError("burst_multiplier must be >= 1.0")
        if self.algorithm != "token_bucket" and self.burst_multiplier != 1.5:
            raise ValueError("burst_multiplier only applies to token_bucket algorithm")
        if self.enforcement_mode == "queue":
            if self.queue_max_size <= 0:
                raise ValueError("queue_max_size must be positive when enforcement_mode='queue'")
            if self.queue_timeout_seconds <= 0:
                raise ValueError("queue_timeout_seconds must be positive when enforcement_mode='queue'")
        if self.enable_distributed and not self.redis_url:
            raise ValueError("redis_url required when enable_distributed=True")
        if not any([
            self.requests_per_minute,
            self.requests_per_hour,
            self.requests_per_day,
            self.tokens_per_minute,
            self.tokens_per_hour,
            self.tokens_per_day,
        ]):
            raise ValueError("At least one rate limit must be configured")


@dataclass
class RateLimitStatus:
    """Current rate limit status for an entity."""

    entity_id: str  # user_id, model_id, backend_id, or "global"
    entity_type: Literal["global", "user", "model", "backend"]
    requests_remaining: int | None
    tokens_remaining: int | None
    reset_time: float  # Unix timestamp when limit resets
    retry_after_seconds: int | None  # Seconds to wait before retry
    is_rate_limited: bool
    current_queue_size: int = 0


@dataclass
class RateLimitEvent:
    """Record of a rate limit event."""

    timestamp: float
    entity_id: str
    entity_type: Literal["global", "user", "model", "backend"]
    request_id: str
    was_allowed: bool
    was_queued: bool
    was_blocked: bool
    requests_remaining: int | None
    tokens_remaining: int | None
    retry_after_seconds: int | None
    queue_position: int | None = None


@dataclass
class RateLimitMetrics:
    """Aggregated rate limiting metrics."""

    total_requests: int = 0
    allowed_requests: int = 0
    blocked_requests: int = 0
    queued_requests: int = 0
    downgraded_requests: int = 0
    warned_requests: int = 0
    total_queue_time_seconds: float = 0.0
    avg_queue_time_seconds: float = 0.0
    max_queue_time_seconds: float = 0.0
    queue_timeouts: int = 0
    burst_allowances_used: int = 0
    rate_limit_hits_by_entity: dict[str, int] = field(default_factory=dict)
    requests_by_entity: dict[str, int] = field(default_factory=dict)
    tokens_by_entity: dict[str, int] = field(default_factory=dict)

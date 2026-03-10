"""Rate Limiter Plugin for Mellea.

This plugin enforces rate limits on LLM requests to prevent API quota exhaustion,
enforce fair usage, and protect against abuse.

Example:
    >>> from rate_limiter import RateLimiter, RateLimitConfig
    >>> from mellea import start_session
    >>>
    >>> config = RateLimitConfig(
    ...     requests_per_minute=60,
    ...     algorithm="token_bucket",
    ...     enforcement_mode="block"
    ... )
    >>> limiter = RateLimiter(config)
    >>>
    >>> with start_session(backend="ollama", plugins=[limiter]) as m:
    ...     result = m.instruct("What is machine learning?")
"""

from .config import RateLimitConfig, RateLimitEvent, RateLimitMetrics, RateLimitStatus
from .plugin import RateLimitExceededError, RateLimiter

__all__ = [
    "RateLimiter",
    "RateLimitConfig",
    "RateLimitExceededError",
    "RateLimitStatus",
    "RateLimitMetrics",
    "RateLimitEvent",
]

__version__ = "0.1.0"

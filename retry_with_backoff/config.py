"""Configuration for retry with backoff plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class RetryConfig:
    """Configuration for retry with backoff.

    Attributes:
        max_attempts: Maximum number of retry attempts (including initial attempt)
        initial_delay: Initial delay in seconds before first retry
        max_delay: Maximum delay in seconds between retries
        backoff_multiplier: Multiplier for exponential backoff (e.g., 2.0 doubles delay each time)
        jitter: Add random jitter to delays (0.0-1.0, where 1.0 = up to 100% jitter)
        retry_on_timeout: Retry on timeout errors
        retry_on_rate_limit: Retry on rate limit errors
        retry_on_server_error: Retry on 5xx server errors
        retry_on_network_error: Retry on network/connection errors
        retryable_exceptions: List of exception types to retry on
        non_retryable_exceptions: List of exception types to never retry
        retry_on_status_codes: HTTP status codes to retry on
        circuit_breaker_threshold: Number of consecutive failures before opening circuit (0 to disable)
        circuit_breaker_timeout: Seconds to wait before attempting to close circuit
    """

    max_attempts: int = 3
    initial_delay: float = 1.0
    max_delay: float = 60.0
    backoff_multiplier: float = 2.0
    jitter: float = 0.1
    retry_on_timeout: bool = True
    retry_on_rate_limit: bool = True
    retry_on_server_error: bool = True
    retry_on_network_error: bool = True
    retryable_exceptions: list[type[Exception]] = field(default_factory=list)
    non_retryable_exceptions: list[type[Exception]] = field(default_factory=list)
    retry_on_status_codes: list[int] = field(
        default_factory=lambda: [429, 500, 502, 503, 504]
    )
    circuit_breaker_threshold: int = 5
    circuit_breaker_timeout: float = 60.0

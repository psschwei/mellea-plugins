"""Configuration for circuit breaker plugin."""

from dataclasses import dataclass
from enum import Enum


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Blocking requests
    HALF_OPEN = "half_open"  # Testing recovery


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker.

    Attributes:
        failure_threshold: Number of consecutive failures before opening circuit
        success_threshold: Number of consecutive successes in half-open to close circuit
        timeout: Seconds to wait before transitioning from open to half-open
        half_open_max_calls: Maximum calls allowed in half-open state for testing
        excluded_exceptions: Exception types that don't count as failures
        monitor_window: Time window in seconds for tracking failure rate (0 = disabled)
        failure_rate_threshold: Failure rate (0.0-1.0) to open circuit in monitor window
        min_calls_in_window: Minimum calls before failure rate is considered
    """

    failure_threshold: int = 5
    success_threshold: int = 2
    timeout: float = 60.0
    half_open_max_calls: int = 3
    excluded_exceptions: list[type[Exception]] = None
    monitor_window: float = 0.0
    failure_rate_threshold: float = 0.5
    min_calls_in_window: int = 10

    def __post_init__(self):
        """Initialize default values."""
        if self.excluded_exceptions is None:
            self.excluded_exceptions = []

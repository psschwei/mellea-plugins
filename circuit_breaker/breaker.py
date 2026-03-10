"""Core circuit breaker implementation."""

import logging
import time
from collections import deque
from collections.abc import Callable
from typing import Any

from circuit_breaker.config import CircuitBreakerConfig, CircuitState

logger = logging.getLogger(__name__)


class CircuitBreakerError(Exception):
    """Raised when circuit breaker is open."""



class CircuitBreaker:
    """Circuit breaker implementation with state machine.

    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Circuit is open, requests fail immediately
    - HALF_OPEN: Testing recovery, limited requests allowed
    """

    def __init__(self, name: str, config: CircuitBreakerConfig):
        """Initialize circuit breaker.

        Args:
            name: Name of the circuit (e.g., backend name)
            config: Circuit breaker configuration
        """
        self.name = name
        self.config = config
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time: float | None = None
        self.half_open_calls = 0

        # For failure rate monitoring
        self.call_history: deque[tuple[float, bool]] = deque()  # (timestamp, success)

    def _clean_old_calls(self) -> None:
        """Remove calls outside the monitoring window."""
        if self.config.monitor_window <= 0:
            return

        cutoff_time = time.time() - self.config.monitor_window
        while self.call_history and self.call_history[0][0] < cutoff_time:
            self.call_history.popleft()

    def _calculate_failure_rate(self) -> float:
        """Calculate failure rate in the monitoring window.

        Returns:
            Failure rate (0.0-1.0), or 0.0 if insufficient data
        """
        if self.config.monitor_window <= 0:
            return 0.0

        self._clean_old_calls()

        if len(self.call_history) < self.config.min_calls_in_window:
            return 0.0

        failures = sum(1 for _, success in self.call_history if not success)
        return failures / len(self.call_history)

    def _should_open_by_rate(self) -> bool:
        """Check if circuit should open based on failure rate.

        Returns:
            True if failure rate exceeds threshold
        """
        if self.config.monitor_window <= 0:
            return False

        failure_rate = self._calculate_failure_rate()
        return failure_rate >= self.config.failure_rate_threshold

    def _transition_to_open(self) -> None:
        """Transition circuit to OPEN state."""
        self.state = CircuitState.OPEN
        self.last_failure_time = time.time()
        logger.warning(
            f"Circuit breaker '{self.name}' opened after {self.failure_count} failures"
        )

    def _transition_to_half_open(self) -> None:
        """Transition circuit to HALF_OPEN state."""
        self.state = CircuitState.HALF_OPEN
        self.half_open_calls = 1  # First call that triggered transition
        self.success_count = 0
        logger.info(f"Circuit breaker '{self.name}' entering half-open state")

    def _transition_to_closed(self) -> None:
        """Transition circuit to CLOSED state."""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.half_open_calls = 0
        logger.info(f"Circuit breaker '{self.name}' closed after successful recovery")

    def can_execute(self) -> bool:
        """Check if a request can be executed.

        Returns:
            True if request should be allowed

        Raises:
            CircuitBreakerError: If circuit is open
        """
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            # Check if timeout has elapsed
            if self.last_failure_time is not None:
                elapsed = time.time() - self.last_failure_time
                if elapsed >= self.config.timeout:
                    self._transition_to_half_open()
                    return True

            raise CircuitBreakerError(
                f"Circuit breaker '{self.name}' is open. "
                f"Retry after {self.config.timeout}s timeout."
            )

        if self.state == CircuitState.HALF_OPEN:
            # Allow limited calls in half-open state
            if self.half_open_calls < self.config.half_open_max_calls:
                self.half_open_calls += 1
                return True

            raise CircuitBreakerError(
                f"Circuit breaker '{self.name}' is half-open. "
                f"Maximum test calls ({self.config.half_open_max_calls}) reached."
            )

        return False

    def record_success(self) -> None:
        """Record a successful operation."""
        # Track in history for rate monitoring
        if self.config.monitor_window > 0:
            self.call_history.append((time.time(), True))

        if self.state == CircuitState.CLOSED:
            # Reset failure count on success
            self.failure_count = 0

        elif self.state == CircuitState.HALF_OPEN:
            self.success_count += 1
            logger.debug(
                f"Circuit breaker '{self.name}' success in half-open: "
                f"{self.success_count}/{self.config.success_threshold}"
            )

            # Transition to closed if enough successes
            if self.success_count >= self.config.success_threshold:
                self._transition_to_closed()

    def record_failure(self, error: Exception) -> None:
        """Record a failed operation.

        Args:
            error: The exception that occurred
        """
        # Check if exception should be excluded
        for exc_type in self.config.excluded_exceptions:
            if isinstance(error, exc_type):
                logger.debug(
                    f"Circuit breaker '{self.name}' ignoring excluded exception: "
                    f"{type(error).__name__}"
                )
                return

        # Track in history for rate monitoring
        if self.config.monitor_window > 0:
            self.call_history.append((time.time(), False))

        if self.state == CircuitState.CLOSED:
            self.failure_count += 1
            logger.debug(
                f"Circuit breaker '{self.name}' failure: "
                f"{self.failure_count}/{self.config.failure_threshold}"
            )

            # Check consecutive failures threshold
            if self.failure_count >= self.config.failure_threshold:
                self._transition_to_open()
                return

            # Check failure rate threshold
            if self._should_open_by_rate():
                logger.warning(
                    f"Circuit breaker '{self.name}' opening due to high failure rate: "
                    f"{self._calculate_failure_rate():.2%}"
                )
                self._transition_to_open()

        elif self.state == CircuitState.HALF_OPEN:
            # Any failure in half-open returns to open
            logger.warning(
                f"Circuit breaker '{self.name}' failed in half-open state, "
                f"returning to open"
            )
            self._transition_to_open()

    def get_state(self) -> dict[str, Any]:
        """Get current circuit breaker state.

        Returns:
            Dictionary with state information
        """
        state_info = {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "half_open_calls": self.half_open_calls,
        }

        if self.config.monitor_window > 0:
            self._clean_old_calls()
            state_info["failure_rate"] = self._calculate_failure_rate()
            state_info["calls_in_window"] = len(self.call_history)

        if self.state == CircuitState.OPEN and self.last_failure_time is not None:
            elapsed = time.time() - self.last_failure_time
            state_info["time_until_half_open"] = max(0, self.config.timeout - elapsed)

        return state_info

    async def execute(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Execute a function with circuit breaker protection.

        Args:
            func: Function to execute (can be sync or async)
            *args: Positional arguments
            **kwargs: Keyword arguments

        Returns:
            Result of the function

        Raises:
            CircuitBreakerError: If circuit is open
        """
        import asyncio

        # Check if execution is allowed
        self.can_execute()

        try:
            # Execute function
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)

            # Record success
            self.record_success()
            return result

        except Exception as e:
            # Record failure
            self.record_failure(e)
            raise

"""Core retry logic with exponential backoff."""

import asyncio
import logging
import random
import time
from collections.abc import Callable
from typing import Any, TypeVar

from retry_with_backoff.config import RetryConfig

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryExhaustedError(Exception):
    """Raised when all retry attempts have been exhausted."""



class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is open."""



class CircuitBreaker:
    """Simple circuit breaker implementation."""

    def __init__(self, threshold: int, timeout: float):
        """Initialize circuit breaker.

        Args:
            threshold: Number of consecutive failures before opening
            timeout: Seconds to wait before attempting to close
        """
        self.threshold = threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time: float | None = None
        self.is_open = False

    def record_success(self) -> None:
        """Record a successful operation."""
        self.failure_count = 0
        self.is_open = False
        self.last_failure_time = None

    def record_failure(self) -> None:
        """Record a failed operation."""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.failure_count >= self.threshold:
            self.is_open = True
            logger.warning(
                f"Circuit breaker opened after {self.failure_count} consecutive failures"
            )

    def can_attempt(self) -> bool:
        """Check if an attempt can be made.

        Returns:
            True if circuit is closed or half-open
        """
        if not self.is_open:
            return True

        # Check if timeout has elapsed (half-open state)
        if self.last_failure_time is not None:
            elapsed = time.time() - self.last_failure_time
            if elapsed >= self.timeout:
                logger.info("Circuit breaker entering half-open state")
                self.is_open = False
                return True

        return False


class RetryHandler:
    """Handles retry logic with exponential backoff."""

    def __init__(self, config: RetryConfig):
        """Initialize retry handler.

        Args:
            config: Retry configuration
        """
        self.config = config
        self.circuit_breaker: CircuitBreaker | None = None

        if config.circuit_breaker_threshold > 0:
            self.circuit_breaker = CircuitBreaker(
                config.circuit_breaker_threshold, config.circuit_breaker_timeout
            )

    def should_retry(self, error: Exception, attempt: int) -> bool:
        """Determine if an error should be retried.

        Args:
            error: The exception that occurred
            attempt: Current attempt number (1-indexed)

        Returns:
            True if the error should be retried (based on error type, not attempt count)
        """
        # Note: Attempt count checking is done in execute_with_retry

        # Check non-retryable exceptions first
        for exc_type in self.config.non_retryable_exceptions:
            if isinstance(error, exc_type):
                logger.debug(
                    f"Not retrying non-retryable exception: {type(error).__name__}"
                )
                return False

        # Check retryable exceptions
        for exc_type in self.config.retryable_exceptions:
            if isinstance(error, exc_type):
                logger.debug(f"Retrying retryable exception: {type(error).__name__}")
                return True

        # Check for common transient errors
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        if self.config.retry_on_timeout and (
            "timeout" in error_str
            or "timed out" in error_str
            or "timeout" in error_type
        ):
            return True

        if self.config.retry_on_rate_limit and (
            "rate limit" in error_str or "429" in error_str
        ):
            return True

        if self.config.retry_on_server_error and any(
            code in error_str for code in ["500", "502", "503", "504"]
        ):
            return True

        if self.config.retry_on_network_error and any(
            term in error_str
            for term in ["connection", "network", "unreachable", "refused"]
        ):
            return True

        # Check for HTTP status codes if available
        if hasattr(error, "status_code"):
            if error.status_code in self.config.retry_on_status_codes:
                return True

        return False

    def calculate_delay(self, attempt: int) -> float:
        """Calculate delay before next retry with exponential backoff and jitter.

        Args:
            attempt: Current attempt number (1-indexed)

        Returns:
            Delay in seconds
        """
        # Exponential backoff: initial_delay * (multiplier ^ (attempt - 1))
        delay = self.config.initial_delay * (
            self.config.backoff_multiplier ** (attempt - 1)
        )

        # Cap at max_delay
        delay = min(delay, self.config.max_delay)

        # Add jitter
        if self.config.jitter > 0:
            jitter_amount = delay * self.config.jitter * random.random()
            delay += jitter_amount

        return delay

    async def execute_with_retry(
        self, func: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> Any:
        """Execute a function with retry logic.

        Args:
            func: Function to execute (can be sync or async)
            *args: Positional arguments for the function
            **kwargs: Keyword arguments for the function

        Returns:
            Result of the function

        Raises:
            RetryExhaustedError: If all retry attempts are exhausted
            CircuitBreakerOpenError: If circuit breaker is open
        """
        last_error: Exception | None = None

        for attempt in range(1, self.config.max_attempts + 1):
            # Check circuit breaker
            if self.circuit_breaker and not self.circuit_breaker.can_attempt():
                raise CircuitBreakerOpenError(
                    f"Circuit breaker is open after {self.circuit_breaker.failure_count} failures"
                )

            try:
                # Execute function (handle both sync and async)
                if asyncio.iscoroutinefunction(func):
                    result = await func(*args, **kwargs)
                else:
                    result = func(*args, **kwargs)

                # Success - record and return
                if self.circuit_breaker:
                    self.circuit_breaker.record_success()

                if attempt > 1:
                    logger.info(f"Retry succeeded on attempt {attempt}")

                return result

            except Exception as e:
                last_error = e

                # Record failure for circuit breaker
                if self.circuit_breaker:
                    self.circuit_breaker.record_failure()

                # Check if we should retry
                if not self.should_retry(e, attempt):
                    logger.debug(
                        f"Not retrying error on attempt {attempt}: {type(e).__name__}: {e}"
                    )
                    raise

                # If this is the last attempt, raise RetryExhaustedError
                if attempt >= self.config.max_attempts:
                    logger.error(
                        f"All {self.config.max_attempts} retry attempts exhausted. "
                        f"Last error: {type(e).__name__}: {e}"
                    )
                    raise RetryExhaustedError(
                        f"Failed after {self.config.max_attempts} attempts. Last error: {e}"
                    ) from e

                # Calculate delay and retry
                delay = self.calculate_delay(attempt)
                logger.warning(
                    f"Attempt {attempt}/{self.config.max_attempts} failed: {type(e).__name__}: {e}. "
                    f"Retrying in {delay:.2f}s..."
                )
                await asyncio.sleep(delay)

        # Should never reach here, but just in case
        raise RetryExhaustedError(
            f"Failed after {self.config.max_attempts} attempts. Last error: {last_error}"
        ) from last_error

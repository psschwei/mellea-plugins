"""Fallback router implementation."""

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from fallback_router.config import FallbackConfig

logger = logging.getLogger(__name__)


@dataclass
class ModelHealth:
    """Track health status of a model.

    Attributes:
        model_id: The model identifier
        is_healthy: Current health status
        consecutive_failures: Number of consecutive failures
        consecutive_successes: Number of consecutive successes
        last_check_time: Timestamp of last health check
        total_requests: Total number of requests to this model
        total_failures: Total number of failures
        total_fallbacks: Number of times this model was used as fallback
    """

    model_id: str
    is_healthy: bool = True
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    last_check_time: float = field(default_factory=time.time)
    total_requests: int = 0
    total_failures: int = 0
    total_fallbacks: int = 0


class FallbackRouter:
    """Router that handles model fallbacks.

    This router maintains health status for models and automatically
    switches to backup models when the primary fails.

    Example:
        >>> config = FallbackConfig(
        ...     model_priority=["gpt-4", "gpt-3.5-turbo", "claude-3-sonnet"],
        ...     health_check_enabled=True
        ... )
        >>> router = FallbackRouter(config)
        >>> model = router.get_next_model()
    """

    def __init__(self, config: FallbackConfig):
        """Initialize the fallback router.

        Args:
            config: Fallback configuration
        """
        self.config = config
        self.model_health: dict[str, ModelHealth] = {}
        self._initialize_models()
        self._health_check_task: asyncio.Task | None = None

        if config.health_check_enabled:
            logger.info("Health checking enabled for fallback router")

    def _initialize_models(self) -> None:
        """Initialize health tracking for all models in priority list."""
        for model_id in self.config.model_priority:
            self.model_health[model_id] = ModelHealth(model_id=model_id)
        logger.info(
            f"Initialized fallback router with {len(self.config.model_priority)} models: "
            f"{', '.join(self.config.model_priority)}"
        )

    def should_fallback(self, error: Exception) -> bool:
        """Determine if an error should trigger fallback.

        Args:
            error: The error that occurred

        Returns:
            True if fallback should be attempted
        """
        error_type = type(error).__name__
        error_msg = str(error).lower()

        # Check for timeout errors
        if self.config.fallback_on_timeout and (
            "timeout" in error_msg
            or error_type in ["TimeoutError", "asyncio.TimeoutError"]
        ):
            logger.debug(f"Fallback triggered by timeout: {error}")
            return True

        # Check for rate limit errors
        if self.config.fallback_on_rate_limit and (
            "rate limit" in error_msg
            or "429" in error_msg
            or error_type == "RateLimitError"
        ):
            logger.debug(f"Fallback triggered by rate limit: {error}")
            return True

        # Check for server errors
        if self.config.fallback_on_server_error and (
            "500" in error_msg
            or "502" in error_msg
            or "503" in error_msg
            or "504" in error_msg
            or error_type in ["ServerError", "InternalServerError"]
        ):
            logger.debug(f"Fallback triggered by server error: {error}")
            return True

        # Check for network errors
        if self.config.fallback_on_network_error and (
            "connection" in error_msg
            or "network" in error_msg
            or error_type in ["ConnectionError", "NetworkError"]
        ):
            logger.debug(f"Fallback triggered by network error: {error}")
            return True

        return False

    def get_next_model(
        self, current_model: str | None = None, attempt: int = 0
    ) -> str | None:
        """Get the next model to try.

        Args:
            current_model: The model that just failed (if any)
            attempt: Current attempt number (0 = first attempt)

        Returns:
            Next model ID to try, or None if no more fallbacks available
        """
        if attempt >= self.config.max_fallback_attempts:
            logger.warning(
                f"Max fallback attempts ({self.config.max_fallback_attempts}) reached"
            )
            return None

        # Get list of healthy models in priority order
        available_models = [
            model_id
            for model_id in self.config.model_priority
            if self.model_health[model_id].is_healthy
        ]

        if not available_models:
            logger.error("No healthy models available for fallback")
            return None

        # If this is the first attempt, return the primary model
        if current_model is None:
            model = available_models[0]
            logger.debug(f"Using primary model: {model}")
            return model

        # Find the next model in priority order
        try:
            current_index = self.config.model_priority.index(current_model)
            # Look for next healthy model after current one
            for model_id in self.config.model_priority[current_index + 1 :]:
                if self.model_health[model_id].is_healthy:
                    if self.config.alert_on_fallback:
                        logger.warning(
                            f"Falling back from {current_model} to {model_id} "
                            f"(attempt {attempt + 1})"
                        )
                    self.model_health[model_id].total_fallbacks += 1
                    return model_id
        except ValueError:
            logger.warning(f"Current model {current_model} not in priority list")

        logger.error(f"No fallback available after {current_model}")
        return None

    def record_success(self, model_id: str) -> None:
        """Record a successful request for a model.

        Args:
            model_id: The model that succeeded
        """
        if model_id not in self.model_health:
            logger.warning(f"Unknown model {model_id}, initializing health tracking")
            self.model_health[model_id] = ModelHealth(model_id=model_id)

        health = self.model_health[model_id]
        health.total_requests += 1
        health.consecutive_successes += 1
        health.consecutive_failures = 0

        # Mark as healthy if threshold reached
        if (
            not health.is_healthy
            and health.consecutive_successes >= self.config.healthy_threshold
        ):
            health.is_healthy = True
            logger.info(
                f"Model {model_id} marked as healthy after "
                f"{health.consecutive_successes} consecutive successes"
            )

    def record_failure(self, model_id: str, error: Exception) -> None:
        """Record a failed request for a model.

        Args:
            model_id: The model that failed
            error: The error that occurred
        """
        if model_id not in self.model_health:
            logger.warning(f"Unknown model {model_id}, initializing health tracking")
            self.model_health[model_id] = ModelHealth(model_id=model_id)

        health = self.model_health[model_id]
        health.total_requests += 1
        health.total_failures += 1
        health.consecutive_failures += 1
        health.consecutive_successes = 0

        # Mark as unhealthy if threshold reached
        if (
            health.is_healthy
            and health.consecutive_failures >= self.config.unhealthy_threshold
        ):
            health.is_healthy = False
            logger.warning(
                f"Model {model_id} marked as unhealthy after "
                f"{health.consecutive_failures} consecutive failures"
            )

    def get_metrics(self) -> dict[str, Any]:
        """Get fallback metrics for all models.

        Returns:
            Dictionary of metrics per model
        """
        metrics = {}
        for model_id, health in self.model_health.items():
            success_rate = (
                (health.total_requests - health.total_failures) / health.total_requests
                if health.total_requests > 0
                else 0.0
            )
            metrics[model_id] = {
                "is_healthy": health.is_healthy,
                "total_requests": health.total_requests,
                "total_failures": health.total_failures,
                "total_fallbacks": health.total_fallbacks,
                "success_rate": success_rate,
                "consecutive_failures": health.consecutive_failures,
                "consecutive_successes": health.consecutive_successes,
            }
        return metrics

    async def start_health_checks(self) -> None:
        """Start periodic health checks for models."""
        if not self.config.health_check_enabled:
            return

        async def health_check_loop() -> None:
            while True:
                await asyncio.sleep(self.config.health_check_interval)
                # In a real implementation, this would ping each model
                # For now, we just log that health checks are running
                logger.debug("Running health checks for models")

        self._health_check_task = asyncio.create_task(health_check_loop())

    async def stop_health_checks(self) -> None:
        """Stop periodic health checks."""
        if self._health_check_task:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass
            self._health_check_task = None

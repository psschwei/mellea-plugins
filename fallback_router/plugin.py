"""Fallback router plugin implementation."""

import logging
from typing import Any

from fallback_router.config import FallbackConfig
from fallback_router.router import FallbackRouter
from mellea.core.base import Component
from mellea.plugins import hook

logger = logging.getLogger(__name__)


class FallbackRouterPlugin:
    """Plugin for automatic model fallback on failures.

    This plugin intercepts generation errors and automatically switches
    to backup models based on configured priority list.

    Example:
        >>> from mellea import MelleaSession
        >>> from fallback_router import FallbackRouterPlugin, FallbackConfig
        >>>
        >>> config = FallbackConfig(
        ...     model_priority=["gpt-4", "gpt-3.5-turbo", "claude-3-sonnet"],
        ...     health_check_enabled=True
        ... )
        >>> plugin = FallbackRouterPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(self, config: FallbackConfig | None = None):
        """Initialize the fallback router plugin.

        Args:
            config: Fallback configuration. If None, uses default config.
        """
        self.config = config or FallbackConfig()
        self.router = FallbackRouter(self.config)
        self._current_attempt: dict[str, int] = {}  # Track attempts per request
        self._current_model: dict[
            str, str | None
        ] = {}  # Track current model per request
        logger.info(
            f"Fallback router plugin initialized with {len(self.config.model_priority)} models"
        )

    def _get_request_id(self, kwargs: dict[str, Any]) -> str:
        """Generate a unique request ID from hook kwargs.

        Args:
            kwargs: Hook keyword arguments

        Returns:
            Request identifier
        """
        # Use component or generation context to identify request
        component = kwargs.get("component")
        if component:
            return f"component_{id(component)}"
        return f"request_{id(kwargs)}"

    @hook("generation_pre_call")
    async def select_model(self, **kwargs: Any) -> dict[str, Any]:
        """Select the appropriate model before generation.

        Args:
            **kwargs: Hook arguments including model_id, sampling_params, etc.

        Returns:
            Dictionary with potentially modified model_id
        """
        request_id = self._get_request_id(kwargs)
        current_attempt = self._current_attempt.get(request_id, 0)
        current_model = self._current_model.get(request_id)

        # Get next model to try
        next_model = self.router.get_next_model(current_model, current_attempt)

        if next_model is None:
            logger.error("No models available for fallback")
            return {}

        # Update tracking
        self._current_model[request_id] = next_model

        # Override model_id if we have a fallback
        if current_model is not None and next_model != current_model:
            logger.info(f"Switching from {current_model} to {next_model}")
            return {"model_id": next_model}

        return {}

    @hook("generation_post_call")
    async def handle_generation_result(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Handle generation results and errors.

        Args:
            error: The error that occurred (if any)
            **kwargs: Hook arguments

        Returns:
            Empty dict or raises error if no fallback available
        """
        request_id = self._get_request_id(kwargs)
        current_model = self._current_model.get(request_id)

        if current_model is None:
            # No model selected yet, nothing to do
            return {}

        if error is None:
            # Success! Record it and clean up
            self.router.record_success(current_model)
            self._cleanup_request(request_id)
            return {}

        # Error occurred
        self.router.record_failure(current_model, error)

        # Check if we should fallback
        if not self.router.should_fallback(error):
            logger.debug(f"Error not eligible for fallback: {type(error).__name__}")
            self._cleanup_request(request_id)
            raise error

        # Increment attempt counter
        current_attempt = self._current_attempt.get(request_id, 0)
        self._current_attempt[request_id] = current_attempt + 1

        # Check if we have more fallbacks available
        next_model = self.router.get_next_model(
            current_model, self._current_attempt[request_id]
        )

        if next_model is None:
            logger.error(f"No more fallback models available after {current_model}")
            self._cleanup_request(request_id)
            raise error

        # Signal that we want to retry with the next model
        # The hook system will need to support retry mechanism
        logger.info(f"Will retry with fallback model: {next_model}")
        return {}

    @hook("component_post_error")
    async def handle_component_error(
        self, component: Component, error: Exception, **kwargs: Any
    ) -> dict[str, Any]:
        """Handle component errors with fallback logic.

        Args:
            component: The component that failed
            error: The error that occurred
            **kwargs: Additional hook arguments

        Returns:
            Empty dict or raises error if no fallback available
        """
        request_id = self._get_request_id(kwargs)
        current_model = self._current_model.get(request_id)

        if current_model is None:
            # No model tracking for this component
            return {}

        logger.debug(
            f"Component error in {component.__class__.__name__}: "
            f"{type(error).__name__}: {error}"
        )

        # Record failure
        self.router.record_failure(current_model, error)

        # Check if we should fallback
        if not self.router.should_fallback(error):
            self._cleanup_request(request_id)
            raise error

        # Try to get next model
        current_attempt = self._current_attempt.get(request_id, 0)
        self._current_attempt[request_id] = current_attempt + 1

        next_model = self.router.get_next_model(
            current_model, self._current_attempt[request_id]
        )

        if next_model is None:
            self._cleanup_request(request_id)
            raise error

        return {}

    def _cleanup_request(self, request_id: str) -> None:
        """Clean up tracking for a completed request.

        Args:
            request_id: The request identifier
        """
        self._current_attempt.pop(request_id, None)
        self._current_model.pop(request_id, None)

    def get_metrics(self) -> dict[str, Any]:
        """Get fallback metrics.

        Returns:
            Dictionary of metrics per model
        """
        return self.router.get_metrics()


@hook("generation_pre_call")
async def fallback_router(
    config: FallbackConfig | None = None, **kwargs: Any
) -> dict[str, Any]:
    """Standalone hook function for fallback routing.

    This is a simpler alternative to using the full plugin class.
    Note: This standalone version has limited functionality compared to
    the plugin class as it cannot maintain state across hooks.

    Args:
        config: Optional fallback configuration
        **kwargs: Hook arguments

    Returns:
        Dictionary with potentially modified model_id

    Example:
        >>> from mellea import MelleaSession
        >>> from fallback_router import fallback_router, FallbackConfig
        >>>
        >>> config = FallbackConfig(
        ...     model_priority=["gpt-4", "gpt-3.5-turbo"]
        ... )
        >>> session = MelleaSession(
        ...     hooks=[lambda **kw: fallback_router(config=config, **kw)]
        ... )
    """
    cfg = config or FallbackConfig()

    # For standalone hook, we can only select the primary model
    # Full fallback logic requires stateful plugin
    if cfg.model_priority:
        primary_model = cfg.model_priority[0]
        logger.debug(f"Using primary model: {primary_model}")
        return {"model_id": primary_model}

    return {}

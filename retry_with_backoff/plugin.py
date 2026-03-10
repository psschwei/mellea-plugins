"""Retry with backoff plugin implementation."""

import logging
from typing import Any

from mellea.core.base import Component
from mellea.plugins import hook
from retry_with_backoff.config import RetryConfig
from retry_with_backoff.retry_logic import RetryHandler

logger = logging.getLogger(__name__)


class RetryPlugin:
    """Plugin for automatic retry with exponential backoff.

    This plugin intercepts generation and component errors to automatically
    retry failed operations with exponential backoff and jitter.

    Example:
        >>> from mellea import MelleaSession
        >>> from retry_with_backoff import RetryPlugin, RetryConfig
        >>>
        >>> config = RetryConfig(
        ...     max_attempts=3,
        ...     initial_delay=1.0,
        ...     backoff_multiplier=2.0
        ... )
        >>> plugin = RetryPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(self, config: RetryConfig | None = None):
        """Initialize the retry plugin.

        Args:
            config: Retry configuration. If None, uses default config.
        """
        self.config = config or RetryConfig()
        self.retry_handler = RetryHandler(self.config)
        logger.info(
            f"Retry plugin initialized with max_attempts={self.config.max_attempts}, "
            f"initial_delay={self.config.initial_delay}s"
        )

    @hook("generation_post_call")
    async def retry_generation(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Handle generation errors with retry logic.

        Args:
            error: The error that occurred (if any)
            **kwargs: Additional hook arguments

        Returns:
            Empty dict (error handling is done by re-raising)
        """
        if error is not None:
            logger.debug(f"Generation error detected: {type(error).__name__}: {error}")
            # The hook system will handle the retry by re-executing
            # We just need to determine if it should be retried
            if not self.retry_handler.should_retry(error, 1):
                # Not retryable, let it propagate
                raise error

        return {}

    @hook("component_post_error")
    async def retry_component(
        self, component: Component, error: Exception, **kwargs: Any
    ) -> dict[str, Any]:
        """Handle component errors with retry logic.

        Args:
            component: The component that failed
            error: The error that occurred
            **kwargs: Additional hook arguments

        Returns:
            Empty dict (error handling is done by re-raising)
        """
        logger.debug(
            f"Component error detected in {component.__class__.__name__}: "
            f"{type(error).__name__}: {error}"
        )

        # Determine if error should be retried
        if not self.retry_handler.should_retry(error, 1):
            # Not retryable, let it propagate
            raise error

        return {}

    @hook("tool_post_invoke")
    async def retry_tool(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Handle tool invocation errors with retry logic.

        Args:
            error: The error that occurred (if any)
            **kwargs: Additional hook arguments

        Returns:
            Empty dict (error handling is done by re-raising)
        """
        if error is not None:
            logger.debug(f"Tool error detected: {type(error).__name__}: {error}")

            if not self.retry_handler.should_retry(error, 1):
                # Not retryable, let it propagate
                raise error

        return {}


@hook("generation_post_call")
async def retry_with_backoff(
    error: Exception | None = None, config: RetryConfig | None = None, **kwargs: Any
) -> dict[str, Any]:
    """Standalone hook function for retry with backoff.

    This is a simpler alternative to using the full plugin class.
    Useful when you don't need to share state across hooks.

    Args:
        error: The error that occurred (if any)
        config: Optional retry configuration
        **kwargs: Additional hook arguments

    Returns:
        Empty dict (error handling is done by re-raising)

    Example:
        >>> from mellea import MelleaSession
        >>> from retry_with_backoff import retry_with_backoff, RetryConfig
        >>>
        >>> config = RetryConfig(max_attempts=3)
        >>> session = MelleaSession(hooks=[lambda **kw: retry_with_backoff(config=config, **kw)])
    """
    if error is not None:
        cfg = config or RetryConfig()
        retry_handler = RetryHandler(cfg)

        if not retry_handler.should_retry(error, 1):
            raise error

    return {}

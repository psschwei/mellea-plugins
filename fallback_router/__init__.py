"""Fallback router plugin for Mellea.

This plugin provides automatic model fallback when the primary model fails.
It maintains health status for models and routes requests to backup models
based on configured priority.

Example:
    >>> from mellea import MelleaSession
    >>> from fallback_router import FallbackRouterPlugin, FallbackConfig
    >>>
    >>> config = FallbackConfig(
    ...     model_priority=["gpt-4", "gpt-3.5-turbo", "claude-3-sonnet"],
    ...     health_check_enabled=True,
    ...     max_fallback_attempts=3
    ... )
    >>> plugin = FallbackRouterPlugin(config)
    >>> session = MelleaSession(plugins=[plugin])
"""

from fallback_router.config import FallbackConfig
from fallback_router.plugin import FallbackRouterPlugin, fallback_router
from fallback_router.router import FallbackRouter, ModelHealth

__all__ = [
    "FallbackConfig",
    "FallbackRouter",
    "FallbackRouterPlugin",
    "ModelHealth",
    "fallback_router",
]

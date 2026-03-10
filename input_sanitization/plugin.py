"""Input sanitization plugin implementation."""

import logging
from typing import Any

from input_sanitization.config import InputSanitizationConfig
from input_sanitization.sanitizer import InputSanitizer
from mellea.core.base import Component
from mellea.plugins import hook

logger = logging.getLogger(__name__)


class InputSanitizationPlugin:
    """Plugin for sanitizing user inputs before processing.

    This plugin intercepts component creation to sanitize all string inputs,
    preventing security issues like injection attacks and malformed data.

    Example:
        >>> from mellea import MelleaSession
        >>> from input_sanitization import InputSanitizationPlugin, InputSanitizationConfig
        >>>
        >>> config = InputSanitizationConfig(
        ...     strip_html=True,
        ...     prevent_sql_injection=True,
        ...     mode="warn"
        ... )
        >>> plugin = InputSanitizationPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(self, config: InputSanitizationConfig | None = None):
        """Initialize the input sanitization plugin.

        Args:
            config: Sanitization configuration. If None, uses default config.
        """
        self.config = config or InputSanitizationConfig()
        self.sanitizer = InputSanitizer(self.config)
        logger.info(
            f"Input sanitization plugin initialized with mode={self.config.mode}"
        )

    @hook("component_pre_create")
    async def sanitize_component_inputs(
        self, component: Component, inputs: dict[str, Any], **kwargs: Any
    ) -> dict[str, Any]:
        """Sanitize component inputs before creation.

        Args:
            component: The component being created
            inputs: Input dictionary to sanitize
            **kwargs: Additional hook arguments

        Returns:
            Dictionary with sanitized inputs
        """
        logger.debug(f"Sanitizing inputs for component: {component.__class__.__name__}")

        # Sanitize all string values in the inputs
        sanitized = self.sanitizer.sanitize_dict(inputs)

        # Log if any changes were made
        if sanitized != inputs:
            logger.info(
                f"Sanitized inputs for {component.__class__.__name__}: "
                f"{len(inputs)} fields processed"
            )

        return {"inputs": sanitized}


@hook("component_pre_create")
async def sanitize_input(
    component: Component,
    inputs: dict[str, Any],
    config: InputSanitizationConfig | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Standalone hook function for input sanitization.

    This is a simpler alternative to using the full plugin class.
    Useful when you don't need to share state across hooks.

    Args:
        component: The component being created
        inputs: Input dictionary to sanitize
        config: Optional sanitization configuration
        **kwargs: Additional hook arguments

    Returns:
        Dictionary with sanitized inputs

    Example:
        >>> from mellea import MelleaSession
        >>> from input_sanitization import sanitize_input, InputSanitizationConfig
        >>>
        >>> config = InputSanitizationConfig(strip_html=True)
        >>> session = MelleaSession(hooks=[lambda **kw: sanitize_input(config=config, **kw)])
    """
    cfg = config or InputSanitizationConfig()
    sanitizer = InputSanitizer(cfg)
    sanitized = sanitizer.sanitize_dict(inputs)
    return {"inputs": sanitized}

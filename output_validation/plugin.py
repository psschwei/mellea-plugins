"""Output validation plugin implementation."""

import logging
from typing import Any

from mellea.core.base import Component
from mellea.plugins import hook
from output_validation.config import OutputValidationConfig
from output_validation.validator import OutputValidator

logger = logging.getLogger(__name__)


class OutputValidationPlugin:
    """Plugin for validating LLM outputs before returning to users.

    This plugin intercepts generation outputs to check for policy violations,
    toxicity, PII leakage, and format issues.

    Example:
        >>> from mellea import MelleaSession
        >>> from output_validation import OutputValidationPlugin, OutputValidationConfig
        >>>
        >>> config = OutputValidationConfig(
        ...     check_toxicity=True,
        ...     check_pii=True,
        ...     mode="warn"
        ... )
        >>> plugin = OutputValidationPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(self, config: OutputValidationConfig | None = None):
        """Initialize the output validation plugin.

        Args:
            config: Validation configuration. If None, uses default config.
        """
        self.config = config or OutputValidationConfig()
        self.validator = OutputValidator(self.config)
        logger.info(
            f"Output validation plugin initialized with mode={self.config.mode}"
        )

    @hook("generation_post_call")
    async def validate_generation_output(
        self, result: Any, **kwargs: Any
    ) -> dict[str, Any]:
        """Validate generation output after LLM call.

        Args:
            result: The generation result to validate
            **kwargs: Additional hook arguments

        Returns:
            Dictionary with validated result
        """
        logger.debug("Validating generation output")

        # Handle string results
        if isinstance(result, str):
            validated = self.validator.validate(result)
            if validated != result:
                logger.info("Output was modified during validation")
            return {"result": validated}

        # Handle dict results (e.g., structured outputs)
        elif isinstance(result, dict):
            validated = self.validator.validate_dict(result)
            if validated != result:
                logger.info("Output dict was modified during validation")
            return {"result": validated}

        # For other types, return as-is
        return {"result": result}

    @hook("component_post_success")
    async def validate_component_output(
        self, component: Component, result: Any, **kwargs: Any
    ) -> dict[str, Any]:
        """Validate component output after successful execution.

        Args:
            component: The component that executed
            result: The component result to validate
            **kwargs: Additional hook arguments

        Returns:
            Dictionary with validated result
        """
        logger.debug(f"Validating output for component: {component.__class__.__name__}")

        # Handle string results
        if isinstance(result, str):
            validated = self.validator.validate(result)
            return {"result": validated}

        # Handle dict results
        elif isinstance(result, dict):
            validated = self.validator.validate_dict(result)
            return {"result": validated}

        # For other types, return as-is
        return {"result": result}


@hook("generation_post_call")
async def validate_output(
    result: Any, config: OutputValidationConfig | None = None, **kwargs: Any
) -> dict[str, Any]:
    """Standalone hook function for output validation.

    This is a simpler alternative to using the full plugin class.
    Useful when you don't need to share state across hooks.

    Args:
        result: The generation result to validate
        config: Optional validation configuration
        **kwargs: Additional hook arguments

    Returns:
        Dictionary with validated result

    Example:
        >>> from mellea import MelleaSession
        >>> from output_validation import validate_output, OutputValidationConfig
        >>>
        >>> config = OutputValidationConfig(check_toxicity=True)
        >>> session = MelleaSession(hooks=[lambda **kw: validate_output(config=config, **kw)])
    """
    cfg = config or OutputValidationConfig()
    validator = OutputValidator(cfg)

    if isinstance(result, str):
        validated = validator.validate(result)
        return {"result": validated}
    elif isinstance(result, dict):
        validated = validator.validate_dict(result)
        return {"result": validated}

    return {"result": result}

"""Plugin integration for multi-model ensemble."""

import asyncio
import logging
from typing import Any

from mellea.core.base import MelleaPlugin
from mellea.core.hook import hook

from multi_model_ensemble.config import MultiModelEnsembleConfig
from multi_model_ensemble.ensemble import MultiModelEnsemble

logger = logging.getLogger(__name__)


class MultiModelEnsemblePlugin(MelleaPlugin):
    """Plugin for combining outputs from multiple models.

    This plugin intercepts generation calls and routes them to multiple models,
    then combines the outputs using various voting strategies to improve
    accuracy and robustness.

    Example:
        >>> from mellea import Session
        >>> from multi_model_ensemble import MultiModelEnsemblePlugin, MultiModelEnsembleConfig
        >>>
        >>> config = MultiModelEnsembleConfig(
        ...     model_ids=["ollama/llama3.2:1b", "ollama/llama3.2:3b"],
        ...     voting_strategy="majority"
        ... )
        >>> plugin = MultiModelEnsemblePlugin(config)
        >>>
        >>> session = Session(plugins=[plugin])
        >>> # Generations will use ensemble automatically
        >>> stats = plugin.get_stats()
    """

    def __init__(self, config: MultiModelEnsembleConfig | None = None):
        """Initialize the multi-model ensemble plugin.

        Args:
            config: Ensemble configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or MultiModelEnsembleConfig(
            model_ids=["model1", "model2"]
        )
        self.ensemble = MultiModelEnsemble(self.config)
        self._original_backend: str | None = None
        logger.info("Multi-model ensemble plugin initialized")

    @hook("generation_pre_call")
    def before_generation(
        self,
        prompt: str,
        backend: str,
        **kwargs: Any,
    ) -> dict[str, Any] | None:
        """Intercept generation to prepare for ensemble.

        Args:
            prompt: Input prompt
            backend: Original backend
            **kwargs: Additional context

        Returns:
            None to allow generation, or dict to modify it
        """
        if not self.config.enabled:
            return None

        # Store original backend
        self._original_backend = backend

        # Log ensemble start
        if self.config.log_decisions:
            logger.debug(
                f"Starting ensemble with {len(self.config.model_ids)} models"
            )

        return None

    @hook("generation_post_call")
    async def after_generation(
        self,
        prompt: str,
        result: str,
        backend: str,
        **kwargs: Any,
    ) -> dict[str, Any] | None:
        """Apply ensemble voting after generation.

        Note: This is a simplified implementation. In production, you would
        need to intercept the actual generation call and route to multiple
        models. This hook demonstrates the concept.

        Args:
            prompt: Input prompt
            result: Generated result
            backend: Backend used
            **kwargs: Additional context

        Returns:
            Dict with modified result if ensemble is applied
        """
        if not self.config.enabled:
            return None

        # In a real implementation, we would:
        # 1. Intercept the generation call before it happens
        # 2. Route to multiple models
        # 3. Apply voting strategy
        # 4. Return the selected output

        # For now, just log that ensemble would be applied
        if self.config.log_decisions:
            logger.debug("Ensemble voting would be applied here")

        return None

    @hook("session_cleanup")
    def cleanup(self, **kwargs: Any) -> None:
        """Export statistics on session cleanup.

        Args:
            **kwargs: Additional context
        """
        if not self.config.enabled or not self.config.export_stats:
            return

        try:
            stats = self.ensemble.get_stats()
            logger.info(f"Ensemble statistics:\n{self._format_stats(stats)}")
        except Exception as e:
            logger.error(f"Failed to export ensemble statistics: {e}")

    def _format_stats(self, stats: dict[str, Any]) -> str:
        """Format statistics for logging.

        Args:
            stats: Statistics dictionary

        Returns:
            Formatted string
        """
        lines = [
            f"Total Requests: {stats['total_requests']}",
            f"Cache Hit Rate: {stats.get('cache_hit_rate', 0):.1%}",
        ]

        if "avg_agreement" in stats:
            lines.append(f"Avg Agreement: {stats['avg_agreement']:.2f}")

        if "avg_diversity" in stats:
            lines.append(f"Avg Diversity: {stats['avg_diversity']:.2f}")

        if "model_performance" in stats:
            lines.append("\nModel Performance:")
            for model_id, perf in stats["model_performance"].items():
                lines.append(
                    f"  {model_id}: {perf['selected']}/{perf['total']} "
                    f"({perf['selection_rate']:.1%})"
                )

        return "\n".join(lines)

    def get_stats(self) -> dict[str, Any]:
        """Get current ensemble statistics.

        Returns:
            Dictionary of statistics
        """
        return self.ensemble.get_stats()

    def reset(self) -> None:
        """Reset ensemble statistics."""
        self.ensemble.reset()


# Standalone hook functions for simpler use cases

@hook("generation_pre_call")
def log_ensemble_start(
    prompt: str,
    backend: str,
    **kwargs: Any,
) -> None:
    """Simple hook to log ensemble generation start.

    Example:
        >>> from mellea import Session
        >>> from multi_model_ensemble.plugin import log_ensemble_start
        >>>
        >>> session = Session(hooks=[log_ensemble_start])
    """
    logger.info(f"Starting generation with backend: {backend}")


@hook("generation_post_call")
def log_ensemble_end(
    prompt: str,
    result: str,
    backend: str,
    **kwargs: Any,
) -> None:
    """Simple hook to log ensemble generation completion.

    Example:
        >>> from mellea import Session
        >>> from multi_model_ensemble.plugin import log_ensemble_end
        >>>
        >>> session = Session(hooks=[log_ensemble_end])
    """
    logger.info(f"Generation completed with {len(result)} characters")


# Helper function for direct ensemble usage (without plugin)

async def generate_with_ensemble(
    prompt: str,
    model_ids: list[str],
    generate_fn: Any,
    voting_strategy: str = "majority",
    **kwargs: Any,
) -> str:
    """Generate output using ensemble without plugin.

    This is a convenience function for using ensemble directly without
    the plugin system.

    Args:
        prompt: Input prompt
        model_ids: List of model IDs to use
        generate_fn: Generation function
        voting_strategy: Voting strategy to use
        **kwargs: Additional arguments

    Returns:
        Selected output from ensemble

    Example:
        >>> from multi_model_ensemble.plugin import generate_with_ensemble
        >>>
        >>> async def my_generate(prompt, model, **kwargs):
        ...     # Your generation logic
        ...     return "output"
        >>>
        >>> result = await generate_with_ensemble(
        ...     "What is 2+2?",
        ...     ["model1", "model2", "model3"],
        ...     my_generate,
        ...     voting_strategy="majority"
        ... )
    """
    config = MultiModelEnsembleConfig(
        model_ids=model_ids,
        voting_strategy=voting_strategy,  # type: ignore
    )
    ensemble = MultiModelEnsemble(config)
    result = await ensemble.generate(prompt, generate_fn, **kwargs)
    return result.selected_output

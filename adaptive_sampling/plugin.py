"""Plugin integration for adaptive sampling."""

import logging
from typing import Any

from mellea.core.base import MelleaPlugin
from mellea.core.hook import hook

from adaptive_sampling.config import AdaptiveSamplingConfig
from adaptive_sampling.sampler import AdaptiveSampler

logger = logging.getLogger(__name__)


class AdaptiveSamplingPlugin(MelleaPlugin):
    """Plugin for dynamically adjusting sampling parameters.

    This plugin analyzes task complexity and adjusts temperature, top_p,
    and top_k parameters to optimize for accuracy, creativity, or consistency.

    Example:
        >>> from mellea import Session
        >>> from adaptive_sampling import AdaptiveSamplingPlugin, AdaptiveSamplingConfig
        >>>
        >>> config = AdaptiveSamplingConfig(
        ...     detect_complexity=True,
        ...     enable_learning=True
        ... )
        >>> plugin = AdaptiveSamplingPlugin(config)
        >>>
        >>> session = Session(
        ...     backend="ollama/llama3.2:1b",
        ...     plugins=[plugin]
        ... )
        >>> # Sampling parameters will be adjusted automatically
    """

    def __init__(self, config: AdaptiveSamplingConfig | None = None):
        """Initialize the adaptive sampling plugin.

        Args:
            config: Sampler configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or AdaptiveSamplingConfig()
        self.sampler = AdaptiveSampler(self.config)
        logger.info("Adaptive sampling plugin initialized")

    @hook("generation_pre_call")
    def before_generation(
        self,
        prompt: str,
        sampling_params: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any] | None:
        """Adjust sampling parameters before generation.

        Args:
            prompt: Input prompt
            sampling_params: Current sampling parameters
            **kwargs: Additional context

        Returns:
            Dict with adjusted sampling parameters
        """
        if not self.config.enabled:
            return None

        # Get task type hint if available
        task_type = kwargs.get("task_type")

        # Get adaptive parameters
        params = self.sampler.get_parameters(prompt, task_type, **kwargs)

        # Build adjusted parameters
        adjusted = {
            "temperature": params.temperature,
            "top_p": params.top_p,
            "top_k": params.top_k,
        }

        # Store parameters for post-generation tracking
        kwargs["_adaptive_params"] = params

        if self.config.log_adjustments:
            logger.debug(
                f"Adjusted sampling: temp={params.temperature:.2f}, "
                f"top_p={params.top_p:.2f}, top_k={params.top_k}, "
                f"complexity={params.complexity.value}"
            )

        return {"sampling_params": adjusted}

    @hook("component_post_success")
    def after_generation(
        self,
        prompt: str,
        result: Any,
        **kwargs: Any,
    ) -> None:
        """Record performance after successful generation.

        Args:
            prompt: Input prompt
            result: Generated result
            **kwargs: Additional context including _adaptive_params
        """
        if not self.config.enabled or not self.config.track_performance:
            return

        # Get parameters used
        params = kwargs.get("_adaptive_params")
        if not params:
            return

        # Get performance metrics
        quality_score = kwargs.get("quality_score", 0.8)  # Default if not provided
        latency = kwargs.get("latency", 0.0)
        hallucination_detected = kwargs.get("hallucination_detected", False)
        consistency_score = kwargs.get("consistency_score", 1.0)

        # Record performance
        self.sampler.record_performance(
            prompt=prompt,
            parameters=params,
            quality_score=quality_score,
            latency=latency,
            hallucination_detected=hallucination_detected,
            consistency_score=consistency_score,
        )

    @hook("session_cleanup")
    def cleanup(self, **kwargs: Any) -> None:
        """Export statistics on session cleanup.

        Args:
            **kwargs: Additional context
        """
        if not self.config.enabled or not self.config.export_stats:
            return

        try:
            stats = self.sampler.get_stats()
            logger.info(f"Adaptive sampling statistics:\n{self._format_stats(stats)}")
        except Exception as e:
            logger.error(f"Failed to export adaptive sampling statistics: {e}")

    def _format_stats(self, stats: dict[str, Any]) -> str:
        """Format statistics for logging.

        Args:
            stats: Statistics dictionary

        Returns:
            Formatted string
        """
        lines = [
            f"Total Requests: {stats['total_requests']}",
            f"Parameter Adjustments: {stats['parameter_adjustments']}",
            f"Performance Records: {stats['performance_records']}",
            f"Task Profiles Cached: {stats['task_profiles_cached']}",
        ]

        if stats.get("complexity_distribution"):
            lines.append("\nComplexity Distribution:")
            for complexity, count in stats["complexity_distribution"].items():
                lines.append(f"  {complexity}: {count}")

        if stats.get("avg_quality_by_complexity"):
            lines.append("\nAverage Quality by Complexity:")
            for complexity, quality in stats["avg_quality_by_complexity"].items():
                lines.append(f"  {complexity}: {quality:.2f}")

        return "\n".join(lines)

    def get_stats(self) -> dict[str, Any]:
        """Get current sampler statistics.

        Returns:
            Dictionary of statistics
        """
        return self.sampler.get_stats()

    def set_manual_override(
        self,
        prompt_pattern: str,
        temperature: float,
        top_p: float,
        top_k: int,
    ) -> None:
        """Set manual parameter override.

        Args:
            prompt_pattern: Pattern to match prompts
            temperature: Override temperature
            top_p: Override top_p
            top_k: Override top_k
        """
        self.sampler.set_manual_override(prompt_pattern, temperature, top_p, top_k)

    def reset(self) -> None:
        """Reset sampler statistics."""
        self.sampler.reset()


# Standalone hook functions for simpler use cases

@hook("generation_pre_call")
def adjust_temperature_by_length(
    prompt: str,
    sampling_params: dict[str, Any] | None = None,
    **kwargs: Any,
) -> dict[str, Any] | None:
    """Simple hook to adjust temperature based on prompt length.

    Example:
        >>> from mellea import Session
        >>> from adaptive_sampling.plugin import adjust_temperature_by_length
        >>>
        >>> session = Session(hooks=[adjust_temperature_by_length])
    """
    # Simple heuristic: shorter prompts get lower temperature
    if len(prompt) < 50:
        temperature = 0.3
    elif len(prompt) < 200:
        temperature = 0.7
    else:
        temperature = 0.9

    logger.debug(f"Adjusted temperature to {temperature} based on prompt length")
    return {"sampling_params": {"temperature": temperature}}


@hook("generation_pre_call")
def reduce_temperature_for_math(
    prompt: str,
    sampling_params: dict[str, Any] | None = None,
    **kwargs: Any,
) -> dict[str, Any] | None:
    """Simple hook to reduce temperature for math problems.

    Example:
        >>> from mellea import Session
        >>> from adaptive_sampling.plugin import reduce_temperature_for_math
        >>>
        >>> session = Session(hooks=[reduce_temperature_for_math])
    """
    # Detect math-related prompts
    if any(char in prompt for char in "0123456789+-*/="):
        logger.debug("Math detected, reducing temperature to 0.2")
        return {"sampling_params": {"temperature": 0.2}}

    return None


@hook("generation_pre_call")
def increase_temperature_for_creative(
    prompt: str,
    sampling_params: dict[str, Any] | None = None,
    **kwargs: Any,
) -> dict[str, Any] | None:
    """Simple hook to increase temperature for creative tasks.

    Example:
        >>> from mellea import Session
        >>> from adaptive_sampling.plugin import increase_temperature_for_creative
        >>>
        >>> session = Session(hooks=[increase_temperature_for_creative])
    """
    # Detect creative prompts
    creative_words = ["create", "write", "imagine", "story", "poem", "creative"]
    if any(word in prompt.lower() for word in creative_words):
        logger.debug("Creative task detected, increasing temperature to 1.0")
        return {"sampling_params": {"temperature": 1.0, "top_p": 0.95}}

    return None

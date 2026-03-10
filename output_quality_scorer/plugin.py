"""Output Quality Scorer plugin for Mellea."""

import logging
from typing import Any

from mellea.core.base import GenerationResult
from mellea.plugins import MelleaPlugin, hook

from output_quality_scorer.config import OutputQualityScorerConfig
from output_quality_scorer.scorer import OutputQualityScorer, QualityScore

logger = logging.getLogger(__name__)


class OutputQualityScorerPlugin(MelleaPlugin):
    """Plugin for scoring LLM output quality.

    This plugin evaluates response quality using heuristics, LLM-as-judge,
    or hybrid approaches. It can flag, block, or retry low-quality responses.

    Example:
        >>> from mellea import Session
        >>> from output_quality_scorer import OutputQualityScorerPlugin, OutputQualityScorerConfig
        >>>
        >>> config = OutputQualityScorerConfig(
        ...     scoring_method=ScoringMethod.HEURISTIC,
        ...     min_quality_threshold=0.5,
        ...     flag_low_quality=True
        ... )
        >>> plugin = OutputQualityScorerPlugin(config)
        >>>
        >>> session = Session(plugins=[plugin])
        >>> # Responses are automatically scored
        >>>
        >>> # Get statistics
        >>> stats = plugin.get_stats()
        >>> print(f"Average quality: {stats['average_score']:.2f}")
    """

    def __init__(self, config: OutputQualityScorerConfig | None = None):
        """Initialize the output quality scorer plugin.

        Args:
            config: Quality scorer configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or OutputQualityScorerConfig()
        self.scorer = OutputQualityScorer(self.config)
        self._retry_counts: dict[int, int] = {}
        self._prompts: dict[int, str] = {}
        logger.info("Output quality scorer plugin initialized")

    @hook("generation_pre_call")
    def on_generation_pre_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        **kwargs: Any,
    ) -> None:
        """Store prompt for later quality scoring.

        Args:
            model_id: Model identifier
            messages: Messages being sent
            **kwargs: Additional generation parameters
        """
        if not self.config.enabled:
            return

        # Extract prompt from messages
        call_id = id(messages)
        for msg in messages:
            if msg.get("role") == "user":
                self._prompts[call_id] = msg.get("content", "")
                break

    @hook("generation_post_call")
    def on_generation_post_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        result: GenerationResult,
        **kwargs: Any,
    ) -> GenerationResult | None:
        """Score response quality after generation.

        Args:
            model_id: Model identifier
            messages: Messages that were sent
            result: Generation result
            **kwargs: Additional generation parameters

        Returns:
            Modified result or None to block the response
        """
        if not self.config.enabled:
            return result

        # Extract response text
        response = result.text if hasattr(result, "text") else str(result)

        # Get prompt
        call_id = id(messages)
        prompt = self._prompts.pop(call_id, None)

        # Score the response
        score = self.scorer.score(
            response=response,
            prompt=prompt,
            model_id=model_id,
        )

        # Handle low quality
        if score.is_low_quality:
            self._handle_low_quality(
                score=score,
                response=response,
                model_id=model_id,
                messages=messages,
            )

            # Block if configured
            if self.config.block_low_quality:
                logger.error(
                    f"Blocking low-quality response "
                    f"(score: {score.overall_score:.2f})"
                )
                return None

            # Retry if configured
            if self.config.auto_retry_low_quality:
                retry_count = self._retry_counts.get(call_id, 0)

                if retry_count < self.config.max_retries:
                    self._retry_counts[call_id] = retry_count + 1
                    logger.info(
                        f"Retrying due to low quality "
                        f"(attempt {retry_count + 1}/{self.config.max_retries})"
                    )
                    # Return None to trigger retry
                    # Note: Actual retry logic would need to be implemented
                    # in the session/backend layer
                    return None
                else:
                    logger.warning(
                        f"Max retries ({self.config.max_retries}) reached, "
                        f"returning low-quality response"
                    )
                    self._retry_counts.pop(call_id, None)

        return result

    @hook("component_post_success")
    def on_component_post_success(
        self,
        component_name: str,
        result: Any,
        **kwargs: Any,
    ) -> None:
        """Score component output quality.

        Args:
            component_name: Name of the component
            result: Component result
            **kwargs: Additional component parameters
        """
        if not self.config.enabled:
            return

        # Score component output if it's a string
        if isinstance(result, str):
            score = self.scorer.score(
                response=result,
                component=component_name,
            )

            if score.is_low_quality and self.config.flag_low_quality:
                logger.warning(
                    f"Low-quality output from component '{component_name}' "
                    f"(score: {score.overall_score:.2f})"
                )

    def _handle_low_quality(
        self,
        score: QualityScore,
        response: str,
        model_id: str,
        messages: list[dict[str, Any]],
    ) -> None:
        """Handle a low-quality response.

        Args:
            score: Quality score
            response: The response
            model_id: Model identifier
            messages: Messages that were sent
        """
        if self.config.flag_low_quality:
            logger.warning(
                f"Low-quality response detected "
                f"(score: {score.overall_score:.2f}): "
                f"{', '.join(score.reasons)}"
            )

    @hook("session_cleanup")
    def on_session_cleanup(self) -> None:
        """Export quality statistics on session cleanup."""
        if not self.config.enabled:
            return

        if self.config.export_scores:
            results = self.scorer.export_results()
            logger.info(f"Quality scoring statistics:\n{results}")

        # Clean up tracking dicts
        self._retry_counts.clear()
        self._prompts.clear()

    def get_stats(self) -> dict[str, Any]:
        """Get scoring statistics.

        Returns:
            Dictionary of statistics
        """
        return self.scorer.get_stats()

    def get_quality_trend(self) -> list[float]:
        """Get recent quality trend.

        Returns:
            List of recent quality scores
        """
        return self.scorer.get_quality_trend()

    def export_results(self, format: str | None = None) -> str:
        """Export scoring results.

        Args:
            format: Export format (json, csv, text). If None, uses config.

        Returns:
            Formatted results string
        """
        return self.scorer.export_results(format)

    def reset(self) -> None:
        """Reset scoring statistics."""
        self.scorer.reset()
        self._retry_counts.clear()
        self._prompts.clear()

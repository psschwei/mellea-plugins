"""A/B Testing Framework plugin for Mellea."""

import logging
import time
from typing import Any

from mellea.core.base import GenerationResult
from mellea.plugins import MelleaPlugin, hook

from ab_testing_framework.config import ABTestConfig
from ab_testing_framework.framework import ABTestFramework

logger = logging.getLogger(__name__)


class ABTestingPlugin(MelleaPlugin):
    """Plugin for A/B testing LLM models.

    This plugin enables comparing two models by splitting traffic between them,
    tracking quality metrics, performing statistical analysis, and determining
    winners based on configurable criteria.

    Example:
        >>> from mellea import Session
        >>> from ab_testing_framework import ABTestingPlugin, ABTestConfig
        >>>
        >>> config = ABTestConfig(
        ...     test_name="gpt4_vs_claude",
        ...     variant_a_model="gpt-4",
        ...     variant_b_model="claude-3",
        ...     traffic_split_strategy=TrafficSplitStrategy.EQUAL,
        ...     auto_winner_selection=True
        ... )
        >>> plugin = ABTestingPlugin(config)
        >>>
        >>> # The plugin will automatically split traffic and track results
        >>> session = Session(plugins=[plugin])
        >>>
        >>> # Get results
        >>> results = plugin.get_results()
        >>> print(results)
    """

    def __init__(self, config: ABTestConfig | None = None):
        """Initialize the A/B testing plugin.

        Args:
            config: A/B test configuration. If None, uses default config.
        """
        super().__init__()
        if config is None:
            raise ValueError(
                "ABTestConfig must be provided with variant_a_model and variant_b_model"
            )
        self.config = config
        self.framework = ABTestFramework(self.config)
        self._generation_start_times: dict[int, float] = {}
        self._generation_variants: dict[int, tuple[str, str]] = {}
        self._generation_inputs: dict[int, str] = {}
        logger.info(f"A/B testing plugin initialized for test '{self.config.test_name}'")

    @hook("generation_pre_call")
    def on_generation_pre_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Assign variant and potentially override model.

        Args:
            model_id: Original model identifier
            messages: Messages being sent
            **kwargs: Additional generation parameters

        Returns:
            Modified kwargs with potentially different model_id
        """
        if not self.config.enabled:
            return kwargs

        # Extract input text for deterministic assignment
        input_text = None
        if messages and self.config.deterministic_assignment:
            # Use last user message as input
            for msg in reversed(messages):
                if msg.get("role") == "user":
                    input_text = msg.get("content", "")
                    break

        # Assign variant
        variant, assigned_model = self.framework.assign_variant(input_text)

        # Track this generation
        call_id = id(messages)
        self._generation_start_times[call_id] = time.time()
        self._generation_variants[call_id] = (variant, assigned_model)
        if input_text:
            self._generation_inputs[call_id] = input_text

        # Override model_id in kwargs
        modified_kwargs = kwargs.copy()
        modified_kwargs["model_id"] = assigned_model

        logger.debug(
            f"A/B test: assigned variant {variant} with model {assigned_model}"
        )

        return modified_kwargs

    @hook("generation_post_call")
    def on_generation_post_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        result: GenerationResult,
        **kwargs: Any,
    ) -> None:
        """Record test result after generation.

        Args:
            model_id: Model identifier (may be overridden)
            messages: Messages that were sent
            result: Generation result
            **kwargs: Additional generation parameters
        """
        if not self.config.enabled:
            return

        # Get tracking info
        call_id = id(messages)
        start_time = self._generation_start_times.pop(call_id, None)
        variant_info = self._generation_variants.pop(call_id, None)
        input_text = self._generation_inputs.pop(call_id, None)

        if start_time is None or variant_info is None:
            logger.warning("No tracking info found for generation call")
            return

        variant, assigned_model = variant_info
        latency = time.time() - start_time

        # Calculate cost (simplified - use actual pricing in production)
        prompt_tokens = getattr(result, "prompt_tokens", 0)
        completion_tokens = getattr(result, "completion_tokens", 0)
        cost = self._estimate_cost(assigned_model, prompt_tokens, completion_tokens)

        # Record result
        self.framework.record_result(
            variant=variant,
            model_id=assigned_model,
            latency=latency,
            cost=cost,
            input_text=input_text,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    def _estimate_cost(
        self, model_id: str, prompt_tokens: int, completion_tokens: int
    ) -> float:
        """Estimate cost for a generation.

        Args:
            model_id: Model identifier
            prompt_tokens: Number of prompt tokens
            completion_tokens: Number of completion tokens

        Returns:
            Estimated cost in dollars
        """
        # Simplified cost estimation
        # In production, use actual pricing tables
        cost_per_1k_prompt = 0.01
        cost_per_1k_completion = 0.03

        if "gpt-4" in model_id.lower():
            cost_per_1k_prompt = 0.03
            cost_per_1k_completion = 0.06
        elif "claude" in model_id.lower():
            cost_per_1k_prompt = 0.015
            cost_per_1k_completion = 0.075

        cost = (
            (prompt_tokens / 1000) * cost_per_1k_prompt
            + (completion_tokens / 1000) * cost_per_1k_completion
        )

        return cost

    @hook("session_cleanup")
    def on_session_cleanup(self) -> None:
        """Export final results on session cleanup."""
        if not self.config.enabled:
            return

        if self.config.export_results:
            results = self.framework.export_results()
            logger.info(f"Final A/B test results:\n{results}")

        # Clean up tracking dicts
        self._generation_start_times.clear()
        self._generation_variants.clear()
        self._generation_inputs.clear()

    def get_results(self) -> dict[str, Any]:
        """Get test results summary.

        Returns:
            Dictionary with test results
        """
        return self.framework.get_results()

    def export_results(self, format: str | None = None) -> str:
        """Export test results.

        Args:
            format: Export format (json, csv, text). If None, uses config.

        Returns:
            Formatted results string
        """
        return self.framework.export_results(format)

    def get_winner(self) -> tuple[str, float] | None:
        """Get the winner if determined.

        Returns:
            Tuple of (variant, confidence) or None if no winner yet
        """
        if self.framework.test.winner:
            return (
                self.framework.test.winner,
                self.framework.test.winner_confidence or 0.0,
            )
        return None

    def reset(self) -> None:
        """Reset test data."""
        self.framework.reset()
        self._generation_start_times.clear()
        self._generation_variants.clear()
        self._generation_inputs.clear()

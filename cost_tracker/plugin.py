"""Cost Tracker plugin implementation."""

import logging
from typing import Any

from cost_tracker.config import CostTrackerConfig
from cost_tracker.tracker import CostTracker
from mellea.plugins import hook

logger = logging.getLogger(__name__)


class CostTrackerPlugin:
    """Plugin for tracking LLM costs.

    This plugin monitors spending across sessions, users, models, and components,
    providing detailed cost breakdowns and budget management.

    Example:
        >>> from mellea import MelleaSession
        >>> from cost_tracker import CostTrackerPlugin, CostTrackerConfig
        >>>
        >>> config = CostTrackerConfig(
        ...     budget_limit=10.0,
        ...     alert_threshold=80.0,
        ...     track_by_model=True
        ... )
        >>> plugin = CostTrackerPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
        >>>
        >>> # Use session normally, costs are tracked automatically
        >>> # Get report at any time
        >>> report = plugin.get_report()
        >>> print(report)
    """

    def __init__(self, config: CostTrackerConfig | None = None):
        """Initialize the cost tracker plugin.

        Args:
            config: Cost tracker configuration. If None, uses default config.
        """
        self.config = config or CostTrackerConfig()
        self.tracker = CostTracker(self.config)
        logger.info("Cost tracker plugin initialized")

    @hook("generation_post_call")
    async def track_generation_cost(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Track cost after generation call.

        Args:
            error: The error that occurred (if any)
            **kwargs: Hook arguments including usage info

        Returns:
            Empty dict or raises error if budget exceeded and blocking enabled
        """
        if not self.config.enabled or error is not None:
            return {}

        # Extract usage information
        usage = kwargs.get("usage")
        if not usage:
            return {}

        # Get token counts
        input_tokens = getattr(usage, "input_tokens", 0)
        output_tokens = getattr(usage, "output_tokens", 0)
        total_tokens = getattr(usage, "total_tokens", input_tokens + output_tokens)

        # Get model_id
        model_id = kwargs.get("model_id", "unknown")

        # Get optional identifiers
        user_id = kwargs.get("user_id")
        session_id = kwargs.get("session_id")
        component = kwargs.get("component")
        if component and hasattr(component, "__name__"):
            component = component.__name__
        elif component and hasattr(component, "name"):
            component = component.name

        # Record cost
        self.tracker.record_cost(
            model_id=model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            user_id=user_id,
            session_id=session_id,
            component=str(component) if component else None,
        )

        # Check if over budget and blocking is enabled
        if self.config.block_on_overage and self.tracker.is_over_budget():
            budget = self.config.budget_limit
            total = self.tracker.get_total_cost()
            raise RuntimeError(
                f"Budget exceeded: ${total:.{self.config.decimal_places}f} / "
                f"${budget:.{self.config.decimal_places}f}. "
                "Request blocked by cost tracker."
            )

        return {}

    @hook("session_cleanup")
    async def generate_final_report(self, **kwargs: Any) -> dict[str, Any]:
        """Generate final cost report on session cleanup.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        if not self.config.enabled or not self.config.report_on_cleanup:
            return {}

        report = self.tracker.get_report()
        logger.info(f"Final cost report:\n{report}")
        return {}

    def get_report(self, format: str | None = None) -> str:
        """Get a cost report.

        Args:
            format: Output format (json, csv, text). If None, uses config.

        Returns:
            Formatted report string
        """
        return self.tracker.get_report(format=format)

    def get_total_cost(self) -> float:
        """Get total cost.

        Returns:
            Total cost in configured currency
        """
        return self.tracker.get_total_cost()

    def get_cost_by_model(self) -> dict[str, float]:
        """Get costs broken down by model.

        Returns:
            Dictionary mapping model_id to total cost
        """
        return self.tracker.get_cost_by_model()

    def get_cost_by_user(self) -> dict[str, float]:
        """Get costs broken down by user.

        Returns:
            Dictionary mapping user_id to total cost
        """
        return self.tracker.get_cost_by_user()

    def get_cost_by_component(self) -> dict[str, float]:
        """Get costs broken down by component.

        Returns:
            Dictionary mapping component name to total cost
        """
        return self.tracker.get_cost_by_component()

    def get_forecast(self) -> dict[str, Any]:
        """Get cost forecast.

        Returns:
            Dictionary with forecast data
        """
        return self.tracker.get_forecast()

    def is_over_budget(self) -> bool:
        """Check if over budget.

        Returns:
            True if over budget, False otherwise
        """
        return self.tracker.is_over_budget()

    def get_stats(self) -> dict[str, Any]:
        """Get tracker statistics.

        Returns:
            Dictionary of tracker stats
        """
        return self.tracker.get_stats()

    def reset(self) -> None:
        """Reset all cost tracking data."""
        self.tracker.reset()


@hook("generation_post_call")
async def track_cost(
    config: CostTrackerConfig | None = None, **kwargs: Any
) -> dict[str, Any]:
    """Standalone hook function for cost tracking.

    This is a simpler alternative to using the full plugin class.
    Note: This standalone version has limited functionality as it cannot
    maintain state across hooks or generate reports.

    Args:
        config: Optional cost tracker configuration
        **kwargs: Hook arguments

    Returns:
        Empty dict

    Example:
        >>> from mellea import MelleaSession
        >>> from cost_tracker import track_cost, CostTrackerConfig
        >>>
        >>> config = CostTrackerConfig(budget_limit=10.0)
        >>> session = MelleaSession(
        ...     hooks=[lambda **kw: track_cost(config=config, **kw)]
        ... )
    """
    cfg = config or CostTrackerConfig()

    if not cfg.enabled:
        return {}

    # Extract usage information
    usage = kwargs.get("usage")
    if not usage:
        return {}

    # Get token counts
    input_tokens = getattr(usage, "input_tokens", 0)
    output_tokens = getattr(usage, "output_tokens", 0)
    model_id = kwargs.get("model_id", "unknown")

    # Log cost (standalone hook cannot maintain state)
    logger.info(
        f"Cost tracking: {model_id} - {input_tokens} in, {output_tokens} out"
    )

    return {}

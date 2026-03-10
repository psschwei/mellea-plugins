"""Core cost tracking logic."""

import json
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from cost_tracker.config import CostTrackerConfig

logger = logging.getLogger(__name__)


@dataclass
class CostEntry:
    """A single cost entry.

    Attributes:
        timestamp: When the cost was incurred
        model_id: Model used
        input_tokens: Number of input tokens
        output_tokens: Number of output tokens
        total_tokens: Total tokens
        input_cost: Cost of input tokens
        output_cost: Cost of output tokens
        total_cost: Total cost
        user_id: Optional user identifier
        session_id: Optional session identifier
        component: Optional component/function name
        tags: Optional custom tags
    """

    timestamp: float
    model_id: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    input_cost: float
    output_cost: float
    total_cost: float
    user_id: str | None = None
    session_id: str | None = None
    component: str | None = None
    tags: dict[str, str] = field(default_factory=dict)


class CostTracker:
    """Tracker for monitoring LLM costs.

    This class tracks costs across sessions, users, models, and components,
    providing detailed breakdowns and budget management.

    Example:
        >>> from cost_tracker import CostTracker, CostTrackerConfig
        >>>
        >>> config = CostTrackerConfig(
        ...     budget_limit=10.0,
        ...     alert_threshold=80.0
        ... )
        >>> tracker = CostTracker(config)
        >>>
        >>> # Record a cost
        >>> tracker.record_cost(
        ...     model_id="gpt-4",
        ...     input_tokens=100,
        ...     output_tokens=50
        ... )
        >>>
        >>> # Get report
        >>> report = tracker.get_report()
        >>> print(report)
    """

    def __init__(self, config: CostTrackerConfig | None = None):
        """Initialize the cost tracker.

        Args:
            config: Cost tracker configuration. If None, uses default config.
        """
        self.config = config or CostTrackerConfig()
        self.entries: list[CostEntry] = []
        self.session_start_time = time.time()
        self._last_export_time = time.time()
        self._alert_sent = False
        logger.info("Cost tracker initialized")

    def record_cost(
        self,
        model_id: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        total_tokens: int | None = None,
        user_id: str | None = None,
        session_id: str | None = None,
        component: str | None = None,
        **tags: str,
    ) -> CostEntry:
        """Record a cost entry.

        Args:
            model_id: Model identifier
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            total_tokens: Total tokens (if None, calculated as input + output)
            user_id: Optional user identifier
            session_id: Optional session identifier
            component: Optional component/function name
            **tags: Additional tags for cost attribution

        Returns:
            The created cost entry
        """
        if not self.config.enabled:
            return CostEntry(
                timestamp=time.time(),
                model_id=model_id,
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                input_cost=0.0,
                output_cost=0.0,
                total_cost=0.0,
            )

        # Calculate total tokens
        if total_tokens is None:
            total_tokens = input_tokens + output_tokens

        # Calculate costs
        input_cost, output_cost = self._calculate_cost(
            model_id, input_tokens, output_tokens
        )
        total_cost = input_cost + output_cost

        # Create entry
        entry = CostEntry(
            timestamp=time.time(),
            model_id=model_id,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            input_cost=input_cost,
            output_cost=output_cost,
            total_cost=total_cost,
            user_id=user_id,
            session_id=session_id,
            component=component,
            tags={**self.config.tags, **tags},
        )

        self.entries.append(entry)

        # Check budget
        if self.config.budget_limit > 0:
            self._check_budget()

        # Auto-export if configured
        if self.config.auto_export_interval > 0:
            if time.time() - self._last_export_time >= self.config.auto_export_interval:
                self._auto_export()

        logger.debug(
            f"Recorded cost: {model_id} - "
            f"{input_tokens} in, {output_tokens} out - "
            f"${total_cost:.{self.config.decimal_places}f}"
        )

        return entry

    def _calculate_cost(
        self, model_id: str, input_tokens: int, output_tokens: int
    ) -> tuple[float, float]:
        """Calculate cost for token usage.

        Args:
            model_id: Model identifier
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens

        Returns:
            Tuple of (input_cost, output_cost)
        """
        # Check for model-specific costs
        if model_id in self.config.model_costs:
            costs = self.config.model_costs[model_id]
            input_rate = costs.get("input", self.config.default_input_cost_per_1k)
            output_rate = costs.get("output", self.config.default_output_cost_per_1k)
        else:
            input_rate = self.config.default_input_cost_per_1k
            output_rate = self.config.default_output_cost_per_1k

        input_cost = (input_tokens / 1000) * input_rate
        output_cost = (output_tokens / 1000) * output_rate

        return input_cost, output_cost

    def _check_budget(self) -> None:
        """Check budget and send alerts if necessary."""
        total_cost = self.get_total_cost()
        budget = self.config.budget_limit

        if budget <= 0:
            return

        percentage = (total_cost / budget) * 100

        # Alert on threshold
        if (
            self.config.alert_on_threshold
            and percentage >= self.config.alert_threshold
            and not self._alert_sent
        ):
            logger.warning(
                f"Cost alert: {percentage:.1f}% of budget used "
                f"(${total_cost:.{self.config.decimal_places}f} / "
                f"${budget:.{self.config.decimal_places}f})"
            )
            self._alert_sent = True

        # Alert on overage
        if self.config.alert_on_overage and total_cost > budget:
            logger.error(
                f"Budget exceeded: ${total_cost:.{self.config.decimal_places}f} / "
                f"${budget:.{self.config.decimal_places}f}"
            )

    def is_over_budget(self) -> bool:
        """Check if current spending exceeds budget.

        Returns:
            True if over budget, False otherwise
        """
        if self.config.budget_limit <= 0:
            return False
        return self.get_total_cost() > self.config.budget_limit

    def get_total_cost(self) -> float:
        """Get total cost across all entries.

        Returns:
            Total cost in configured currency
        """
        return sum(entry.total_cost for entry in self.entries)

    def get_cost_by_model(self) -> dict[str, float]:
        """Get costs broken down by model.

        Returns:
            Dictionary mapping model_id to total cost
        """
        costs: dict[str, float] = defaultdict(float)
        for entry in self.entries:
            costs[entry.model_id] += entry.total_cost
        return dict(costs)

    def get_cost_by_user(self) -> dict[str, float]:
        """Get costs broken down by user.

        Returns:
            Dictionary mapping user_id to total cost
        """
        if not self.config.track_by_user:
            return {}

        costs: dict[str, float] = defaultdict(float)
        for entry in self.entries:
            if entry.user_id:
                costs[entry.user_id] += entry.total_cost
        return dict(costs)

    def get_cost_by_component(self) -> dict[str, float]:
        """Get costs broken down by component.

        Returns:
            Dictionary mapping component name to total cost
        """
        if not self.config.track_by_component:
            return {}

        costs: dict[str, float] = defaultdict(float)
        for entry in self.entries:
            if entry.component:
                costs[entry.component] += entry.total_cost
        return dict(costs)

    def get_token_usage(self) -> dict[str, int]:
        """Get total token usage.

        Returns:
            Dictionary with input, output, and total token counts
        """
        return {
            "input": sum(entry.input_tokens for entry in self.entries),
            "output": sum(entry.output_tokens for entry in self.entries),
            "total": sum(entry.total_tokens for entry in self.entries),
        }

    def get_forecast(self) -> dict[str, Any]:
        """Generate cost forecast based on historical data.

        Returns:
            Dictionary with forecast data
        """
        if not self.config.forecast_enabled or not self.entries:
            return {}

        # Calculate daily average
        session_duration_days = (time.time() - self.session_start_time) / 86400
        if session_duration_days < 0.1:  # Less than ~2.4 hours
            session_duration_days = 0.1  # Minimum to avoid division by zero

        total_cost = self.get_total_cost()
        daily_average = total_cost / session_duration_days

        # Forecast for configured window
        forecast_cost = daily_average * self.config.forecast_window

        return {
            "daily_average": round(daily_average, self.config.decimal_places),
            "forecast_days": self.config.forecast_window,
            "forecast_cost": round(forecast_cost, self.config.decimal_places),
            "forecast_date": (
                datetime.now() + timedelta(days=self.config.forecast_window)
            ).isoformat(),
        }

    def get_report(self, format: str | None = None) -> str:
        """Generate a cost report.

        Args:
            format: Output format (json, csv, text). If None, uses config.

        Returns:
            Formatted report string
        """
        format = format or self.config.export_format

        if format == "json":
            return self._format_json()
        elif format == "csv":
            return self._format_csv()
        else:  # text
            return self._format_text()

    def _format_json(self) -> str:
        """Format report as JSON.

        Returns:
            JSON formatted report
        """
        data = {
            "total_cost": round(self.get_total_cost(), self.config.decimal_places),
            "currency": self.config.currency,
            "total_entries": len(self.entries),
            "token_usage": self.get_token_usage(),
        }

        if self.config.budget_limit > 0:
            data["budget"] = {
                "limit": self.config.budget_limit,
                "used": round(self.get_total_cost(), self.config.decimal_places),
                "remaining": round(
                    self.config.budget_limit - self.get_total_cost(),
                    self.config.decimal_places,
                ),
                "percentage": round(
                    (self.get_total_cost() / self.config.budget_limit) * 100, 2
                ),
            }

        if self.config.track_by_model:
            data["by_model"] = {
                model: round(cost, self.config.decimal_places)
                for model, cost in self.get_cost_by_model().items()
            }

        if self.config.track_by_user:
            data["by_user"] = {
                user: round(cost, self.config.decimal_places)
                for user, cost in self.get_cost_by_user().items()
            }

        if self.config.track_by_component:
            data["by_component"] = {
                comp: round(cost, self.config.decimal_places)
                for comp, cost in self.get_cost_by_component().items()
            }

        if self.config.forecast_enabled:
            data["forecast"] = self.get_forecast()

        return json.dumps(data, indent=2)

    def _format_csv(self) -> str:
        """Format report as CSV.

        Returns:
            CSV formatted report
        """
        lines = [
            "timestamp,model_id,input_tokens,output_tokens,total_tokens,"
            "input_cost,output_cost,total_cost,user_id,session_id,component"
        ]

        for entry in self.entries:
            lines.append(
                f"{entry.timestamp},{entry.model_id},{entry.input_tokens},"
                f"{entry.output_tokens},{entry.total_tokens},"
                f"{entry.input_cost:.{self.config.decimal_places}f},"
                f"{entry.output_cost:.{self.config.decimal_places}f},"
                f"{entry.total_cost:.{self.config.decimal_places}f},"
                f"{entry.user_id or ''},{entry.session_id or ''},{entry.component or ''}"
            )

        return "\n".join(lines)

    def _format_text(self) -> str:
        """Format report as plain text.

        Returns:
            Text formatted report
        """
        lines = ["Cost Tracker Report", "=" * 50, ""]

        total_cost = self.get_total_cost()
        lines.append(
            f"Total Cost: ${total_cost:.{self.config.decimal_places}f} {self.config.currency}"
        )
        lines.append(f"Total Entries: {len(self.entries)}")

        # Token usage
        tokens = self.get_token_usage()
        lines.append(f"\nToken Usage:")
        lines.append(f"  Input: {tokens['input']:,}")
        lines.append(f"  Output: {tokens['output']:,}")
        lines.append(f"  Total: {tokens['total']:,}")

        # Budget
        if self.config.budget_limit > 0:
            budget = self.config.budget_limit
            remaining = budget - total_cost
            percentage = (total_cost / budget) * 100
            lines.append(f"\nBudget:")
            lines.append(f"  Limit: ${budget:.{self.config.decimal_places}f}")
            lines.append(f"  Used: ${total_cost:.{self.config.decimal_places}f}")
            lines.append(f"  Remaining: ${remaining:.{self.config.decimal_places}f}")
            lines.append(f"  Percentage: {percentage:.1f}%")

        # By model
        if self.config.track_by_model:
            by_model = self.get_cost_by_model()
            if by_model:
                lines.append(f"\nCost by Model:")
                for model, cost in sorted(
                    by_model.items(), key=lambda x: x[1], reverse=True
                ):
                    lines.append(f"  {model}: ${cost:.{self.config.decimal_places}f}")

        # By user
        if self.config.track_by_user:
            by_user = self.get_cost_by_user()
            if by_user:
                lines.append(f"\nCost by User:")
                for user, cost in sorted(
                    by_user.items(), key=lambda x: x[1], reverse=True
                ):
                    lines.append(f"  {user}: ${cost:.{self.config.decimal_places}f}")

        # By component
        if self.config.track_by_component:
            by_component = self.get_cost_by_component()
            if by_component:
                lines.append(f"\nCost by Component:")
                for comp, cost in sorted(
                    by_component.items(), key=lambda x: x[1], reverse=True
                ):
                    lines.append(f"  {comp}: ${cost:.{self.config.decimal_places}f}")

        # Forecast
        if self.config.forecast_enabled:
            forecast = self.get_forecast()
            if forecast:
                lines.append(f"\nCost Forecast:")
                lines.append(
                    f"  Daily Average: ${forecast['daily_average']:.{self.config.decimal_places}f}"
                )
                lines.append(
                    f"  {forecast['forecast_days']}-Day Forecast: "
                    f"${forecast['forecast_cost']:.{self.config.decimal_places}f}"
                )

        return "\n".join(lines)

    def _auto_export(self) -> None:
        """Automatically export cost data."""
        if not self.config.export_path:
            logger.warning("Auto-export enabled but no export_path configured")
            return

        try:
            report = self.get_report()
            with open(self.config.export_path, "w") as f:
                f.write(report)
            logger.info(f"Cost data exported to {self.config.export_path}")
            self._last_export_time = time.time()
        except Exception as e:
            logger.error(f"Failed to export cost data: {e}")

    def get_stats(self) -> dict[str, Any]:
        """Get tracker statistics.

        Returns:
            Dictionary of tracker stats
        """
        return {
            "enabled": self.config.enabled,
            "total_entries": len(self.entries),
            "total_cost": round(self.get_total_cost(), self.config.decimal_places),
            "currency": self.config.currency,
            "budget_limit": self.config.budget_limit,
            "over_budget": self.is_over_budget(),
        }

    def reset(self) -> None:
        """Reset all cost tracking data."""
        self.entries.clear()
        self.session_start_time = time.time()
        self._last_export_time = time.time()
        self._alert_sent = False
        logger.info("Cost tracker data reset")

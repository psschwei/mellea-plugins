"""Configuration for the Cost Tracker plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class CostTrackerConfig:
    """Configuration for cost tracking.

    Attributes:
        enabled: Enable cost tracking (default: True)
        track_by_user: Track costs per user (default: False)
        track_by_session: Track costs per session (default: True)
        track_by_model: Track costs per model (default: True)
        track_by_component: Track costs per component/function (default: False)
        default_input_cost_per_1k: Default cost per 1k input tokens in USD (default: 0.01)
        default_output_cost_per_1k: Default cost per 1k output tokens in USD (default: 0.03)
        model_costs: Model-specific pricing overrides (default: {})
        budget_limit: Maximum budget in USD, 0 = unlimited (default: 0.0)
        budget_period: Budget period - session, daily, weekly, monthly (default: session)
        alert_threshold: Alert when cost reaches this percentage of budget (default: 80.0)
        alert_on_threshold: Enable budget threshold alerts (default: True)
        alert_on_overage: Alert when budget is exceeded (default: True)
        block_on_overage: Block requests when budget exceeded (default: False)
        currency: Currency symbol for display (default: USD)
        decimal_places: Decimal places for cost display (default: 4)
        include_free_models: Include free/local models in tracking (default: True)
        export_format: Export format - json, csv, text (default: json)
        auto_export_interval: Seconds between auto-exports, 0 = disabled (default: 0.0)
        export_path: Path for cost exports (default: None)
        report_on_cleanup: Generate report on session cleanup (default: True)
        forecast_enabled: Enable cost forecasting (default: False)
        forecast_window: Days to forecast (default: 7)
        tags: Custom tags for cost attribution (default: {})
    """

    enabled: bool = True
    track_by_user: bool = False
    track_by_session: bool = True
    track_by_model: bool = True
    track_by_component: bool = False
    default_input_cost_per_1k: float = 0.01
    default_output_cost_per_1k: float = 0.03
    model_costs: dict[str, dict[str, float]] = field(default_factory=dict)
    budget_limit: float = 0.0
    budget_period: Literal["session", "daily", "weekly", "monthly"] = "session"
    alert_threshold: float = 80.0
    alert_on_threshold: bool = True
    alert_on_overage: bool = True
    block_on_overage: bool = False
    currency: str = "USD"
    decimal_places: int = 4
    include_free_models: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    auto_export_interval: float = 0.0
    export_path: str | None = None
    report_on_cleanup: bool = True
    forecast_enabled: bool = False
    forecast_window: int = 7
    tags: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.budget_limit < 0:
            raise ValueError("budget_limit must be non-negative")

        if not 0 <= self.alert_threshold <= 100:
            raise ValueError("alert_threshold must be between 0 and 100")

        if self.decimal_places < 0:
            raise ValueError("decimal_places must be non-negative")

        valid_periods = ["session", "daily", "weekly", "monthly"]
        if self.budget_period not in valid_periods:
            raise ValueError(
                f"budget_period must be one of {valid_periods}, got {self.budget_period}"
            )

        valid_formats = ["json", "csv", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

        if self.forecast_window < 1:
            raise ValueError("forecast_window must be at least 1 day")

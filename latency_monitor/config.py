"""Configuration for the Latency Monitor plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class LatencyMonitorConfig:
    """Configuration for latency monitoring.

    Attributes:
        enabled: Enable latency monitoring (default: True)
        latency_threshold: Latency threshold in seconds for alerts (default: 5.0)
        percentile_thresholds: Percentile thresholds for SLA monitoring (default: {})
        track_percentiles: Percentiles to track (default: [50, 95, 99])
        alert_on_threshold: Alert when latency exceeds threshold (default: True)
        alert_on_sla_violation: Alert on SLA violations (default: True)
        sla_p95_threshold: P95 latency SLA in seconds (default: 2.0)
        sla_p99_threshold: P99 latency SLA in seconds (default: 5.0)
        track_by_model: Track latency per model (default: True)
        track_by_component: Track latency per component (default: True)
        window_size: Number of recent requests to track for percentiles (default: 1000)
        alert_cooldown: Seconds between repeated alerts (default: 300.0)
        log_slow_requests: Log details of slow requests (default: True)
        slow_request_details: Include full request details in logs (default: False)
        historical_tracking: Enable historical trend analysis (default: True)
        history_window_hours: Hours of history to keep (default: 24)
        incident_management_enabled: Enable incident management integration (default: False)
        incident_webhook_url: Webhook URL for incident notifications (default: None)
        incident_severity: Severity level for incidents - low, medium, high, critical (default: medium)
        auto_report_interval: Seconds between auto-reports, 0 = disabled (default: 0.0)
        report_on_cleanup: Generate report on session cleanup (default: True)
        export_format: Export format - json, text (default: json)
        regression_detection: Enable performance regression detection (default: False)
        regression_threshold: Percentage increase to trigger regression alert (default: 20.0)
        baseline_window_hours: Hours to use for baseline calculation (default: 24)
    """

    enabled: bool = True
    latency_threshold: float = 5.0
    percentile_thresholds: dict[int, float] = field(default_factory=dict)
    track_percentiles: list[int] = field(default_factory=lambda: [50, 95, 99])
    alert_on_threshold: bool = True
    alert_on_sla_violation: bool = True
    sla_p95_threshold: float = 2.0
    sla_p99_threshold: float = 5.0
    track_by_model: bool = True
    track_by_component: bool = True
    window_size: int = 1000
    alert_cooldown: float = 300.0
    log_slow_requests: bool = True
    slow_request_details: bool = False
    historical_tracking: bool = True
    history_window_hours: int = 24
    incident_management_enabled: bool = False
    incident_webhook_url: str | None = None
    incident_severity: Literal["low", "medium", "high", "critical"] = "medium"
    auto_report_interval: float = 0.0
    report_on_cleanup: bool = True
    export_format: Literal["json", "text"] = "json"
    regression_detection: bool = False
    regression_threshold: float = 20.0
    baseline_window_hours: int = 24

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.latency_threshold <= 0:
            raise ValueError("latency_threshold must be positive")

        if self.sla_p95_threshold <= 0:
            raise ValueError("sla_p95_threshold must be positive")

        if self.sla_p99_threshold <= 0:
            raise ValueError("sla_p99_threshold must be positive")

        if not all(0 <= p <= 100 for p in self.track_percentiles):
            raise ValueError("track_percentiles must be between 0 and 100")

        if self.window_size <= 0:
            raise ValueError("window_size must be positive")

        if self.alert_cooldown < 0:
            raise ValueError("alert_cooldown must be non-negative")

        if self.history_window_hours <= 0:
            raise ValueError("history_window_hours must be positive")

        valid_severities = ["low", "medium", "high", "critical"]
        if self.incident_severity not in valid_severities:
            raise ValueError(
                f"incident_severity must be one of {valid_severities}, "
                f"got {self.incident_severity}"
            )

        valid_formats = ["json", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

        if self.regression_threshold <= 0:
            raise ValueError("regression_threshold must be positive")

        if self.baseline_window_hours <= 0:
            raise ValueError("baseline_window_hours must be positive")

"""Core latency monitoring logic."""

import json
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from latency_monitor.config import LatencyMonitorConfig

logger = logging.getLogger(__name__)


@dataclass
class LatencyEntry:
    """A single latency measurement.

    Attributes:
        timestamp: When the measurement was taken
        latency: Latency in seconds
        model_id: Model used
        component: Component/function name
        success: Whether the request succeeded
        details: Optional additional details
    """

    timestamp: float
    latency: float
    model_id: str
    component: str | None = None
    success: bool = True
    details: dict[str, Any] = field(default_factory=dict)


class LatencyMonitor:
    """Monitor for tracking and alerting on LLM latencies.

    This class tracks latency metrics, calculates percentiles, monitors SLAs,
    and detects performance regressions.

    Example:
        >>> from latency_monitor import LatencyMonitor, LatencyMonitorConfig
        >>>
        >>> config = LatencyMonitorConfig(
        ...     latency_threshold=5.0,
        ...     sla_p95_threshold=2.0
        ... )
        >>> monitor = LatencyMonitor(config)
        >>>
        >>> # Record a latency
        >>> monitor.record_latency(
        ...     latency=1.5,
        ...     model_id="gpt-4",
        ...     component="summarize"
        ... )
        >>>
        >>> # Get report
        >>> report = monitor.get_report()
        >>> print(report)
    """

    def __init__(self, config: LatencyMonitorConfig | None = None):
        """Initialize the latency monitor.

        Args:
            config: Latency monitor configuration. If None, uses default config.
        """
        self.config = config or LatencyMonitorConfig()
        self.entries: deque[LatencyEntry] = deque(maxlen=self.config.window_size)
        self.by_model: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.config.window_size)
        )
        self.by_component: dict[str, deque[float]] = defaultdict(
            lambda: deque(maxlen=self.config.window_size)
        )
        self._last_alert_time: dict[str, float] = {}
        self._last_report_time = time.time()
        self._sla_violations = 0
        self._threshold_violations = 0
        logger.info("Latency monitor initialized")

    def record_latency(
        self,
        latency: float,
        model_id: str,
        component: str | None = None,
        success: bool = True,
        **details: Any,
    ) -> None:
        """Record a latency measurement.

        Args:
            latency: Latency in seconds
            model_id: Model identifier
            component: Optional component/function name
            success: Whether the request succeeded
            **details: Additional details to log
        """
        if not self.config.enabled:
            return

        # Create entry
        entry = LatencyEntry(
            timestamp=time.time(),
            latency=latency,
            model_id=model_id,
            component=component,
            success=success,
            details=details,
        )

        # Store entry
        self.entries.append(entry)

        # Track by model
        if self.config.track_by_model:
            self.by_model[model_id].append(latency)

        # Track by component
        if self.config.track_by_component and component:
            self.by_component[component].append(latency)

        # Check thresholds
        if self.config.alert_on_threshold and latency > self.config.latency_threshold:
            self._alert_threshold_violation(entry)

        # Check SLA
        if self.config.alert_on_sla_violation:
            self._check_sla_violation()

        # Check for regression
        if self.config.regression_detection:
            self._check_regression()

        # Log slow requests
        if self.config.log_slow_requests and latency > self.config.latency_threshold:
            self._log_slow_request(entry)

        # Auto-report if configured
        if self.config.auto_report_interval > 0:
            if time.time() - self._last_report_time >= self.config.auto_report_interval:
                self._auto_report()

    def _alert_threshold_violation(self, entry: LatencyEntry) -> None:
        """Alert on threshold violation.

        Args:
            entry: The latency entry that violated the threshold
        """
        alert_key = f"threshold_{entry.model_id}"
        last_alert = self._last_alert_time.get(alert_key, 0)

        if time.time() - last_alert < self.config.alert_cooldown:
            return

        self._threshold_violations += 1
        self._last_alert_time[alert_key] = time.time()

        logger.warning(
            f"Latency threshold exceeded: {entry.latency:.3f}s > "
            f"{self.config.latency_threshold:.3f}s "
            f"(model: {entry.model_id}, component: {entry.component})"
        )

        if self.config.incident_management_enabled:
            self._create_incident(
                title=f"High Latency: {entry.model_id}",
                description=f"Latency {entry.latency:.3f}s exceeded threshold "
                f"{self.config.latency_threshold:.3f}s",
                severity=self.config.incident_severity,
            )

    def _check_sla_violation(self) -> None:
        """Check for SLA violations."""
        if len(self.entries) < 10:  # Need minimum data
            return

        latencies = [e.latency for e in self.entries]
        p95 = self._calculate_percentile(latencies, 95)
        p99 = self._calculate_percentile(latencies, 99)

        # Check P95 SLA
        if p95 > self.config.sla_p95_threshold:
            alert_key = "sla_p95"
            last_alert = self._last_alert_time.get(alert_key, 0)

            if time.time() - last_alert >= self.config.alert_cooldown:
                self._sla_violations += 1
                self._last_alert_time[alert_key] = time.time()

                logger.error(
                    f"P95 SLA violation: {p95:.3f}s > {self.config.sla_p95_threshold:.3f}s"
                )

                if self.config.incident_management_enabled:
                    self._create_incident(
                        title="P95 SLA Violation",
                        description=f"P95 latency {p95:.3f}s exceeded SLA "
                        f"{self.config.sla_p95_threshold:.3f}s",
                        severity="high",
                    )

        # Check P99 SLA
        if p99 > self.config.sla_p99_threshold:
            alert_key = "sla_p99"
            last_alert = self._last_alert_time.get(alert_key, 0)

            if time.time() - last_alert >= self.config.alert_cooldown:
                self._sla_violations += 1
                self._last_alert_time[alert_key] = time.time()

                logger.error(
                    f"P99 SLA violation: {p99:.3f}s > {self.config.sla_p99_threshold:.3f}s"
                )

                if self.config.incident_management_enabled:
                    self._create_incident(
                        title="P99 SLA Violation",
                        description=f"P99 latency {p99:.3f}s exceeded SLA "
                        f"{self.config.sla_p99_threshold:.3f}s",
                        severity="critical",
                    )

    def _check_regression(self) -> None:
        """Check for performance regression."""
        if len(self.entries) < 100:  # Need sufficient data
            return

        # Calculate baseline (older data)
        baseline_cutoff = time.time() - (self.config.baseline_window_hours * 3600)
        baseline_latencies = [
            e.latency for e in self.entries if e.timestamp < baseline_cutoff
        ]

        if len(baseline_latencies) < 10:
            return

        # Calculate recent average
        recent_latencies = [e.latency for e in list(self.entries)[-50:]]
        baseline_avg = sum(baseline_latencies) / len(baseline_latencies)
        recent_avg = sum(recent_latencies) / len(recent_latencies)

        # Check for regression
        if recent_avg > baseline_avg * (1 + self.config.regression_threshold / 100):
            alert_key = "regression"
            last_alert = self._last_alert_time.get(alert_key, 0)

            if time.time() - last_alert >= self.config.alert_cooldown:
                self._last_alert_time[alert_key] = time.time()
                increase_pct = ((recent_avg - baseline_avg) / baseline_avg) * 100

                logger.warning(
                    f"Performance regression detected: "
                    f"latency increased {increase_pct:.1f}% "
                    f"(baseline: {baseline_avg:.3f}s, recent: {recent_avg:.3f}s)"
                )

                if self.config.incident_management_enabled:
                    self._create_incident(
                        title="Performance Regression",
                        description=f"Latency increased {increase_pct:.1f}% "
                        f"from baseline {baseline_avg:.3f}s to {recent_avg:.3f}s",
                        severity="medium",
                    )

    def _log_slow_request(self, entry: LatencyEntry) -> None:
        """Log details of a slow request.

        Args:
            entry: The slow latency entry
        """
        if self.config.slow_request_details:
            logger.warning(
                f"Slow request: {entry.latency:.3f}s - "
                f"model: {entry.model_id}, component: {entry.component}, "
                f"details: {entry.details}"
            )
        else:
            logger.warning(
                f"Slow request: {entry.latency:.3f}s - "
                f"model: {entry.model_id}, component: {entry.component}"
            )

    def _create_incident(
        self, title: str, description: str, severity: str
    ) -> None:
        """Create an incident (placeholder for webhook integration).

        Args:
            title: Incident title
            description: Incident description
            severity: Incident severity
        """
        if not self.config.incident_webhook_url:
            logger.debug(f"Incident: {title} ({severity})")
            return

        # Placeholder for webhook integration
        logger.info(
            f"Would create incident: {title} ({severity}) - {description}"
        )

    def _calculate_percentile(self, values: list[float], percentile: int) -> float:
        """Calculate percentile from values.

        Args:
            values: List of values
            percentile: Percentile to calculate (0-100)

        Returns:
            Percentile value
        """
        if not values:
            return 0.0

        sorted_values = sorted(values)
        index = int(len(sorted_values) * percentile / 100)
        index = min(index, len(sorted_values) - 1)
        return sorted_values[index]

    def get_percentiles(self) -> dict[int, float]:
        """Get current percentiles.

        Returns:
            Dictionary mapping percentile to latency value
        """
        if not self.entries:
            return {p: 0.0 for p in self.config.track_percentiles}

        latencies = [e.latency for e in self.entries]
        return {
            p: self._calculate_percentile(latencies, p)
            for p in self.config.track_percentiles
        }

    def get_percentiles_by_model(self) -> dict[str, dict[int, float]]:
        """Get percentiles broken down by model.

        Returns:
            Dictionary mapping model_id to percentiles
        """
        if not self.config.track_by_model:
            return {}

        result = {}
        for model_id, latencies in self.by_model.items():
            if latencies:
                result[model_id] = {
                    p: self._calculate_percentile(list(latencies), p)
                    for p in self.config.track_percentiles
                }
        return result

    def get_percentiles_by_component(self) -> dict[str, dict[int, float]]:
        """Get percentiles broken down by component.

        Returns:
            Dictionary mapping component to percentiles
        """
        if not self.config.track_by_component:
            return {}

        result = {}
        for component, latencies in self.by_component.items():
            if latencies:
                result[component] = {
                    p: self._calculate_percentile(list(latencies), p)
                    for p in self.config.track_percentiles
                }
        return result

    def get_sla_status(self) -> dict[str, Any]:
        """Get SLA compliance status.

        Returns:
            Dictionary with SLA status
        """
        percentiles = self.get_percentiles()
        p95 = percentiles.get(95, 0.0)
        p99 = percentiles.get(99, 0.0)

        return {
            "p95": {
                "value": round(p95, 3),
                "threshold": self.config.sla_p95_threshold,
                "compliant": p95 <= self.config.sla_p95_threshold,
            },
            "p99": {
                "value": round(p99, 3),
                "threshold": self.config.sla_p99_threshold,
                "compliant": p99 <= self.config.sla_p99_threshold,
            },
            "total_violations": self._sla_violations,
        }

    def get_report(self, format: str | None = None) -> str:
        """Generate a latency report.

        Args:
            format: Output format (json, text). If None, uses config.

        Returns:
            Formatted report string
        """
        format = format or self.config.export_format

        if format == "json":
            return self._format_json()
        else:  # text
            return self._format_text()

    def _format_json(self) -> str:
        """Format report as JSON.

        Returns:
            JSON formatted report
        """
        data = {
            "total_requests": len(self.entries),
            "percentiles": {
                f"p{p}": round(v, 3) for p, v in self.get_percentiles().items()
            },
            "sla_status": self.get_sla_status(),
            "threshold_violations": self._threshold_violations,
        }

        if self.config.track_by_model:
            data["by_model"] = {
                model: {f"p{p}": round(v, 3) for p, v in percentiles.items()}
                for model, percentiles in self.get_percentiles_by_model().items()
            }

        if self.config.track_by_component:
            data["by_component"] = {
                comp: {f"p{p}": round(v, 3) for p, v in percentiles.items()}
                for comp, percentiles in self.get_percentiles_by_component().items()
            }

        return json.dumps(data, indent=2)

    def _format_text(self) -> str:
        """Format report as plain text.

        Returns:
            Text formatted report
        """
        lines = ["Latency Monitor Report", "=" * 50, ""]

        lines.append(f"Total Requests: {len(self.entries)}")
        lines.append(f"Threshold Violations: {self._threshold_violations}")

        # Percentiles
        lines.append(f"\nLatency Percentiles:")
        for p, v in self.get_percentiles().items():
            lines.append(f"  p{p}: {v:.3f}s")

        # SLA Status
        sla = self.get_sla_status()
        lines.append(f"\nSLA Status:")
        lines.append(
            f"  P95: {sla['p95']['value']:.3f}s "
            f"(threshold: {sla['p95']['threshold']:.3f}s) "
            f"{'✅' if sla['p95']['compliant'] else '❌'}"
        )
        lines.append(
            f"  P99: {sla['p99']['value']:.3f}s "
            f"(threshold: {sla['p99']['threshold']:.3f}s) "
            f"{'✅' if sla['p99']['compliant'] else '❌'}"
        )
        lines.append(f"  Total Violations: {sla['total_violations']}")

        # By model
        if self.config.track_by_model:
            by_model = self.get_percentiles_by_model()
            if by_model:
                lines.append(f"\nLatency by Model:")
                for model, percentiles in by_model.items():
                    lines.append(f"  {model}:")
                    for p, v in percentiles.items():
                        lines.append(f"    p{p}: {v:.3f}s")

        # By component
        if self.config.track_by_component:
            by_component = self.get_percentiles_by_component()
            if by_component:
                lines.append(f"\nLatency by Component:")
                for comp, percentiles in by_component.items():
                    lines.append(f"  {comp}:")
                    for p, v in percentiles.items():
                        lines.append(f"    p{p}: {v:.3f}s")

        return "\n".join(lines)

    def _auto_report(self) -> None:
        """Generate and log automatic report."""
        report = self.get_report()
        logger.info(f"Auto-generated latency report:\n{report}")
        self._last_report_time = time.time()

    def get_stats(self) -> dict[str, Any]:
        """Get monitor statistics.

        Returns:
            Dictionary of monitor stats
        """
        return {
            "enabled": self.config.enabled,
            "total_requests": len(self.entries),
            "threshold_violations": self._threshold_violations,
            "sla_violations": self._sla_violations,
            "latency_threshold": self.config.latency_threshold,
            "sla_p95_threshold": self.config.sla_p95_threshold,
            "sla_p99_threshold": self.config.sla_p99_threshold,
        }

    def reset(self) -> None:
        """Reset all monitoring data."""
        self.entries.clear()
        self.by_model.clear()
        self.by_component.clear()
        self._last_alert_time.clear()
        self._last_report_time = time.time()
        self._sla_violations = 0
        self._threshold_violations = 0
        logger.info("Latency monitor data reset")

"""Telemetry collector implementation."""

import logging
import time
from collections import defaultdict
from typing import Any

from telemetry_collector.config import TelemetryConfig

logger = logging.getLogger(__name__)


class MetricCollector:
    """Base metric collector interface."""

    def record_counter(
        self, name: str, value: float = 1.0, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a counter metric."""
        raise NotImplementedError

    def record_gauge(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a gauge metric."""
        raise NotImplementedError

    def record_histogram(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a histogram metric."""
        raise NotImplementedError

    def flush(self) -> None:
        """Flush metrics to backend."""


class ConsoleCollector(MetricCollector):
    """Console-based metric collector for development."""

    def __init__(self, config: TelemetryConfig):
        """Initialize console collector.

        Args:
            config: Telemetry configuration
        """
        self.config = config
        self.metrics: dict[str, list[tuple[float, dict[str, Any]]]] = defaultdict(list)

    def record_counter(
        self, name: str, value: float = 1.0, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a counter metric."""
        attrs = attributes or {}
        self.metrics[f"counter.{name}"].append((value, attrs))
        logger.info(f"[COUNTER] {name}={value} {attrs}")

    def record_gauge(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a gauge metric."""
        attrs = attributes or {}
        self.metrics[f"gauge.{name}"].append((value, attrs))
        logger.info(f"[GAUGE] {name}={value} {attrs}")

    def record_histogram(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a histogram metric."""
        attrs = attributes or {}
        self.metrics[f"histogram.{name}"].append((value, attrs))
        logger.info(f"[HISTOGRAM] {name}={value} {attrs}")

    def get_metrics(self) -> dict[str, list[tuple[float, dict[str, Any]]]]:
        """Get all collected metrics."""
        return dict(self.metrics)

    def flush(self) -> None:
        """Flush metrics (no-op for console)."""


class PrometheusCollector(MetricCollector):
    """Prometheus metric collector."""

    def __init__(self, config: TelemetryConfig):
        """Initialize Prometheus collector.

        Args:
            config: Telemetry configuration
        """
        self.config = config
        self._counters: dict[str, float] = defaultdict(float)
        self._gauges: dict[str, float] = {}
        self._histograms: dict[str, list[float]] = defaultdict(list)

        logger.info(
            f"Prometheus collector initialized (port={config.prometheus_port}, "
            f"path={config.prometheus_path})"
        )

    def record_counter(
        self, name: str, value: float = 1.0, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a counter metric."""
        key = self._make_key(name, attributes)
        self._counters[key] += value

    def record_gauge(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a gauge metric."""
        key = self._make_key(name, attributes)
        self._gauges[key] = value

    def record_histogram(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a histogram metric."""
        key = self._make_key(name, attributes)
        self._histograms[key].append(value)

    def _make_key(self, name: str, attributes: dict[str, Any] | None) -> str:
        """Create metric key from name and attributes."""
        if not attributes:
            return name
        attr_str = ",".join(f"{k}={v}" for k, v in sorted(attributes.items()))
        return f"{name}{{{attr_str}}}"

    def get_metrics_text(self) -> str:
        """Get metrics in Prometheus text format."""
        lines = []

        # Counters
        for key, value in self._counters.items():
            lines.append(f"{self.config.metric_prefix}_{key} {value}")

        # Gauges
        for key, value in self._gauges.items():
            lines.append(f"{self.config.metric_prefix}_{key} {value}")

        # Histograms (simplified - just count and sum)
        for key, values in self._histograms.items():
            if values:
                lines.append(f"{self.config.metric_prefix}_{key}_count {len(values)}")
                lines.append(f"{self.config.metric_prefix}_{key}_sum {sum(values)}")

        return "\n".join(lines)


class OpenTelemetryCollector(MetricCollector):
    """OpenTelemetry metric collector."""

    def __init__(self, config: TelemetryConfig):
        """Initialize OpenTelemetry collector.

        Args:
            config: Telemetry configuration
        """
        self.config = config
        self._metrics: list[dict[str, Any]] = []

        logger.info(
            f"OpenTelemetry collector initialized (endpoint={config.endpoint}, "
            f"service={config.service_name})"
        )

    def record_counter(
        self, name: str, value: float = 1.0, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a counter metric."""
        self._metrics.append(
            {
                "type": "counter",
                "name": name,
                "value": value,
                "attributes": attributes or {},
                "timestamp": time.time(),
            }
        )

    def record_gauge(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a gauge metric."""
        self._metrics.append(
            {
                "type": "gauge",
                "name": name,
                "value": value,
                "attributes": attributes or {},
                "timestamp": time.time(),
            }
        )

    def record_histogram(
        self, name: str, value: float, attributes: dict[str, Any] | None = None
    ) -> None:
        """Record a histogram metric."""
        self._metrics.append(
            {
                "type": "histogram",
                "name": name,
                "value": value,
                "attributes": attributes or {},
                "timestamp": time.time(),
            }
        )

    def flush(self) -> None:
        """Flush metrics to OpenTelemetry backend."""
        if not self._metrics:
            return

        logger.info(f"Flushing {len(self._metrics)} metrics to OpenTelemetry")
        # In a real implementation, this would export to OTLP endpoint
        self._metrics.clear()


class TelemetryCollector:
    """Main telemetry collector that manages metrics collection.

    Example:
        >>> config = TelemetryConfig(backend="console")
        >>> collector = TelemetryCollector(config)
        >>> collector.record_generation_latency(1.5, model_id="gpt-4")
    """

    def __init__(self, config: TelemetryConfig):
        """Initialize the telemetry collector.

        Args:
            config: Telemetry configuration
        """
        self.config = config
        self.collector = self._create_collector()
        self._start_time = time.time()

    def _create_collector(self) -> MetricCollector:
        """Create the appropriate metric collector based on config."""
        if not self.config.enabled:
            return ConsoleCollector(self.config)  # Dummy collector

        if self.config.backend == "console":
            return ConsoleCollector(self.config)
        elif self.config.backend == "prometheus":
            return PrometheusCollector(self.config)
        elif self.config.backend == "opentelemetry":
            return OpenTelemetryCollector(self.config)
        else:
            logger.warning(f"Unknown backend {self.config.backend}, using console")
            return ConsoleCollector(self.config)

    def _add_common_attributes(
        self, attributes: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Add common attributes to metrics."""
        attrs = {
            "service": self.config.service_name,
            "version": self.config.service_version,
            "environment": self.config.environment,
            **self.config.custom_attributes,
        }
        if attributes:
            attrs.update(attributes)
        return attrs

    def record_generation_latency(
        self, latency: float, model_id: str | None = None, success: bool = True
    ) -> None:
        """Record generation latency metric."""
        if not self.config.collect_latency_metrics:
            return

        attrs = self._add_common_attributes(
            {"model_id": model_id or "unknown", "success": str(success)}
        )
        self.collector.record_histogram("generation_latency_seconds", latency, attrs)

    def record_token_usage(
        self, tokens: int, token_type: str = "total", model_id: str | None = None
    ) -> None:
        """Record token usage metric."""
        if not self.config.collect_token_metrics:
            return

        attrs = self._add_common_attributes(
            {"model_id": model_id or "unknown", "token_type": token_type}
        )
        self.collector.record_histogram("token_usage", float(tokens), attrs)
        self.collector.record_counter("tokens_total", float(tokens), attrs)

    def record_cost(self, cost: float, model_id: str | None = None) -> None:
        """Record cost metric."""
        if not self.config.collect_cost_metrics:
            return

        attrs = self._add_common_attributes({"model_id": model_id or "unknown"})
        self.collector.record_counter("cost_total", cost, attrs)

    def record_error(
        self, error_type: str, model_id: str | None = None, component: str | None = None
    ) -> None:
        """Record error metric."""
        if not self.config.collect_error_metrics:
            return

        attrs = self._add_common_attributes(
            {
                "error_type": error_type,
                "model_id": model_id or "unknown",
                "component": component or "unknown",
            }
        )
        self.collector.record_counter("errors_total", 1.0, attrs)

    def record_request(self, model_id: str | None = None, success: bool = True) -> None:
        """Record request metric."""
        attrs = self._add_common_attributes(
            {"model_id": model_id or "unknown", "success": str(success)}
        )
        self.collector.record_counter("requests_total", 1.0, attrs)

    def record_component_execution(
        self, component_name: str, latency: float, success: bool = True
    ) -> None:
        """Record component execution metric."""
        if not self.config.collect_latency_metrics:
            return

        attrs = self._add_common_attributes(
            {"component": component_name, "success": str(success)}
        )
        self.collector.record_histogram("component_latency_seconds", latency, attrs)

    def record_tool_invocation(
        self, tool_name: str, latency: float, success: bool = True
    ) -> None:
        """Record tool invocation metric."""
        if not self.config.collect_latency_metrics:
            return

        attrs = self._add_common_attributes(
            {"tool": tool_name, "success": str(success)}
        )
        self.collector.record_histogram("tool_latency_seconds", latency, attrs)
        self.collector.record_counter("tool_invocations_total", 1.0, attrs)

    def record_sampling_iterations(self, iterations: int, converged: bool) -> None:
        """Record sampling loop iterations."""
        attrs = self._add_common_attributes({"converged": str(converged)})
        self.collector.record_histogram("sampling_iterations", float(iterations), attrs)

    def get_uptime(self) -> float:
        """Get service uptime in seconds."""
        return time.time() - self._start_time

    def flush(self) -> None:
        """Flush metrics to backend."""
        self.collector.flush()

    def get_stats(self) -> dict[str, Any]:
        """Get collector statistics."""
        stats = {
            "enabled": self.config.enabled,
            "backend": self.config.backend,
            "service_name": self.config.service_name,
            "uptime_seconds": self.get_uptime(),
        }

        # Add backend-specific stats
        if isinstance(self.collector, ConsoleCollector):
            metrics = self.collector.get_metrics()
            stats["metrics_collected"] = sum(len(v) for v in metrics.values())
        elif isinstance(self.collector, PrometheusCollector):
            stats["prometheus_port"] = self.config.prometheus_port
            stats["prometheus_path"] = self.config.prometheus_path

        return stats

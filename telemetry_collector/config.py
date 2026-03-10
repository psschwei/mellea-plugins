"""Configuration for telemetry collector plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class TelemetryConfig:
    """Configuration for telemetry collection.

    Attributes:
        enabled: Enable telemetry collection
        backend: Telemetry backend (opentelemetry, prometheus, custom, console)
        service_name: Service name for telemetry
        service_version: Service version
        environment: Environment name (production, staging, development)
        endpoint: Endpoint URL for telemetry backend
        export_interval: Interval in seconds to export metrics
        collect_system_metrics: Collect system metrics (CPU, memory)
        collect_model_metrics: Collect model-specific metrics
        collect_latency_metrics: Collect latency metrics
        collect_token_metrics: Collect token usage metrics
        collect_cost_metrics: Collect cost metrics
        collect_error_metrics: Collect error metrics
        latency_buckets: Histogram buckets for latency (in seconds)
        token_buckets: Histogram buckets for token counts
        enable_traces: Enable distributed tracing
        enable_logs: Enable log export
        sample_rate: Sampling rate for traces (0.0-1.0)
        custom_attributes: Custom attributes to add to all metrics
        prometheus_port: Port for Prometheus metrics endpoint
        prometheus_path: Path for Prometheus metrics endpoint
        metric_prefix: Prefix for all metric names
        export_timeout: Timeout for metric export in seconds
    """

    enabled: bool = True
    backend: Literal["opentelemetry", "prometheus", "custom", "console"] = "console"
    service_name: str = "mellea"
    service_version: str = "1.0.0"
    environment: str = "development"
    endpoint: str | None = None
    export_interval: float = 60.0
    collect_system_metrics: bool = False
    collect_model_metrics: bool = True
    collect_latency_metrics: bool = True
    collect_token_metrics: bool = True
    collect_cost_metrics: bool = True
    collect_error_metrics: bool = True
    latency_buckets: list[float] = field(
        default_factory=lambda: [0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0]
    )
    token_buckets: list[int] = field(
        default_factory=lambda: [10, 50, 100, 500, 1000, 5000, 10000]
    )
    enable_traces: bool = False
    enable_logs: bool = False
    sample_rate: float = 1.0
    custom_attributes: dict[str, str] = field(default_factory=dict)
    prometheus_port: int = 8000
    prometheus_path: str = "/metrics"
    metric_prefix: str = "mellea"
    export_timeout: float = 30.0

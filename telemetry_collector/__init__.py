"""Telemetry collector plugin for Mellea.

This plugin provides comprehensive telemetry collection for LLM operations
with support for multiple backends including OpenTelemetry, Prometheus,
and console output.

Example:
    >>> from mellea import MelleaSession
    >>> from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig
    >>>
    >>> config = TelemetryConfig(
    ...     backend="prometheus",
    ...     prometheus_port=8000,
    ...     collect_latency_metrics=True,
    ...     collect_token_metrics=True
    ... )
    >>> plugin = TelemetryCollectorPlugin(config)
    >>> session = MelleaSession(plugins=[plugin])
"""

from telemetry_collector.collector import TelemetryCollector
from telemetry_collector.config import TelemetryConfig
from telemetry_collector.plugin import TelemetryCollectorPlugin, collect_telemetry

__all__ = [
    "TelemetryCollector",
    "TelemetryCollectorPlugin",
    "TelemetryConfig",
    "collect_telemetry",
]

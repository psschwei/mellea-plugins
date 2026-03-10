"""Latency Monitor plugin for alerting on slow LLM responses."""

from latency_monitor.config import LatencyMonitorConfig
from latency_monitor.monitor import LatencyMonitor
from latency_monitor.plugin import LatencyMonitorPlugin

__all__ = [
    "LatencyMonitorConfig",
    "LatencyMonitor",
    "LatencyMonitorPlugin",
]

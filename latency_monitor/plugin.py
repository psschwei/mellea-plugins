"""Latency Monitor plugin for Mellea."""

import logging
import time
from typing import Any

from mellea.core.base import GenerationResult
from mellea.plugins import MelleaPlugin, hook

from latency_monitor.config import LatencyMonitorConfig
from latency_monitor.monitor import LatencyMonitor

logger = logging.getLogger(__name__)


class LatencyMonitorPlugin(MelleaPlugin):
    """Plugin for monitoring and alerting on LLM latencies.

    This plugin tracks latency metrics, calculates percentiles, monitors SLAs,
    and detects performance regressions. It can alert on slow responses and
    integrate with incident management systems.

    Example:
        >>> from mellea import Session
        >>> from latency_monitor import LatencyMonitorPlugin, LatencyMonitorConfig
        >>>
        >>> config = LatencyMonitorConfig(
        ...     latency_threshold=5.0,
        ...     sla_p95_threshold=2.0,
        ...     alert_on_threshold=True
        ... )
        >>> plugin = LatencyMonitorPlugin(config)
        >>>
        >>> session = Session(plugins=[plugin])
        >>> # Use session normally, latencies are tracked automatically
        >>>
        >>> # Get report
        >>> report = plugin.monitor.get_report()
        >>> print(report)
    """

    def __init__(self, config: LatencyMonitorConfig | None = None):
        """Initialize the latency monitor plugin.

        Args:
            config: Latency monitor configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or LatencyMonitorConfig()
        self.monitor = LatencyMonitor(self.config)
        self._generation_start_times: dict[int, float] = {}
        self._component_start_times: dict[int, float] = {}
        logger.info("Latency monitor plugin initialized")

    @hook("generation_pre_call")
    def on_generation_pre_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        **kwargs: Any,
    ) -> None:
        """Track generation start time.

        Args:
            model_id: Model identifier
            messages: Messages being sent
            **kwargs: Additional generation parameters
        """
        if not self.config.enabled:
            return

        # Use id() to track this specific call
        call_id = id(messages)
        self._generation_start_times[call_id] = time.time()

    @hook("generation_post_call")
    def on_generation_post_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        result: GenerationResult,
        **kwargs: Any,
    ) -> None:
        """Record generation latency.

        Args:
            model_id: Model identifier
            messages: Messages that were sent
            result: Generation result
            **kwargs: Additional generation parameters
        """
        if not self.config.enabled:
            return

        # Calculate latency
        call_id = id(messages)
        start_time = self._generation_start_times.pop(call_id, None)

        if start_time is None:
            logger.warning("No start time found for generation call")
            return

        latency = time.time() - start_time

        # Record latency
        self.monitor.record_latency(
            latency=latency,
            model_id=model_id,
            component=None,  # No component context in generation hooks
            success=True,  # If we got here, generation succeeded
            prompt_tokens=getattr(result, "prompt_tokens", None),
            completion_tokens=getattr(result, "completion_tokens", None),
        )

    @hook("component_pre_execute")
    def on_component_pre_execute(
        self,
        component_name: str,
        **kwargs: Any,
    ) -> None:
        """Track component execution start time.

        Args:
            component_name: Name of the component being executed
            **kwargs: Additional component parameters
        """
        if not self.config.enabled or not self.config.track_by_component:
            return

        # Use component_name hash for tracking
        call_id = hash(component_name + str(time.time()))
        self._component_start_times[call_id] = time.time()

    @hook("component_post_success")
    def on_component_post_success(
        self,
        component_name: str,
        result: Any,
        **kwargs: Any,
    ) -> None:
        """Record component execution latency.

        Args:
            component_name: Name of the component that executed
            result: Component execution result
            **kwargs: Additional component parameters
        """
        if not self.config.enabled or not self.config.track_by_component:
            return

        # Find the most recent start time for this component
        # (This is a simplification; in production you'd want better tracking)
        if not self._component_start_times:
            return

        # Get the oldest start time (FIFO)
        call_id = min(self._component_start_times.keys())
        start_time = self._component_start_times.pop(call_id)

        latency = time.time() - start_time

        # Extract model_id if available
        model_id = kwargs.get("model_id", "unknown")

        # Record latency
        self.monitor.record_latency(
            latency=latency,
            model_id=model_id,
            component=component_name,
            success=True,
        )

    @hook("session_cleanup")
    def on_session_cleanup(self) -> None:
        """Generate final report on session cleanup."""
        if not self.config.enabled:
            return

        if self.config.report_on_cleanup:
            report = self.monitor.get_report()
            logger.info(f"Final latency report:\n{report}")

        # Clean up tracking dicts
        self._generation_start_times.clear()
        self._component_start_times.clear()

    def get_report(self, format: str | None = None) -> str:
        """Get latency report.

        Args:
            format: Output format (json, text). If None, uses config.

        Returns:
            Formatted report string
        """
        return self.monitor.get_report(format)

    def get_stats(self) -> dict[str, Any]:
        """Get monitor statistics.

        Returns:
            Dictionary of monitor stats
        """
        return self.monitor.get_stats()

    def reset(self) -> None:
        """Reset monitoring data."""
        self.monitor.reset()
        self._generation_start_times.clear()
        self._component_start_times.clear()

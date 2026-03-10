"""Telemetry collector plugin implementation."""

import logging
import time
from typing import Any

from mellea.core.base import Component
from mellea.plugins import hook
from telemetry_collector.collector import TelemetryCollector
from telemetry_collector.config import TelemetryConfig

logger = logging.getLogger(__name__)


class TelemetryCollectorPlugin:
    """Plugin for collecting telemetry metrics.

    This plugin collects metrics about LLM operations including latency,
    token usage, costs, and errors, and exports them to various backends.

    Example:
        >>> from mellea import MelleaSession
        >>> from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig
        >>>
        >>> config = TelemetryConfig(
        ...     backend="prometheus",
        ...     prometheus_port=8000
        ... )
        >>> plugin = TelemetryCollectorPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(self, config: TelemetryConfig | None = None):
        """Initialize the telemetry collector plugin.

        Args:
            config: Telemetry configuration. If None, uses default config.
        """
        self.config = config or TelemetryConfig()
        self.collector = TelemetryCollector(self.config)
        self._request_start_times: dict[str, float] = {}
        logger.info(
            f"Telemetry collector plugin initialized with backend={self.config.backend}"
        )

    def _get_request_id(self, kwargs: dict[str, Any]) -> str:
        """Generate a unique request ID from hook kwargs.

        Args:
            kwargs: Hook keyword arguments

        Returns:
            Request identifier
        """
        component = kwargs.get("component")
        if component:
            return f"component_{id(component)}"
        return f"request_{id(kwargs)}"

    @hook("session_pre_init")
    async def track_session_init(self, **kwargs: Any) -> dict[str, Any]:
        """Track session initialization.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        self.collector.record_counter("sessions_total", 1.0)
        return {}

    @hook("component_pre_execute")
    async def track_component_start(
        self, component: Component, **kwargs: Any
    ) -> dict[str, Any]:
        """Track component execution start.

        Args:
            component: The component being executed
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self._request_start_times[request_id] = time.time()
        return {}

    @hook("component_post_success")
    async def track_component_success(
        self, component: Component, result: Any, **kwargs: Any
    ) -> dict[str, Any]:
        """Track component execution success.

        Args:
            component: The component that succeeded
            result: The execution result
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)

        if start_time:
            latency = time.time() - start_time
            self.collector.record_component_execution(
                component.__class__.__name__, latency, success=True
            )

        return {}

    @hook("component_post_error")
    async def track_component_error(
        self, component: Component, error: Exception, **kwargs: Any
    ) -> dict[str, Any]:
        """Track component execution error.

        Args:
            component: The component that failed
            error: The error that occurred
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)

        if start_time:
            latency = time.time() - start_time
            self.collector.record_component_execution(
                component.__class__.__name__, latency, success=False
            )

        self.collector.record_error(
            error_type=type(error).__name__, component=component.__class__.__name__
        )

        return {}

    @hook("generation_pre_call")
    async def track_generation_start(self, **kwargs: Any) -> dict[str, Any]:
        """Track generation call start.

        Args:
            **kwargs: Hook arguments including model_id

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self._request_start_times[request_id] = time.time()
        return {}

    @hook("generation_post_call")
    async def track_generation_result(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Track generation call result.

        Args:
            error: The error that occurred (if any)
            **kwargs: Hook arguments including model_id, response

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)
        model_id = kwargs.get("model_id")
        success = error is None

        # Record request
        self.collector.record_request(model_id=model_id, success=success)

        # Record latency
        if start_time:
            latency = time.time() - start_time
            self.collector.record_generation_latency(
                latency, model_id=model_id, success=success
            )

        # Record token usage if available
        response = kwargs.get("response")
        if response and hasattr(response, "usage"):
            usage = response.usage
            if hasattr(usage, "prompt_tokens"):
                self.collector.record_token_usage(
                    usage.prompt_tokens, token_type="prompt", model_id=model_id
                )
            if hasattr(usage, "completion_tokens"):
                self.collector.record_token_usage(
                    usage.completion_tokens, token_type="completion", model_id=model_id
                )
            if hasattr(usage, "total_tokens"):
                self.collector.record_token_usage(
                    usage.total_tokens, token_type="total", model_id=model_id
                )

        # Record error if present
        if error:
            self.collector.record_error(
                error_type=type(error).__name__, model_id=model_id
            )

        return {}

    @hook("tool_pre_invoke")
    async def track_tool_start(self, **kwargs: Any) -> dict[str, Any]:
        """Track tool invocation start.

        Args:
            **kwargs: Hook arguments including tool_name

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self._request_start_times[request_id] = time.time()
        return {}

    @hook("tool_post_invoke")
    async def track_tool_result(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Track tool invocation result.

        Args:
            error: The error that occurred (if any)
            **kwargs: Hook arguments including tool_name

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)
        tool_name = kwargs.get("tool_name", "unknown")
        success = error is None

        if start_time:
            latency = time.time() - start_time
            self.collector.record_tool_invocation(tool_name, latency, success=success)

        if error:
            self.collector.record_error(
                error_type=type(error).__name__, component=f"tool:{tool_name}"
            )

        return {}

    @hook("sampling_loop_end")
    async def track_sampling_end(self, **kwargs: Any) -> dict[str, Any]:
        """Track sampling loop end.

        Args:
            **kwargs: Hook arguments including iterations, converged

        Returns:
            Empty dict
        """
        iterations = kwargs.get("iterations", 0)
        converged = kwargs.get("converged", False)

        self.collector.record_sampling_iterations(iterations, converged)

        return {}

    @hook("session_cleanup")
    async def flush_metrics(self, **kwargs: Any) -> dict[str, Any]:
        """Flush metrics on session cleanup.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        self.collector.flush()
        return {}

    def get_stats(self) -> dict[str, Any]:
        """Get telemetry collector statistics.

        Returns:
            Dictionary of statistics
        """
        return self.collector.get_stats()

    def get_metrics_text(self) -> str | None:
        """Get metrics in Prometheus text format (if using Prometheus backend).

        Returns:
            Metrics text or None if not using Prometheus
        """
        from telemetry_collector.collector import PrometheusCollector

        if isinstance(self.collector.collector, PrometheusCollector):
            return self.collector.collector.get_metrics_text()
        return None


@hook("generation_post_call")
async def collect_telemetry(
    config: TelemetryConfig | None = None, **kwargs: Any
) -> dict[str, Any]:
    """Standalone hook function for telemetry collection.

    This is a simpler alternative to using the full plugin class.
    Note: This standalone version has limited functionality compared to
    the plugin class as it cannot maintain state across hooks.

    Args:
        config: Optional telemetry configuration
        **kwargs: Hook arguments

    Returns:
        Empty dict

    Example:
        >>> from mellea import MelleaSession
        >>> from telemetry_collector import collect_telemetry, TelemetryConfig
        >>>
        >>> config = TelemetryConfig(backend="console")
        >>> session = MelleaSession(
        ...     hooks=[lambda **kw: collect_telemetry(config=config, **kw)]
        ... )
    """
    cfg = config or TelemetryConfig()
    collector = TelemetryCollector(cfg)

    # Record basic generation metrics
    model_id = kwargs.get("model_id")
    error = kwargs.get("error")
    success = error is None

    collector.record_request(model_id=model_id, success=success)

    if error:
        collector.record_error(error_type=type(error).__name__, model_id=model_id)

    return {}

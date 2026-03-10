"""Generative Slot Profiler plugin implementation."""

import logging
from typing import Any

from generative_slot_profiler.config import ProfilerConfig
from generative_slot_profiler.profiler import GenerativeSlotProfiler
from mellea.core.base import Component
from mellea.plugins import hook

logger = logging.getLogger(__name__)


class GenerativeSlotProfilerPlugin:
    """Plugin for profiling generative function performance.

    This plugin tracks performance metrics for each generative function including:
    - Execution latency
    - Token usage
    - Success/failure rates
    - Call frequency
    - Cost estimation

    Example:
        >>> from mellea import MelleaSession
        >>> from generative_slot_profiler import GenerativeSlotProfilerPlugin, ProfilerConfig
        >>>
        >>> config = ProfilerConfig(
        ...     track_latency=True,
        ...     track_token_usage=True,
        ...     output_format="table"
        ... )
        >>> plugin = GenerativeSlotProfilerPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
        >>>
        >>> # Use session normally, metrics are tracked automatically
        >>> # Get report at any time
        >>> report = plugin.get_report()
        >>> print(report)
    """

    def __init__(self, config: ProfilerConfig | None = None):
        """Initialize the profiler plugin.

        Args:
            config: Profiler configuration. If None, uses default config.
        """
        self.config = config or ProfilerConfig()
        self.profiler = GenerativeSlotProfiler(self.config)
        self._active_components: dict[int, str] = {}  # component_id -> call_id
        logger.info("Generative slot profiler plugin initialized")

    @hook("component_pre_execute")
    async def start_profiling(self, component: Component, **kwargs: Any) -> dict[str, Any]:
        """Start profiling a component execution.

        Args:
            component: The component being executed
            **kwargs: Additional hook arguments

        Returns:
            Empty dict (no modifications to execution)
        """
        if not self.config.enabled:
            return {}

        # Get function name from component
        function_name = component.__class__.__name__
        if hasattr(component, "__name__"):
            function_name = component.__name__
        elif hasattr(component, "name"):
            function_name = component.name

        # Get model_id if available
        model_id = kwargs.get("model_id")
        if not model_id and hasattr(component, "model_id"):
            model_id = component.model_id

        # Start tracking
        call_id = self.profiler.start_tracking(
            function_name=function_name,
            model_id=model_id,
            component_type=component.__class__.__name__,
        )

        # Store call_id for this component
        self._active_components[id(component)] = call_id

        logger.debug(f"Started profiling {function_name}")
        return {}

    @hook("component_post_success")
    async def end_profiling_success(
        self, component: Component, result: Any = None, **kwargs: Any
    ) -> dict[str, Any]:
        """End profiling after successful component execution.

        Args:
            component: The component that executed
            result: The result of the execution
            **kwargs: Additional hook arguments including usage info

        Returns:
            Empty dict (no modifications to result)
        """
        if not self.config.enabled:
            return {}

        component_id = id(component)
        if component_id not in self._active_components:
            return {}

        call_id = self._active_components.pop(component_id)

        # Extract token usage if available
        tokens = None
        usage = kwargs.get("usage")
        if usage:
            tokens = {
                "input": getattr(usage, "input_tokens", 0),
                "output": getattr(usage, "output_tokens", 0),
                "total": getattr(usage, "total_tokens", 0),
            }

        # End tracking
        self.profiler.end_tracking(call_id=call_id, success=True, tokens=tokens)

        function_name = component.__class__.__name__
        logger.debug(f"Completed profiling {function_name} (success)")
        return {}

    @hook("component_post_error")
    async def end_profiling_error(
        self, component: Component, error: Exception, **kwargs: Any
    ) -> dict[str, Any]:
        """End profiling after component execution error.

        Args:
            component: The component that failed
            error: The error that occurred
            **kwargs: Additional hook arguments

        Returns:
            Empty dict (no modifications to error handling)
        """
        if not self.config.enabled:
            return {}

        component_id = id(component)
        if component_id not in self._active_components:
            return {}

        call_id = self._active_components.pop(component_id)

        # End tracking with error
        self.profiler.end_tracking(call_id=call_id, success=False, error=error)

        function_name = component.__class__.__name__
        logger.debug(f"Completed profiling {function_name} (error: {type(error).__name__})")
        return {}

    @hook("session_cleanup")
    async def generate_final_report(self, **kwargs: Any) -> dict[str, Any]:
        """Generate final profiling report on session cleanup.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        if not self.config.enabled or not self.config.report_on_cleanup:
            return {}

        report = self.profiler.get_report()
        logger.info(f"Final profiling report:\n{report}")
        return {}

    def get_report(self, format: str | None = None) -> str:
        """Get a profiling report.

        Args:
            format: Output format (json, text, table). If None, uses config.

        Returns:
            Formatted report string
        """
        return self.profiler.get_report(format=format)

    def get_stats(self) -> dict[str, Any]:
        """Get profiler statistics.

        Returns:
            Dictionary of profiler stats
        """
        return self.profiler.get_stats()

    def reset(self) -> None:
        """Reset all profiling data."""
        self.profiler.reset()


@hook("component_pre_execute")
async def profile_component(
    component: Component, config: ProfilerConfig | None = None, **kwargs: Any
) -> dict[str, Any]:
    """Standalone hook function for profiling components.

    This is a simpler alternative to using the full plugin class.
    Note: This standalone version has limited functionality as it cannot
    maintain state across hooks or generate reports.

    Args:
        component: The component being executed
        config: Optional profiler configuration
        **kwargs: Hook arguments

    Returns:
        Empty dict

    Example:
        >>> from mellea import MelleaSession
        >>> from generative_slot_profiler import profile_component, ProfilerConfig
        >>>
        >>> config = ProfilerConfig(track_latency=True)
        >>> session = MelleaSession(
        ...     hooks=[lambda **kw: profile_component(config=config, **kw)]
        ... )
    """
    cfg = config or ProfilerConfig()

    if not cfg.enabled:
        return {}

    function_name = component.__class__.__name__
    logger.debug(f"Profiling component: {function_name}")

    # For standalone hook, we can only log the execution
    # Full profiling requires stateful plugin
    return {}

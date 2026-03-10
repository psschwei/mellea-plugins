"""Plugin integration for tool usage monitoring."""

import logging
import time
from typing import Any

from mellea.core.base import MelleaPlugin
from mellea.core.hook import hook

from tool_usage_monitor.config import ToolUsageMonitorConfig
from tool_usage_monitor.monitor import ToolUsageMonitor

logger = logging.getLogger(__name__)


class ToolUsageMonitorPlugin(MelleaPlugin):
    """Plugin for monitoring tool usage and performance.

    This plugin tracks tool invocations, costs, success rates, and provides
    recommendations for optimization. It can enforce rate limits and usage
    limits per tool.

    Example:
        >>> from mellea import Session
        >>> from tool_usage_monitor import ToolUsageMonitorPlugin, ToolUsageMonitorConfig
        >>>
        >>> config = ToolUsageMonitorConfig(
        ...     track_costs=True,
        ...     enable_rate_limiting=True,
        ...     per_tool_rate_limits={"expensive_tool": 10}
        ... )
        >>> plugin = ToolUsageMonitorPlugin(config)
        >>>
        >>> session = Session(plugins=[plugin])
        >>> # Use session with tools...
        >>> stats = plugin.monitor.get_stats()
    """

    def __init__(self, config: ToolUsageMonitorConfig | None = None):
        """Initialize the tool usage monitor plugin.

        Args:
            config: Monitor configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or ToolUsageMonitorConfig()
        self.monitor = ToolUsageMonitor(self.config)
        self._active_tools: dict[str, float] = {}  # tool_id -> start_time
        self._tool_stack: list[str] = []  # Stack for tracking nested calls
        logger.info("Tool usage monitor plugin initialized")

    @hook("tool_pre_invoke")
    def before_tool_invoke(
        self,
        tool_name: str,
        tool_args: dict[str, Any],
        **kwargs: Any,
    ) -> dict[str, Any] | None:
        """Track tool invocation start.

        Args:
            tool_name: Name of the tool being invoked
            tool_args: Arguments passed to the tool
            **kwargs: Additional context

        Returns:
            None to allow invocation, or dict with 'block' key to prevent it
        """
        if not self.config.enabled:
            return None

        # Generate unique ID for this invocation
        tool_id = f"{tool_name}_{time.time()}"

        # Track start time
        self._active_tools[tool_id] = time.time()

        # Track parent tool for dependency analysis
        parent_tool = self._tool_stack[-1] if self._tool_stack else None
        self._tool_stack.append(tool_name)

        # Check rate limits
        if self.config.enable_rate_limiting:
            if self._is_rate_limited(tool_name):
                logger.warning(f"Tool '{tool_name}' is rate limited")
                return {"block": True, "reason": "Rate limit exceeded"}

        # Check usage limits
        if self.config.enable_usage_limits:
            if self._is_usage_limited(tool_name):
                logger.warning(f"Tool '{tool_name}' usage limit exceeded")
                return {"block": True, "reason": "Usage limit exceeded"}

        # Log invocation
        if self.config.log_invocations:
            logger.debug(f"Tool '{tool_name}' invoked with args: {tool_args}")

        # Store tool_id in kwargs for post-invoke hook
        kwargs["_tool_id"] = tool_id
        kwargs["_parent_tool"] = parent_tool

        return None

    @hook("tool_post_invoke")
    def after_tool_invoke(
        self,
        tool_name: str,
        result: Any,
        error: Exception | None = None,
        **kwargs: Any,
    ) -> None:
        """Track tool invocation completion.

        Args:
            tool_name: Name of the tool
            result: Result from the tool (if successful)
            error: Error if tool failed
            **kwargs: Additional context including _tool_id from pre-invoke
        """
        if not self.config.enabled:
            return

        # Get tool_id from kwargs
        tool_id = kwargs.get("_tool_id")
        parent_tool = kwargs.get("_parent_tool")

        # Calculate duration
        if tool_id and tool_id in self._active_tools:
            start_time = self._active_tools.pop(tool_id)
            duration = time.time() - start_time
        else:
            duration = 0.0

        # Pop from stack
        if self._tool_stack and self._tool_stack[-1] == tool_name:
            self._tool_stack.pop()

        # Determine success
        success = error is None

        # Get error message
        error_msg = str(error) if error else None

        # Record invocation
        self.monitor.record_invocation(
            tool_name=tool_name,
            duration=duration,
            success=success,
            error=error_msg,
            parent_tool=parent_tool,
            result_type=type(result).__name__ if result is not None else None,
        )

    @hook("session_cleanup")
    def cleanup(self, **kwargs: Any) -> None:
        """Export statistics on session cleanup.

        Args:
            **kwargs: Additional context
        """
        if not self.config.enabled or not self.config.export_stats:
            return

        try:
            report = self.monitor.export_results()
            logger.info(f"Tool usage report:\n{report}")
        except Exception as e:
            logger.error(f"Failed to export tool usage report: {e}")

    def _is_rate_limited(self, tool_name: str) -> bool:
        """Check if tool is currently rate limited.

        Args:
            tool_name: Name of the tool

        Returns:
            True if rate limited, False otherwise
        """
        # Get rate limit
        rate_limit = self.config.per_tool_rate_limits.get(
            tool_name, self.config.global_rate_limit
        )

        if rate_limit == 0:
            return False  # No limit

        # Check current rate
        window = self.monitor.rate_limit_windows[tool_name]
        cutoff = time.time() - 60.0

        # Count calls in last minute
        recent_calls = sum(1 for ts in window if ts >= cutoff)

        return recent_calls >= rate_limit

    def _is_usage_limited(self, tool_name: str) -> bool:
        """Check if tool has exceeded usage limits.

        Args:
            tool_name: Name of the tool

        Returns:
            True if usage limited, False otherwise
        """
        # Check per-tool limit
        tool_limit = self.config.per_tool_limits.get(
            tool_name, self.config.max_calls_per_tool
        )

        if tool_limit > 0:
            if self.monitor.tool_call_counts[tool_name] >= tool_limit:
                return True

        # Check global limit
        if self.config.max_calls_per_session > 0:
            total_calls = sum(self.monitor.tool_call_counts.values())
            if total_calls >= self.config.max_calls_per_session:
                return True

        return False

    def get_stats(self) -> dict[str, Any]:
        """Get current usage statistics.

        Returns:
            Dictionary of statistics
        """
        return self.monitor.get_stats()

    def get_dependency_graph(self) -> dict[str, list[str]]:
        """Get tool dependency graph.

        Returns:
            Dictionary mapping tools to their dependencies
        """
        return self.monitor.get_dependency_graph()

    def export_results(self, format: str | None = None) -> str:
        """Export usage statistics.

        Args:
            format: Export format (json, csv, text)

        Returns:
            Formatted results string
        """
        return self.monitor.export_results(format)

    def reset(self) -> None:
        """Reset usage statistics."""
        self.monitor.reset()
        self._active_tools.clear()
        self._tool_stack.clear()


# Standalone hook functions for simpler use cases

@hook("tool_pre_invoke")
def track_tool_start(
    tool_name: str,
    tool_args: dict[str, Any],
    **kwargs: Any,
) -> None:
    """Simple hook to log tool invocations.

    Example:
        >>> from mellea import Session
        >>> from tool_usage_monitor.plugin import track_tool_start, track_tool_end
        >>>
        >>> session = Session(hooks=[track_tool_start, track_tool_end])
    """
    logger.info(f"Tool '{tool_name}' starting with args: {tool_args}")


@hook("tool_post_invoke")
def track_tool_end(
    tool_name: str,
    result: Any,
    error: Exception | None = None,
    **kwargs: Any,
) -> None:
    """Simple hook to log tool completion.

    Example:
        >>> from mellea import Session
        >>> from tool_usage_monitor.plugin import track_tool_start, track_tool_end
        >>>
        >>> session = Session(hooks=[track_tool_start, track_tool_end])
    """
    if error:
        logger.warning(f"Tool '{tool_name}' failed: {error}")
    else:
        logger.info(f"Tool '{tool_name}' completed successfully")

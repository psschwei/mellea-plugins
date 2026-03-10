"""Core tool usage monitoring logic."""

import json
import logging
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from typing import Any

from tool_usage_monitor.config import ToolUsageMonitorConfig

logger = logging.getLogger(__name__)


@dataclass
class ToolInvocation:
    """Record of a tool invocation.

    Attributes:
        tool_name: Name of the tool
        timestamp: When the tool was invoked
        duration: How long the tool took (seconds)
        success: Whether the invocation succeeded
        error: Error message if failed
        cost: Cost of the invocation
        metadata: Additional metadata
    """

    tool_name: str
    timestamp: float
    duration: float
    success: bool
    error: str | None = None
    cost: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class ToolUsageMonitor:
    """Monitor for tracking tool usage and performance.

    This class tracks tool invocations, costs, success rates, dependencies,
    and provides recommendations for optimization.

    Example:
        >>> from tool_usage_monitor import ToolUsageMonitor, ToolUsageMonitorConfig
        >>>
        >>> config = ToolUsageMonitorConfig(
        ...     track_costs=True,
        ...     enable_rate_limiting=True
        ... )
        >>> monitor = ToolUsageMonitor(config)
        >>>
        >>> # Track tool invocation
        >>> monitor.record_invocation("search_tool", 0.5, True, cost=0.01)
        >>>
        >>> # Get statistics
        >>> stats = monitor.get_stats()
        >>> print(f"Total calls: {stats['total_calls']}")
    """

    def __init__(self, config: ToolUsageMonitorConfig | None = None):
        """Initialize the tool usage monitor.

        Args:
            config: Monitor configuration. If None, uses default config.
        """
        self.config = config or ToolUsageMonitorConfig()
        self.invocations: deque[ToolInvocation] = deque(
            maxlen=self.config.stats_window_size
        )
        self.tool_call_counts: Counter[str] = Counter()
        self.tool_success_counts: Counter[str] = Counter()
        self.tool_failure_counts: Counter[str] = Counter()
        self.tool_latencies: defaultdict[str, list[float]] = defaultdict(list)
        self.tool_costs: defaultdict[str, float] = defaultdict(float)
        self.dependencies: defaultdict[str, set[str]] = defaultdict(set)
        self.rate_limit_windows: defaultdict[str, deque[float]] = defaultdict(
            lambda: deque()
        )
        self._total_cost = 0.0
        self._last_report_time = time.time()
        logger.info("Tool usage monitor initialized")

    def record_invocation(
        self,
        tool_name: str,
        duration: float,
        success: bool,
        error: str | None = None,
        cost: float | None = None,
        parent_tool: str | None = None,
        **metadata: Any,
    ) -> None:
        """Record a tool invocation.

        Args:
            tool_name: Name of the tool
            duration: Duration in seconds
            success: Whether invocation succeeded
            error: Error message if failed
            cost: Cost of invocation (if None, uses config)
            parent_tool: Parent tool if this is a nested call
            **metadata: Additional metadata
        """
        if not self.config.enabled:
            return

        timestamp = time.time()

        # Calculate cost
        if cost is None:
            cost = self.config.tool_costs.get(
                tool_name, self.config.default_tool_cost
            )

        # Create invocation record
        invocation = ToolInvocation(
            tool_name=tool_name,
            timestamp=timestamp,
            duration=duration,
            success=success,
            error=error,
            cost=cost,
            metadata=metadata,
        )

        # Store invocation
        if self.config.track_stats:
            self.invocations.append(invocation)

        # Update counters
        self.tool_call_counts[tool_name] += 1

        if success:
            self.tool_success_counts[tool_name] += 1
        else:
            self.tool_failure_counts[tool_name] += 1

        # Track latency
        if self.config.track_latency:
            self.tool_latencies[tool_name].append(duration)

        # Track cost
        if self.config.track_costs:
            self.tool_costs[tool_name] += cost
            self._total_cost += cost

        # Track dependencies
        if self.config.track_dependencies and parent_tool:
            self.dependencies[parent_tool].add(tool_name)

        # Check rate limits
        if self.config.enable_rate_limiting:
            self._check_rate_limit(tool_name, timestamp)

        # Check usage limits
        if self.config.enable_usage_limits:
            self._check_usage_limit(tool_name)

        # Alert on failures
        if not success and self.config.log_failures:
            logger.warning(f"Tool '{tool_name}' failed: {error}")

        # Alert on high failure rate
        if self.config.alert_on_high_failure:
            self._check_failure_rate(tool_name)

        # Alert on slow tools
        if self.config.alert_on_slow_tools and duration > self.config.latency_threshold:
            logger.warning(
                f"Tool '{tool_name}' exceeded latency threshold: "
                f"{duration:.2f}s > {self.config.latency_threshold}s"
            )

        # Log invocation
        if self.config.log_invocations:
            self._log_invocation(invocation)

        # Auto-report
        if self.config.auto_report_interval > 0:
            if time.time() - self._last_report_time >= self.config.auto_report_interval:
                self._auto_report()

    def _check_rate_limit(self, tool_name: str, timestamp: float) -> None:
        """Check if tool is within rate limits.

        Args:
            tool_name: Name of the tool
            timestamp: Current timestamp
        """
        # Get rate limit for tool
        rate_limit = self.config.per_tool_rate_limits.get(
            tool_name, self.config.global_rate_limit
        )

        if rate_limit == 0:
            return  # No limit

        # Clean old timestamps (older than 1 minute)
        window = self.rate_limit_windows[tool_name]
        cutoff = timestamp - 60.0
        while window and window[0] < cutoff:
            window.popleft()

        # Check if over limit
        if len(window) >= rate_limit:
            logger.warning(
                f"Tool '{tool_name}' exceeded rate limit: "
                f"{len(window)} calls/min > {rate_limit} calls/min"
            )

        # Add current timestamp
        window.append(timestamp)

    def _check_usage_limit(self, tool_name: str) -> None:
        """Check if tool is within usage limits.

        Args:
            tool_name: Name of the tool
        """
        # Check per-tool limit
        tool_limit = self.config.per_tool_limits.get(
            tool_name, self.config.max_calls_per_tool
        )

        if tool_limit > 0 and self.tool_call_counts[tool_name] > tool_limit:
            logger.warning(
                f"Tool '{tool_name}' exceeded usage limit: "
                f"{self.tool_call_counts[tool_name]} > {tool_limit}"
            )

        # Check global limit
        if self.config.max_calls_per_session > 0:
            total_calls = sum(self.tool_call_counts.values())
            if total_calls > self.config.max_calls_per_session:
                logger.warning(
                    f"Total tool calls exceeded session limit: "
                    f"{total_calls} > {self.config.max_calls_per_session}"
                )

    def _check_failure_rate(self, tool_name: str) -> None:
        """Check if tool has high failure rate.

        Args:
            tool_name: Name of the tool
        """
        total = self.tool_call_counts[tool_name]
        if total < 5:  # Need at least 5 calls
            return

        failures = self.tool_failure_counts[tool_name]
        failure_rate = failures / total

        if failure_rate > self.config.failure_rate_threshold:
            logger.warning(
                f"Tool '{tool_name}' has high failure rate: "
                f"{failure_rate:.1%} > {self.config.failure_rate_threshold:.1%}"
            )

    def _log_invocation(self, invocation: ToolInvocation) -> None:
        """Log a tool invocation.

        Args:
            invocation: The invocation to log
        """
        if self.config.log_details:
            logger.info(
                f"Tool '{invocation.tool_name}' invoked:\n"
                f"  Duration: {invocation.duration:.3f}s\n"
                f"  Success: {invocation.success}\n"
                f"  Cost: ${invocation.cost:.4f}\n"
                f"  Error: {invocation.error or 'None'}"
            )
        else:
            status = "✓" if invocation.success else "✗"
            logger.debug(
                f"{status} {invocation.tool_name} ({invocation.duration:.3f}s)"
            )

    def get_stats(self) -> dict[str, Any]:
        """Get tool usage statistics.

        Returns:
            Dictionary of statistics
        """
        total_calls = sum(self.tool_call_counts.values())
        total_successes = sum(self.tool_success_counts.values())
        total_failures = sum(self.tool_failure_counts.values())

        stats = {
            "total_calls": total_calls,
            "total_successes": total_successes,
            "total_failures": total_failures,
            "success_rate": total_successes / total_calls if total_calls > 0 else 0.0,
            "total_cost": round(self._total_cost, 4),
            "unique_tools": len(self.tool_call_counts),
        }

        # Per-tool stats
        tool_stats = {}
        for tool_name in self.tool_call_counts:
            calls = self.tool_call_counts[tool_name]
            successes = self.tool_success_counts[tool_name]
            failures = self.tool_failure_counts[tool_name]

            tool_stat = {
                "calls": calls,
                "successes": successes,
                "failures": failures,
                "success_rate": successes / calls if calls > 0 else 0.0,
                "cost": round(self.tool_costs[tool_name], 4),
            }

            # Add latency stats
            if tool_name in self.tool_latencies:
                latencies = self.tool_latencies[tool_name]
                tool_stat["avg_latency"] = round(sum(latencies) / len(latencies), 3)
                tool_stat["min_latency"] = round(min(latencies), 3)
                tool_stat["max_latency"] = round(max(latencies), 3)

            tool_stats[tool_name] = tool_stat

        stats["tools"] = tool_stats

        # Add recommendations if enabled
        if self.config.enable_recommendations:
            stats["recommendations"] = self._generate_recommendations()

        return stats

    def _generate_recommendations(self) -> list[str]:
        """Generate optimization recommendations.

        Returns:
            List of recommendations
        """
        recommendations = []

        for tool_name in self.tool_call_counts:
            calls = self.tool_call_counts[tool_name]

            if calls < self.config.recommendation_threshold:
                continue

            # Check failure rate
            failures = self.tool_failure_counts[tool_name]
            failure_rate = failures / calls
            if failure_rate > 0.3:
                recommendations.append(
                    f"Tool '{tool_name}' has high failure rate ({failure_rate:.1%}). "
                    f"Consider investigating errors or adding retry logic."
                )

            # Check latency
            if tool_name in self.tool_latencies:
                latencies = self.tool_latencies[tool_name]
                avg_latency = sum(latencies) / len(latencies)
                if avg_latency > self.config.latency_threshold:
                    recommendations.append(
                        f"Tool '{tool_name}' is slow (avg {avg_latency:.2f}s). "
                        f"Consider optimization or caching."
                    )

            # Check cost
            cost = self.tool_costs[tool_name]
            if cost > 1.0:  # More than $1
                recommendations.append(
                    f"Tool '{tool_name}' is expensive (${cost:.2f}). "
                    f"Consider rate limiting or cheaper alternatives."
                )

        return recommendations

    def get_dependency_graph(self) -> dict[str, list[str]]:
        """Get tool dependency graph.

        Returns:
            Dictionary mapping tools to their dependencies
        """
        return {tool: list(deps) for tool, deps in self.dependencies.items()}

    def export_results(self, format: str | None = None) -> str:
        """Export usage statistics.

        Args:
            format: Export format (json, csv, text). If None, uses config.

        Returns:
            Formatted results string
        """
        format = format or self.config.export_format

        if format == "json":
            return self._export_json()
        elif format == "csv":
            return self._export_csv()
        else:  # text
            return self._export_text()

    def _export_json(self) -> str:
        """Export results as JSON.

        Returns:
            JSON formatted results
        """
        stats = self.get_stats()
        return json.dumps(stats, indent=2)

    def _export_csv(self) -> str:
        """Export results as CSV.

        Returns:
            CSV formatted results
        """
        lines = []
        lines.append("tool_name,calls,successes,failures,success_rate,cost,avg_latency")

        stats = self.get_stats()
        for tool_name, tool_stat in stats["tools"].items():
            lines.append(
                f"{tool_name},{tool_stat['calls']},{tool_stat['successes']},"
                f"{tool_stat['failures']},{tool_stat['success_rate']:.3f},"
                f"{tool_stat['cost']},{tool_stat.get('avg_latency', 0):.3f}"
            )

        return "\n".join(lines)

    def _export_text(self) -> str:
        """Export results as text.

        Returns:
            Text formatted results
        """
        stats = self.get_stats()
        lines = [
            "Tool Usage Statistics",
            "=" * 50,
            f"Total Calls: {stats['total_calls']}",
            f"Total Successes: {stats['total_successes']}",
            f"Total Failures: {stats['total_failures']}",
            f"Success Rate: {stats['success_rate']:.1%}",
            f"Total Cost: ${stats['total_cost']:.4f}",
            f"Unique Tools: {stats['unique_tools']}",
            "",
            "Per-Tool Statistics:",
            "-" * 50,
        ]

        for tool_name, tool_stat in stats["tools"].items():
            lines.append(f"\n{tool_name}:")
            lines.append(f"  Calls: {tool_stat['calls']}")
            lines.append(f"  Success Rate: {tool_stat['success_rate']:.1%}")
            lines.append(f"  Cost: ${tool_stat['cost']:.4f}")
            if "avg_latency" in tool_stat:
                lines.append(f"  Avg Latency: {tool_stat['avg_latency']:.3f}s")

        if stats.get("recommendations"):
            lines.append("\nRecommendations:")
            lines.append("-" * 50)
            for rec in stats["recommendations"]:
                lines.append(f"• {rec}")

        return "\n".join(lines)

    def _auto_report(self) -> None:
        """Generate and log automatic report."""
        report = self.export_results()
        logger.info(f"Auto-generated tool usage report:\n{report}")
        self._last_report_time = time.time()

    def reset(self) -> None:
        """Reset usage statistics."""
        self.invocations.clear()
        self.tool_call_counts.clear()
        self.tool_success_counts.clear()
        self.tool_failure_counts.clear()
        self.tool_latencies.clear()
        self.tool_costs.clear()
        self.dependencies.clear()
        self.rate_limit_windows.clear()
        self._total_cost = 0.0
        self._last_report_time = time.time()
        logger.info("Tool usage monitor statistics reset")

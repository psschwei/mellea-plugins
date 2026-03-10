"""Core profiler logic for tracking generative function performance."""

import json
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from generative_slot_profiler.config import ProfilerConfig

logger = logging.getLogger(__name__)


@dataclass
class FunctionStats:
    """Statistics for a single generative function.

    Attributes:
        name: Function name
        total_calls: Total number of calls
        successful_calls: Number of successful calls
        failed_calls: Number of failed calls
        total_latency: Total latency in seconds
        latencies: List of individual latencies
        total_input_tokens: Total input tokens used
        total_output_tokens: Total output tokens used
        total_tokens: Total tokens (input + output)
        total_cost: Total estimated cost in USD
        model_breakdown: Stats broken down by model_id
        first_call_time: Timestamp of first call
        last_call_time: Timestamp of last call
    """

    name: str
    total_calls: int = 0
    successful_calls: int = 0
    failed_calls: int = 0
    total_latency: float = 0.0
    latencies: list[float] = field(default_factory=list)
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    model_breakdown: dict[str, dict[str, Any]] = field(default_factory=dict)
    first_call_time: float | None = None
    last_call_time: float | None = None

    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        if self.total_calls == 0:
            return 0.0
        return (self.successful_calls / self.total_calls) * 100

    @property
    def avg_latency(self) -> float:
        """Calculate average latency."""
        if self.total_calls == 0:
            return 0.0
        return self.total_latency / self.total_calls

    @property
    def avg_tokens(self) -> float:
        """Calculate average tokens per call."""
        if self.total_calls == 0:
            return 0.0
        return self.total_tokens / self.total_calls

    @property
    def avg_cost(self) -> float:
        """Calculate average cost per call."""
        if self.total_calls == 0:
            return 0.0
        return self.total_cost / self.total_calls

    def get_percentile(self, percentile: int) -> float:
        """Calculate latency percentile.

        Args:
            percentile: Percentile to calculate (0-100)

        Returns:
            Latency at the given percentile
        """
        if not self.latencies:
            return 0.0
        sorted_latencies = sorted(self.latencies)
        index = int(len(sorted_latencies) * percentile / 100)
        index = min(index, len(sorted_latencies) - 1)
        return sorted_latencies[index]


class GenerativeSlotProfiler:
    """Profiler for tracking generative function performance.

    This class tracks metrics for each generative function including:
    - Execution latency
    - Token usage
    - Success/failure rates
    - Call frequency
    - Cost estimation

    Example:
        >>> from generative_slot_profiler import GenerativeSlotProfiler, ProfilerConfig
        >>>
        >>> config = ProfilerConfig(track_latency=True, track_token_usage=True)
        >>> profiler = GenerativeSlotProfiler(config)
        >>>
        >>> # Track a function call
        >>> profiler.start_tracking("my_function")
        >>> # ... function executes ...
        >>> profiler.end_tracking("my_function", success=True, tokens={"total": 100})
        >>>
        >>> # Get report
        >>> report = profiler.get_report()
        >>> print(report)
    """

    def __init__(self, config: ProfilerConfig | None = None):
        """Initialize the profiler.

        Args:
            config: Profiler configuration. If None, uses default config.
        """
        self.config = config or ProfilerConfig()
        self.stats: dict[str, FunctionStats] = {}
        self.active_calls: dict[str, dict[str, Any]] = {}
        self._last_report_time = time.time()
        logger.info("Generative slot profiler initialized")

    def start_tracking(
        self, function_name: str, model_id: str | None = None, **kwargs: Any
    ) -> str:
        """Start tracking a function call.

        Args:
            function_name: Name of the function being tracked
            model_id: Optional model ID being used
            **kwargs: Additional metadata to track

        Returns:
            Call ID for this tracking session
        """
        if not self.config.enabled:
            return ""

        call_id = f"{function_name}_{id(kwargs)}_{time.time()}"
        self.active_calls[call_id] = {
            "function_name": function_name,
            "model_id": model_id,
            "start_time": time.time(),
            "metadata": kwargs,
        }

        # Initialize stats if first call
        if function_name not in self.stats:
            self.stats[function_name] = FunctionStats(name=function_name)
            self.stats[function_name].first_call_time = time.time()

        return call_id

    def end_tracking(
        self,
        call_id: str,
        success: bool = True,
        tokens: dict[str, int] | None = None,
        error: Exception | None = None,
        **kwargs: Any,
    ) -> None:
        """End tracking a function call and record metrics.

        Args:
            call_id: Call ID from start_tracking
            success: Whether the call succeeded
            tokens: Token usage dict with 'input', 'output', 'total' keys
            error: Exception if call failed
            **kwargs: Additional metadata
        """
        if not self.config.enabled or call_id not in self.active_calls:
            return

        call_data = self.active_calls.pop(call_id)
        function_name = call_data["function_name"]
        model_id = call_data.get("model_id")
        start_time = call_data["start_time"]
        latency = time.time() - start_time

        stats = self.stats[function_name]

        # Update call counts
        stats.total_calls += 1
        if success:
            stats.successful_calls += 1
        else:
            stats.failed_calls += 1

        # Update latency
        if self.config.track_latency:
            stats.total_latency += latency
            stats.latencies.append(latency)

        # Update token usage
        if self.config.track_token_usage and tokens:
            input_tokens = tokens.get("input", 0)
            output_tokens = tokens.get("output", 0)
            total_tokens = tokens.get("total", input_tokens + output_tokens)

            stats.total_input_tokens += input_tokens
            stats.total_output_tokens += output_tokens
            stats.total_tokens += total_tokens

            # Calculate cost
            if self.config.track_cost:
                cost = self._calculate_cost(
                    model_id, input_tokens, output_tokens, total_tokens
                )
                stats.total_cost += cost

        # Update model breakdown
        if self.config.include_model_breakdown and model_id:
            if model_id not in stats.model_breakdown:
                stats.model_breakdown[model_id] = {
                    "calls": 0,
                    "successes": 0,
                    "failures": 0,
                    "latency": 0.0,
                    "tokens": 0,
                    "cost": 0.0,
                }

            breakdown = stats.model_breakdown[model_id]
            breakdown["calls"] += 1
            if success:
                breakdown["successes"] += 1
            else:
                breakdown["failures"] += 1
            breakdown["latency"] += latency
            if tokens:
                breakdown["tokens"] += tokens.get("total", 0)
            if self.config.track_cost and tokens:
                breakdown["cost"] += self._calculate_cost(
                    model_id,
                    tokens.get("input", 0),
                    tokens.get("output", 0),
                    tokens.get("total", 0),
                )

        stats.last_call_time = time.time()

        # Auto-report if configured
        if self.config.auto_report_interval > 0:
            if time.time() - self._last_report_time >= self.config.auto_report_interval:
                self._auto_report()

    def _calculate_cost(
        self, model_id: str | None, input_tokens: int, output_tokens: int, total_tokens: int
    ) -> float:
        """Calculate cost for token usage.

        Args:
            model_id: Model ID
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens
            total_tokens: Total tokens

        Returns:
            Estimated cost in USD
        """
        # Check for model-specific costs
        if model_id and model_id in self.config.model_costs:
            costs = self.config.model_costs[model_id]
            input_cost = (input_tokens / 1000) * costs.get(
                "input", self.config.cost_per_1k_input_tokens
            )
            output_cost = (output_tokens / 1000) * costs.get(
                "output", self.config.cost_per_1k_output_tokens
            )
            return input_cost + output_cost

        # Use default costs
        input_cost = (input_tokens / 1000) * self.config.cost_per_1k_input_tokens
        output_cost = (output_tokens / 1000) * self.config.cost_per_1k_output_tokens
        return input_cost + output_cost

    def _auto_report(self) -> None:
        """Generate and log automatic report."""
        report = self.get_report()
        logger.info(f"Auto-generated profiler report:\n{report}")
        self._last_report_time = time.time()

    def get_report(self, format: str | None = None) -> str:
        """Generate a profiling report.

        Args:
            format: Output format (json, text, table). If None, uses config.

        Returns:
            Formatted report string
        """
        format = format or self.config.output_format

        # Filter and sort functions
        functions = [
            stats
            for stats in self.stats.values()
            if stats.total_calls >= self.config.min_calls_for_stats
        ]

        # Sort functions
        if self.config.sort_by == "calls":
            functions.sort(key=lambda s: s.total_calls, reverse=True)
        elif self.config.sort_by == "latency":
            functions.sort(key=lambda s: s.total_latency, reverse=True)
        elif self.config.sort_by == "tokens":
            functions.sort(key=lambda s: s.total_tokens, reverse=True)
        elif self.config.sort_by == "cost":
            functions.sort(key=lambda s: s.total_cost, reverse=True)
        elif self.config.sort_by == "success_rate":
            functions.sort(key=lambda s: s.success_rate, reverse=False)

        # Limit to top N
        if self.config.top_n > 0:
            functions = functions[: self.config.top_n]

        if format == "json":
            return self._format_json(functions)
        elif format == "text":
            return self._format_text(functions)
        else:  # table
            return self._format_table(functions)

    def _format_json(self, functions: list[FunctionStats]) -> str:
        """Format report as JSON.

        Args:
            functions: List of function stats

        Returns:
            JSON formatted report
        """
        data = []
        for stats in functions:
            func_data: dict[str, Any] = {
                "name": stats.name,
                "calls": stats.total_calls,
                "success_rate": round(stats.success_rate, 2),
            }

            if self.config.track_latency:
                func_data["latency"] = {
                    "total": round(stats.total_latency, 3),
                    "avg": round(stats.avg_latency, 3),
                }
                for p in self.config.latency_percentiles:
                    func_data["latency"][f"p{p}"] = round(stats.get_percentile(p), 3)

            if self.config.track_token_usage:
                func_data["tokens"] = {
                    "total": stats.total_tokens,
                    "avg": round(stats.avg_tokens, 1),
                    "input": stats.total_input_tokens,
                    "output": stats.total_output_tokens,
                }

            if self.config.track_cost:
                func_data["cost"] = {
                    "total": round(stats.total_cost, 4),
                    "avg": round(stats.avg_cost, 4),
                }

            if self.config.include_model_breakdown and stats.model_breakdown:
                func_data["models"] = stats.model_breakdown

            data.append(func_data)

        return json.dumps(data, indent=2)

    def _format_text(self, functions: list[FunctionStats]) -> str:
        """Format report as plain text.

        Args:
            functions: List of function stats

        Returns:
            Text formatted report
        """
        lines = ["Generative Function Profiler Report", "=" * 50, ""]

        for stats in functions:
            name = stats.name[: self.config.max_function_name_length]
            lines.append(f"Function: {name}")
            lines.append(f"  Calls: {stats.total_calls}")
            lines.append(
                f"  Success Rate: {stats.success_rate:.1f}% "
                f"({stats.successful_calls}/{stats.total_calls})"
            )

            if self.config.track_latency:
                lines.append(f"  Latency:")
                lines.append(f"    Total: {stats.total_latency:.3f}s")
                lines.append(f"    Avg: {stats.avg_latency:.3f}s")
                for p in self.config.latency_percentiles:
                    lines.append(f"    p{p}: {stats.get_percentile(p):.3f}s")

            if self.config.track_token_usage:
                lines.append(f"  Tokens:")
                lines.append(f"    Total: {stats.total_tokens:,}")
                lines.append(f"    Avg: {stats.avg_tokens:.1f}")
                lines.append(f"    Input: {stats.total_input_tokens:,}")
                lines.append(f"    Output: {stats.total_output_tokens:,}")

            if self.config.track_cost:
                lines.append(f"  Cost:")
                lines.append(f"    Total: ${stats.total_cost:.4f}")
                lines.append(f"    Avg: ${stats.avg_cost:.4f}")

            if self.config.include_model_breakdown and stats.model_breakdown:
                lines.append(f"  Model Breakdown:")
                for model_id, breakdown in stats.model_breakdown.items():
                    lines.append(f"    {model_id}:")
                    lines.append(f"      Calls: {breakdown['calls']}")
                    lines.append(
                        f"      Success Rate: "
                        f"{breakdown['successes'] / breakdown['calls'] * 100:.1f}%"
                    )
                    if self.config.track_latency:
                        lines.append(
                            f"      Avg Latency: "
                            f"{breakdown['latency'] / breakdown['calls']:.3f}s"
                        )
                    if self.config.track_token_usage:
                        lines.append(
                            f"      Avg Tokens: "
                            f"{breakdown['tokens'] / breakdown['calls']:.1f}"
                        )
                    if self.config.track_cost:
                        lines.append(
                            f"      Avg Cost: "
                            f"${breakdown['cost'] / breakdown['calls']:.4f}"
                        )

            lines.append("")

        return "\n".join(lines)

    def _format_table(self, functions: list[FunctionStats]) -> str:
        """Format report as a table.

        Args:
            functions: List of function stats

        Returns:
            Table formatted report
        """
        if not functions:
            return "No functions tracked yet."

        # Build header
        headers = ["Function", "Calls", "Success%"]
        if self.config.track_latency:
            headers.extend(["Avg Latency", "p95"])
        if self.config.track_token_usage:
            headers.extend(["Avg Tokens"])
        if self.config.track_cost:
            headers.extend(["Avg Cost"])

        # Build rows
        rows = []
        for stats in functions:
            name = stats.name[: self.config.max_function_name_length]
            row = [name, str(stats.total_calls), f"{stats.success_rate:.1f}%"]

            if self.config.track_latency:
                row.append(f"{stats.avg_latency:.3f}s")
                row.append(f"{stats.get_percentile(95):.3f}s")

            if self.config.track_token_usage:
                row.append(f"{stats.avg_tokens:.0f}")

            if self.config.track_cost:
                row.append(f"${stats.avg_cost:.4f}")

            rows.append(row)

        # Calculate column widths
        col_widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                col_widths[i] = max(col_widths[i], len(cell))

        # Format table
        lines = []
        separator = "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"

        # Header
        lines.append(separator)
        header_row = (
            "|"
            + "|".join(f" {h:<{col_widths[i]}} " for i, h in enumerate(headers))
            + "|"
        )
        lines.append(header_row)
        lines.append(separator)

        # Data rows
        for row in rows:
            data_row = (
                "|"
                + "|".join(f" {cell:<{col_widths[i]}} " for i, cell in enumerate(row))
                + "|"
            )
            lines.append(data_row)

        lines.append(separator)

        return "\n".join(lines)

    def get_stats(self) -> dict[str, Any]:
        """Get profiler statistics.

        Returns:
            Dictionary of profiler stats
        """
        return {
            "enabled": self.config.enabled,
            "total_functions": len(self.stats),
            "total_calls": sum(s.total_calls for s in self.stats.values()),
            "active_calls": len(self.active_calls),
            "output_format": self.config.output_format,
        }

    def reset(self) -> None:
        """Reset all profiling data."""
        self.stats.clear()
        self.active_calls.clear()
        self._last_report_time = time.time()
        logger.info("Profiler data reset")

"""Configuration for the Tool Usage Monitor plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class ToolUsageMonitorConfig:
    """Configuration for tool usage monitoring.

    Attributes:
        enabled: Enable tool usage monitoring (default: True)
        
        # Rate Limiting
        enable_rate_limiting: Enable per-tool rate limiting (default: False)
        global_rate_limit: Global tool calls per minute (default: 0 = unlimited)
        per_tool_rate_limits: Rate limits per tool name (default: {})
        
        # Cost Attribution
        track_costs: Track tool invocation costs (default: True)
        tool_costs: Cost per tool invocation in dollars (default: {})
        default_tool_cost: Default cost for unlisted tools (default: 0.0)
        
        # Usage Limits
        enable_usage_limits: Enable usage limits (default: False)
        max_calls_per_session: Max tool calls per session (default: 0 = unlimited)
        max_calls_per_tool: Max calls per tool per session (default: 0 = unlimited)
        per_tool_limits: Specific limits per tool (default: {})
        
        # Success/Failure Tracking
        track_success_rate: Track success/failure rates (default: True)
        alert_on_high_failure: Alert on high failure rate (default: False)
        failure_rate_threshold: Threshold for failure alerts (default: 0.5)
        
        # Dependency Analysis
        track_dependencies: Track tool call dependencies (default: True)
        build_dependency_graph: Build tool dependency graph (default: False)
        
        # Performance Tracking
        track_latency: Track tool invocation latency (default: True)
        latency_threshold: Latency threshold for alerts in seconds (default: 5.0)
        alert_on_slow_tools: Alert on slow tool calls (default: False)
        
        # Recommendations
        enable_recommendations: Enable tool recommendations (default: False)
        recommendation_threshold: Min calls for recommendations (default: 10)
        
        # Logging
        log_invocations: Log tool invocations (default: True)
        log_details: Include detailed invocation info (default: False)
        log_failures: Always log failures (default: True)
        
        # Statistics
        track_stats: Track usage statistics (default: True)
        stats_window_size: Number of invocations to track (default: 1000)
        
        # Export
        export_stats: Export statistics on cleanup (default: True)
        export_format: Export format - json, csv, text (default: json)
        auto_report_interval: Seconds between auto-reports, 0 = disabled (default: 0.0)
    """

    enabled: bool = True

    # Rate Limiting
    enable_rate_limiting: bool = False
    global_rate_limit: int = 0  # 0 = unlimited
    per_tool_rate_limits: dict[str, int] = field(default_factory=dict)

    # Cost Attribution
    track_costs: bool = True
    tool_costs: dict[str, float] = field(default_factory=dict)
    default_tool_cost: float = 0.0

    # Usage Limits
    enable_usage_limits: bool = False
    max_calls_per_session: int = 0  # 0 = unlimited
    max_calls_per_tool: int = 0  # 0 = unlimited
    per_tool_limits: dict[str, int] = field(default_factory=dict)

    # Success/Failure Tracking
    track_success_rate: bool = True
    alert_on_high_failure: bool = False
    failure_rate_threshold: float = 0.5

    # Dependency Analysis
    track_dependencies: bool = True
    build_dependency_graph: bool = False

    # Performance Tracking
    track_latency: bool = True
    latency_threshold: float = 5.0
    alert_on_slow_tools: bool = False

    # Recommendations
    enable_recommendations: bool = False
    recommendation_threshold: int = 10

    # Logging
    log_invocations: bool = True
    log_details: bool = False
    log_failures: bool = True

    # Statistics
    track_stats: bool = True
    stats_window_size: int = 1000

    # Export
    export_stats: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    auto_report_interval: float = 0.0

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.global_rate_limit < 0:
            raise ValueError("global_rate_limit must be non-negative")

        for tool, limit in self.per_tool_rate_limits.items():
            if limit < 0:
                raise ValueError(f"Rate limit for {tool} must be non-negative")

        for tool, cost in self.tool_costs.items():
            if cost < 0:
                raise ValueError(f"Cost for {tool} must be non-negative")

        if self.default_tool_cost < 0:
            raise ValueError("default_tool_cost must be non-negative")

        if self.max_calls_per_session < 0:
            raise ValueError("max_calls_per_session must be non-negative")

        if self.max_calls_per_tool < 0:
            raise ValueError("max_calls_per_tool must be non-negative")

        for tool, limit in self.per_tool_limits.items():
            if limit < 0:
                raise ValueError(f"Limit for {tool} must be non-negative")

        if not 0 <= self.failure_rate_threshold <= 1:
            raise ValueError("failure_rate_threshold must be between 0 and 1")

        if self.latency_threshold < 0:
            raise ValueError("latency_threshold must be non-negative")

        if self.recommendation_threshold < 0:
            raise ValueError("recommendation_threshold must be non-negative")

        if self.stats_window_size <= 0:
            raise ValueError("stats_window_size must be positive")

        if self.auto_report_interval < 0:
            raise ValueError("auto_report_interval must be non-negative")

        valid_formats = ["json", "csv", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

"""Configuration for the Generative Slot Profiler plugin."""

from dataclasses import dataclass, field


@dataclass
class ProfilerConfig:
    """Configuration for generative slot profiling.

    Attributes:
        enabled: Enable profiling (default: True)
        track_latency: Track execution latency per function (default: True)
        track_token_usage: Track token usage per function (default: True)
        track_success_rate: Track success/failure rates (default: True)
        track_call_frequency: Track how often each function is called (default: True)
        output_format: Output format - json, text, table (default: table)
        min_calls_for_stats: Minimum calls before showing statistics (default: 1)
        latency_percentiles: Percentiles to calculate for latency (default: [50, 95, 99])
        show_flame_graph: Generate flame graph data for complex workflows (default: False)
        flame_graph_threshold: Minimum latency in seconds to include in flame graph (default: 0.1)
        auto_report_interval: Seconds between auto-reports, 0 = disabled (default: 0)
        report_on_cleanup: Generate report on session cleanup (default: True)
        include_model_breakdown: Break down stats by model_id (default: True)
        include_sampling_params: Include sampling parameters in breakdown (default: False)
        track_cost: Track estimated costs per function (default: True)
        cost_per_1k_input_tokens: Default cost per 1k input tokens in USD (default: 0.01)
        cost_per_1k_output_tokens: Default cost per 1k output tokens in USD (default: 0.03)
        model_costs: Model-specific costs override (default: {})
        max_function_name_length: Maximum length for function names in reports (default: 50)
        sort_by: Sort functions by - calls, latency, tokens, cost, success_rate (default: calls)
        top_n: Show only top N functions, 0 = all (default: 0)
    """

    enabled: bool = True
    track_latency: bool = True
    track_token_usage: bool = True
    track_success_rate: bool = True
    track_call_frequency: bool = True
    output_format: str = "table"
    min_calls_for_stats: int = 1
    latency_percentiles: list[int] = field(default_factory=lambda: [50, 95, 99])
    show_flame_graph: bool = False
    flame_graph_threshold: float = 0.1
    auto_report_interval: float = 0.0
    report_on_cleanup: bool = True
    include_model_breakdown: bool = True
    include_sampling_params: bool = False
    track_cost: bool = True
    cost_per_1k_input_tokens: float = 0.01
    cost_per_1k_output_tokens: float = 0.03
    model_costs: dict[str, dict[str, float]] = field(default_factory=dict)
    max_function_name_length: int = 50
    sort_by: str = "calls"
    top_n: int = 0

    def __post_init__(self) -> None:
        """Validate configuration."""
        valid_formats = ["json", "text", "table"]
        if self.output_format not in valid_formats:
            raise ValueError(
                f"output_format must be one of {valid_formats}, got {self.output_format}"
            )

        valid_sort_by = ["calls", "latency", "tokens", "cost", "success_rate"]
        if self.sort_by not in valid_sort_by:
            raise ValueError(
                f"sort_by must be one of {valid_sort_by}, got {self.sort_by}"
            )

        if self.min_calls_for_stats < 0:
            raise ValueError("min_calls_for_stats must be non-negative")

        if self.top_n < 0:
            raise ValueError("top_n must be non-negative")

        if not all(0 <= p <= 100 for p in self.latency_percentiles):
            raise ValueError("latency_percentiles must be between 0 and 100")

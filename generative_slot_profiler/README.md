# Generative Slot Profiler Plugin

Track performance of individual generative functions with detailed metrics including latency, token usage, success rates, and cost estimation.

## Features

- **Per-Function Tracking**: Monitor each generative function independently
- **Latency Metrics**: Track execution time with percentile calculations (p50, p95, p99)
- **Token Usage**: Monitor input, output, and total token consumption
- **Success Rates**: Track success/failure rates for reliability monitoring
- **Cost Estimation**: Calculate costs based on token usage and model pricing
- **Model Breakdown**: Break down metrics by model_id for multi-model applications
- **Multiple Output Formats**: JSON, text, or table format reports
- **Auto-Reporting**: Optional automatic report generation at intervals
- **Call Frequency Analysis**: Track how often each function is called
- **Optimization Recommendations**: Identify bottlenecks and high-cost functions

## Installation

The generative slot profiler plugin is included with Mellea. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession
from generative_slot_profiler import GenerativeSlotProfilerPlugin, ProfilerConfig

# Configure profiler
config = ProfilerConfig(
    track_latency=True,
    track_token_usage=True,
    track_cost=True,
    output_format="table"
)

# Create plugin and session
plugin = GenerativeSlotProfilerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Define generative functions
@session.generative
def summarize_text(text: str) -> str:
    """Summarize the given text."""
    ...

@session.generative
def analyze_sentiment(text: str) -> str:
    """Analyze sentiment of the text."""
    ...

# Use functions normally
summary = summarize_text("Long text here...")
sentiment = analyze_sentiment("Some text...")

# Get profiling report
report = plugin.get_report()
print(report)
```

## Configuration

### ProfilerConfig

```python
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
```

## Usage Examples

### Basic Profiling

```python
from generative_slot_profiler import GenerativeSlotProfilerPlugin, ProfilerConfig

config = ProfilerConfig(
    track_latency=True,
    track_token_usage=True,
    output_format="table"
)

plugin = GenerativeSlotProfilerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Use session normally, profiling happens automatically
```

### Table Format Report

```python
config = ProfilerConfig(output_format="table")
plugin = GenerativeSlotProfilerPlugin(config)

# ... use session ...

report = plugin.get_report()
print(report)
```

**Example Output:**
```
+------------------+-------+----------+-------------+--------+-----------+------------+
| Function         | Calls | Success% | Avg Latency | p95    | Avg Tokens| Avg Cost   |
+------------------+-------+----------+-------------+--------+-----------+------------+
| summarize_text   | 100   | 98.0%    | 1.234s      | 2.100s | 250       | $0.0075    |
| analyze_sentiment| 85    | 100.0%   | 0.456s      | 0.890s | 120       | $0.0036    |
| extract_keywords | 50    | 96.0%    | 0.789s      | 1.500s | 180       | $0.0054    |
+------------------+-------+----------+-------------+--------+-----------+------------+
```

### Text Format Report

```python
config = ProfilerConfig(output_format="text")
plugin = GenerativeSlotProfilerPlugin(config)

report = plugin.get_report()
print(report)
```

**Example Output:**
```
Generative Function Profiler Report
==================================================

Function: summarize_text
  Calls: 100
  Success Rate: 98.0% (98/100)
  Latency:
    Total: 123.400s
    Avg: 1.234s
    p50: 1.100s
    p95: 2.100s
    p99: 2.500s
  Tokens:
    Total: 25,000
    Avg: 250.0
    Input: 15,000
    Output: 10,000
  Cost:
    Total: $0.7500
    Avg: $0.0075
  Model Breakdown:
    gpt-4:
      Calls: 60
      Success Rate: 98.3%
      Avg Latency: 1.500s
      Avg Tokens: 280.0
      Avg Cost: $0.0084
    gpt-3.5-turbo:
      Calls: 40
      Success Rate: 97.5%
      Avg Latency: 0.800s
      Avg Tokens: 200.0
      Avg Cost: $0.0060
```

### JSON Format Report

```python
config = ProfilerConfig(output_format="json")
plugin = GenerativeSlotProfilerPlugin(config)

report = plugin.get_report()
print(report)
```

**Example Output:**
```json
[
  {
    "name": "summarize_text",
    "calls": 100,
    "success_rate": 98.0,
    "latency": {
      "total": 123.4,
      "avg": 1.234,
      "p50": 1.1,
      "p95": 2.1,
      "p99": 2.5
    },
    "tokens": {
      "total": 25000,
      "avg": 250.0,
      "input": 15000,
      "output": 10000
    },
    "cost": {
      "total": 0.75,
      "avg": 0.0075
    },
    "models": {
      "gpt-4": {
        "calls": 60,
        "successes": 59,
        "failures": 1,
        "latency": 90.0,
        "tokens": 16800,
        "cost": 0.504
      }
    }
  }
]
```

### Cost Tracking

```python
# Configure with custom model costs
config = ProfilerConfig(
    track_cost=True,
    model_costs={
        "gpt-4": {
            "input": 0.03,   # $0.03 per 1k input tokens
            "output": 0.06   # $0.06 per 1k output tokens
        },
        "gpt-3.5-turbo": {
            "input": 0.001,  # $0.001 per 1k input tokens
            "output": 0.002  # $0.002 per 1k output tokens
        }
    }
)

plugin = GenerativeSlotProfilerPlugin(config)
```

### Performance Optimization

```python
# Sort by latency to find slowest functions
config = ProfilerConfig(
    sort_by="latency",
    top_n=10,  # Show only top 10 slowest
    latency_percentiles=[50, 90, 95, 99]
)

plugin = GenerativeSlotProfilerPlugin(config)

# ... use session ...

# Identify bottlenecks
report = plugin.get_report()
print(report)
```

### Cost Optimization

```python
# Sort by cost to find most expensive functions
config = ProfilerConfig(
    sort_by="cost",
    top_n=5,  # Show only top 5 most expensive
    track_cost=True,
    include_model_breakdown=True
)

plugin = GenerativeSlotProfilerPlugin(config)
```

### Auto-Reporting

```python
# Generate reports automatically every 60 seconds
config = ProfilerConfig(
    auto_report_interval=60.0,
    output_format="text"
)

plugin = GenerativeSlotProfilerPlugin(config)
# Reports will be logged automatically
```

### Model Comparison

```python
# Compare performance across different models
config = ProfilerConfig(
    include_model_breakdown=True,
    output_format="text"
)

plugin = GenerativeSlotProfilerPlugin(config)

# ... use session with multiple models ...

# See per-model breakdown in report
report = plugin.get_report()
print(report)
```

### Filtering Results

```python
# Only show functions with at least 10 calls
config = ProfilerConfig(
    min_calls_for_stats=10,
    sort_by="calls"
)

plugin = GenerativeSlotProfilerPlugin(config)
```

## Collected Metrics

### Per-Function Metrics

| Metric | Description |
|--------|-------------|
| Total Calls | Number of times function was called |
| Successful Calls | Number of successful executions |
| Failed Calls | Number of failed executions |
| Success Rate | Percentage of successful calls |
| Total Latency | Sum of all execution times |
| Average Latency | Mean execution time |
| Latency Percentiles | p50, p95, p99 (configurable) |
| Total Tokens | Sum of all tokens used |
| Average Tokens | Mean tokens per call |
| Input Tokens | Total input tokens |
| Output Tokens | Total output tokens |
| Total Cost | Estimated total cost |
| Average Cost | Mean cost per call |

### Model Breakdown (Optional)

For each model used by a function:
- Call count
- Success/failure counts
- Total latency
- Total tokens
- Total cost

## Use Cases

### 1. Performance Optimization

Identify slow functions and bottlenecks:

```python
config = ProfilerConfig(
    sort_by="latency",
    latency_percentiles=[50, 90, 95, 99],
    output_format="table"
)

plugin = GenerativeSlotProfilerPlugin(config)
# Identify functions with high p95/p99 latency
```

### 2. Cost Attribution

Track costs by feature or function:

```python
config = ProfilerConfig(
    track_cost=True,
    sort_by="cost",
    include_model_breakdown=True
)

plugin = GenerativeSlotProfilerPlugin(config)
# See which functions are most expensive
```

### 3. Reliability Monitoring

Monitor success rates:

```python
config = ProfilerConfig(
    track_success_rate=True,
    sort_by="success_rate",
    min_calls_for_stats=10
)

plugin = GenerativeSlotProfilerPlugin(config)
# Identify unreliable functions
```

### 4. A/B Testing

Compare different implementations:

```python
config = ProfilerConfig(
    include_model_breakdown=True,
    track_latency=True,
    track_cost=True
)

plugin = GenerativeSlotProfilerPlugin(config)
# Compare metrics across different models
```

### 5. Capacity Planning

Understand usage patterns:

```python
config = ProfilerConfig(
    track_call_frequency=True,
    sort_by="calls",
    output_format="json"
)

plugin = GenerativeSlotProfilerPlugin(config)
# Export data for capacity planning
```

## Getting Statistics

```python
plugin = GenerativeSlotProfilerPlugin(config)
session = MelleaSession(plugins=[plugin])

# ... use session ...

# Get profiler stats
stats = plugin.get_stats()
print(f"Total functions tracked: {stats['total_functions']}")
print(f"Total calls: {stats['total_calls']}")
print(f"Active calls: {stats['active_calls']}")

# Get full report
report = plugin.get_report()
print(report)

# Get report in different format
json_report = plugin.get_report(format="json")
```

## Best Practices

1. **Enable in Development**: Use profiler during development to identify issues early
2. **Sample in Production**: Use `min_calls_for_stats` to filter noise in production
3. **Monitor Key Metrics**: Focus on latency percentiles (p95, p99) for SLA tracking
4. **Track Costs**: Enable cost tracking to prevent budget overruns
5. **Use Model Breakdown**: Compare performance across different models
6. **Sort Strategically**: Sort by different metrics to find different issues
7. **Auto-Report Carefully**: Set appropriate intervals to avoid log spam
8. **Export Data**: Use JSON format for integration with monitoring systems

## Performance Considerations

- **Overhead**: Minimal (<1% for most workloads)
- **Memory**: Stores latency history for percentile calculations
- **Storage**: Consider resetting periodically for long-running sessions

## Troubleshooting

### No Metrics Appearing

- Check `enabled=True` in config
- Verify functions are decorated with `@session.generative`
- Ensure plugin is added to session

### Missing Token Metrics

- Verify backend returns usage information
- Check that `track_token_usage=True`
- Some backends may not provide token counts

### Inaccurate Costs

- Update `model_costs` with accurate pricing
- Verify token counts are correct
- Check that model_id matches cost configuration

### Large Memory Usage

- Reduce `latency_percentiles` list
- Use `min_calls_for_stats` to filter
- Reset profiler periodically with `plugin.reset()`

## Integration with Other Plugins

### With Telemetry Collector

```python
from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig
from generative_slot_profiler import GenerativeSlotProfilerPlugin, ProfilerConfig

telemetry = TelemetryCollectorPlugin(TelemetryConfig(backend="prometheus"))
profiler = GenerativeSlotProfilerPlugin(ProfilerConfig(track_cost=True))

session = MelleaSession(plugins=[telemetry, profiler])
# Combine system-wide metrics with per-function profiling
```

### With Audit Logger

```python
from audit_logger import AuditLoggerPlugin, AuditLoggerConfig
from generative_slot_profiler import GenerativeSlotProfilerPlugin, ProfilerConfig

audit = AuditLoggerPlugin(AuditLoggerConfig(log_performance_metrics=True))
profiler = GenerativeSlotProfilerPlugin(ProfilerConfig(output_format="json"))

session = MelleaSession(plugins=[audit, profiler])
# Combine audit trails with performance profiling
```

## Limitations

- **No Cross-Session State**: Profiling data is per-session
- **Memory Growth**: Latency history grows with calls
- **No Distributed Profiling**: Cannot aggregate across multiple instances
- **Limited Flame Graph**: Flame graph feature is placeholder

## Contributing

To improve this plugin:
1. Add flame graph generation
2. Implement distributed profiling
3. Add more visualization options
4. Improve memory efficiency
5. Add sampling strategies

See [CONTRIBUTING.md](../CONTRIBUTING.md) for guidelines.

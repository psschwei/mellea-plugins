# Tool Usage Monitor Plugin

Track and limit tool invocations with comprehensive monitoring, cost attribution, and performance analysis.

## Features

- **Usage Tracking**: Monitor tool invocations, success rates, and call frequencies
- **Rate Limiting**: Enforce per-tool and global rate limits (calls per minute)
- **Cost Attribution**: Track costs per tool and per session
- **Usage Limits**: Set maximum calls per tool or per session
- **Performance Monitoring**: Track latency and identify slow tools
- **Dependency Analysis**: Build tool call dependency graphs
- **Success/Failure Tracking**: Monitor error rates and alert on high failures
- **Recommendations**: Get optimization suggestions based on usage patterns
- **Multiple Export Formats**: Export statistics as JSON, CSV, or text
- **Auto-Reporting**: Periodic automatic statistics reports

## Quick Start

```python
from mellea import Session
from tool_usage_monitor import ToolUsageMonitorPlugin, ToolUsageMonitorConfig

# Create configuration
config = ToolUsageMonitorConfig(
    track_costs=True,
    enable_rate_limiting=True,
    per_tool_rate_limits={"expensive_tool": 10}  # Max 10 calls/min
)

# Create plugin
plugin = ToolUsageMonitorPlugin(config)

# Use with session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin]
)

# Your tool usage is now monitored
# Get statistics at any time
stats = plugin.get_stats()
print(f"Total calls: {stats['total_calls']}")
print(f"Total cost: ${stats['total_cost']:.4f}")
```

## Configuration

### Basic Configuration

```python
from tool_usage_monitor import ToolUsageMonitorConfig

config = ToolUsageMonitorConfig(
    enabled=True,                    # Enable monitoring
    track_costs=True,                # Track tool costs
    track_latency=True,              # Track invocation latency
    track_success_rate=True,         # Track success/failure rates
    log_invocations=True,            # Log tool calls
)
```

### Rate Limiting

```python
config = ToolUsageMonitorConfig(
    enable_rate_limiting=True,
    global_rate_limit=100,           # Max 100 calls/min globally
    per_tool_rate_limits={
        "search_api": 10,            # Max 10 calls/min
        "expensive_tool": 5,         # Max 5 calls/min
    }
)
```

### Cost Attribution

```python
config = ToolUsageMonitorConfig(
    track_costs=True,
    tool_costs={
        "search_api": 0.05,          # $0.05 per call
        "analyze_tool": 0.01,        # $0.01 per call
        "summarize_tool": 0.02,      # $0.02 per call
    },
    default_tool_cost=0.001,         # Default for unlisted tools
)
```

### Usage Limits

```python
config = ToolUsageMonitorConfig(
    enable_usage_limits=True,
    max_calls_per_session=1000,     # Max 1000 total calls
    max_calls_per_tool=100,          # Max 100 calls per tool
    per_tool_limits={
        "expensive_tool": 10,        # Specific limit for this tool
    }
)
```

### Performance Monitoring

```python
config = ToolUsageMonitorConfig(
    track_latency=True,
    latency_threshold=5.0,           # Alert on >5s latency
    alert_on_slow_tools=True,        # Enable slow tool alerts
)
```

### Failure Tracking

```python
config = ToolUsageMonitorConfig(
    track_success_rate=True,
    alert_on_high_failure=True,
    failure_rate_threshold=0.5,      # Alert if >50% failures
    log_failures=True,               # Always log failures
)
```

### Recommendations

```python
config = ToolUsageMonitorConfig(
    enable_recommendations=True,
    recommendation_threshold=10,     # Need 10 calls for recommendations
)
```

### Export and Reporting

```python
config = ToolUsageMonitorConfig(
    export_stats=True,
    export_format="json",            # json, csv, or text
    auto_report_interval=300.0,      # Report every 5 minutes
)
```

## Usage Examples

### Example 1: Basic Tracking

```python
from mellea import Session, generative
from tool_usage_monitor import ToolUsageMonitorPlugin, ToolUsageMonitorConfig

@generative
def search_web(query: str) -> str:
    """Search the web."""
    ...

config = ToolUsageMonitorConfig(
    track_costs=True,
    track_latency=True,
)

plugin = ToolUsageMonitorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use tools
result = session.run(search_web, query="AI news")

# Get statistics
stats = plugin.get_stats()
print(f"Total calls: {stats['total_calls']}")
print(f"Success rate: {stats['success_rate']:.1%}")
```

### Example 2: Rate Limiting

```python
config = ToolUsageMonitorConfig(
    enable_rate_limiting=True,
    per_tool_rate_limits={"search_web": 5}  # Max 5/min
)

plugin = ToolUsageMonitorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Calls beyond limit will be blocked
for i in range(10):
    try:
        result = session.run(search_web, query=f"Query {i}")
        print(f"Call {i+1}: Success")
    except Exception as e:
        print(f"Call {i+1}: Blocked - {e}")
```

### Example 3: Cost Tracking

```python
config = ToolUsageMonitorConfig(
    track_costs=True,
    tool_costs={
        "search_web": 0.05,
        "analyze_sentiment": 0.01,
    }
)

plugin = ToolUsageMonitorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use tools
session.run(search_web, query="AI")
session.run(analyze_sentiment, text="Great!")

# Get cost breakdown
stats = plugin.get_stats()
print(f"Total cost: ${stats['total_cost']:.4f}")
for tool, tool_stats in stats["tools"].items():
    print(f"{tool}: ${tool_stats['cost']:.4f}")
```

### Example 4: Export Statistics

```python
plugin = ToolUsageMonitorPlugin()
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use tools...

# Export in different formats
json_report = plugin.export_results("json")
csv_report = plugin.export_results("csv")
text_report = plugin.export_results("text")

print(text_report)
```

### Example 5: Dependency Analysis

```python
config = ToolUsageMonitorConfig(
    track_dependencies=True,
    build_dependency_graph=True,
)

plugin = ToolUsageMonitorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use tools (some may call others)...

# Get dependency graph
graph = plugin.get_dependency_graph()
print("Tool Dependencies:")
for tool, deps in graph.items():
    print(f"{tool} calls: {', '.join(deps)}")
```

### Example 6: Optimization Recommendations

```python
config = ToolUsageMonitorConfig(
    enable_recommendations=True,
    recommendation_threshold=5,
)

plugin = ToolUsageMonitorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use tools multiple times...

# Get recommendations
stats = plugin.get_stats()
if "recommendations" in stats:
    print("Optimization Recommendations:")
    for rec in stats["recommendations"]:
        print(f"  • {rec}")
```

## Use Cases

### 1. API Quota Management

Prevent exceeding external API quotas:

```python
config = ToolUsageMonitorConfig(
    enable_rate_limiting=True,
    per_tool_rate_limits={
        "google_search": 100,    # Google API limit
        "openai_api": 60,        # OpenAI rate limit
    }
)
```

### 2. Cost Control

Track and limit spending on expensive tools:

```python
config = ToolUsageMonitorConfig(
    track_costs=True,
    tool_costs={
        "gpt4_analysis": 0.10,
        "web_scraping": 0.05,
    },
    enable_usage_limits=True,
    per_tool_limits={
        "gpt4_analysis": 100,    # Limit expensive calls
    }
)
```

### 3. Performance Optimization

Identify and optimize slow tools:

```python
config = ToolUsageMonitorConfig(
    track_latency=True,
    alert_on_slow_tools=True,
    latency_threshold=3.0,
    enable_recommendations=True,
)
```

### 4. Reliability Monitoring

Track tool reliability and failures:

```python
config = ToolUsageMonitorConfig(
    track_success_rate=True,
    alert_on_high_failure=True,
    failure_rate_threshold=0.3,  # Alert if >30% failures
    log_failures=True,
)
```

### 5. Usage Analytics

Understand tool usage patterns:

```python
config = ToolUsageMonitorConfig(
    track_stats=True,
    track_dependencies=True,
    export_stats=True,
    auto_report_interval=3600.0,  # Hourly reports
)
```

## API Reference

### ToolUsageMonitorConfig

Configuration dataclass for the monitor.

**Key Attributes:**
- `enabled` (bool): Enable monitoring (default: True)
- `enable_rate_limiting` (bool): Enable rate limits (default: False)
- `track_costs` (bool): Track tool costs (default: True)
- `enable_usage_limits` (bool): Enable usage limits (default: False)
- `track_latency` (bool): Track latency (default: True)
- `track_success_rate` (bool): Track success rates (default: True)
- `enable_recommendations` (bool): Enable recommendations (default: False)

### ToolUsageMonitorPlugin

Main plugin class.

**Methods:**
- `get_stats() -> dict`: Get current statistics
- `get_dependency_graph() -> dict`: Get tool dependencies
- `export_results(format: str) -> str`: Export statistics
- `reset()`: Reset all statistics

**Hooks Used:**
- `tool_pre_invoke`: Track tool start, check limits
- `tool_post_invoke`: Track completion, record metrics
- `session_cleanup`: Export final statistics

### ToolUsageMonitor

Core monitoring class (used internally by plugin).

**Methods:**
- `record_invocation(...)`: Record a tool invocation
- `get_stats() -> dict`: Get usage statistics
- `export_results(format: str) -> str`: Export results
- `reset()`: Reset statistics

## Statistics Format

### JSON Format

```json
{
  "total_calls": 150,
  "total_successes": 145,
  "total_failures": 5,
  "success_rate": 0.967,
  "total_cost": 2.45,
  "unique_tools": 5,
  "tools": {
    "search_web": {
      "calls": 50,
      "successes": 48,
      "failures": 2,
      "success_rate": 0.96,
      "cost": 1.00,
      "avg_latency": 0.523,
      "min_latency": 0.234,
      "max_latency": 1.234
    }
  },
  "recommendations": [
    "Tool 'search_web' has high failure rate (4.0%). Consider investigating errors.",
    "Tool 'expensive_tool' is expensive ($1.50). Consider rate limiting."
  ]
}
```

### CSV Format

```csv
tool_name,calls,successes,failures,success_rate,cost,avg_latency
search_web,50,48,2,0.960,1.000,0.523
analyze_sentiment,30,30,0,1.000,0.300,0.234
summarize_text,70,67,3,0.957,1.150,0.456
```

### Text Format

```
Tool Usage Statistics
==================================================
Total Calls: 150
Total Successes: 145
Total Failures: 5
Success Rate: 96.7%
Total Cost: $2.4500
Unique Tools: 5

Per-Tool Statistics:
--------------------------------------------------

search_web:
  Calls: 50
  Success Rate: 96.0%
  Cost: $1.0000
  Avg Latency: 0.523s

Recommendations:
--------------------------------------------------
• Tool 'search_web' has high failure rate (4.0%). Consider investigating errors.
• Tool 'expensive_tool' is expensive ($1.50). Consider rate limiting.
```

## Best Practices

### 1. Set Appropriate Rate Limits

```python
# Start conservative, adjust based on actual usage
config = ToolUsageMonitorConfig(
    enable_rate_limiting=True,
    per_tool_rate_limits={
        "external_api": 50,  # Based on API provider limits
        "expensive_tool": 10,  # Based on cost constraints
    }
)
```

### 2. Track Costs for Budget Control

```python
# Define costs for all tools
config = ToolUsageMonitorConfig(
    track_costs=True,
    tool_costs={
        "tool1": 0.01,
        "tool2": 0.05,
        "tool3": 0.10,
    },
    default_tool_cost=0.001,  # Fallback for new tools
)
```

### 3. Enable Recommendations for Optimization

```python
# Get actionable insights
config = ToolUsageMonitorConfig(
    enable_recommendations=True,
    recommendation_threshold=10,  # Enough data for patterns
    track_latency=True,
    track_success_rate=True,
)
```

### 4. Use Auto-Reporting for Long Sessions

```python
# Periodic reports for monitoring
config = ToolUsageMonitorConfig(
    auto_report_interval=1800.0,  # Every 30 minutes
    export_format="text",  # Human-readable
)
```

### 5. Monitor Dependencies for Complex Workflows

```python
# Understand tool interactions
config = ToolUsageMonitorConfig(
    track_dependencies=True,
    build_dependency_graph=True,
)
```

## Troubleshooting

### Issue: Rate Limits Too Restrictive

**Problem**: Tools are being blocked too frequently.

**Solution**:
```python
# Increase limits or disable for specific tools
config = ToolUsageMonitorConfig(
    enable_rate_limiting=True,
    per_tool_rate_limits={
        "frequently_used_tool": 100,  # Increase limit
    }
)
```

### Issue: High Memory Usage

**Problem**: Monitor consuming too much memory.

**Solution**:
```python
# Reduce stats window size
config = ToolUsageMonitorConfig(
    stats_window_size=100,  # Default is 1000
)
```

### Issue: Missing Cost Data

**Problem**: Costs showing as $0.00.

**Solution**:
```python
# Define costs for all tools
config = ToolUsageMonitorConfig(
    track_costs=True,
    tool_costs={
        "your_tool": 0.01,  # Add explicit costs
    },
    default_tool_cost=0.001,  # Set non-zero default
)
```

### Issue: No Recommendations

**Problem**: Recommendations list is empty.

**Solution**:
```python
# Lower threshold and ensure enough calls
config = ToolUsageMonitorConfig(
    enable_recommendations=True,
    recommendation_threshold=5,  # Lower threshold
)
# Make sure you have at least 5 calls per tool
```

## Integration Examples

### With Cost Tracker Plugin

```python
from cost_tracker import CostTrackerPlugin
from tool_usage_monitor import ToolUsageMonitorPlugin

# Both plugins track costs independently
cost_plugin = CostTrackerPlugin()
monitor_plugin = ToolUsageMonitorPlugin(
    ToolUsageMonitorConfig(track_costs=True)
)

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[cost_plugin, monitor_plugin]
)
```

### With Rate Limiter Plugin

```python
from rate_limiter import RateLimiterPlugin
from tool_usage_monitor import ToolUsageMonitorPlugin

# Monitor tracks usage, rate limiter enforces limits
rate_limiter = RateLimiterPlugin()
monitor = ToolUsageMonitorPlugin(
    ToolUsageMonitorConfig(enable_rate_limiting=True)
)

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[rate_limiter, monitor]
)
```

### With Audit Logger

```python
from audit_logger import AuditLoggerPlugin
from tool_usage_monitor import ToolUsageMonitorPlugin

# Audit logger records all events, monitor tracks metrics
audit = AuditLoggerPlugin()
monitor = ToolUsageMonitorPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[audit, monitor]
)
```

## Performance Considerations

- **Memory**: Monitor stores up to `stats_window_size` invocations (default: 1000)
- **Overhead**: Minimal overhead per tool call (~0.1ms)
- **Rate Limiting**: Uses sliding window algorithm (O(1) per check)
- **Statistics**: Computed on-demand, not continuously

## Security Considerations

- **Cost Limits**: Prevent runaway spending with usage limits
- **Rate Limits**: Protect against abuse and API quota exhaustion
- **Logging**: Be careful with sensitive data in tool arguments
- **Export**: Sanitize statistics before sharing externally

## Contributing

To improve this plugin:
1. Add new metrics or tracking capabilities
2. Improve recommendation algorithms
3. Add integration with monitoring systems
4. Enhance export formats
5. Add visualization capabilities

## License

This plugin is part of the Mellea project and follows the same license.

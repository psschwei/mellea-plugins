# Latency Monitor Plugin

Alert on slow LLM responses and monitor SLA compliance.

## Features

- **Configurable Thresholds**: Set latency thresholds for alerts
- **Percentile Tracking**: Monitor P50, P95, P99 latencies
- **SLA Monitoring**: Track compliance with P95/P99 SLA targets
- **Multi-Dimensional Tracking**: Break down latency by model and component
- **Performance Regression Detection**: Automatically detect latency increases
- **Alert Management**: Configurable cooldown periods to prevent alert fatigue
- **Incident Integration**: Webhook support for incident management systems
- **Detailed Logging**: Log slow requests with optional full details
- **Auto-Reporting**: Periodic automatic report generation
- **Multiple Export Formats**: JSON and text report formats

## Quick Start

```python
from mellea import Session, generative
from latency_monitor import LatencyMonitorPlugin, LatencyMonitorConfig

# Configure latency monitoring
config = LatencyMonitorConfig(
    latency_threshold=5.0,      # Alert if request > 5 seconds
    sla_p95_threshold=2.0,      # P95 should be < 2 seconds
    sla_p99_threshold=4.0,      # P99 should be < 4 seconds
    alert_on_threshold=True,
    alert_on_sla_violation=True,
)

# Create plugin
plugin = LatencyMonitorPlugin(config)

# Use in session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin],
)

@generative
def summarize(text: str) -> str:
    """Summarize the text in one sentence."""
    ...

# Use normally - latencies are tracked automatically
summary = summarize("Long text here...")

# Get report
report = plugin.get_report()
print(report)
```

## Configuration

### LatencyMonitorConfig

```python
@dataclass
class LatencyMonitorConfig:
    # Basic Settings
    enabled: bool = True
    latency_threshold: float = 5.0
    
    # Percentile Tracking
    track_percentiles: list[int] = [50, 95, 99]
    window_size: int = 1000
    
    # SLA Monitoring
    alert_on_sla_violation: bool = True
    sla_p95_threshold: float = 2.0
    sla_p99_threshold: float = 5.0
    
    # Alerting
    alert_on_threshold: bool = True
    alert_cooldown: float = 300.0  # 5 minutes
    
    # Tracking Dimensions
    track_by_model: bool = True
    track_by_component: bool = True
    
    # Logging
    log_slow_requests: bool = True
    slow_request_details: bool = False
    
    # Historical Analysis
    historical_tracking: bool = True
    history_window_hours: int = 24
    
    # Regression Detection
    regression_detection: bool = False
    regression_threshold: float = 20.0  # % increase
    baseline_window_hours: int = 24
    
    # Incident Management
    incident_management_enabled: bool = False
    incident_webhook_url: str | None = None
    incident_severity: Literal["low", "medium", "high", "critical"] = "medium"
    
    # Reporting
    auto_report_interval: float = 0.0  # 0 = disabled
    report_on_cleanup: bool = True
    export_format: Literal["json", "text"] = "json"
```

## Usage Examples

### Basic Monitoring

```python
from latency_monitor import LatencyMonitorPlugin, LatencyMonitorConfig

config = LatencyMonitorConfig(
    latency_threshold=3.0,
    alert_on_threshold=True,
)

plugin = LatencyMonitorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use session normally
# Alerts will be logged when latency > 3 seconds
```

### SLA Monitoring

```python
config = LatencyMonitorConfig(
    sla_p95_threshold=2.0,  # P95 must be < 2s
    sla_p99_threshold=5.0,  # P99 must be < 5s
    alert_on_sla_violation=True,
)

plugin = LatencyMonitorPlugin(config)

# After some requests
sla_status = plugin.monitor.get_sla_status()
print(f"P95 Compliant: {sla_status['p95']['compliant']}")
print(f"P99 Compliant: {sla_status['p99']['compliant']}")
```

### Performance Regression Detection

```python
config = LatencyMonitorConfig(
    regression_detection=True,
    regression_threshold=20.0,  # Alert on 20% increase
    baseline_window_hours=24,   # Compare to last 24h
)

plugin = LatencyMonitorPlugin(config)

# Plugin will automatically alert if recent latency
# increases by 20% compared to baseline
```

### Component-Level Tracking

```python
config = LatencyMonitorConfig(
    track_by_component=True,
    track_by_model=True,
)

plugin = LatencyMonitorPlugin(config)

# After requests
by_component = plugin.monitor.get_percentiles_by_component()
for component, percentiles in by_component.items():
    print(f"{component}: P95={percentiles[95]:.3f}s")

by_model = plugin.monitor.get_percentiles_by_model()
for model, percentiles in by_model.items():
    print(f"{model}: P95={percentiles[95]:.3f}s")
```

### Incident Management Integration

```python
config = LatencyMonitorConfig(
    incident_management_enabled=True,
    incident_webhook_url="https://your-incident-system.com/webhook",
    incident_severity="high",
    latency_threshold=10.0,
)

plugin = LatencyMonitorPlugin(config)

# When latency > 10s, an incident will be created
# (webhook integration is a placeholder - implement as needed)
```

### Auto-Reporting

```python
config = LatencyMonitorConfig(
    auto_report_interval=300.0,  # Report every 5 minutes
    export_format="text",
)

plugin = LatencyMonitorPlugin(config)

# Reports will be automatically logged every 5 minutes
```

### Manual Reporting

```python
plugin = LatencyMonitorPlugin()

# Generate text report
text_report = plugin.get_report(format="text")
print(text_report)

# Generate JSON report
json_report = plugin.get_report(format="json")
import json
data = json.loads(json_report)
print(f"P95: {data['percentiles']['p95']}s")
```

## Use Cases

### 1. Production SLA Monitoring

Monitor production systems to ensure latency SLAs are met:

```python
config = LatencyMonitorConfig(
    sla_p95_threshold=2.0,
    sla_p99_threshold=5.0,
    alert_on_sla_violation=True,
    incident_management_enabled=True,
    incident_severity="critical",
)
```

### 2. Performance Optimization

Identify slow components for optimization:

```python
config = LatencyMonitorConfig(
    track_by_component=True,
    log_slow_requests=True,
    slow_request_details=True,
)

# After running
by_component = plugin.monitor.get_percentiles_by_component()
# Identify slowest components
```

### 3. Capacity Planning

Track latency trends to plan capacity:

```python
config = LatencyMonitorConfig(
    historical_tracking=True,
    history_window_hours=168,  # 1 week
    auto_report_interval=3600.0,  # Hourly reports
)
```

### 4. Regression Detection

Catch performance regressions in CI/CD:

```python
config = LatencyMonitorConfig(
    regression_detection=True,
    regression_threshold=10.0,  # Alert on 10% increase
    baseline_window_hours=24,
)
```

### 5. User Experience Monitoring

Ensure good user experience with latency limits:

```python
config = LatencyMonitorConfig(
    latency_threshold=3.0,  # Users expect < 3s
    alert_on_threshold=True,
    alert_cooldown=60.0,  # Alert every minute if needed
)
```

## API Reference

### LatencyMonitorPlugin

```python
class LatencyMonitorPlugin(MelleaPlugin):
    def __init__(self, config: LatencyMonitorConfig | None = None)
    def get_report(self, format: str | None = None) -> str
    def get_stats(self) -> dict[str, Any]
    def reset(self) -> None
```

### LatencyMonitor

```python
class LatencyMonitor:
    def __init__(self, config: LatencyMonitorConfig | None = None)
    def record_latency(
        self,
        latency: float,
        model_id: str,
        component: str | None = None,
        success: bool = True,
        **details: Any,
    ) -> None
    def get_percentiles(self) -> dict[int, float]
    def get_percentiles_by_model(self) -> dict[str, dict[int, float]]
    def get_percentiles_by_component(self) -> dict[str, dict[int, float]]
    def get_sla_status(self) -> dict[str, Any]
    def get_report(self, format: str | None = None) -> str
    def get_stats(self) -> dict[str, Any]
    def reset(self) -> None
```

## Hooks Used

- `generation_pre_call`: Start timing generation requests
- `generation_post_call`: Record generation latency
- `component_pre_execute`: Start timing component execution
- `component_post_success`: Record component latency
- `session_cleanup`: Generate final report

## Best Practices

### 1. Set Realistic Thresholds

```python
# Don't set thresholds too low
config = LatencyMonitorConfig(
    latency_threshold=10.0,  # Not 1.0 for complex tasks
    sla_p95_threshold=5.0,   # Allow for variability
)
```

### 2. Use Alert Cooldown

```python
# Prevent alert fatigue
config = LatencyMonitorConfig(
    alert_cooldown=300.0,  # 5 minutes between alerts
)
```

### 3. Track by Component

```python
# Identify bottlenecks
config = LatencyMonitorConfig(
    track_by_component=True,
    track_by_model=True,
)
```

### 4. Enable Regression Detection in CI

```python
# Catch performance regressions early
config = LatencyMonitorConfig(
    regression_detection=True,
    regression_threshold=15.0,  # 15% increase
)
```

### 5. Use Appropriate Window Size

```python
# Larger window for stable percentiles
config = LatencyMonitorConfig(
    window_size=1000,  # Last 1000 requests
)
```

## Troubleshooting

### Issue: Too Many Alerts

**Solution**: Increase alert cooldown or threshold

```python
config = LatencyMonitorConfig(
    alert_cooldown=600.0,  # 10 minutes
    latency_threshold=10.0,  # Higher threshold
)
```

### Issue: Percentiles Not Accurate

**Solution**: Increase window size

```python
config = LatencyMonitorConfig(
    window_size=5000,  # More data points
)
```

### Issue: Missing Component Tracking

**Solution**: Ensure track_by_component is enabled

```python
config = LatencyMonitorConfig(
    track_by_component=True,
)
```

### Issue: No Regression Alerts

**Solution**: Check baseline window and threshold

```python
config = LatencyMonitorConfig(
    regression_detection=True,
    baseline_window_hours=24,  # Sufficient baseline
    regression_threshold=10.0,  # Lower threshold
)
```

## Integration Examples

### With Telemetry Collector

```python
from latency_monitor import LatencyMonitorPlugin
from telemetry_collector import TelemetryCollectorPlugin

latency_plugin = LatencyMonitorPlugin(
    LatencyMonitorConfig(track_by_component=True)
)
telemetry_plugin = TelemetryCollectorPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[latency_plugin, telemetry_plugin],
)

# Both plugins track metrics
```

### With Circuit Breaker

```python
from latency_monitor import LatencyMonitorPlugin
from circuit_breaker import CircuitBreakerPlugin

# Monitor latency and fail fast on slow backends
latency_plugin = LatencyMonitorPlugin(
    LatencyMonitorConfig(latency_threshold=5.0)
)
circuit_plugin = CircuitBreakerPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[latency_plugin, circuit_plugin],
)
```

### With Cost Tracker

```python
from latency_monitor import LatencyMonitorPlugin
from cost_tracker import CostTrackerPlugin

# Monitor both cost and latency
latency_plugin = LatencyMonitorPlugin()
cost_plugin = CostTrackerPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[latency_plugin, cost_plugin],
)

# Analyze cost vs latency tradeoffs
```

## Performance Considerations

- **Overhead**: Minimal (<1ms per request)
- **Memory**: O(window_size) per tracked dimension
- **CPU**: Percentile calculation is O(n log n) but cached
- **Recommended window_size**: 1000-5000 for most use cases

## License

Same as Mellea project.

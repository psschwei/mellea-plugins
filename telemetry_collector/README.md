# Telemetry Collector Plugin

Comprehensive telemetry collection for LLM operations with support for multiple backends including OpenTelemetry, Prometheus, and console output.

## Features

- **Multiple Backends**: OpenTelemetry, Prometheus, console, or custom
- **Rich Metrics**: Latency, token usage, costs, errors, and more
- **Distributed Tracing**: Optional trace collection (OpenTelemetry)
- **Histogram Metrics**: Configurable buckets for latency and token distributions
- **Custom Attributes**: Add service-specific metadata to all metrics
- **Real-time Export**: Configurable export intervals
- **Prometheus Endpoint**: Built-in HTTP endpoint for Prometheus scraping
- **Low Overhead**: Minimal performance impact

## Installation

The telemetry collector plugin is included with Mellea. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession
from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig

# Configure telemetry
config = TelemetryConfig(
    backend="console",  # or "prometheus", "opentelemetry"
    collect_latency_metrics=True,
    collect_token_metrics=True,
    collect_cost_metrics=True
)

# Create plugin and session
plugin = TelemetryCollectorPlugin(config)
session = MelleaSession(plugins=[plugin])

# All operations are automatically tracked
@session.generative
def analyze_text(text: str) -> str:
    """Analyze the sentiment of the given text."""
    ...

result = analyze_text("This is amazing!")
# Metrics: latency, tokens, requests, etc. are collected
```

## Configuration

### TelemetryConfig

```python
@dataclass
class TelemetryConfig:
    """Configuration for telemetry collection.
    
    Attributes:
        enabled: Enable telemetry collection (default: True)
        backend: Backend type - opentelemetry, prometheus, custom, console (default: console)
        service_name: Service name for telemetry (default: "mellea")
        service_version: Service version (default: "1.0.0")
        environment: Environment name (default: "development")
        endpoint: Endpoint URL for telemetry backend (default: None)
        export_interval: Interval in seconds to export metrics (default: 60.0)
        collect_system_metrics: Collect system metrics (CPU, memory) (default: False)
        collect_model_metrics: Collect model-specific metrics (default: True)
        collect_latency_metrics: Collect latency metrics (default: True)
        collect_token_metrics: Collect token usage metrics (default: True)
        collect_cost_metrics: Collect cost metrics (default: True)
        collect_error_metrics: Collect error metrics (default: True)
        latency_buckets: Histogram buckets for latency in seconds (default: [0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0])
        token_buckets: Histogram buckets for token counts (default: [10, 50, 100, 500, 1000, 5000, 10000])
        enable_traces: Enable distributed tracing (default: False)
        enable_logs: Enable log export (default: False)
        sample_rate: Sampling rate for traces 0.0-1.0 (default: 1.0)
        custom_attributes: Custom attributes to add to all metrics (default: {})
        prometheus_port: Port for Prometheus metrics endpoint (default: 8000)
        prometheus_path: Path for Prometheus metrics endpoint (default: "/metrics")
        metric_prefix: Prefix for all metric names (default: "mellea")
        export_timeout: Timeout for metric export in seconds (default: 30.0)
    """
```

## Usage Examples

### Console Backend (Development)

```python
from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig

config = TelemetryConfig(
    backend="console",
    collect_latency_metrics=True,
    collect_token_metrics=True
)

plugin = TelemetryCollectorPlugin(config)
session = MelleaSession(plugins=[plugin])

# Metrics are logged to console
```

**Example Output:**
```
[COUNTER] requests_total=1.0 {'service': 'mellea', 'model_id': 'gpt-4', 'success': 'True'}
[HISTOGRAM] generation_latency_seconds=1.234 {'service': 'mellea', 'model_id': 'gpt-4'}
[HISTOGRAM] token_usage=150.0 {'service': 'mellea', 'model_id': 'gpt-4', 'token_type': 'total'}
```

### Prometheus Backend

```python
config = TelemetryConfig(
    backend="prometheus",
    prometheus_port=8000,
    prometheus_path="/metrics",
    metric_prefix="mellea",
    collect_latency_metrics=True,
    collect_token_metrics=True,
    collect_error_metrics=True
)

plugin = TelemetryCollectorPlugin(config)
session = MelleaSession(plugins=[plugin])

# Metrics available at http://localhost:8000/metrics
# Get metrics text
metrics_text = plugin.get_metrics_text()
print(metrics_text)
```

**Example Prometheus Metrics:**
```
mellea_requests_total{model_id="gpt-4",success="True"} 100
mellea_generation_latency_seconds_count{model_id="gpt-4"} 100
mellea_generation_latency_seconds_sum{model_id="gpt-4"} 123.45
mellea_tokens_total{model_id="gpt-4",token_type="total"} 15000
mellea_errors_total{error_type="TimeoutError",model_id="gpt-4"} 2
```

### OpenTelemetry Backend

```python
config = TelemetryConfig(
    backend="opentelemetry",
    endpoint="http://localhost:4318",  # OTLP endpoint
    service_name="my-llm-service",
    service_version="2.0.0",
    environment="production",
    enable_traces=True,
    sample_rate=0.1,  # Sample 10% of traces
    custom_attributes={
        "team": "ml-platform",
        "region": "us-east-1"
    }
)

plugin = TelemetryCollectorPlugin(config)
session = MelleaSession(plugins=[plugin])
```

### Custom Attributes

```python
config = TelemetryConfig(
    backend="prometheus",
    custom_attributes={
        "environment": "production",
        "service": "chatbot",
        "version": "1.2.3",
        "team": "ai-team",
        "region": "us-west-2"
    }
)

plugin = TelemetryCollectorPlugin(config)
# All metrics will include these attributes
```

### Selective Metric Collection

```python
# Only collect latency and errors
config = TelemetryConfig(
    backend="prometheus",
    collect_latency_metrics=True,
    collect_token_metrics=False,
    collect_cost_metrics=False,
    collect_error_metrics=True
)

plugin = TelemetryCollectorPlugin(config)
```

### Custom Histogram Buckets

```python
config = TelemetryConfig(
    backend="prometheus",
    # Fine-grained latency buckets for fast models
    latency_buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
    # Custom token buckets
    token_buckets=[1, 10, 50, 100, 500, 1000, 5000]
)

plugin = TelemetryCollectorPlugin(config)
```

## Collected Metrics

### Request Metrics

| Metric | Type | Description | Labels |
|--------|------|-------------|--------|
| `requests_total` | Counter | Total number of requests | model_id, success |
| `sessions_total` | Counter | Total number of sessions | - |

### Latency Metrics

| Metric | Type | Description | Labels |
|--------|------|-------------|--------|
| `generation_latency_seconds` | Histogram | Generation call latency | model_id, success |
| `component_latency_seconds` | Histogram | Component execution latency | component, success |
| `tool_latency_seconds` | Histogram | Tool invocation latency | tool, success |

### Token Metrics

| Metric | Type | Description | Labels |
|--------|------|-------------|--------|
| `token_usage` | Histogram | Token usage distribution | model_id, token_type |
| `tokens_total` | Counter | Total tokens used | model_id, token_type |

### Error Metrics

| Metric | Type | Description | Labels |
|--------|------|-------------|--------|
| `errors_total` | Counter | Total number of errors | error_type, model_id, component |

### Tool Metrics

| Metric | Type | Description | Labels |
|--------|------|-------------|--------|
| `tool_invocations_total` | Counter | Total tool invocations | tool, success |

### Sampling Metrics

| Metric | Type | Description | Labels |
|--------|------|-------------|--------|
| `sampling_iterations` | Histogram | Sampling loop iterations | converged |

## Monitoring & Dashboards

### Prometheus + Grafana

1. **Configure Prometheus** to scrape metrics:

```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'mellea'
    static_configs:
      - targets: ['localhost:8000']
```

2. **Create Grafana Dashboard** with panels for:
   - Request rate (requests/sec)
   - Latency percentiles (p50, p95, p99)
   - Token usage over time
   - Error rate
   - Cost tracking

### Example Grafana Queries

```promql
# Request rate
rate(mellea_requests_total[5m])

# P95 latency
histogram_quantile(0.95, rate(mellea_generation_latency_seconds_bucket[5m]))

# Error rate
rate(mellea_errors_total[5m]) / rate(mellea_requests_total[5m])

# Token usage rate
rate(mellea_tokens_total[5m])

# Cost per minute
rate(mellea_cost_total[1m]) * 60
```

### DataDog Integration

```python
config = TelemetryConfig(
    backend="opentelemetry",
    endpoint="http://datadog-agent:4318",
    service_name="mellea-service",
    custom_attributes={
        "env": "production",
        "service": "llm-api"
    }
)
```

### New Relic Integration

```python
config = TelemetryConfig(
    backend="opentelemetry",
    endpoint="https://otlp.nr-data.net:4318",
    service_name="mellea-service",
    custom_attributes={
        "environment": "production"
    }
)
```

## Use Cases

### 1. Production Monitoring

Track service health and performance:

```python
config = TelemetryConfig(
    backend="prometheus",
    prometheus_port=8000,
    service_name="llm-api",
    environment="production",
    collect_latency_metrics=True,
    collect_error_metrics=True,
    custom_attributes={
        "version": "1.0.0",
        "region": "us-east-1"
    }
)
```

### 2. SLA Tracking

Monitor latency SLAs:

```python
config = TelemetryConfig(
    backend="prometheus",
    collect_latency_metrics=True,
    latency_buckets=[0.1, 0.5, 1.0, 2.0, 5.0],  # SLA thresholds
    custom_attributes={
        "sla_tier": "premium"
    }
)
```

### 3. Cost Attribution

Track costs by team/project:

```python
config = TelemetryConfig(
    backend="prometheus",
    collect_cost_metrics=True,
    collect_token_metrics=True,
    custom_attributes={
        "team": "ml-research",
        "project": "chatbot-v2",
        "cost_center": "engineering"
    }
)
```

### 4. Performance Optimization

Identify bottlenecks:

```python
config = TelemetryConfig(
    backend="console",
    collect_latency_metrics=True,
    collect_token_metrics=True,
    # Fine-grained buckets for analysis
    latency_buckets=[0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0]
)
```

### 5. A/B Testing

Compare model performance:

```python
config = TelemetryConfig(
    backend="prometheus",
    collect_latency_metrics=True,
    collect_token_metrics=True,
    collect_cost_metrics=True,
    custom_attributes={
        "experiment": "model-comparison",
        "variant": "gpt-4-vs-claude"
    }
)
```

## Getting Statistics

```python
plugin = TelemetryCollectorPlugin(config)
session = MelleaSession(plugins=[plugin])

# ... use session ...

# Get collector stats
stats = plugin.get_stats()
print(f"Backend: {stats['backend']}")
print(f"Service: {stats['service_name']}")
print(f"Uptime: {stats['uptime_seconds']}s")

# For Prometheus backend, get metrics text
if stats['backend'] == 'prometheus':
    metrics = plugin.get_metrics_text()
    print(metrics)
```

## Best Practices

1. **Choose the Right Backend**:
   - Development: `console` for quick debugging
   - Production: `prometheus` or `opentelemetry` for monitoring
   - Custom: Implement your own collector

2. **Set Appropriate Buckets**:
   - Latency: Match your SLA thresholds
   - Tokens: Match your typical usage patterns

3. **Use Custom Attributes**:
   - Add service, version, environment for filtering
   - Include team, project for cost attribution

4. **Monitor Key Metrics**:
   - Request rate and latency (p50, p95, p99)
   - Error rate and types
   - Token usage and costs

5. **Set Up Alerts**:
   - High latency (p95 > threshold)
   - High error rate (> 1%)
   - Unusual token usage
   - Cost spikes

6. **Sample Traces in Production**:
   - Use `sample_rate < 1.0` to reduce overhead
   - Sample more for critical paths

7. **Export Regularly**:
   - Set `export_interval` based on your needs
   - Lower for real-time monitoring
   - Higher to reduce overhead

## Performance Considerations

- **Overhead**: Minimal (<1% for most workloads)
- **Memory**: Metrics stored in memory until export
- **Network**: Exports happen asynchronously
- **Sampling**: Use for high-volume services

## Troubleshooting

### Metrics Not Appearing

- Check `enabled=True` in config
- Verify backend is configured correctly
- Check endpoint connectivity (for OpenTelemetry)
- Ensure Prometheus is scraping the endpoint

### High Memory Usage

- Reduce `export_interval` to export more frequently
- Use sampling for high-volume services
- Disable unused metric types

### Missing Token Metrics

- Ensure backend returns usage information
- Check that `collect_token_metrics=True`
- Verify response has `usage` attribute

### Prometheus Endpoint Not Accessible

- Check `prometheus_port` is not in use
- Verify firewall rules
- Check `prometheus_path` configuration

## Integration with Other Plugins

### With Rate Limiter

```python
from rate_limiter import RateLimiterPlugin, RateLimiterConfig
from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig

rate_limiter = RateLimiterPlugin(RateLimiterConfig())
telemetry = TelemetryCollectorPlugin(TelemetryConfig(
    backend="prometheus",
    custom_attributes={"feature": "rate-limiting"}
))

session = MelleaSession(plugins=[rate_limiter, telemetry])
# Track rate limit hits and performance
```

### With Cost Tracker

```python
from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig

telemetry = TelemetryCollectorPlugin(TelemetryConfig(
    backend="prometheus",
    collect_cost_metrics=True,
    collect_token_metrics=True,
    custom_attributes={
        "cost_center": "ml-team",
        "budget": "q1-2024"
    }
))
```

## Limitations

- **No Built-in Alerting**: Use external tools (Prometheus Alertmanager, DataDog)
- **In-Memory Storage**: Metrics lost on crash (use persistent backends)
- **No Metric Aggregation**: Aggregation happens in backend
- **Limited System Metrics**: Focus is on LLM operations

## Contributing

To improve this plugin:
1. Add more metric types
2. Implement additional backends
3. Add system metrics collection
4. Improve histogram bucket auto-tuning
5. Add metric sampling strategies

See [CONTRIBUTING.md](../CONTRIBUTING.md) for guidelines.

# Fallback Router Plugin

Automatically switches to backup models when the primary model fails, ensuring high availability and reliability for LLM applications.

## Features

- **Prioritized Model List**: Define fallback order for multiple models
- **Health Tracking**: Monitor model health and automatically skip unhealthy models
- **Configurable Triggers**: Fallback on timeouts, rate limits, server errors, or network issues
- **Metrics & Monitoring**: Track success rates, fallback counts, and model health
- **Capability Matching**: Ensure fallback models support required features
- **Automatic Recovery**: Unhealthy models automatically recover after consecutive successes

## Installation

The fallback router plugin is included with Mellea. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession
from fallback_router import FallbackRouterPlugin, FallbackConfig

# Configure fallback routing
config = FallbackConfig(
    model_priority=[
        "gpt-4",              # Primary model
        "gpt-3.5-turbo",      # First fallback
        "claude-3-sonnet"     # Second fallback
    ],
    max_fallback_attempts=3,
    health_check_enabled=True
)

# Create plugin and session
plugin = FallbackRouterPlugin(config)
session = MelleaSession(plugins=[plugin])

# Your code will automatically fallback on failures
@session.generative
def analyze_text(text: str) -> str:
    """Analyze the sentiment of the given text."""
    ...

# If gpt-4 fails, automatically tries gpt-3.5-turbo, then claude-3-sonnet
result = analyze_text("This is amazing!")
```

## Configuration

### FallbackConfig

```python
@dataclass
class FallbackConfig:
    """Configuration for fallback routing.
    
    Attributes:
        model_priority: Ordered list of model IDs (first = primary, rest = fallbacks)
        max_fallback_attempts: Maximum number of fallback models to try (default: 3)
        fallback_on_timeout: Fallback on timeout errors (default: True)
        fallback_on_rate_limit: Fallback on rate limit errors (default: True)
        fallback_on_server_error: Fallback on 5xx server errors (default: True)
        fallback_on_network_error: Fallback on network/connection errors (default: True)
        fallback_on_status_codes: HTTP status codes that trigger fallback (default: [429, 500, 502, 503, 504])
        health_check_enabled: Enable health checking for models (default: False)
        health_check_interval: Seconds between health checks (default: 60.0)
        health_check_timeout: Timeout for health check requests (default: 5.0)
        unhealthy_threshold: Consecutive failures before marking unhealthy (default: 3)
        healthy_threshold: Consecutive successes before marking healthy (default: 2)
        capability_matching: Ensure fallback models support required features (default: True)
        preserve_sampling_params: Use same sampling parameters for fallback (default: True)
        track_metrics: Track fallback metrics (default: True)
        alert_on_fallback: Log warnings when falling back (default: True)
    """
```

## Usage Examples

### Basic Fallback

```python
from fallback_router import FallbackRouterPlugin, FallbackConfig

config = FallbackConfig(
    model_priority=["gpt-4", "gpt-3.5-turbo"],
    max_fallback_attempts=2
)

plugin = FallbackRouterPlugin(config)
session = MelleaSession(plugins=[plugin])
```

### Multi-Cloud Fallback

```python
# Fallback across different providers
config = FallbackConfig(
    model_priority=[
        "gpt-4",                    # OpenAI
        "claude-3-opus",            # Anthropic
        "gemini-pro",               # Google
        "llama-3-70b"               # Local/Ollama
    ],
    max_fallback_attempts=4,
    fallback_on_timeout=True,
    fallback_on_rate_limit=True
)
```

### Health Monitoring

```python
# Enable health checks for proactive failover
config = FallbackConfig(
    model_priority=["gpt-4", "gpt-3.5-turbo", "claude-3-sonnet"],
    health_check_enabled=True,
    health_check_interval=30.0,  # Check every 30 seconds
    unhealthy_threshold=3,        # Mark unhealthy after 3 failures
    healthy_threshold=2           # Mark healthy after 2 successes
)

plugin = FallbackRouterPlugin(config)

# Get health metrics
metrics = plugin.get_metrics()
for model_id, stats in metrics.items():
    print(f"{model_id}: {stats['success_rate']:.1%} success rate")
```

### Cost Optimization

```python
# Fallback to cheaper models when primary is unavailable
config = FallbackConfig(
    model_priority=[
        "gpt-4",              # Premium, expensive
        "gpt-3.5-turbo",      # Fast, cheaper
        "llama-3-8b"          # Local, free
    ],
    fallback_on_rate_limit=True,  # Fallback when hitting rate limits
    alert_on_fallback=True         # Log when using cheaper models
)
```

### Regional Failover

```python
# Fallback across regions for high availability
config = FallbackConfig(
    model_priority=[
        "gpt-4-us-east",
        "gpt-4-us-west",
        "gpt-4-eu-west",
        "gpt-4-asia"
    ],
    fallback_on_network_error=True,
    fallback_on_timeout=True
)
```

## Monitoring & Metrics

### Get Fallback Metrics

```python
plugin = FallbackRouterPlugin(config)
session = MelleaSession(plugins=[plugin])

# ... use session ...

# Get detailed metrics
metrics = plugin.get_metrics()

for model_id, stats in metrics.items():
    print(f"\n{model_id}:")
    print(f"  Healthy: {stats['is_healthy']}")
    print(f"  Total Requests: {stats['total_requests']}")
    print(f"  Total Failures: {stats['total_failures']}")
    print(f"  Success Rate: {stats['success_rate']:.1%}")
    print(f"  Times Used as Fallback: {stats['total_fallbacks']}")
```

### Example Output

```
gpt-4:
  Healthy: True
  Total Requests: 100
  Total Failures: 5
  Success Rate: 95.0%
  Times Used as Fallback: 0

gpt-3.5-turbo:
  Healthy: True
  Total Requests: 5
  Total Failures: 0
  Success Rate: 100.0%
  Times Used as Fallback: 5

claude-3-sonnet:
  Healthy: True
  Total Requests: 0
  Total Failures: 0
  Success Rate: 0.0%
  Times Used as Fallback: 0
```

## Use Cases

### 1. High Availability Production Systems

Ensure your application stays online even when a provider has an outage:

```python
config = FallbackConfig(
    model_priority=["primary-model", "backup-model-1", "backup-model-2"],
    health_check_enabled=True,
    alert_on_fallback=True  # Get notified when using backups
)
```

### 2. Cost Optimization

Use expensive models when available, fallback to cheaper alternatives:

```python
config = FallbackConfig(
    model_priority=["gpt-4", "gpt-3.5-turbo", "local-llama"],
    fallback_on_rate_limit=True,  # Switch when hitting quota
    max_fallback_attempts=3
)
```

### 3. Multi-Region Deployment

Route to different regions based on availability:

```python
config = FallbackConfig(
    model_priority=[
        "model-us-east",
        "model-us-west", 
        "model-eu",
        "model-asia"
    ],
    fallback_on_timeout=True,
    fallback_on_network_error=True
)
```

### 4. Development & Testing

Use production models with local fallback for development:

```python
config = FallbackConfig(
    model_priority=[
        "gpt-4",           # Try production first
        "ollama/llama3"    # Fallback to local for dev
    ],
    fallback_on_rate_limit=True,
    fallback_on_timeout=True
)
```

## How It Works

1. **Model Selection**: On each request, the plugin selects the highest-priority healthy model
2. **Error Detection**: If the request fails, the plugin checks if the error is eligible for fallback
3. **Health Tracking**: Failed requests mark the model as potentially unhealthy
4. **Automatic Fallback**: The plugin switches to the next healthy model in the priority list
5. **Recovery**: Models automatically recover after consecutive successful requests

### Fallback Flow

```
Request → Primary Model
    ↓ (fails)
Check if error is fallback-eligible
    ↓ (yes)
Mark primary as potentially unhealthy
    ↓
Try First Fallback Model
    ↓ (fails)
Try Second Fallback Model
    ↓ (succeeds)
Mark fallback as healthy
    ↓
Return result
```

## Best Practices

1. **Order by Preference**: Put your preferred models first in the priority list
2. **Enable Health Checks**: For production, enable health monitoring to proactively detect issues
3. **Monitor Metrics**: Regularly check fallback metrics to identify patterns
4. **Set Appropriate Thresholds**: Tune `unhealthy_threshold` based on your error rates
5. **Alert on Fallbacks**: Enable `alert_on_fallback` to get notified when using backup models
6. **Test Fallback Paths**: Regularly test that your fallback models work as expected
7. **Consider Costs**: Be aware of cost differences between primary and fallback models

## Limitations

- **Stateless Standalone Hook**: The standalone `fallback_router` hook function has limited functionality compared to the plugin class
- **No Cross-Session State**: Health tracking is per-session, not shared across sessions
- **Manual Health Checks**: Health checks are currently placeholder (would need backend integration)
- **No Capability Verification**: Capability matching is not yet implemented

## Integration with Other Plugins

### With Retry Plugin

```python
from retry_with_backoff import RetryPlugin, RetryConfig
from fallback_router import FallbackRouterPlugin, FallbackConfig

# Retry on transient errors, fallback on persistent failures
retry_plugin = RetryPlugin(RetryConfig(max_attempts=3))
fallback_plugin = FallbackRouterPlugin(FallbackConfig(
    model_priority=["gpt-4", "gpt-3.5-turbo"]
))

session = MelleaSession(plugins=[retry_plugin, fallback_plugin])
```

### With Circuit Breaker

```python
from circuit_breaker import CircuitBreakerPlugin, CircuitBreakerConfig
from fallback_router import FallbackRouterPlugin, FallbackConfig

# Circuit breaker prevents cascading failures
# Fallback router provides alternative models
cb_plugin = CircuitBreakerPlugin(CircuitBreakerConfig())
fallback_plugin = FallbackRouterPlugin(FallbackConfig(
    model_priority=["primary", "backup"]
))

session = MelleaSession(plugins=[cb_plugin, fallback_plugin])
```

## Troubleshooting

### No Fallback Occurring

- Check that `fallback_on_*` settings match your error types
- Verify models are in `model_priority` list
- Check `max_fallback_attempts` is not too low

### All Models Marked Unhealthy

- Lower `unhealthy_threshold` if errors are transient
- Check if errors are actually fallback-eligible
- Verify backend connectivity

### Excessive Fallbacks

- Investigate why primary model is failing
- Consider increasing `unhealthy_threshold`
- Check if rate limits are too low

## Contributing

To improve this plugin:
1. Add real health check implementation
2. Implement capability matching
3. Add cross-session state persistence
4. Improve error classification
5. Add more metrics and monitoring

See [CONTRIBUTING.md](../CONTRIBUTING.md) for guidelines.

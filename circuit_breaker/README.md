# Circuit Breaker Plugin

Prevents cascading failures by temporarily disabling failing backends when they exceed error thresholds, allowing them time to recover.

## Features

- **State Machine**: CLOSED → OPEN → HALF_OPEN → CLOSED
- **Configurable Thresholds**: Control when circuit opens and closes
- **Failure Rate Monitoring**: Open circuit based on failure percentage
- **Per-Backend Isolation**: Separate circuit breakers for each backend
- **Half-Open Testing**: Gradual recovery with limited test calls
- **Excluded Exceptions**: Don't count certain errors as failures
- **Manual Reset**: Force circuit breaker to close
- **Detailed State Tracking**: Monitor circuit health in real-time

## Installation

The plugin is included in the Mellea repository. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from circuit_breaker import CircuitBreakerPlugin, CircuitBreakerConfig

# Configure circuit breaker
config = CircuitBreakerConfig(
    failure_threshold=5,
    timeout=60.0,
    success_threshold=2
)

# Create plugin
plugin = CircuitBreakerPlugin(config)

# Use in session
backend = OllamaModelBackend(model="llama3.2:1b")
session = MelleaSession(backend=backend, plugins=[plugin])

@generative
def generate_text(prompt: str) -> str:
    """Generate text with circuit breaker protection.
    
    Args:
        prompt: Input prompt
        
    Returns:
        Generated text
    """
    ...

# Automatically protected by circuit breaker
result = session.run(generate_text, prompt="Tell me about AI")
```

## Configuration

### CircuitBreakerConfig

```python
@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5              # Consecutive failures to open circuit
    success_threshold: int = 2              # Consecutive successes to close circuit
    timeout: float = 60.0                   # Seconds before trying half-open
    half_open_max_calls: int = 3            # Test calls allowed in half-open
    excluded_exceptions: list[type[Exception]] = []  # Exceptions to ignore
    monitor_window: float = 0.0             # Time window for failure rate (0 = disabled)
    failure_rate_threshold: float = 0.5     # Failure rate to open circuit
    min_calls_in_window: int = 10           # Minimum calls before rate is considered
```

## Circuit States

### CLOSED (Normal Operation)
- All requests pass through
- Failures are counted
- Opens when threshold is reached

### OPEN (Blocking Requests)
- All requests fail immediately with `CircuitBreakerError`
- Waits for timeout period
- Transitions to HALF_OPEN after timeout

### HALF_OPEN (Testing Recovery)
- Limited number of test calls allowed
- Success → increment success counter
- Failure → return to OPEN
- Enough successes → transition to CLOSED

## Usage Examples

### Basic Circuit Breaker

```python
config = CircuitBreakerConfig(
    failure_threshold=3,
    timeout=30.0
)
plugin = CircuitBreakerPlugin(config)

# Circuit opens after 3 consecutive failures
# Waits 30 seconds before testing recovery
```

### Per-Backend Circuit Breakers

```python
config = CircuitBreakerConfig(failure_threshold=5)
plugin = CircuitBreakerPlugin(config, per_backend=True)

# Each backend has its own circuit breaker
# Failure in one backend doesn't affect others
```

### Global Circuit Breaker

```python
config = CircuitBreakerConfig(failure_threshold=5)
plugin = CircuitBreakerPlugin(config, per_backend=False)

# Single circuit breaker for all backends
# Useful for protecting downstream services
```

### Failure Rate Monitoring

```python
config = CircuitBreakerConfig(
    failure_threshold=10,           # High threshold for consecutive
    monitor_window=60.0,            # Monitor last 60 seconds
    failure_rate_threshold=0.5,     # Open at 50% failure rate
    min_calls_in_window=5           # Need 5 calls minimum
)
plugin = CircuitBreakerPlugin(config)

# Opens if failure rate exceeds 50% in last 60 seconds
# More sophisticated than just consecutive failures
```

### Excluded Exceptions

```python
class ValidationError(Exception):
    """User input validation error."""
    pass

config = CircuitBreakerConfig(
    failure_threshold=5,
    excluded_exceptions=[ValidationError, ValueError]
)
plugin = CircuitBreakerPlugin(config)

# ValidationError and ValueError don't count as failures
# Useful for distinguishing transient vs permanent errors
```

### High Availability Configuration

```python
config = CircuitBreakerConfig(
    failure_threshold=10,           # Tolerate more failures
    success_threshold=3,            # Require more proof of recovery
    timeout=120.0,                  # Longer recovery time
    half_open_max_calls=5,          # More test calls
    monitor_window=300.0,           # 5 minute window
    failure_rate_threshold=0.7,     # Only open at 70% failure
    min_calls_in_window=20          # Need significant data
)
plugin = CircuitBreakerPlugin(config, per_backend=True)

# Optimized for high availability
# Less aggressive, more tolerant of transient issues
```

### Aggressive Protection

```python
config = CircuitBreakerConfig(
    failure_threshold=2,            # Open quickly
    success_threshold=3,            # Require more proof
    timeout=10.0,                   # Short timeout
    half_open_max_calls=1,          # Single test call
    monitor_window=30.0,            # Short window
    failure_rate_threshold=0.3,     # Open at 30% failure
    min_calls_in_window=3           # Quick to react
)
plugin = CircuitBreakerPlugin(config)

# Fast failure for time-sensitive applications
# Protects against cascading failures quickly
```

## Monitoring Circuit State

### Get Current State

```python
# Get state for specific backend
state = plugin.get_state("llama3.2:1b")
print(state)
# {
#     'name': 'llama3.2:1b',
#     'state': 'closed',
#     'failure_count': 0,
#     'success_count': 0,
#     'half_open_calls': 0
# }

# Get all states
all_states = plugin.get_state()
print(all_states)
```

### Manual Reset

```python
# Reset specific backend
plugin.reset("llama3.2:1b")

# Reset all breakers
plugin.reset()
```

## Standalone Hook Function

For simpler use cases without shared state:

```python
from circuit_breaker import circuit_breaker, CircuitBreakerConfig

config = CircuitBreakerConfig(failure_threshold=5)

session = MelleaSession(
    backend=backend,
    hooks=[lambda **kw: circuit_breaker(config=config, **kw)]
)
```

**Note**: The standalone function creates a new circuit breaker for each call, so it's not suitable for production. Use `CircuitBreakerPlugin` instead.

## State Transitions

```
CLOSED --[failure_threshold reached]--> OPEN
OPEN --[timeout elapsed]--> HALF_OPEN
HALF_OPEN --[success_threshold reached]--> CLOSED
HALF_OPEN --[any failure]--> OPEN
```

## Use Cases

1. **Multi-Backend Deployments**: Isolate failures to specific backends
2. **Graceful Degradation**: Prevent cascading failures across services
3. **Automatic Failover**: Combined with fallback router for redundancy
4. **Rate Limit Protection**: Prevent overwhelming failing services
5. **Cost Control**: Stop expensive calls to failing backends
6. **High Availability**: Maintain service during partial outages

## Best Practices

1. **Start Conservative**: Begin with higher thresholds and tune based on metrics
2. **Use Per-Backend**: Isolate failures to specific backends
3. **Monitor State**: Track circuit breaker state changes
4. **Set Appropriate Timeouts**: Balance recovery time vs user experience
5. **Exclude Expected Errors**: Don't count validation errors as failures
6. **Combine with Retry**: Use with retry plugin for transient errors
7. **Test Recovery**: Ensure half-open state works correctly
8. **Alert on Opens**: Monitor when circuits open frequently

## Performance Considerations

- **Minimal Overhead**: State checks are O(1)
- **Memory Usage**: Tracks call history for failure rate monitoring
- **Thread Safety**: Not thread-safe, use one plugin per session
- **Distributed Systems**: Circuit breaker is per-session, not distributed

## Limitations

- Not distributed (each session has its own circuit breakers)
- No automatic health checks (relies on actual calls)
- Cannot predict failures before they occur
- May cause temporary service disruption during recovery

## Advanced: Distributed Circuit Breaker

For production systems with multiple instances, consider using Redis:

```python
import redis
from circuit_breaker.breaker import CircuitBreaker, CircuitState

class DistributedCircuitBreaker(CircuitBreaker):
    def __init__(self, name: str, config: CircuitBreakerConfig, redis_client: redis.Redis):
        super().__init__(name, config)
        self.redis = redis_client
        self.key_prefix = f"circuit_breaker:{name}"
    
    def _get_state(self) -> CircuitState:
        state = self.redis.get(f"{self.key_prefix}:state")
        if state:
            return CircuitState(state.decode())
        return CircuitState.CLOSED
    
    def _set_state(self, state: CircuitState):
        self.redis.set(f"{self.key_prefix}:state", state.value)
        if state == CircuitState.OPEN:
            self.redis.expire(f"{self.key_prefix}:state", int(self.config.timeout))
    
    def record_failure(self, error: Exception):
        # Increment failure counter in Redis
        failures = self.redis.incr(f"{self.key_prefix}:failures")
        if failures >= self.config.failure_threshold:
            self._set_state(CircuitState.OPEN)

# Use in plugin
plugin = CircuitBreakerPlugin(config)
plugin.breakers["backend"] = DistributedCircuitBreaker("backend", config, redis_client)
```

## Testing

Run the example script:

```bash
uv run python circuit_breaker/example.py
```

Run tests:

```bash
uv run pytest test/plugins/test_circuit_breaker.py
```

## Metrics to Monitor

- **Circuit Opens**: How often circuits open
- **Time in Open State**: Duration of outages
- **Half-Open Success Rate**: Recovery success rate
- **Failure Rate**: Percentage of failed calls
- **Recovery Time**: Time from open to closed

## Combining with Other Plugins

### With Retry Plugin

```python
from retry_with_backoff import RetryPlugin, RetryConfig
from circuit_breaker import CircuitBreakerPlugin, CircuitBreakerConfig

retry_config = RetryConfig(max_attempts=3)
circuit_config = CircuitBreakerConfig(failure_threshold=5)

session = MelleaSession(
    backend=backend,
    plugins=[
        RetryPlugin(retry_config),      # Retry transient errors
        CircuitBreakerPlugin(circuit_config)  # Prevent cascading failures
    ]
)
```

### With Fallback Router

```python
from circuit_breaker import CircuitBreakerPlugin, CircuitBreakerConfig

# Circuit breaker per backend
circuit_config = CircuitBreakerConfig(failure_threshold=3)
circuit_plugin = CircuitBreakerPlugin(circuit_config, per_backend=True)

# Fallback router switches to backup when circuit opens
# (Fallback router implementation not shown)
```

## Contributing

To improve the plugin:
1. Add distributed circuit breaker support
2. Implement automatic health checks
3. Add more sophisticated failure detection
4. Improve state persistence
5. Add more examples and tests

## License

Same as Mellea project license.

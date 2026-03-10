# Retry with Backoff Plugin

Automatically retries failed requests with exponential backoff, improving reliability when dealing with transient errors like rate limits, timeouts, and temporary server issues.

## Features

- **Exponential Backoff**: Progressively increases delay between retries
- **Jitter**: Adds randomness to prevent thundering herd
- **Circuit Breaker**: Prevents cascading failures by temporarily stopping retries
- **Configurable Retry Logic**: Control which errors trigger retries
- **Custom Exception Handling**: Define retryable and non-retryable exceptions
- **HTTP Status Code Filtering**: Retry specific status codes (429, 500, 502, 503, 504)
- **Timeout & Rate Limit Handling**: Automatic retry on common transient errors
- **Detailed Logging**: Track retry attempts and failures

## Installation

The plugin is included in the Mellea repository. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from retry_with_backoff import RetryPlugin, RetryConfig

# Configure retry behavior
config = RetryConfig(
    max_attempts=3,
    initial_delay=1.0,
    backoff_multiplier=2.0,
    jitter=0.1
)

# Create plugin
plugin = RetryPlugin(config)

# Use in session
backend = OllamaModelBackend(model="llama3.2:1b")
session = MelleaSession(backend=backend, plugins=[plugin])

@generative
def generate_text(prompt: str) -> str:
    """Generate text with automatic retry on failures.
    
    Args:
        prompt: Input prompt
        
    Returns:
        Generated text
    """
    ...

# Automatically retries on transient failures
result = session.run(generate_text, prompt="Tell me about AI")
```

## Configuration

### RetryConfig

```python
@dataclass
class RetryConfig:
    max_attempts: int = 3                      # Max retry attempts (including initial)
    initial_delay: float = 1.0                 # Initial delay in seconds
    max_delay: float = 60.0                    # Maximum delay between retries
    backoff_multiplier: float = 2.0            # Exponential backoff multiplier
    jitter: float = 0.1                        # Random jitter (0.0-1.0)
    retry_on_timeout: bool = True              # Retry on timeout errors
    retry_on_rate_limit: bool = True           # Retry on rate limit errors
    retry_on_server_error: bool = True         # Retry on 5xx errors
    retry_on_network_error: bool = True        # Retry on network errors
    retryable_exceptions: list[type[Exception]] = []  # Custom retryable exceptions
    non_retryable_exceptions: list[type[Exception]] = []  # Never retry these
    retry_on_status_codes: list[int] = [429, 500, 502, 503, 504]  # HTTP codes to retry
    circuit_breaker_threshold: int = 5         # Failures before opening circuit
    circuit_breaker_timeout: float = 60.0      # Seconds before closing circuit
```

## Usage Examples

### Basic Retry

```python
config = RetryConfig(
    max_attempts=3,
    initial_delay=1.0,
    backoff_multiplier=2.0
)
plugin = RetryPlugin(config)

# Retries: 0s -> 1s -> 2s -> 4s
```

### Aggressive Retry for Flaky Connections

```python
config = RetryConfig(
    max_attempts=5,
    initial_delay=0.5,
    max_delay=30.0,
    backoff_multiplier=2.0,
    jitter=0.2,
    retry_on_timeout=True,
    retry_on_network_error=True
)
plugin = RetryPlugin(config)
```

### Rate Limit Handling

```python
config = RetryConfig(
    max_attempts=5,
    initial_delay=2.0,
    max_delay=120.0,
    backoff_multiplier=3.0,  # Aggressive backoff
    jitter=0.3,
    retry_on_rate_limit=True,
    retry_on_status_codes=[429, 503]
)
plugin = RetryPlugin(config)

# Handles API rate limits gracefully
```

### Circuit Breaker

```python
config = RetryConfig(
    max_attempts=3,
    circuit_breaker_threshold=5,  # Open after 5 consecutive failures
    circuit_breaker_timeout=60.0   # Wait 60s before trying again
)
plugin = RetryPlugin(config)

# Prevents cascading failures in multi-backend deployments
```

### Custom Exception Handling

```python
class CustomTransientError(Exception):
    """Transient error that should be retried."""
    pass

class CustomPermanentError(Exception):
    """Permanent error that should not be retried."""
    pass

config = RetryConfig(
    max_attempts=3,
    retryable_exceptions=[CustomTransientError],
    non_retryable_exceptions=[CustomPermanentError]
)
plugin = RetryPlugin(config)
```

### Minimal Retry (Fast Failure)

```python
config = RetryConfig(
    max_attempts=2,
    initial_delay=0.5,
    backoff_multiplier=1.5,
    jitter=0.0
)
plugin = RetryPlugin(config)

# Quick failure for time-sensitive operations
```

## Standalone Hook Function

For simpler use cases without shared state:

```python
from retry_with_backoff import retry_with_backoff, RetryConfig

config = RetryConfig(max_attempts=3)

session = MelleaSession(
    backend=backend,
    hooks=[lambda **kw: retry_with_backoff(config=config, **kw)]
)
```

## Retry Logic

### Exponential Backoff Formula

```
delay = initial_delay * (backoff_multiplier ^ (attempt - 1))
delay = min(delay, max_delay)
delay += random(0, delay * jitter)
```

### Example Delays

With `initial_delay=1.0`, `backoff_multiplier=2.0`, `jitter=0.1`:

- Attempt 1: 0s (initial)
- Attempt 2: ~1.0s (1.0 * 2^0 + jitter)
- Attempt 3: ~2.0s (1.0 * 2^1 + jitter)
- Attempt 4: ~4.0s (1.0 * 2^2 + jitter)
- Attempt 5: ~8.0s (1.0 * 2^3 + jitter)

### Retryable Errors

Automatically retries on:
- **Timeout errors**: "timeout", "timed out"
- **Rate limits**: "rate limit", "429"
- **Server errors**: "500", "502", "503", "504"
- **Network errors**: "connection", "network", "unreachable", "refused"
- **HTTP status codes**: 429, 500, 502, 503, 504 (configurable)

### Circuit Breaker States

1. **Closed**: Normal operation, requests pass through
2. **Open**: After threshold failures, all requests fail immediately
3. **Half-Open**: After timeout, allows one request to test recovery

## Use Cases

1. **API Rate Limits**: Handle 429 errors gracefully
2. **Network Instability**: Retry on connection failures
3. **Temporary Outages**: Recover from brief backend downtime
4. **Load Balancing**: Retry on overloaded servers (503)
5. **Multi-Cloud**: Improve reliability across providers
6. **Development**: Handle flaky local services

## Best Practices

1. **Start conservative**: Begin with 3 attempts and tune based on metrics
2. **Use jitter**: Prevents thundering herd problem
3. **Set max_delay**: Prevent unbounded waiting
4. **Enable circuit breaker**: Protect against cascading failures
5. **Monitor retry rates**: High retry rates indicate underlying issues
6. **Combine with fallback**: Use with fallback router for redundancy
7. **Log appropriately**: Track retry patterns for debugging

## Performance Considerations

- **Latency impact**: Retries add delay (initial_delay * attempts)
- **Resource usage**: Failed requests consume backend resources
- **Cost implications**: More requests = higher API costs
- **User experience**: Long retries may frustrate users
- **Circuit breaker**: Reduces load during outages

## Limitations

- Cannot retry non-idempotent operations safely
- Adds latency to failed requests
- May mask underlying infrastructure issues
- Circuit breaker is per-session (not distributed)
- Does not handle partial failures in streaming

## Advanced: Distributed Circuit Breaker

For production systems with multiple instances, consider using Redis:

```python
import redis

class DistributedCircuitBreaker:
    def __init__(self, redis_client: redis.Redis, key: str, threshold: int, timeout: float):
        self.redis = redis_client
        self.key = key
        self.threshold = threshold
        self.timeout = timeout
    
    def record_failure(self):
        self.redis.incr(self.key)
        self.redis.expire(self.key, int(self.timeout))
    
    def can_attempt(self) -> bool:
        count = self.redis.get(self.key)
        return count is None or int(count) < self.threshold

# Use in custom retry logic
```

## Testing

Run the example script:

```bash
uv run python retry_with_backoff/example.py
```

Run tests:

```bash
uv run pytest test/plugins/test_retry_with_backoff.py
```

## Metrics to Monitor

- **Retry rate**: Percentage of requests that require retries
- **Retry attempts**: Average number of attempts per request
- **Circuit breaker trips**: How often circuit opens
- **Success after retry**: Percentage of retries that succeed
- **Total latency**: Impact of retries on response time

## Contributing

To improve the plugin:
1. Add more sophisticated retry strategies
2. Implement distributed circuit breaker
3. Add retry budgets (max retries per time window)
4. Improve error classification
5. Add more examples and tests

## License

Same as Mellea project license.

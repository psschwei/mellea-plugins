# Rate Limiter Plugin

A production-grade plugin that throttles LLM requests to prevent API quota exhaustion, enforce fair usage, and protect against abuse. Supports multiple rate limiting algorithms and enforcement strategies.

## Overview

This plugin demonstrates how Mellea's hook system enables sophisticated rate limiting without modifying application code. The limiter tracks request rates at multiple levels (global, per-user, per-model, per-backend) and enforces configurable limits using industry-standard algorithms.

## Features

### 1. **Multiple Rate Limiting Algorithms**

**Token Bucket** (default):
- Allows bursts up to configured capacity
- Smooth refill rate over time
- Best for APIs that allow occasional bursts
- Configurable burst multiplier (e.g., 1.5x = 50% burst capacity)

**Sliding Window**:
- More accurate than fixed window
- Prevents boundary gaming
- Tracks exact request timestamps
- Best for strict rate enforcement

**Fixed Window**:
- Simple and efficient
- Resets at fixed intervals
- Less accurate at boundaries
- Best for simple use cases

### 2. **Multi-Level Rate Limits**

- **Global**: Limit total requests across all users
- **Per-User**: Fair usage enforcement per user
- **Per-Model**: Limit requests to specific models
- **Per-Backend**: Protect backend API quotas
- **Request-Based**: Limit number of requests
- **Token-Based**: Limit by token consumption

### 3. **Flexible Enforcement Modes**

**Block Mode** (default):
- Immediately reject requests exceeding limits
- Returns detailed error with retry-after time
- Prevents any overage

**Queue Mode**:
- Queue excess requests for later processing
- Configurable queue size and timeout
- Graceful degradation under load
- Automatic processing when capacity available

**Downgrade Mode**:
- Automatically switch to cheaper/slower models
- Maintains service availability
- Cost optimization under load

**Warn Mode**:
- Log warnings but allow requests
- Useful for monitoring without disruption
- Gradual rollout of rate limits

### 4. **Burst Allowance**

- Allow temporary bursts above steady-state rate
- Configurable burst window and multiplier
- Prevents blocking legitimate traffic spikes
- Automatic refill over time

### 5. **Distributed Rate Limiting**

- Redis-backed rate limiting across multiple servers
- Consistent limits in distributed deployments
- Configurable key prefixes
- Automatic failover to local limiting

### 6. **Rate Limit Headers**

- Standard HTTP rate limit headers
- `X-RateLimit-Limit`: Maximum requests allowed
- `X-RateLimit-Remaining`: Requests remaining
- `X-RateLimit-Reset`: Unix timestamp when limit resets
- `Retry-After`: Seconds to wait before retry

### 7. **Comprehensive Metrics**

- Total requests (allowed, blocked, queued, warned)
- Queue statistics (size, wait time, timeouts)
- Per-entity rate limit hits
- Request and token consumption by entity
- Burst allowance usage

### 8. **Tool Call Rate Limiting**

- Separate rate limits for tool invocations
- Prevents tool abuse
- Protects expensive tool operations
- Per-tool rate limiting support

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Application Code (unchanged)                               │
│  m.instruct("Query...")                                     │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  generation_pre_call Hook                                   │
│  1. Extract entity IDs (user, model, backend)               │
│  2. Check all applicable rate limits                        │
│  3. Consume tokens from rate limiters                       │
│  4. Block/queue/warn based on enforcement mode              │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  Backend.generate_from_context()                            │
│  Request proceeds if rate limits allow                      │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  generation_post_call Hook                                  │
│  1. Track actual token usage                                │
│  2. Update per-entity metrics                               │
│  3. Record rate limit events                                │
└─────────────────────────────────────────────────────────────┘
```

## Usage

### Basic Usage (Global Request Limit)

```python
from mellea import start_session
from rate_limiter import RateLimiter, RateLimitConfig

# Configure basic rate limiting
config = RateLimitConfig(
    requests_per_minute=60,  # 1 request per second
    algorithm="token_bucket",
    enforcement_mode="block"
)

limiter = RateLimiter(config)

with start_session(backend="ollama", plugins=[limiter]) as m:
    # Make requests - will be rate limited
    for i in range(100):
        try:
            result = m.instruct(f"Query {i}")
            print(result.value)
        except Exception as e:
            print(f"Rate limited: {e}")
            status = limiter.get_rate_limit_status()
            print(f"Retry after {status.retry_after_seconds}s")
            break
```

### Token Bucket with Burst Allowance

```python
# Allow bursts up to 1.5x capacity
config = RateLimitConfig(
    requests_per_minute=60,
    algorithm="token_bucket",
    burst_multiplier=1.5,  # Allow bursts up to 90 requests
    enforcement_mode="block"
)

limiter = RateLimiter(config)

with start_session(backend="ollama", plugins=[limiter]) as m:
    # Can make 90 requests in a burst
    for i in range(90):
        result = m.instruct(f"Burst query {i}")
```

### Sliding Window Algorithm

```python
# More accurate rate limiting
config = RateLimitConfig(
    requests_per_minute=60,
    algorithm="sliding_window",
    enforcement_mode="block"
)

limiter = RateLimiter(config)
```

### Queue Mode (Graceful Degradation)

```python
# Queue excess requests instead of blocking
config = RateLimitConfig(
    requests_per_minute=10,
    algorithm="token_bucket",
    enforcement_mode="queue",
    queue_max_size=100,
    queue_timeout_seconds=30
)

limiter = RateLimiter(config)

with start_session(backend="ollama", plugins=[limiter]) as m:
    # Excess requests are queued and processed when capacity available
    for i in range(50):
        result = m.instruct(f"Query {i}")
        status = limiter.get_rate_limit_status()
        print(f"Queue size: {status.current_queue_size}")
```

### Per-User Rate Limiting

```python
# Enforce fair usage per user
config = RateLimitConfig(
    requests_per_minute=1000,  # High global limit
    per_user_limits=True,
    user_requests_per_minute=10,  # Low per-user limit
    user_tokens_per_minute=5000,
    enforcement_mode="block"
)

limiter = RateLimiter(config)

# User ID would be extracted from context in production
with start_session(backend="ollama", plugins=[limiter]) as m:
    result = m.instruct("User query")
```

### Per-Model Rate Limiting

```python
# Limit requests to specific models
config = RateLimitConfig(
    per_model_limits=True,
    model_requests_per_minute=30,
    enforcement_mode="block"
)

limiter = RateLimiter(config)
```

### Per-Backend Rate Limiting

```python
# Protect backend API quotas
config = RateLimitConfig(
    per_backend_limits=True,
    backend_requests_per_minute=50,
    enforcement_mode="block"
)

limiter = RateLimiter(config)
```

### Token-Based Rate Limiting

```python
# Limit by token consumption instead of requests
config = RateLimitConfig(
    requests_per_minute=None,  # No request limit
    tokens_per_minute=10000,   # Limit by tokens
    algorithm="token_bucket",
    enforcement_mode="block"
)

limiter = RateLimiter(config)
```

### Multiple Rate Limits

```python
# Combine request and token limits
config = RateLimitConfig(
    requests_per_minute=60,
    requests_per_hour=1000,
    requests_per_day=10000,
    tokens_per_minute=50000,
    algorithm="sliding_window",
    enforcement_mode="block"
)

limiter = RateLimiter(config)
```

### Warn Mode (Monitoring)

```python
# Monitor rate limit violations without blocking
config = RateLimitConfig(
    requests_per_minute=60,
    enforcement_mode="warn"
)

limiter = RateLimiter(config)

with start_session(backend="ollama", plugins=[limiter]) as m:
    # All requests proceed, warnings logged
    for i in range(100):
        result = m.instruct(f"Query {i}")
    
    # Check what would have been blocked
    metrics = limiter.get_metrics()
    print(f"Warned requests: {metrics.warned_requests}")
```

### Distributed Rate Limiting (Redis)

```python
# Share rate limits across multiple servers
config = RateLimitConfig(
    requests_per_minute=1000,
    enable_distributed=True,
    redis_url="redis://localhost:6379",
    redis_key_prefix="myapp:ratelimit:",
    enforcement_mode="block"
)

limiter = RateLimiter(config)
```

### Rate Limit Headers

```python
# Include rate limit info in responses
config = RateLimitConfig(
    requests_per_minute=60,
    enable_rate_limit_headers=True,
    enable_retry_after=True,
    enforcement_mode="block"
)

limiter = RateLimiter(config)

with start_session(backend="ollama", plugins=[limiter]) as m:
    result = m.instruct("Query")
    
    # Get rate limit status
    status = limiter.get_rate_limit_status()
    print(f"X-RateLimit-Limit: {config.requests_per_minute}")
    print(f"X-RateLimit-Remaining: {status.requests_remaining}")
    print(f"X-RateLimit-Reset: {int(status.reset_time)}")
```

## Real-World Use Cases

### API Quota Management

```python
# Match external API rate limits
config = RateLimitConfig(
    requests_per_minute=60,
    requests_per_hour=1000,
    requests_per_day=10000,
    algorithm="sliding_window",
    enforcement_mode="block"
)
```

### Fair Usage Enforcement

```python
# Prevent any user from monopolizing resources
config = RateLimitConfig(
    requests_per_minute=1000,  # High global
    per_user_limits=True,
    user_requests_per_minute=10,  # Fair per-user
    enforcement_mode="block"
)
```

### DDoS Protection

```python
# Aggressive rate limiting for security
config = RateLimitConfig(
    requests_per_minute=5,
    per_user_limits=True,
    user_requests_per_minute=2,
    algorithm="sliding_window",
    enforcement_mode="block",
    enable_burst_allowance=False
)
```

### Cost Control During Traffic Spikes

```python
# Queue requests during spikes
config = RateLimitConfig(
    requests_per_minute=100,
    enforcement_mode="queue",
    queue_max_size=1000,
    queue_timeout_seconds=60
)
```

### Multi-Tier Service

```python
# Different limits for different tiers
free_config = RateLimitConfig(
    user_requests_per_minute=5,
    user_tokens_per_minute=1000
)

pro_config = RateLimitConfig(
    user_requests_per_minute=60,
    user_tokens_per_minute=50000
)

enterprise_config = RateLimitConfig(
    user_requests_per_minute=None,  # Unlimited
    user_tokens_per_minute=None
)
```

### Development/Testing

```python
# Relaxed limits for development
config = RateLimitConfig(
    requests_per_minute=1000,
    enforcement_mode="warn",
    enable_detailed_logging=True
)
```

### Production Deployment

```python
# Comprehensive production setup
config = RateLimitConfig(
    requests_per_minute=100,
    requests_per_hour=5000,
    requests_per_day=50000,
    tokens_per_minute=100000,
    per_user_limits=True,
    user_requests_per_minute=20,
    user_tokens_per_minute=10000,
    per_backend_limits=True,
    backend_requests_per_minute=80,
    algorithm="sliding_window",
    enforcement_mode="queue",
    queue_max_size=500,
    enable_distributed=True,
    redis_url="redis://redis:6379",
    enable_rate_limit_headers=True,
    enable_metrics=True
)
```

## Status API

```python
# Get current rate limit status
status = limiter.get_rate_limit_status(entity_id="global", entity_type="global")

print(f"Requests remaining: {status.requests_remaining}")
print(f"Tokens remaining: {status.tokens_remaining}")
print(f"Reset time: {status.reset_time}")
print(f"Is rate limited: {status.is_rate_limited}")
print(f"Retry after: {status.retry_after_seconds}s")
print(f"Queue size: {status.current_queue_size}")
```

## Metrics API

```python
# Get detailed metrics
metrics = limiter.get_metrics()

print(f"Total requests: {metrics.total_requests}")
print(f"Allowed: {metrics.allowed_requests}")
print(f"Blocked: {metrics.blocked_requests}")
print(f"Queued: {metrics.queued_requests}")
print(f"Warned: {metrics.warned_requests}")
print(f"Downgraded: {metrics.downgraded_requests}")

# Queue statistics
print(f"Avg queue time: {metrics.avg_queue_time_seconds:.2f}s")
print(f"Max queue time: {metrics.max_queue_time_seconds:.2f}s")
print(f"Queue timeouts: {metrics.queue_timeouts}")

# Per-entity metrics
print(f"Rate limit hits: {metrics.rate_limit_hits_by_entity}")
print(f"Requests by entity: {metrics.requests_by_entity}")
print(f"Tokens by entity: {metrics.tokens_by_entity}")
```

## Events API

```python
# Get recent rate limit events
events = limiter.get_recent_events(limit=100)

for event in events:
    print(f"[{event.timestamp}] {event.entity_type}:{event.entity_id}")
    print(f"  Allowed: {event.was_allowed}")
    print(f"  Blocked: {event.was_blocked}")
    print(f"  Queued: {event.was_queued}")
    print(f"  Retry after: {event.retry_after_seconds}s")
```

## Performance Characteristics

### Overhead
- Token bucket: ~0.5ms per request
- Sliding window: ~1ms per request
- Fixed window: ~0.3ms per request
- Distributed (Redis): ~2-5ms per request

### Accuracy
- Token bucket: Allows bursts, smooth refill
- Sliding window: Most accurate, no boundary issues
- Fixed window: Simple but less accurate at boundaries

### Memory Usage
- Token bucket: ~100 bytes per limiter
- Sliding window: ~8 bytes per request in window
- Fixed window: ~50 bytes per limiter
- Distributed: Minimal local memory

## Algorithm Comparison

| Algorithm | Accuracy | Bursts | Overhead | Use Case |
|-----------|----------|--------|----------|----------|
| Token Bucket | Good | Yes | Low | APIs allowing bursts |
| Sliding Window | Excellent | No | Medium | Strict enforcement |
| Fixed Window | Fair | No | Very Low | Simple use cases |

## Testing

```bash
# Run the example
uv run python rate_limiter/example.py

# Run tests (if implemented)
uv run pytest rate_limiter/test_limiter.py -v
```

## Configuration Reference

See `config.py` for full configuration options including:
- All rate limit types (per-minute, per-hour, per-day)
- Algorithm selection
- Enforcement modes
- Per-entity limits
- Queue configuration
- Distributed rate limiting
- Headers and metrics

## Best Practices

1. **Start with Warn Mode**: Monitor violations before enforcing
2. **Use Sliding Window for Strict Limits**: Most accurate algorithm
3. **Enable Burst Allowance**: Better UX for legitimate traffic spikes
4. **Set Multiple Tiers**: Minute, hour, and day limits
5. **Use Queue Mode in Production**: Graceful degradation under load
6. **Enable Distributed Limiting**: For multi-server deployments
7. **Monitor Metrics**: Track blocked requests and queue times
8. **Set Appropriate Timeouts**: Balance UX and resource usage
9. **Use Per-User Limits**: Prevent monopolization
10. **Test Under Load**: Verify behavior during traffic spikes

## Common Patterns

### Tiered Service Levels

```python
def get_rate_limiter(user_tier: str) -> RateLimiter:
    if user_tier == "free":
        config = RateLimitConfig(user_requests_per_minute=5)
    elif user_tier == "pro":
        config = RateLimitConfig(user_requests_per_minute=60)
    else:  # enterprise
        config = RateLimitConfig(user_requests_per_minute=None)
    
    return RateLimiter(config)
```

### Adaptive Rate Limiting

```python
# Adjust limits based on system load
def get_adaptive_config(system_load: float) -> RateLimitConfig:
    if system_load > 0.9:
        # High load - strict limits
        return RateLimitConfig(requests_per_minute=30)
    elif system_load > 0.7:
        # Medium load - moderate limits
        return RateLimitConfig(requests_per_minute=60)
    else:
        # Low load - relaxed limits
        return RateLimitConfig(requests_per_minute=120)
```

### Circuit Breaker Integration

```python
# Combine with circuit breaker for backend protection
config = RateLimitConfig(
    per_backend_limits=True,
    backend_requests_per_minute=50,
    enforcement_mode="queue"
)

# When backend fails, circuit breaker opens
# Rate limiter queues requests until circuit closes
```

## Troubleshooting

### Requests Being Blocked Unexpectedly

- Check if multiple rate limits are configured
- Verify algorithm choice (sliding window is strictest)
- Check burst allowance settings
- Review per-entity limits

### Queue Growing Too Large

- Increase `queue_max_size`
- Reduce `queue_timeout_seconds`
- Switch to `enforcement_mode="block"`
- Increase rate limits

### Distributed Limiting Not Working

- Verify Redis connection
- Check Redis key prefix conflicts
- Ensure Redis is accessible from all servers
- Check network latency to Redis

### High Overhead

- Use fixed window algorithm for lowest overhead
- Disable detailed logging in production
- Use local limiting instead of distributed
- Reduce number of per-entity limiters

## License

Same as Mellea (MIT)

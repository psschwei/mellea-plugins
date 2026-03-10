"""Example usage of the Rate Limiter Plugin."""

import asyncio
import logging
import time

from mellea import start_session

from .config import RateLimitConfig
from .plugin import RateLimitExceededError, RateLimiter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# Suppress noisy loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("fancy_logger").setLevel(logging.WARNING)


def example_basic_rate_limiting():
    """Example 1: Basic rate limiting with token bucket."""
    print("\n" + "=" * 80)
    print("Example 1: Basic Rate Limiting (60 requests/minute)")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=5,  # Low limit for demo
        algorithm="token_bucket",
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        # Make rapid requests
        for i in range(8):
            print(f"\n[Request {i+1}]")
            try:
                result = m.instruct(f"What is {i}+{i}?")
                print(f"✓ Response: {result.value}")
                
                # Check status
                status = limiter.get_rate_limit_status()
                print(f"  Remaining: {status.requests_remaining} requests")
            except Exception as e:
                print(f"✗ BLOCKED: Rate limit exceeded")
                print(f"  Retry after: {limiter.get_rate_limit_status().retry_after_seconds}s")
                break

    # Print metrics
    print("\n" + "-" * 80)
    print("Metrics:")
    print("-" * 80)
    metrics = limiter.get_metrics()
    print(f"Total requests: {metrics.total_requests}")
    print(f"Allowed: {metrics.allowed_requests}")
    print(f"Blocked: {metrics.blocked_requests}")


def example_burst_allowance():
    """Example 2: Token bucket with burst allowance."""
    print("\n" + "=" * 80)
    print("Example 2: Burst Allowance (1.5x capacity)")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=10,
        algorithm="token_bucket",
        burst_multiplier=1.5,  # Allow bursts up to 15 requests
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        print("Making burst of requests...")
        burst_size = 12
        
        for i in range(burst_size):
            try:
                result = m.instruct(f"Quick query {i}")
                print(f"[{i+1}/{burst_size}] ✓ Processed")
            except Exception as e:
                print(f"[{i+1}/{burst_size}] ✗ Rate limited")
                break

        print("\nWaiting for refill...")
        time.sleep(2)
        
        print("\nTrying again after refill:")
        try:
            result = m.instruct("After refill")
            print("✓ Request succeeded after refill")
        except Exception as e:
            print("✗ Still rate limited")


def example_sliding_window():
    """Example 3: Sliding window algorithm (more accurate)."""
    print("\n" + "=" * 80)
    print("Example 3: Sliding Window Algorithm")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=10,
        algorithm="sliding_window",
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        print("Making requests with sliding window...")
        
        for i in range(12):
            try:
                result = m.instruct(f"Query {i}")
                status = limiter.get_rate_limit_status()
                print(f"[{i+1}] ✓ Remaining: {status.requests_remaining}")
                
                if i == 5:
                    print("\n  Pausing 10 seconds...")
                    time.sleep(10)
                    print("  Resumed (old requests should have expired)\n")
                    
            except Exception as e:
                print(f"[{i+1}] ✗ Rate limited")


def example_fixed_window():
    """Example 4: Fixed window algorithm (simple but less accurate)."""
    print("\n" + "=" * 80)
    print("Example 4: Fixed Window Algorithm")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=5,
        algorithm="fixed_window",
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        print("Making requests in fixed window...")
        
        for i in range(8):
            try:
                result = m.instruct(f"Query {i}")
                print(f"[{i+1}] ✓ Processed")
            except Exception as e:
                print(f"[{i+1}] ✗ Rate limited")
                print("\nWaiting for window to reset...")
                time.sleep(60)
                print("Window reset, trying again...")
                try:
                    result = m.instruct("After reset")
                    print("✓ Request succeeded after reset")
                except Exception as e:
                    print("✗ Still rate limited")
                break


def example_warn_mode():
    """Example 5: Warn mode - log warnings but continue."""
    print("\n" + "=" * 80)
    print("Example 5: Warn Mode")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=3,
        algorithm="token_bucket",
        enforcement_mode="warn",
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        print("Making requests in warn mode (all should succeed)...")
        
        for i in range(6):
            result = m.instruct(f"Query {i}")
            print(f"[{i+1}] ✓ Processed (warnings logged)")

    metrics = limiter.get_metrics()
    print(f"\nWarned requests: {metrics.warned_requests}")


def example_queue_mode():
    """Example 6: Queue mode - queue requests when rate limited."""
    print("\n" + "=" * 80)
    print("Example 6: Queue Mode")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=5,
        algorithm="token_bucket",
        enforcement_mode="queue",
        queue_max_size=10,
        queue_timeout_seconds=30,
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        print("Making requests (excess will be queued)...")
        
        for i in range(8):
            result = m.instruct(f"Query {i}")
            status = limiter.get_rate_limit_status()
            print(f"[{i+1}] ✓ Processed (queue size: {status.current_queue_size})")

    metrics = limiter.get_metrics()
    print(f"\nQueued requests: {metrics.queued_requests}")
    print(f"Avg queue time: {metrics.avg_queue_time_seconds:.2f}s")


def example_per_user_limits():
    """Example 7: Per-user rate limiting."""
    print("\n" + "=" * 80)
    print("Example 7: Per-User Rate Limiting")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=100,  # High global limit
        per_user_limits=True,
        user_requests_per_minute=5,  # Low per-user limit
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    # Note: In production, user_id would be extracted from context
    # For demo, we're just showing the concept
    
    with start_session(backend="ollama", plugins=[limiter]) as m:
        print("User A making requests...")
        for i in range(7):
            try:
                result = m.instruct(f"User A query {i}")
                print(f"[User A - {i+1}] ✓ Processed")
            except Exception as e:
                print(f"[User A - {i+1}] ✗ Rate limited")
                break

    print("\nNote: In production, different users would have separate limits")


def example_token_based_limiting():
    """Example 8: Token-based rate limiting."""
    print("\n" + "=" * 80)
    print("Example 8: Token-Based Rate Limiting")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=None,  # No request limit
        tokens_per_minute=1000,    # Limit by tokens
        algorithm="token_bucket",
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        queries = [
            "Hi",  # Small
            "What is Python?",  # Medium
            "Explain machine learning in detail with examples",  # Large
        ]
        
        for i, query in enumerate(queries, 1):
            try:
                print(f"\n[Query {i}] {query[:50]}...")
                result = m.instruct(query)
                status = limiter.get_rate_limit_status()
                print(f"✓ Processed")
                print(f"  Tokens remaining: {status.tokens_remaining}")
            except Exception as e:
                print(f"✗ Token limit exceeded")


def example_multiple_limits():
    """Example 9: Multiple rate limits (requests + tokens)."""
    print("\n" + "=" * 80)
    print("Example 9: Multiple Rate Limits")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=10,
        tokens_per_minute=5000,
        algorithm="token_bucket",
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        print("Making requests with both request and token limits...")
        
        for i in range(15):
            try:
                result = m.instruct(f"Query {i}: Explain topic")
                status = limiter.get_rate_limit_status()
                print(f"[{i+1}] ✓ Requests: {status.requests_remaining}, Tokens: {status.tokens_remaining}")
            except Exception as e:
                print(f"[{i+1}] ✗ Rate limited")
                break


def example_rate_limit_headers():
    """Example 10: Rate limit headers in responses."""
    print("\n" + "=" * 80)
    print("Example 10: Rate Limit Headers")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=10,
        algorithm="token_bucket",
        enforcement_mode="block",
        enable_rate_limit_headers=True,
        enable_retry_after=True,
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        result = m.instruct("Test query")
        
        # In production, these would be in response headers
        status = limiter.get_rate_limit_status()
        print("Rate Limit Headers (would be in HTTP response):")
        print(f"  X-RateLimit-Limit: {config.requests_per_minute}")
        print(f"  X-RateLimit-Remaining: {status.requests_remaining}")
        print(f"  X-RateLimit-Reset: {int(status.reset_time)}")
        
        if status.is_rate_limited:
            print(f"  Retry-After: {status.retry_after_seconds}")


def example_metrics_and_monitoring():
    """Example 11: Detailed metrics and monitoring."""
    print("\n" + "=" * 80)
    print("Example 11: Metrics and Monitoring")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=10,
        algorithm="token_bucket",
        enforcement_mode="block",
        enable_metrics=True,
        enable_detailed_logging=True,
    )

    limiter = RateLimiter(config)

    with start_session(backend="ollama", plugins=[limiter]) as m:
        # Make various requests
        for i in range(15):
            try:
                result = m.instruct(f"Query {i}")
            except Exception:
                pass

    # Print comprehensive metrics
    print("\n" + "-" * 80)
    print("Comprehensive Metrics:")
    print("-" * 80)
    metrics = limiter.get_metrics()
    print(f"Total requests: {metrics.total_requests}")
    print(f"Allowed: {metrics.allowed_requests}")
    print(f"Blocked: {metrics.blocked_requests}")
    print(f"Queued: {metrics.queued_requests}")
    print(f"Warned: {metrics.warned_requests}")
    
    if metrics.queued_requests > 0:
        print(f"\nQueue Statistics:")
        print(f"  Avg queue time: {metrics.avg_queue_time_seconds:.2f}s")
        print(f"  Max queue time: {metrics.max_queue_time_seconds:.2f}s")
        print(f"  Queue timeouts: {metrics.queue_timeouts}")
    
    print(f"\nRate Limit Hits by Entity:")
    for entity, hits in metrics.rate_limit_hits_by_entity.items():
        print(f"  {entity}: {hits}")


def example_real_world_api():
    """Example 12: Real-world API rate limiting scenario."""
    print("\n" + "=" * 80)
    print("Example 12: Real-World API Scenario")
    print("=" * 80 + "\n")

    # Simulate typical API rate limits
    config = RateLimitConfig(
        requests_per_minute=60,      # 1 request/second
        requests_per_hour=1000,      # Hourly limit
        requests_per_day=10000,      # Daily limit
        algorithm="sliding_window",
        enforcement_mode="block",
        enable_rate_limit_headers=True,
        enable_retry_after=True,
    )

    limiter = RateLimiter(config)

    print("Simulating API with multiple rate limit tiers...")
    print("  - 60 requests/minute")
    print("  - 1000 requests/hour")
    print("  - 10000 requests/day")
    
    with start_session(backend="ollama", plugins=[limiter]) as m:
        # Make a few requests
        for i in range(5):
            result = m.instruct(f"API call {i}")
            status = limiter.get_rate_limit_status()
            print(f"\n[Request {i+1}]")
            print(f"  ✓ Success")
            print(f"  Remaining (minute): {status.requests_remaining}")
            print(f"  Reset time: {time.strftime('%H:%M:%S', time.localtime(status.reset_time))}")


def example_ddos_protection():
    """Example 13: DDoS protection with aggressive rate limiting."""
    print("\n" + "=" * 80)
    print("Example 13: DDoS Protection")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=5,       # Very strict
        per_user_limits=True,
        user_requests_per_minute=2,  # Even stricter per user
        algorithm="sliding_window",
        enforcement_mode="block",
        enable_burst_allowance=False,  # No bursts allowed
    )

    limiter = RateLimiter(config)

    print("Simulating DDoS protection with strict limits...")
    
    with start_session(backend="ollama", plugins=[limiter]) as m:
        # Simulate rapid requests (would be from attacker)
        print("\nRapid requests (simulating attack):")
        for i in range(10):
            try:
                result = m.instruct(f"Attack request {i}")
                print(f"[{i+1}] ✓ Allowed")
            except Exception as e:
                print(f"[{i+1}] ✗ BLOCKED (DDoS protection)")
                if i >= 3:
                    break

    metrics = limiter.get_metrics()
    print(f"\nBlocked {metrics.blocked_requests} suspicious requests")


def example_fair_usage():
    """Example 14: Fair usage enforcement across users."""
    print("\n" + "=" * 80)
    print("Example 14: Fair Usage Enforcement")
    print("=" * 80 + "\n")

    config = RateLimitConfig(
        requests_per_minute=100,     # High global limit
        per_user_limits=True,
        user_requests_per_minute=10, # Fair per-user limit
        user_tokens_per_minute=5000, # Fair token limit
        algorithm="token_bucket",
        enforcement_mode="block",
    )

    limiter = RateLimiter(config)

    print("Enforcing fair usage across multiple users...")
    print("  Global: 100 req/min")
    print("  Per user: 10 req/min, 5000 tokens/min")
    print("\nThis prevents any single user from monopolizing resources")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("Rate Limiter Plugin - Examples")
    print("=" * 80)

    # Run examples
    example_basic_rate_limiting()
    example_burst_allowance()
    example_sliding_window()
    example_fixed_window()
    example_warn_mode()
    example_queue_mode()
    example_per_user_limits()
    example_token_based_limiting()
    example_multiple_limits()
    example_rate_limit_headers()
    example_metrics_and_monitoring()
    example_real_world_api()
    example_ddos_protection()
    example_fair_usage()

    print("\n" + "=" * 80)
    print("All examples completed!")
    print("=" * 80 + "\n")

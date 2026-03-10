"""Example usage of the fallback router plugin."""

import logging

from fallback_router import FallbackConfig, FallbackRouterPlugin
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend

# Configure logging to see fallback attempts
logging.basicConfig(level=logging.INFO)


@generative
def generate_text(prompt: str) -> str:
    """Generate text from a prompt.

    Args:
        prompt: The input prompt

    Returns:
        Generated text

    Examples:
        >>> generate_text("Hello")
        "Hello! How can I help you?"
    """


def example_basic_fallback():
    """Basic example with two-model fallback."""
    print("\n=== Basic Fallback Example ===")

    config = FallbackConfig(
        model_priority=["llama3.2:3b", "llama3.2:1b"],
        max_fallback_attempts=2,
        alert_on_fallback=True,
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Tell me about AI")
    print(f"Result: {result}")

    # Show metrics
    metrics = plugin.get_metrics()
    print("\nMetrics:")
    for model_id, stats in metrics.items():
        print(
            f"  {model_id}: {stats['total_requests']} requests, {stats['success_rate']:.1%} success"
        )


def example_multi_model_fallback():
    """Example with multiple fallback models."""
    print("\n=== Multi-Model Fallback Example ===")

    config = FallbackConfig(
        model_priority=[
            "llama3.2:3b",  # Primary (larger model)
            "llama3.2:1b",  # First fallback (smaller, faster)
            "qwen2.5:0.5b",  # Second fallback (smallest)
        ],
        max_fallback_attempts=3,
        fallback_on_timeout=True,
        fallback_on_server_error=True,
        alert_on_fallback=True,
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result: {result}")

    # Show detailed metrics
    metrics = plugin.get_metrics()
    print("\nDetailed Metrics:")
    for model_id, stats in metrics.items():
        print(f"\n{model_id}:")
        print(f"  Healthy: {stats['is_healthy']}")
        print(f"  Total Requests: {stats['total_requests']}")
        print(f"  Total Failures: {stats['total_failures']}")
        print(f"  Success Rate: {stats['success_rate']:.1%}")
        print(f"  Times Used as Fallback: {stats['total_fallbacks']}")


def example_health_monitoring():
    """Example with health monitoring enabled."""
    print("\n=== Health Monitoring Example ===")

    config = FallbackConfig(
        model_priority=["llama3.2:3b", "llama3.2:1b", "qwen2.5:0.5b"],
        health_check_enabled=True,
        health_check_interval=30.0,
        unhealthy_threshold=3,
        healthy_threshold=2,
        max_fallback_attempts=3,
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is deep learning?")
    print(f"Result: {result}")

    # Show health status
    metrics = plugin.get_metrics()
    print("\nHealth Status:")
    for model_id, stats in metrics.items():
        status = "✓ Healthy" if stats["is_healthy"] else "✗ Unhealthy"
        print(
            f"  {model_id}: {status} ({stats['consecutive_failures']} consecutive failures)"
        )


def example_cost_optimization():
    """Example optimized for cost with fallback to cheaper models."""
    print("\n=== Cost Optimization Example ===")

    config = FallbackConfig(
        model_priority=[
            "llama3.2:3b",  # Premium model (more capable)
            "llama3.2:1b",  # Standard model (balanced)
            "qwen2.5:0.5b",  # Budget model (fast & cheap)
        ],
        fallback_on_rate_limit=True,
        fallback_on_timeout=True,
        max_fallback_attempts=3,
        alert_on_fallback=True,  # Alert when using cheaper models
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain neural networks")
    print(f"Result: {result}")


def example_high_availability():
    """Example for high availability with aggressive fallback."""
    print("\n=== High Availability Example ===")

    config = FallbackConfig(
        model_priority=["llama3.2:3b", "llama3.2:1b", "qwen2.5:0.5b"],
        max_fallback_attempts=3,
        fallback_on_timeout=True,
        fallback_on_rate_limit=True,
        fallback_on_server_error=True,
        fallback_on_network_error=True,
        fallback_on_status_codes=[429, 500, 502, 503, 504],
        health_check_enabled=True,
        unhealthy_threshold=2,  # Mark unhealthy quickly
        healthy_threshold=3,  # Require more successes to recover
        alert_on_fallback=True,
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Describe transformers")
    print(f"Result: {result}")


def example_minimal_fallback():
    """Example with minimal fallback for fast failure."""
    print("\n=== Minimal Fallback Example ===")

    config = FallbackConfig(
        model_priority=["llama3.2:1b", "qwen2.5:0.5b"],
        max_fallback_attempts=1,  # Only one fallback attempt
        alert_on_fallback=False,  # Don't alert on fallback
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is NLP?")
    print(f"Result: {result}")


def example_comprehensive():
    """Comprehensive example with all features."""
    print("\n=== Comprehensive Fallback Example ===")

    config = FallbackConfig(
        model_priority=["llama3.2:3b", "llama3.2:1b", "qwen2.5:0.5b"],
        max_fallback_attempts=3,
        fallback_on_timeout=True,
        fallback_on_rate_limit=True,
        fallback_on_server_error=True,
        fallback_on_network_error=True,
        fallback_on_status_codes=[429, 500, 502, 503, 504],
        health_check_enabled=True,
        health_check_interval=60.0,
        health_check_timeout=5.0,
        unhealthy_threshold=3,
        healthy_threshold=2,
        capability_matching=True,
        preserve_sampling_params=True,
        track_metrics=True,
        alert_on_fallback=True,
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_text, prompt="Explain the attention mechanism in detail"
    )
    print(f"Result: {result}")

    # Show comprehensive metrics
    metrics = plugin.get_metrics()
    print("\n=== Comprehensive Metrics ===")
    for model_id, stats in metrics.items():
        print(f"\n{model_id}:")
        print(f"  Status: {'✓ Healthy' if stats['is_healthy'] else '✗ Unhealthy'}")
        print(f"  Total Requests: {stats['total_requests']}")
        print(f"  Total Failures: {stats['total_failures']}")
        print(f"  Success Rate: {stats['success_rate']:.1%}")
        print(f"  Consecutive Failures: {stats['consecutive_failures']}")
        print(f"  Consecutive Successes: {stats['consecutive_successes']}")
        print(f"  Times Used as Fallback: {stats['total_fallbacks']}")


def example_with_multiple_requests():
    """Example showing fallback behavior across multiple requests."""
    print("\n=== Multiple Requests Example ===")

    config = FallbackConfig(
        model_priority=["llama3.2:3b", "llama3.2:1b"],
        max_fallback_attempts=2,
        alert_on_fallback=True,
    )
    plugin = FallbackRouterPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    prompts = [
        "What is AI?",
        "Explain machine learning",
        "What are neural networks?",
        "Describe deep learning",
    ]

    for i, prompt in enumerate(prompts, 1):
        print(f"\nRequest {i}: {prompt}")
        result = session.run(generate_text, prompt=prompt)
        print(f"Result: {result[:100]}...")

    # Show final metrics
    metrics = plugin.get_metrics()
    print("\n=== Final Metrics ===")
    for model_id, stats in metrics.items():
        print(
            f"{model_id}: {stats['total_requests']} requests, {stats['success_rate']:.1%} success"
        )


if __name__ == "__main__":
    # Run all examples
    example_basic_fallback()
    example_multi_model_fallback()
    example_health_monitoring()
    example_cost_optimization()
    example_high_availability()
    example_minimal_fallback()
    example_comprehensive()
    example_with_multiple_requests()

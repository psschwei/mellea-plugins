"""Example usage of the circuit breaker plugin."""

import logging
import time

from circuit_breaker import CircuitBreakerConfig, CircuitBreakerPlugin
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend

# Configure logging to see circuit breaker state changes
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


def example_basic_circuit_breaker():
    """Basic example with default circuit breaker configuration."""
    print("\n=== Basic Circuit Breaker Example ===")

    config = CircuitBreakerConfig(
        failure_threshold=3, timeout=30.0, success_threshold=2
    )
    plugin = CircuitBreakerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Tell me about AI")
    print(f"Result: {result}")

    # Check circuit breaker state
    state = plugin.get_state()
    print(f"Circuit breaker state: {state}")


def example_per_backend_breakers():
    """Example with separate circuit breakers per backend."""
    print("\n=== Per-Backend Circuit Breakers Example ===")

    config = CircuitBreakerConfig(failure_threshold=5, timeout=60.0)
    plugin = CircuitBreakerPlugin(config, per_backend=True)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result: {result}")

    # Check state for specific backend
    state = plugin.get_state("llama3.2:1b")
    print(f"Backend state: {state}")


def example_global_breaker():
    """Example with single global circuit breaker."""
    print("\n=== Global Circuit Breaker Example ===")

    config = CircuitBreakerConfig(failure_threshold=3, timeout=30.0)
    plugin = CircuitBreakerPlugin(config, per_backend=False)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is deep learning?")
    print(f"Result: {result}")

    # Check global state
    state = plugin.get_state()
    print(f"Global circuit breaker state: {state}")


def example_with_failure_rate():
    """Example with failure rate monitoring."""
    print("\n=== Failure Rate Monitoring Example ===")

    config = CircuitBreakerConfig(
        failure_threshold=10,  # High threshold for consecutive failures
        monitor_window=60.0,  # Monitor last 60 seconds
        failure_rate_threshold=0.5,  # Open if 50% of calls fail
        min_calls_in_window=5,  # Need at least 5 calls to calculate rate
        timeout=30.0,
    )
    plugin = CircuitBreakerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Describe neural networks")
    print(f"Result: {result}")

    state = plugin.get_state()
    print(f"Circuit breaker state with failure rate: {state}")


def example_excluded_exceptions():
    """Example with excluded exception types."""
    print("\n=== Excluded Exceptions Example ===")

    class ValidationError(Exception):
        """Custom validation error that shouldn't open circuit."""


    config = CircuitBreakerConfig(
        failure_threshold=3,
        timeout=30.0,
        excluded_exceptions=[ValidationError, ValueError],
    )
    plugin = CircuitBreakerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain transformers")
    print(f"Result: {result}")


def example_half_open_testing():
    """Example demonstrating half-open state behavior."""
    print("\n=== Half-Open State Example ===")

    config = CircuitBreakerConfig(
        failure_threshold=2,  # Open quickly for demo
        success_threshold=2,  # Need 2 successes to close
        half_open_max_calls=3,  # Allow 3 test calls
        timeout=5.0,  # Short timeout for demo
    )
    plugin = CircuitBreakerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Normal operation
    result = session.run(generate_text, prompt="What is NLP?")
    print(f"Result: {result}")

    # Check state
    state = plugin.get_state()
    print(f"Initial state: {state['global']['state']}")

    # Simulate recovery after timeout
    print("\nWaiting for timeout to enter half-open state...")
    time.sleep(6)

    # Next call will be in half-open state
    result = session.run(generate_text, prompt="Explain attention mechanism")
    print(f"Result after timeout: {result}")

    state = plugin.get_state()
    print(f"State after recovery: {state['global']['state']}")


def example_manual_reset():
    """Example with manual circuit breaker reset."""
    print("\n=== Manual Reset Example ===")

    config = CircuitBreakerConfig(failure_threshold=3, timeout=60.0)
    plugin = CircuitBreakerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Describe GANs")
    print(f"Result: {result}")

    # Manually reset circuit breaker
    plugin.reset()
    print("Circuit breaker manually reset")

    state = plugin.get_state()
    print(f"State after reset: {state}")


def example_high_availability():
    """Example optimized for high availability."""
    print("\n=== High Availability Example ===")

    config = CircuitBreakerConfig(
        failure_threshold=10,  # Tolerate more failures
        success_threshold=3,  # Require more successes to close
        timeout=120.0,  # Longer recovery time
        half_open_max_calls=5,  # More test calls
        monitor_window=300.0,  # 5 minute window
        failure_rate_threshold=0.7,  # Only open at 70% failure rate
        min_calls_in_window=20,  # Need significant data
    )
    plugin = CircuitBreakerPlugin(config, per_backend=True)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain reinforcement learning")
    print(f"Result: {result}")

    state = plugin.get_state()
    print(f"HA circuit breaker state: {state}")


def example_aggressive_protection():
    """Example with aggressive circuit breaker for fast failure."""
    print("\n=== Aggressive Protection Example ===")

    config = CircuitBreakerConfig(
        failure_threshold=2,  # Open quickly
        success_threshold=3,  # Require more proof of recovery
        timeout=10.0,  # Short timeout
        half_open_max_calls=1,  # Single test call
        monitor_window=30.0,  # Short window
        failure_rate_threshold=0.3,  # Open at 30% failure rate
        min_calls_in_window=3,  # Quick to react
    )
    plugin = CircuitBreakerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is computer vision?")
    print(f"Result: {result}")

    state = plugin.get_state()
    print(f"Aggressive circuit breaker state: {state}")


def example_comprehensive():
    """Comprehensive example with all features."""
    print("\n=== Comprehensive Circuit Breaker Example ===")

    config = CircuitBreakerConfig(
        failure_threshold=5,
        success_threshold=2,
        timeout=60.0,
        half_open_max_calls=3,
        monitor_window=120.0,
        failure_rate_threshold=0.5,
        min_calls_in_window=10,
        excluded_exceptions=[ValueError],
    )
    plugin = CircuitBreakerPlugin(config, per_backend=True)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_text, prompt="Explain the transformer architecture in detail"
    )
    print(f"Result: {result}")

    # Get detailed state
    state = plugin.get_state()
    print(f"Comprehensive state: {state}")


if __name__ == "__main__":
    # Run all examples
    example_basic_circuit_breaker()
    example_per_backend_breakers()
    example_global_breaker()
    example_with_failure_rate()
    example_excluded_exceptions()
    example_half_open_testing()
    example_manual_reset()
    example_high_availability()
    example_aggressive_protection()
    example_comprehensive()

"""Example usage of the retry with backoff plugin."""

import logging

from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from retry_with_backoff import RetryConfig, RetryPlugin

# Configure logging to see retry attempts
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


def example_basic_retry():
    """Basic example with default retry configuration."""
    print("\n=== Basic Retry Example ===")

    config = RetryConfig(max_attempts=3, initial_delay=1.0, backoff_multiplier=2.0)
    plugin = RetryPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Tell me about AI")
    print(f"Result: {result}")


def example_aggressive_retry():
    """Example with aggressive retry settings for flaky connections."""
    print("\n=== Aggressive Retry Example ===")

    config = RetryConfig(
        max_attempts=5,
        initial_delay=0.5,
        max_delay=30.0,
        backoff_multiplier=2.0,
        jitter=0.2,
        retry_on_timeout=True,
        retry_on_rate_limit=True,
        retry_on_server_error=True,
        retry_on_network_error=True,
    )
    plugin = RetryPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result: {result}")


def example_with_circuit_breaker():
    """Example with circuit breaker to prevent cascading failures."""
    print("\n=== Circuit Breaker Example ===")

    config = RetryConfig(
        max_attempts=3,
        initial_delay=1.0,
        circuit_breaker_threshold=5,
        circuit_breaker_timeout=60.0,
    )
    plugin = RetryPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is deep learning?")
    print(f"Result: {result}")


def example_custom_exceptions():
    """Example with custom retryable exceptions."""
    print("\n=== Custom Exceptions Example ===")

    class CustomTransientError(Exception):
        """Custom transient error that should be retried."""


    class CustomPermanentError(Exception):
        """Custom permanent error that should not be retried."""


    config = RetryConfig(
        max_attempts=3,
        retryable_exceptions=[CustomTransientError],
        non_retryable_exceptions=[CustomPermanentError],
    )
    plugin = RetryPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain neural networks")
    print(f"Result: {result}")


def example_rate_limit_handling():
    """Example optimized for handling rate limits."""
    print("\n=== Rate Limit Handling Example ===")

    config = RetryConfig(
        max_attempts=5,
        initial_delay=2.0,
        max_delay=120.0,
        backoff_multiplier=3.0,  # Aggressive backoff for rate limits
        jitter=0.3,
        retry_on_rate_limit=True,
        retry_on_status_codes=[429, 503],
    )
    plugin = RetryPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Describe transformers")
    print(f"Result: {result}")


def example_minimal_retry():
    """Example with minimal retry for fast failure."""
    print("\n=== Minimal Retry Example ===")

    config = RetryConfig(
        max_attempts=2, initial_delay=0.5, backoff_multiplier=1.5, jitter=0.0
    )
    plugin = RetryPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is NLP?")
    print(f"Result: {result}")


def example_comprehensive():
    """Comprehensive example with all features."""
    print("\n=== Comprehensive Retry Example ===")

    config = RetryConfig(
        max_attempts=4,
        initial_delay=1.0,
        max_delay=60.0,
        backoff_multiplier=2.0,
        jitter=0.15,
        retry_on_timeout=True,
        retry_on_rate_limit=True,
        retry_on_server_error=True,
        retry_on_network_error=True,
        retry_on_status_codes=[429, 500, 502, 503, 504],
        circuit_breaker_threshold=5,
        circuit_breaker_timeout=60.0,
    )
    plugin = RetryPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_text, prompt="Explain the attention mechanism in detail"
    )
    print(f"Result: {result}")


if __name__ == "__main__":
    # Run all examples
    example_basic_retry()
    example_aggressive_retry()
    example_with_circuit_breaker()
    example_custom_exceptions()
    example_rate_limit_handling()
    example_minimal_retry()
    example_comprehensive()

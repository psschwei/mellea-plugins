"""Example usage of the telemetry collector plugin."""

import logging

from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig

# Configure logging to see telemetry output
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


def example_console_backend():
    """Basic example with console backend."""
    print("\n=== Console Backend Example ===")

    config = TelemetryConfig(
        backend="console",
        collect_latency_metrics=True,
        collect_token_metrics=True,
        collect_error_metrics=True,
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Tell me about AI")
    print(f"Result: {result}")

    # Show stats
    stats = plugin.get_stats()
    print(f"\nStats: {stats}")


def example_prometheus_backend():
    """Example with Prometheus backend."""
    print("\n=== Prometheus Backend Example ===")

    config = TelemetryConfig(
        backend="prometheus",
        prometheus_port=8000,
        prometheus_path="/metrics",
        metric_prefix="mellea",
        collect_latency_metrics=True,
        collect_token_metrics=True,
        collect_error_metrics=True,
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result: {result}")

    # Get Prometheus metrics
    metrics_text = plugin.get_metrics_text()
    print("\nPrometheus Metrics:")
    print(metrics_text)


def example_opentelemetry_backend():
    """Example with OpenTelemetry backend."""
    print("\n=== OpenTelemetry Backend Example ===")

    config = TelemetryConfig(
        backend="opentelemetry",
        endpoint="http://localhost:4318",
        service_name="mellea-example",
        service_version="1.0.0",
        environment="development",
        enable_traces=True,
        sample_rate=1.0,
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is deep learning?")
    print(f"Result: {result}")


def example_custom_attributes():
    """Example with custom attributes."""
    print("\n=== Custom Attributes Example ===")

    config = TelemetryConfig(
        backend="console",
        custom_attributes={
            "team": "ml-platform",
            "project": "chatbot",
            "environment": "staging",
            "version": "2.1.0",
        },
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain neural networks")
    print(f"Result: {result}")
    print("All metrics include custom attributes")


def example_selective_metrics():
    """Example collecting only specific metrics."""
    print("\n=== Selective Metrics Example ===")

    config = TelemetryConfig(
        backend="console",
        collect_latency_metrics=True,
        collect_token_metrics=False,  # Disable token metrics
        collect_cost_metrics=False,  # Disable cost metrics
        collect_error_metrics=True,
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Describe transformers")
    print(f"Result: {result}")
    print("Only latency and error metrics collected")


def example_custom_buckets():
    """Example with custom histogram buckets."""
    print("\n=== Custom Buckets Example ===")

    config = TelemetryConfig(
        backend="console",
        # Fine-grained latency buckets for fast models
        latency_buckets=[0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0],
        # Custom token buckets
        token_buckets=[1, 10, 50, 100, 500, 1000],
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is NLP?")
    print(f"Result: {result}")


def example_production_config():
    """Example production configuration."""
    print("\n=== Production Configuration Example ===")

    config = TelemetryConfig(
        backend="prometheus",
        prometheus_port=8000,
        service_name="llm-api",
        service_version="1.0.0",
        environment="production",
        collect_latency_metrics=True,
        collect_token_metrics=True,
        collect_cost_metrics=True,
        collect_error_metrics=True,
        export_interval=60.0,
        custom_attributes={
            "region": "us-east-1",
            "cluster": "prod-cluster-1",
            "team": "ml-platform",
        },
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_text, prompt="Explain the attention mechanism in detail"
    )
    print(f"Result: {result}")


def example_development_config():
    """Example development configuration."""
    print("\n=== Development Configuration Example ===")

    config = TelemetryConfig(
        backend="console",
        service_name="mellea-dev",
        environment="development",
        collect_latency_metrics=True,
        collect_token_metrics=True,
        collect_error_metrics=True,
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is a neural network?")
    print(f"Result: {result}")


def example_cost_tracking():
    """Example focused on cost tracking."""
    print("\n=== Cost Tracking Example ===")

    config = TelemetryConfig(
        backend="console",
        collect_cost_metrics=True,
        collect_token_metrics=True,
        custom_attributes={
            "cost_center": "engineering",
            "project": "chatbot-v2",
            "budget": "q1-2024",
        },
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result: {result}")
    print("Cost metrics tracked with budget attribution")


def example_sla_monitoring():
    """Example for SLA monitoring."""
    print("\n=== SLA Monitoring Example ===")

    config = TelemetryConfig(
        backend="prometheus",
        prometheus_port=8000,
        collect_latency_metrics=True,
        # SLA thresholds as buckets
        latency_buckets=[0.1, 0.5, 1.0, 2.0, 5.0],
        custom_attributes={"sla_tier": "premium", "customer": "enterprise-client"},
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Analyze this text")
    print(f"Result: {result}")


def example_multiple_requests():
    """Example showing metrics across multiple requests."""
    print("\n=== Multiple Requests Example ===")

    config = TelemetryConfig(
        backend="console",
        collect_latency_metrics=True,
        collect_token_metrics=True,
        collect_error_metrics=True,
    )
    plugin = TelemetryCollectorPlugin(config)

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

    # Show final stats
    stats = plugin.get_stats()
    print("\n=== Final Statistics ===")
    for key, value in stats.items():
        print(f"{key}: {value}")


def example_comprehensive():
    """Comprehensive example with all features."""
    print("\n=== Comprehensive Telemetry Example ===")

    config = TelemetryConfig(
        enabled=True,
        backend="console",
        service_name="mellea-comprehensive",
        service_version="1.0.0",
        environment="development",
        collect_system_metrics=False,
        collect_model_metrics=True,
        collect_latency_metrics=True,
        collect_token_metrics=True,
        collect_cost_metrics=True,
        collect_error_metrics=True,
        latency_buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0],
        token_buckets=[10, 50, 100, 500, 1000, 5000, 10000],
        enable_traces=False,
        enable_logs=False,
        sample_rate=1.0,
        custom_attributes={
            "team": "ml-platform",
            "project": "demo",
            "environment": "dev",
        },
        metric_prefix="mellea",
    )
    plugin = TelemetryCollectorPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain the transformer architecture")
    print(f"Result: {result}")

    # Show comprehensive stats
    stats = plugin.get_stats()
    print("\n=== Telemetry Statistics ===")
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    # Run all examples
    example_console_backend()
    example_prometheus_backend()
    example_opentelemetry_backend()
    example_custom_attributes()
    example_selective_metrics()
    example_custom_buckets()
    example_production_config()
    example_development_config()
    example_cost_tracking()
    example_sla_monitoring()
    example_multiple_requests()
    example_comprehensive()

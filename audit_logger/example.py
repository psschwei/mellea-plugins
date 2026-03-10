"""Example usage of the audit logger plugin."""

import logging

from audit_logger import AuditLoggerConfig, AuditLoggerPlugin
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend

# Configure logging to see audit logs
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


def example_basic_json_logging():
    """Basic example with JSON format logging."""
    print("\n=== Basic JSON Logging Example ===")

    config = AuditLoggerConfig(
        output_format="json", log_file="audit_basic.log", log_to_stdout=True
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Tell me about AI")
    print(f"Result: {result}")

    # Show stats
    stats = plugin.get_stats()
    print(f"\nStats: {stats}")


def example_pii_redaction():
    """Example with PII redaction enabled."""
    print("\n=== PII Redaction Example ===")

    config = AuditLoggerConfig(
        output_format="json",
        log_file="audit_pii.log",
        redact_pii=True,
        pii_patterns=[
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
            r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",  # Credit card
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email
            r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",  # Phone
        ],
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # This prompt contains PII that will be redacted in logs
    result = session.run(
        generate_text, prompt="My email is john@example.com and phone is 555-123-4567"
    )
    print(f"Result: {result}")
    print("Check audit_pii.log - PII should be redacted as [REDACTED]")


def example_text_format():
    """Example with text format logging."""
    print("\n=== Text Format Logging Example ===")

    config = AuditLoggerConfig(
        output_format="text", log_file="audit_text.log", log_to_stdout=True
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result: {result}")


def example_structured_format():
    """Example with structured format logging."""
    print("\n=== Structured Format Logging Example ===")

    config = AuditLoggerConfig(
        output_format="structured", log_file="audit_structured.log", log_to_stdout=True
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is deep learning?")
    print(f"Result: {result}")


def example_selective_hooks():
    """Example logging only specific hooks."""
    print("\n=== Selective Hook Logging Example ===")

    config = AuditLoggerConfig(
        output_format="json",
        log_file="audit_selective.log",
        hooks_to_log=[
            "generation_pre_call",
            "generation_post_call",
            "component_post_error",
        ],
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain neural networks")
    print(f"Result: {result}")
    print("Only generation and error hooks are logged")


def example_skip_hooks():
    """Example skipping specific hooks."""
    print("\n=== Skip Hooks Example ===")

    config = AuditLoggerConfig(
        output_format="json",
        log_file="audit_skip.log",
        hooks_to_skip=["sampling_loop_start", "sampling_loop_end"],
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Describe transformers")
    print(f"Result: {result}")
    print("Sampling loop hooks are skipped")


def example_performance_monitoring():
    """Example focused on performance metrics."""
    print("\n=== Performance Monitoring Example ===")

    config = AuditLoggerConfig(
        output_format="json",
        log_file="audit_performance.log",
        log_performance_metrics=True,
        log_inputs=False,  # Reduce noise
        log_outputs=False,  # Reduce noise
        log_metadata=True,
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is NLP?")
    print(f"Result: {result}")
    print("Check audit_performance.log for latency metrics")


def example_compliance_logging():
    """Example for compliance (SOC 2, GDPR)."""
    print("\n=== Compliance Logging Example ===")

    config = AuditLoggerConfig(
        output_format="json",
        log_file="audit_compliance.log",
        redact_pii=True,
        include_timestamps=True,
        include_correlation_ids=True,
        include_stack_traces=True,
        log_level="INFO",
        structured_fields={
            "environment": "production",
            "service": "llm-api",
            "version": "1.0.0",
        },
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_text, prompt="Explain the attention mechanism in detail"
    )
    print(f"Result: {result}")
    print("Compliance-ready log written to audit_compliance.log")


def example_debug_logging():
    """Example with debug level logging."""
    print("\n=== Debug Logging Example ===")

    config = AuditLoggerConfig(
        log_level="DEBUG",
        output_format="text",
        log_to_stdout=True,
        max_input_length=0,  # No truncation
        max_output_length=0,  # No truncation
        include_stack_traces=True,
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is a neural network?")
    print(f"Result: {result}")


def example_truncation():
    """Example with input/output truncation."""
    print("\n=== Truncation Example ===")

    config = AuditLoggerConfig(
        output_format="json",
        log_file="audit_truncated.log",
        max_input_length=50,  # Truncate after 50 chars
        max_output_length=50,
        truncate_marker="... [truncated]",
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    long_prompt = "Explain in great detail " * 10  # Long prompt
    result = session.run(generate_text, prompt=long_prompt)
    print(f"Result: {result[:100]}...")
    print("Check audit_truncated.log - long inputs/outputs are truncated")


def example_correlation_tracking():
    """Example demonstrating correlation ID tracking."""
    print("\n=== Correlation ID Tracking Example ===")

    config = AuditLoggerConfig(
        output_format="json",
        log_file="audit_correlation.log",
        include_correlation_ids=True,
        log_to_stdout=True,
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Multiple requests - each gets unique correlation ID
    for i in range(3):
        _ = session.run(generate_text, prompt=f"Request {i + 1}")
        print(f"Request {i + 1} completed")

    print("Check audit_correlation.log - each request has unique correlation_id")


def example_comprehensive():
    """Comprehensive example with all features."""
    print("\n=== Comprehensive Audit Logging Example ===")

    config = AuditLoggerConfig(
        enabled=True,
        log_level="INFO",
        output_format="json",
        log_file="audit_comprehensive.log",
        log_to_stdout=True,
        include_timestamps=True,
        include_correlation_ids=True,
        redact_pii=True,
        log_inputs=True,
        log_outputs=True,
        log_errors=True,
        log_metadata=True,
        max_input_length=1000,
        max_output_length=1000,
        include_stack_traces=True,
        log_performance_metrics=True,
        structured_fields={
            "environment": "development",
            "service": "mellea-example",
            "version": "1.0.0",
        },
    )
    plugin = AuditLoggerPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="Explain the transformer architecture")
    print(f"Result: {result}")

    # Show comprehensive stats
    stats = plugin.get_stats()
    print("\n=== Audit Logger Statistics ===")
    for key, value in stats.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    # Run all examples
    example_basic_json_logging()
    example_pii_redaction()
    example_text_format()
    example_structured_format()
    example_selective_hooks()
    example_skip_hooks()
    example_performance_monitoring()
    example_compliance_logging()
    example_debug_logging()
    example_truncation()
    example_correlation_tracking()
    example_comprehensive()

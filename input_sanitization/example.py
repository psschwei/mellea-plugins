"""Example usage of the input sanitization plugin."""

import logging

from input_sanitization import InputSanitizationConfig, InputSanitizationPlugin
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend

# Configure logging to see sanitization warnings
logging.basicConfig(level=logging.INFO)


@generative
def greet(name: str) -> str:
    """Generate a greeting for the given name.

    Args:
        name: The name to greet

    Returns:
        A friendly greeting

    Examples:
        >>> greet("Alice")
        "Hello Alice! How are you today?"
    """


def example_basic_sanitization():
    """Basic example with HTML stripping."""
    print("\n=== Basic Sanitization Example ===")

    config = InputSanitizationConfig(strip_html=True, mode="warn")
    plugin = InputSanitizationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # This input contains HTML tags that will be stripped
    malicious_input = "<script>alert('xss')</script>Alice<b>Bold</b>"
    print(f"Input: {malicious_input}")

    result = session.run(greet, name=malicious_input)
    print(f"Result: {result}")


def example_sql_injection_prevention():
    """Example preventing SQL injection patterns."""
    print("\n=== SQL Injection Prevention Example ===")

    config = InputSanitizationConfig(prevent_sql_injection=True, mode="warn")
    plugin = InputSanitizationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # This input contains SQL injection pattern
    sql_injection = "Alice'; DROP TABLE users; --"
    print(f"Input: {sql_injection}")

    result = session.run(greet, name=sql_injection)
    print(f"Result: {result}")


def example_command_injection_prevention():
    """Example preventing command injection patterns."""
    print("\n=== Command Injection Prevention Example ===")

    config = InputSanitizationConfig(prevent_command_injection=True, mode="warn")
    plugin = InputSanitizationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # This input contains command injection pattern
    cmd_injection = "Alice; rm -rf /"
    print(f"Input: {cmd_injection}")

    result = session.run(greet, name=cmd_injection)
    print(f"Result: {result}")


def example_length_limiting():
    """Example with length limiting."""
    print("\n=== Length Limiting Example ===")

    config = InputSanitizationConfig(
        max_length=50, truncate_on_exceed=True, mode="warn"
    )
    plugin = InputSanitizationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # This input is too long and will be truncated
    long_input = "A" * 100
    print(f"Input length: {len(long_input)}")

    result = session.run(greet, name=long_input)
    print(f"Result: {result}")


def example_strict_mode():
    """Example with strict mode that raises errors."""
    print("\n=== Strict Mode Example ===")

    config = InputSanitizationConfig(prevent_sql_injection=True, mode="strict")
    plugin = InputSanitizationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    try:
        # This will raise an error in strict mode
        sql_injection = "Alice'; DROP TABLE users; --"
        print(f"Input: {sql_injection}")
        result = session.run(greet, name=sql_injection)
        print(f"Result: {result}")
    except Exception as e:
        print(f"Error (expected): {e}")


def example_comprehensive():
    """Comprehensive example with all features enabled."""
    print("\n=== Comprehensive Sanitization Example ===")

    config = InputSanitizationConfig(
        strip_html=True,
        prevent_sql_injection=True,
        prevent_command_injection=True,
        normalize_unicode=True,
        max_length=100,
        truncate_on_exceed=True,
        strip_control_chars=True,
        mode="warn",
    )
    plugin = InputSanitizationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Complex malicious input
    malicious = "<script>alert('xss')</script>Alice'; DROP TABLE users; --\x00\x01"
    print(f"Input: {malicious!r}")

    result = session.run(greet, name=malicious)
    print(f"Result: {result}")


if __name__ == "__main__":
    # Run all examples
    example_basic_sanitization()
    example_sql_injection_prevention()
    example_command_injection_prevention()
    example_length_limiting()
    example_strict_mode()
    example_comprehensive()

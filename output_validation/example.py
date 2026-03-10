"""Example usage of the output validation plugin."""

import logging

from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from output_validation import OutputValidationConfig, OutputValidationPlugin

# Configure logging to see validation warnings
logging.basicConfig(level=logging.INFO)


@generative
def generate_response(prompt: str) -> str:
    """Generate a response to the given prompt.

    Args:
        prompt: The input prompt

    Returns:
        A generated response

    Examples:
        >>> generate_response("Tell me about AI")
        "AI is a field of computer science..."
    """


def example_basic_validation():
    """Basic example with toxicity and PII checking."""
    print("\n=== Basic Validation Example ===")

    config = OutputValidationConfig(check_toxicity=True, check_pii=True, mode="warn")
    plugin = OutputValidationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_response, prompt="Tell me about artificial intelligence"
    )
    print(f"Result: {result}")


def example_blocked_terms():
    """Example with blocked terms."""
    print("\n=== Blocked Terms Example ===")

    config = OutputValidationConfig(
        blocked_terms=["confidential", "secret", "internal"], mode="warn"
    )
    plugin = OutputValidationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_response, prompt="Tell me about data security")
    print(f"Result: {result}")


def example_length_limiting():
    """Example with length limiting."""
    print("\n=== Length Limiting Example ===")

    config = OutputValidationConfig(
        max_length=100, truncate_on_exceed=True, mode="warn"
    )
    plugin = OutputValidationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_response, prompt="Write a long essay about machine learning"
    )
    print(f"Result length: {len(result)}")
    print(f"Result: {result}")


def example_strict_mode():
    """Example with strict mode that raises errors."""
    print("\n=== Strict Mode Example ===")

    config = OutputValidationConfig(
        check_toxicity=True,
        toxicity_threshold=0.3,  # Low threshold for demo
        mode="strict",
    )
    plugin = OutputValidationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    try:
        result = session.run(generate_response, prompt="Tell me about cybersecurity")
        print(f"Result: {result}")
    except Exception as e:
        print(f"Validation error (may occur): {e}")


def example_citation_requirement():
    """Example requiring citations in outputs."""
    print("\n=== Citation Requirement Example ===")

    config = OutputValidationConfig(require_citations=True, mode="warn")
    plugin = OutputValidationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_response, prompt="Explain quantum computing with citations and sources"
    )
    print(f"Result: {result}")


def example_custom_validator():
    """Example with custom validation function."""
    print("\n=== Custom Validator Example ===")

    def no_questions(text: str) -> None:
        """Custom validator that rejects outputs containing questions."""
        if "?" in text:
            raise ValueError("Output should not contain questions")

    config = OutputValidationConfig(custom_validators=[no_questions], mode="warn")
    plugin = OutputValidationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_response, prompt="Explain neural networks")
    print(f"Result: {result}")


def example_comprehensive():
    """Comprehensive example with all features enabled."""
    print("\n=== Comprehensive Validation Example ===")

    config = OutputValidationConfig(
        check_toxicity=True,
        toxicity_threshold=0.7,
        check_pii=True,
        blocked_terms=["password", "secret"],
        max_length=500,
        truncate_on_exceed=True,
        mode="warn",
    )
    plugin = OutputValidationPlugin(config)

    backend = OllamaModelBackend(model="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(
        generate_response, prompt="Explain best practices for API security"
    )
    print(f"Result: {result}")


if __name__ == "__main__":
    # Run all examples
    example_basic_validation()
    example_blocked_terms()
    example_length_limiting()
    example_strict_mode()
    example_citation_requirement()
    example_custom_validator()
    example_comprehensive()

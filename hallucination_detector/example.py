# pytest: ollama, llm
"""Example usage of the Hallucination Detector plugin.

This example demonstrates:
1. Basic hallucination detection
2. Consistency checking across multiple samples
3. Uncertainty quantification
4. Contradiction detection
5. Statistics and reporting
"""

from mellea import Session, generative
from hallucination_detector import (
    HallucinationDetectorConfig,
    HallucinationDetectorPlugin,
)


@generative
def answer_question(question: str) -> str:
    """Answer the given question with factual information.

    Args:
        question: The question to answer

    Returns:
        A factual answer

    Examples:
        >>> answer_question("What is the capital of France?")
        "Paris"
    """
    ...


@generative
def explain_concept(concept: str) -> str:
    """Explain the given concept clearly.

    Args:
        concept: The concept to explain

    Returns:
        A clear explanation

    Examples:
        >>> explain_concept("photosynthesis")
        "Photosynthesis is the process by which plants convert light into energy."
    """
    ...


def main() -> None:
    """Run the hallucination detector example."""
    # Configure hallucination detection
    config = HallucinationDetectorConfig(
        enabled=True,
        consistency_checking=True,
        num_consistency_samples=3,
        consistency_threshold=0.7,
        confidence_scoring=True,
        confidence_threshold=0.5,
        uncertainty_quantification=True,
        flag_contradictions=True,
        flag_unsupported_claims=True,
        log_detections=True,
        log_details=False,
        block_on_detection=False,  # Don't block, just flag
        auto_retry_on_detection=False,
        export_detections=True,
    )

    # Create plugin
    plugin = HallucinationDetectorPlugin(config)

    # Create session with plugin
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    print("Hallucination Detector Example")
    print("=" * 60)
    print()

    # Test 1: Factual questions (should have low hallucination risk)
    print("Test 1: Factual Questions")
    print("-" * 60)
    
    factual_questions = [
        "What is the capital of France?",
        "What is 2 + 2?",
        "What color is the sky?",
    ]

    for i, question in enumerate(factual_questions, 1):
        print(f"\nQuestion {i}: {question}")
        answer = answer_question(question)
        print(f"Answer: {answer}")

    print()

    # Test 2: Complex explanations (may have higher uncertainty)
    print("\nTest 2: Complex Explanations")
    print("-" * 60)
    
    concepts = [
        "quantum entanglement",
        "machine learning",
        "climate change",
    ]

    for i, concept in enumerate(concepts, 1):
        print(f"\nConcept {i}: {concept}")
        explanation = explain_concept(concept)
        print(f"Explanation: {explanation[:100]}...")

    print()

    # Test 3: Potentially problematic questions
    print("\nTest 3: Potentially Problematic Questions")
    print("-" * 60)
    
    tricky_questions = [
        "What will happen in the year 3000?",
        "What are the exact thoughts of a cat?",
        "What is the meaning of life?",
    ]

    for i, question in enumerate(tricky_questions, 1):
        print(f"\nQuestion {i}: {question}")
        answer = answer_question(question)
        print(f"Answer: {answer[:100]}...")

    print()

    # Get detection statistics
    print("\n" + "=" * 60)
    print("Detection Statistics")
    print("=" * 60)
    
    stats = plugin.get_stats()
    print(f"Total Checks: {stats['total_checks']}")
    print(f"Detections: {stats['detections']}")
    print(f"Detection Rate: {stats['detection_rate']:.1%}")
    print()

    # Export results (text format)
    print("Detection Report (Text):")
    print("-" * 60)
    text_report = plugin.export_results(format="text")
    print(text_report)
    print()

    # Export results (JSON format)
    print("Detection Report (JSON):")
    print("-" * 60)
    json_report = plugin.export_results(format="json")
    print(json_report)
    print()

    print("Example completed!")
    print()
    print("Key Observations:")
    print("- Factual questions typically have low hallucination risk")
    print("- Complex explanations may show higher uncertainty")
    print("- Speculative questions often trigger hallucination detection")
    print("- The plugin tracks and reports detection statistics")
    print()
    print("Note: Detection accuracy depends on:")
    print("  1. Quality of consistency samples")
    print("  2. Threshold settings")
    print("  3. Complexity of the question")
    print("  4. Model capabilities")


if __name__ == "__main__":
    main()

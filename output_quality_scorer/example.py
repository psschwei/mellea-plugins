# pytest: ollama, llm
"""Example usage of the Output Quality Scorer plugin.

This example demonstrates:
1. Basic quality scoring with heuristics
2. Quality threshold enforcement
3. Low-quality detection and flagging
4. Quality trend tracking
5. Statistics and reporting
"""

from mellea import Session, generative
from output_quality_scorer import (
    OutputQualityScorerConfig,
    OutputQualityScorerPlugin,
    ScoringMethod,
)


@generative
def answer_question(question: str) -> str:
    """Answer the given question clearly and accurately.

    Args:
        question: The question to answer

    Returns:
        A clear, accurate answer

    Examples:
        >>> answer_question("What is the capital of France?")
        "Paris"
    """
    ...


@generative
def write_summary(text: str) -> str:
    """Write a concise summary of the given text.

    Args:
        text: The text to summarize

    Returns:
        A concise summary

    Examples:
        >>> write_summary("Long article about climate change...")
        "Climate change is a pressing global issue..."
    """
    ...


def main() -> None:
    """Run the output quality scorer example."""
    # Configure quality scoring
    config = OutputQualityScorerConfig(
        enabled=True,
        scoring_method=ScoringMethod.HEURISTIC,
        min_quality_threshold=0.5,
        flag_low_quality=True,
        block_low_quality=False,  # Don't block, just flag
        track_quality_trends=True,
        heuristic_checks=[
            "length",
            "completeness",
            "formatting",
            "repetition",
        ],
        log_scores=True,
        log_details=False,
    )

    # Create plugin
    plugin = OutputQualityScorerPlugin(config)

    # Create session with plugin
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    print("Output Quality Scorer Example")
    print("=" * 60)
    print()

    # Test 1: Good quality responses (factual questions)
    print("Test 1: High-Quality Responses")
    print("-" * 60)
    
    good_questions = [
        "What is the capital of France?",
        "What is 2 + 2?",
        "Who wrote Romeo and Juliet?",
    ]

    for i, question in enumerate(good_questions, 1):
        print(f"\nQuestion {i}: {question}")
        answer = answer_question(question)
        print(f"Answer: {answer}")

    print()

    # Test 2: Potentially lower quality (complex questions)
    print("\nTest 2: Complex Questions")
    print("-" * 60)
    
    complex_questions = [
        "Explain quantum mechanics in simple terms.",
        "What are the implications of artificial intelligence?",
        "How does climate change affect biodiversity?",
    ]

    for i, question in enumerate(complex_questions, 1):
        print(f"\nQuestion {i}: {question}")
        answer = answer_question(question)
        print(f"Answer: {answer[:100]}...")

    print()

    # Test 3: Summaries (test completeness and coherence)
    print("\nTest 3: Text Summaries")
    print("-" * 60)
    
    texts = [
        "Artificial intelligence is transforming industries worldwide. "
        "Machine learning algorithms can now perform tasks that once required "
        "human intelligence. This technology has applications in healthcare, "
        "finance, transportation, and many other fields.",
        
        "Climate change poses significant challenges for humanity. "
        "Rising temperatures, extreme weather events, and sea level rise "
        "threaten ecosystems and human societies. Urgent action is needed "
        "to reduce greenhouse gas emissions and adapt to changing conditions.",
    ]

    for i, text in enumerate(texts, 1):
        print(f"\nText {i}: {text[:50]}...")
        summary = write_summary(text)
        print(f"Summary: {summary}")

    print()

    # Get quality statistics
    print("\n" + "=" * 60)
    print("Quality Statistics")
    print("=" * 60)
    
    stats = plugin.get_stats()
    print(f"Total Scores: {stats['total_scores']}")
    print(f"Low Quality Count: {stats['low_quality_count']}")
    print(f"Low Quality Rate: {stats['low_quality_rate']:.1%}")
    print(f"Average Score: {stats['average_score']:.3f}")
    print()

    # Get quality trend
    print("Quality Trend (Recent Scores):")
    print("-" * 60)
    trend = plugin.get_quality_trend()
    if trend:
        print(f"Scores: {[f'{s:.2f}' for s in trend[-10:]]}")
        recent_avg = sum(trend[-10:]) / min(10, len(trend))
        print(f"Recent Average (last 10): {recent_avg:.3f}")
    print()

    # Export results (text format)
    print("Quality Report (Text):")
    print("-" * 60)
    text_report = plugin.export_results(format="text")
    print(text_report)
    print()

    # Export results (JSON format)
    print("Quality Report (JSON):")
    print("-" * 60)
    json_report = plugin.export_results(format="json")
    print(json_report)
    print()

    # Export results (CSV format - first few rows)
    print("Quality Report (CSV - first 5 rows):")
    print("-" * 60)
    csv_report = plugin.export_results(format="csv")
    csv_lines = csv_report.split("\n")
    for line in csv_lines[:6]:  # Header + 5 rows
        print(line)
    print(f"... ({len(csv_lines) - 1} total rows)")
    print()

    print("Example completed!")
    print()
    print("Key Observations:")
    print("- Simple factual questions typically score high")
    print("- Complex questions may have lower scores")
    print("- Completeness and coherence are important factors")
    print("- Quality trends help identify patterns over time")
    print()
    print("Quality Scoring Factors:")
    print("  • Length: Response should be appropriate length")
    print("  • Completeness: Response should be complete")
    print("  • Formatting: Proper capitalization and punctuation")
    print("  • Repetition: Avoid excessive repetition")
    print("  • Relevance: Response should be relevant to prompt")
    print("  • Coherence: Response should be coherent and logical")


if __name__ == "__main__":
    main()

# pytest: ollama, llm
"""Example usage of the A/B Testing Framework plugin.

This example demonstrates:
1. Setting up an A/B test between two models
2. Traffic splitting strategies
3. Automatic result tracking
4. Statistical analysis
5. Winner determination
"""

from mellea import Session, generative
from ab_testing_framework import (
    ABTestConfig,
    ABTestingPlugin,
    TrafficSplitStrategy,
)


@generative
def summarize_text(text: str) -> str:
    """Summarize the given text in one sentence.

    Args:
        text: The text to summarize

    Returns:
        A one-sentence summary

    Examples:
        >>> summarize_text("The quick brown fox jumps over the lazy dog.")
        "A fox jumps over a dog."
    """
    ...


@generative
def answer_question(question: str) -> str:
    """Answer the given question concisely.

    Args:
        question: The question to answer

    Returns:
        A concise answer

    Examples:
        >>> answer_question("What is the capital of France?")
        "Paris"
    """
    ...


def main() -> None:
    """Run the A/B testing example."""
    # Configure A/B test
    config = ABTestConfig(
        test_name="llama_1b_vs_3b",
        variant_a_model="ollama/llama3.2:1b",  # Smaller, faster model
        variant_b_model="ollama/llama3.2:3b",  # Larger, potentially better model
        traffic_split_strategy=TrafficSplitStrategy.EQUAL,
        variant_a_weight=0.5,
        variant_b_weight=0.5,
        min_sample_size=10,
        confidence_level=0.95,
        track_cost_comparison=True,
        track_latency_comparison=True,
        auto_winner_selection=True,
        winner_selection_threshold=0.05,
        log_variant_assignments=True,
        export_results=True,
        export_format="text",
    )

    # Create plugin
    plugin = ABTestingPlugin(config)

    # Create session with plugin
    session = Session(
        backend="ollama/llama3.2:1b",  # Default backend (will be overridden)
        plugins=[plugin],
    )

    print("A/B Testing Framework Example")
    print("=" * 60)
    print(f"Test: {config.test_name}")
    print(f"Variant A: {config.variant_a_model}")
    print(f"Variant B: {config.variant_b_model}")
    print(f"Traffic Split: {config.variant_a_weight:.0%} / {config.variant_b_weight:.0%}")
    print()

    # Run multiple requests to generate test data
    print("Running test requests...")
    print("-" * 60)

    texts = [
        "Artificial intelligence is transforming industries worldwide.",
        "Climate change poses significant challenges for humanity.",
        "The internet has revolutionized global communication.",
        "Renewable energy sources are becoming more cost-effective.",
        "Space exploration continues to push technological boundaries.",
    ]

    for i, text in enumerate(texts, 1):
        print(f"\nRequest {i}: Summarizing...")
        summary = summarize_text(text)
        print(f"  Input: {text[:50]}...")
        print(f"  Summary: {summary}")

    questions = [
        "What is machine learning?",
        "How does photosynthesis work?",
        "What causes earthquakes?",
        "Why is the sky blue?",
        "What is quantum computing?",
    ]

    for i, question in enumerate(questions, 1):
        print(f"\nRequest {i + len(texts)}: Answering question...")
        answer = answer_question(question)
        print(f"  Question: {question}")
        print(f"  Answer: {answer}")

    print("\n" + "=" * 60)
    print("Test Complete - Analyzing Results")
    print("=" * 60)
    print()

    # Get current results
    results = plugin.get_results()

    # Display sample sizes
    print("Sample Sizes:")
    print(f"  Variant A: {results['sample_sizes']['A']} requests")
    print(f"  Variant B: {results['sample_sizes']['B']} requests")
    print()

    # Display latency comparison
    if "latency" in results:
        lat = results["latency"]
        print("Latency Comparison:")
        print(f"  Variant A: {lat['A']['mean']:.3f}s")
        print(f"  Variant B: {lat['B']['mean']:.3f}s")
        print(f"  Difference: {lat['difference']:.3f}s ({lat['percent_change']:+.1f}%)")
        
        if lat['difference'] < 0:
            print(f"  → Variant A is {abs(lat['percent_change']):.1f}% faster")
        else:
            print(f"  → Variant B is {abs(lat['percent_change']):.1f}% faster")
        print()

    # Display cost comparison
    if "cost" in results:
        cost = results["cost"]
        print("Cost Comparison:")
        print(f"  Variant A: ${cost['A']['mean']:.6f} per request")
        print(f"  Variant B: ${cost['B']['mean']:.6f} per request")
        print(f"  Difference: ${cost['difference']:.6f} ({cost['percent_change']:+.1f}%)")
        
        if cost['difference'] < 0:
            print(f"  → Variant A is {abs(cost['percent_change']):.1f}% cheaper")
        else:
            print(f"  → Variant B is {abs(cost['percent_change']):.1f}% cheaper")
        print()

    # Display statistical significance
    if "statistical_significance" in results:
        sig = results["statistical_significance"]
        print("Statistical Significance:")
        print(f"  P-value: {sig['p_value']:.4f}")
        print(f"  Significant: {'Yes ✅' if sig['significant'] else 'No ❌'}")
        print(f"  Confidence Level: {sig['confidence_level']:.0%}")
        print()

    # Display winner if determined
    winner_info = plugin.get_winner()
    if winner_info:
        variant, confidence = winner_info
        winning_model = (
            config.variant_a_model if variant == "A" else config.variant_b_model
        )
        print("Winner Determined:")
        print(f"  🏆 Variant {variant}: {winning_model}")
        print(f"  Confidence: {confidence:.1%}")
        print()
    else:
        print("Winner: Not yet determined (need more samples)")
        print(f"  Minimum samples required: {config.min_sample_size}")
        print()

    # Export full report
    print("Full Report:")
    print("-" * 60)
    text_report = plugin.export_results(format="text")
    print(text_report)
    print()

    # Export JSON report
    print("\nJSON Export:")
    print("-" * 60)
    json_report = plugin.export_results(format="json")
    print(json_report)
    print()

    # Export CSV report
    print("\nCSV Export (first 5 rows):")
    print("-" * 60)
    csv_report = plugin.export_results(format="csv")
    csv_lines = csv_report.split("\n")
    for line in csv_lines[:6]:  # Header + 5 rows
        print(line)
    print(f"... ({len(csv_lines) - 1} total rows)")
    print()

    print("Example completed!")
    print()
    print("Key Takeaways:")
    print("- The plugin automatically splits traffic between variants")
    print("- Results are tracked and analyzed in real-time")
    print("- Statistical significance is calculated automatically")
    print("- Winner can be determined based on configurable criteria")
    print("- Multiple export formats are supported (JSON, CSV, text)")


if __name__ == "__main__":
    main()

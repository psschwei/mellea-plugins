"""Example usage of the Generative Slot Profiler plugin.

This example demonstrates how to use the profiler to track performance
of generative functions including latency, token usage, and costs.
"""

# pytest: ollama, llm

from mellea import MelleaSession
from generative_slot_profiler import GenerativeSlotProfilerPlugin, ProfilerConfig


def main() -> None:
    """Run the profiler example."""
    # Configure profiler
    config = ProfilerConfig(
        track_latency=True,
        track_token_usage=True,
        track_success_rate=True,
        track_cost=True,
        output_format="table",
        report_on_cleanup=True,
        include_model_breakdown=True,
        sort_by="calls",
    )

    # Create plugin and session
    plugin = GenerativeSlotProfilerPlugin(config)
    session = MelleaSession(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Define some generative functions
    @session.generative
    def summarize_text(text: str) -> str:
        """Summarize the given text in one sentence."""
        ...

    @session.generative
    def analyze_sentiment(text: str) -> str:
        """Analyze the sentiment of the text. Return: positive, negative, or neutral."""
        ...

    @session.generative
    def extract_keywords(text: str) -> str:
        """Extract 3-5 key words or phrases from the text."""
        ...

    # Test data
    texts = [
        "This is an amazing product! I love it so much.",
        "The service was terrible and the food was cold.",
        "It's okay, nothing special but not bad either.",
        "Artificial intelligence is transforming how we work and live.",
        "The quick brown fox jumps over the lazy dog.",
    ]

    print("Running profiler example...")
    print("=" * 60)

    # Call functions multiple times
    for i, text in enumerate(texts, 1):
        print(f"\nProcessing text {i}/{len(texts)}...")

        # Summarize
        summary = summarize_text(text)
        print(f"  Summary: {summary}")

        # Analyze sentiment
        sentiment = analyze_sentiment(text)
        print(f"  Sentiment: {sentiment}")

        # Extract keywords (only for longer texts)
        if len(text.split()) > 5:
            keywords = extract_keywords(text)
            print(f"  Keywords: {keywords}")

    # Get intermediate report
    print("\n" + "=" * 60)
    print("INTERMEDIATE REPORT")
    print("=" * 60)
    report = plugin.get_report()
    print(report)

    # Call some functions again to show updated stats
    print("\n" + "=" * 60)
    print("Running additional calls...")
    print("=" * 60)

    for text in texts[:2]:
        summarize_text(text)
        analyze_sentiment(text)

    # Get final report in different formats
    print("\n" + "=" * 60)
    print("FINAL REPORT (Table Format)")
    print("=" * 60)
    print(plugin.get_report(format="table"))

    print("\n" + "=" * 60)
    print("FINAL REPORT (Text Format)")
    print("=" * 60)
    print(plugin.get_report(format="text"))

    print("\n" + "=" * 60)
    print("FINAL REPORT (JSON Format)")
    print("=" * 60)
    print(plugin.get_report(format="json"))

    # Get profiler stats
    print("\n" + "=" * 60)
    print("PROFILER STATISTICS")
    print("=" * 60)
    stats = plugin.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")

    print("\n" + "=" * 60)
    print("Example completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()

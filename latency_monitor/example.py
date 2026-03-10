# pytest: ollama, llm
"""Example usage of the Latency Monitor plugin.

This example demonstrates:
1. Basic latency monitoring
2. SLA threshold configuration
3. Alert on slow requests
4. Percentile tracking
5. Report generation
"""

from mellea import Session, generative
from latency_monitor import LatencyMonitorConfig, LatencyMonitorPlugin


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
def generate_story(topic: str) -> str:
    """Generate a short story about the given topic.

    Args:
        topic: The topic for the story

    Returns:
        A short story (2-3 sentences)

    Examples:
        >>> generate_story("space exploration")
        "The astronaut gazed at Earth from the space station..."
    """
    ...


def main() -> None:
    """Run the latency monitor example."""
    # Configure latency monitoring
    config = LatencyMonitorConfig(
        enabled=True,
        latency_threshold=3.0,  # Alert if any request takes > 3 seconds
        sla_p95_threshold=2.0,  # P95 should be under 2 seconds
        sla_p99_threshold=4.0,  # P99 should be under 4 seconds
        alert_on_threshold=True,
        alert_on_sla_violation=True,
        track_by_component=True,
        log_slow_requests=True,
        report_on_cleanup=True,
    )

    # Create plugin
    plugin = LatencyMonitorPlugin(config)

    # Create session with plugin
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    print("Latency Monitor Example")
    print("=" * 50)
    print()

    # Make several requests to generate latency data
    print("Making requests to generate latency data...")
    print()

    texts = [
        "Artificial intelligence is transforming how we work and live.",
        "Climate change requires immediate global action.",
        "The internet has connected billions of people worldwide.",
    ]

    for i, text in enumerate(texts, 1):
        print(f"Request {i}: Summarizing text...")
        summary = summarize_text(text)
        print(f"  Summary: {summary}")
        print()

    # Generate some stories (potentially slower)
    topics = ["robots", "ocean", "mountains"]
    for i, topic in enumerate(topics, 1):
        print(f"Request {i + len(texts)}: Generating story about {topic}...")
        story = generate_story(topic)
        print(f"  Story: {story}")
        print()

    # Get current statistics
    print("\nCurrent Statistics:")
    print("-" * 50)
    stats = plugin.get_stats()
    print(f"Total Requests: {stats['total_requests']}")
    print(f"Threshold Violations: {stats['threshold_violations']}")
    print(f"SLA Violations: {stats['sla_violations']}")
    print()

    # Get percentiles
    print("Latency Percentiles:")
    print("-" * 50)
    percentiles = plugin.monitor.get_percentiles()
    for p, value in percentiles.items():
        print(f"  P{p}: {value:.3f}s")
    print()

    # Get SLA status
    print("SLA Status:")
    print("-" * 50)
    sla_status = plugin.monitor.get_sla_status()
    p95_status = "✅ Compliant" if sla_status["p95"]["compliant"] else "❌ Violated"
    p99_status = "✅ Compliant" if sla_status["p99"]["compliant"] else "❌ Violated"
    print(
        f"  P95: {sla_status['p95']['value']:.3f}s "
        f"(threshold: {sla_status['p95']['threshold']:.3f}s) {p95_status}"
    )
    print(
        f"  P99: {sla_status['p99']['value']:.3f}s "
        f"(threshold: {sla_status['p99']['threshold']:.3f}s) {p99_status}"
    )
    print()

    # Get breakdown by component
    if config.track_by_component:
        print("Latency by Component:")
        print("-" * 50)
        by_component = plugin.monitor.get_percentiles_by_component()
        for component, percentiles in by_component.items():
            print(f"  {component}:")
            for p, value in percentiles.items():
                print(f"    P{p}: {value:.3f}s")
        print()

    # Generate full report (text format)
    print("Full Report (Text Format):")
    print("-" * 50)
    text_report = plugin.get_report(format="text")
    print(text_report)
    print()

    # Generate JSON report
    print("Full Report (JSON Format):")
    print("-" * 50)
    json_report = plugin.get_report(format="json")
    print(json_report)
    print()

    print("Example completed!")
    print()
    print("Note: The plugin will automatically generate a final report")
    print("      on session cleanup due to report_on_cleanup=True")


if __name__ == "__main__":
    main()

# pytest: ollama, llm
"""Example usage of the Tool Usage Monitor plugin.

This example demonstrates:
1. Basic tool usage tracking
2. Rate limiting per tool
3. Cost attribution
4. Success/failure tracking
5. Dependency analysis
6. Statistics and recommendations
"""

import logging

from mellea import Session, generative

from tool_usage_monitor import ToolUsageMonitorConfig, ToolUsageMonitorPlugin

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Define some example tools
@generative
def search_web(query: str) -> str:
    """Search the web for information.

    Args:
        query: Search query

    Returns:
        Search results

    Examples:
        >>> search_web("Python programming")
        'Results about Python programming...'
    """
    ...


@generative
def analyze_sentiment(text: str) -> str:
    """Analyze sentiment of text.

    Args:
        text: Text to analyze

    Returns:
        Sentiment analysis (positive/negative/neutral)

    Examples:
        >>> analyze_sentiment("I love this!")
        'positive'
    """
    ...


@generative
def summarize_text(text: str, max_length: int = 100) -> str:
    """Summarize text to a maximum length.

    Args:
        text: Text to summarize
        max_length: Maximum length of summary

    Returns:
        Summarized text

    Examples:
        >>> summarize_text("Long text here...", max_length=50)
        'Brief summary...'
    """
    ...


def example_basic_tracking():
    """Example 1: Basic tool usage tracking."""
    print("\n" + "=" * 60)
    print("Example 1: Basic Tool Usage Tracking")
    print("=" * 60)

    # Create config with basic tracking
    config = ToolUsageMonitorConfig(
        track_costs=True,
        track_latency=True,
        track_success_rate=True,
        log_invocations=True,
    )

    # Create plugin
    plugin = ToolUsageMonitorPlugin(config)

    # Create session with plugin
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Use some tools
    print("\nInvoking tools...")
    result1 = session.run(search_web, query="AI news")
    print(f"Search result: {result1[:100]}...")

    result2 = session.run(analyze_sentiment, text="This is amazing!")
    print(f"Sentiment: {result2}")

    result3 = session.run(summarize_text, text="Long article about AI" * 10)
    print(f"Summary: {result3[:100]}...")

    # Get statistics
    print("\nUsage Statistics:")
    stats = plugin.get_stats()
    print(f"Total calls: {stats['total_calls']}")
    print(f"Success rate: {stats['success_rate']:.1%}")
    print(f"Total cost: ${stats['total_cost']:.4f}")

    # Per-tool stats
    print("\nPer-Tool Statistics:")
    for tool_name, tool_stats in stats["tools"].items():
        print(f"\n{tool_name}:")
        print(f"  Calls: {tool_stats['calls']}")
        print(f"  Success rate: {tool_stats['success_rate']:.1%}")
        if "avg_latency" in tool_stats:
            print(f"  Avg latency: {tool_stats['avg_latency']:.3f}s")


def example_rate_limiting():
    """Example 2: Rate limiting per tool."""
    print("\n" + "=" * 60)
    print("Example 2: Rate Limiting")
    print("=" * 60)

    # Create config with rate limits
    config = ToolUsageMonitorConfig(
        enable_rate_limiting=True,
        per_tool_rate_limits={
            "search_web": 5,  # Max 5 calls per minute
            "analyze_sentiment": 10,  # Max 10 calls per minute
        },
        global_rate_limit=20,  # Max 20 total calls per minute
    )

    plugin = ToolUsageMonitorPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Try to exceed rate limit
    print("\nTrying to call search_web 6 times (limit is 5)...")
    for i in range(6):
        try:
            result = session.run(search_web, query=f"Query {i}")
            print(f"Call {i+1}: Success")
        except Exception as e:
            print(f"Call {i+1}: Blocked - {e}")


def example_cost_tracking():
    """Example 3: Cost attribution per tool."""
    print("\n" + "=" * 60)
    print("Example 3: Cost Tracking")
    print("=" * 60)

    # Create config with tool costs
    config = ToolUsageMonitorConfig(
        track_costs=True,
        tool_costs={
            "search_web": 0.05,  # $0.05 per call
            "analyze_sentiment": 0.01,  # $0.01 per call
            "summarize_text": 0.02,  # $0.02 per call
        },
        default_tool_cost=0.001,  # Default for unlisted tools
    )

    plugin = ToolUsageMonitorPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Use tools multiple times
    print("\nInvoking tools with cost tracking...")
    for i in range(3):
        session.run(search_web, query=f"Query {i}")
        session.run(analyze_sentiment, text=f"Text {i}")
        session.run(summarize_text, text=f"Long text {i}")

    # Get cost breakdown
    stats = plugin.get_stats()
    print(f"\nTotal cost: ${stats['total_cost']:.4f}")
    print("\nCost per tool:")
    for tool_name, tool_stats in stats["tools"].items():
        print(f"  {tool_name}: ${tool_stats['cost']:.4f}")


def example_usage_limits():
    """Example 4: Usage limits per tool and session."""
    print("\n" + "=" * 60)
    print("Example 4: Usage Limits")
    print("=" * 60)

    # Create config with usage limits
    config = ToolUsageMonitorConfig(
        enable_usage_limits=True,
        max_calls_per_session=10,  # Max 10 total calls
        per_tool_limits={
            "search_web": 3,  # Max 3 calls per session
        },
    )

    plugin = ToolUsageMonitorPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Try to exceed limits
    print("\nTrying to call search_web 4 times (limit is 3)...")
    for i in range(4):
        try:
            result = session.run(search_web, query=f"Query {i}")
            print(f"Call {i+1}: Success")
        except Exception as e:
            print(f"Call {i+1}: Blocked - {e}")


def example_recommendations():
    """Example 5: Get optimization recommendations."""
    print("\n" + "=" * 60)
    print("Example 5: Optimization Recommendations")
    print("=" * 60)

    # Create config with recommendations enabled
    config = ToolUsageMonitorConfig(
        enable_recommendations=True,
        recommendation_threshold=5,  # Need 5 calls for recommendations
        track_latency=True,
        latency_threshold=2.0,  # Alert on >2s latency
    )

    plugin = ToolUsageMonitorPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Use tools multiple times
    print("\nInvoking tools to generate recommendations...")
    for i in range(10):
        session.run(search_web, query=f"Query {i}")
        session.run(analyze_sentiment, text=f"Text {i}")

    # Get recommendations
    stats = plugin.get_stats()
    if "recommendations" in stats and stats["recommendations"]:
        print("\nRecommendations:")
        for rec in stats["recommendations"]:
            print(f"  • {rec}")
    else:
        print("\nNo recommendations at this time.")


def example_export_formats():
    """Example 6: Export statistics in different formats."""
    print("\n" + "=" * 60)
    print("Example 6: Export Formats")
    print("=" * 60)

    config = ToolUsageMonitorConfig(
        track_costs=True,
        track_latency=True,
    )

    plugin = ToolUsageMonitorPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Use some tools
    print("\nInvoking tools...")
    session.run(search_web, query="AI news")
    session.run(analyze_sentiment, text="Great!")
    session.run(summarize_text, text="Long text")

    # Export in different formats
    print("\n--- JSON Format ---")
    print(plugin.export_results("json"))

    print("\n--- CSV Format ---")
    print(plugin.export_results("csv"))

    print("\n--- Text Format ---")
    print(plugin.export_results("text"))


def main():
    """Run all examples."""
    print("\n" + "=" * 60)
    print("Tool Usage Monitor Plugin Examples")
    print("=" * 60)

    try:
        example_basic_tracking()
        example_rate_limiting()
        example_cost_tracking()
        example_usage_limits()
        example_recommendations()
        example_export_formats()

        print("\n" + "=" * 60)
        print("All examples completed successfully!")
        print("=" * 60)

    except Exception as e:
        logger.error(f"Example failed: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()

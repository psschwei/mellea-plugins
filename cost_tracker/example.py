"""Example usage of the Cost Tracker plugin.

This example demonstrates how to use the cost tracker to monitor
LLM spending with budget limits and detailed breakdowns.
"""

# pytest: ollama, llm

from mellea import MelleaSession
from cost_tracker import CostTrackerPlugin, CostTrackerConfig


def main() -> None:
    """Run the cost tracker example."""
    # Configure cost tracker with budget
    config = CostTrackerConfig(
        budget_limit=1.0,  # $1.00 budget
        alert_threshold=80.0,  # Alert at 80%
        alert_on_threshold=True,
        alert_on_overage=True,
        block_on_overage=False,  # Don't block, just alert
        track_by_model=True,
        track_by_component=True,
        forecast_enabled=True,
        forecast_window=7,
        report_on_cleanup=True,
        model_costs={
            # Custom costs for specific models
            "gpt-4": {"input": 0.03, "output": 0.06},
            "gpt-3.5-turbo": {"input": 0.001, "output": 0.002},
        },
    )

    # Create plugin and session
    plugin = CostTrackerPlugin(config)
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
    def translate_text(text: str, target_language: str) -> str:
        """Translate the text to the target language."""
        ...

    @session.generative
    def generate_title(text: str) -> str:
        """Generate a catchy title for the text."""
        ...

    print("Running cost tracker example...")
    print("=" * 60)

    # Test data
    texts = [
        "Artificial intelligence is revolutionizing healthcare by enabling early disease detection.",
        "Climate change poses significant challenges to global food security and agriculture.",
        "Quantum computing promises to solve complex problems beyond classical computers.",
        "Renewable energy sources are becoming increasingly cost-competitive with fossil fuels.",
        "Space exploration continues to push the boundaries of human knowledge and capability.",
    ]

    # Process texts and track costs
    for i, text in enumerate(texts, 1):
        print(f"\nProcessing text {i}/{len(texts)}...")

        # Summarize
        summary = summarize_text(text)
        print(f"  Summary: {summary}")

        # Generate title
        title = generate_title(text)
        print(f"  Title: {title}")

        # Translate (only for some texts)
        if i % 2 == 0:
            translation = translate_text(text, "Spanish")
            print(f"  Translation: {translation[:50]}...")

        # Show current cost
        current_cost = plugin.get_total_cost()
        print(f"  Current total cost: ${current_cost:.4f}")

        # Check budget status
        if plugin.is_over_budget():
            print("  ⚠️  OVER BUDGET!")

    # Get intermediate report
    print("\n" + "=" * 60)
    print("INTERMEDIATE REPORT")
    print("=" * 60)
    report = plugin.get_report(format="text")
    print(report)

    # Show cost breakdown by model
    print("\n" + "=" * 60)
    print("COST BY MODEL")
    print("=" * 60)
    by_model = plugin.get_cost_by_model()
    for model, cost in sorted(by_model.items(), key=lambda x: x[1], reverse=True):
        print(f"  {model}: ${cost:.4f}")

    # Show cost breakdown by component
    print("\n" + "=" * 60)
    print("COST BY COMPONENT")
    print("=" * 60)
    by_component = plugin.get_cost_by_component()
    for component, cost in sorted(
        by_component.items(), key=lambda x: x[1], reverse=True
    ):
        print(f"  {component}: ${cost:.4f}")

    # Show forecast
    print("\n" + "=" * 60)
    print("COST FORECAST")
    print("=" * 60)
    forecast = plugin.get_forecast()
    if forecast:
        print(f"  Daily Average: ${forecast['daily_average']:.4f}")
        print(
            f"  {forecast['forecast_days']}-Day Forecast: ${forecast['forecast_cost']:.4f}"
        )
        print(f"  Forecast Date: {forecast['forecast_date']}")
    else:
        print("  Forecast not available")

    # Get final report in different formats
    print("\n" + "=" * 60)
    print("FINAL REPORT (JSON Format)")
    print("=" * 60)
    print(plugin.get_report(format="json"))

    print("\n" + "=" * 60)
    print("FINAL REPORT (CSV Format)")
    print("=" * 60)
    csv_report = plugin.get_report(format="csv")
    # Show first 5 lines of CSV
    csv_lines = csv_report.split("\n")
    for line in csv_lines[:6]:  # Header + 5 data lines
        print(line)
    if len(csv_lines) > 6:
        print(f"... ({len(csv_lines) - 6} more lines)")

    # Get tracker stats
    print("\n" + "=" * 60)
    print("TRACKER STATISTICS")
    print("=" * 60)
    stats = plugin.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")

    # Budget status
    print("\n" + "=" * 60)
    print("BUDGET STATUS")
    print("=" * 60)
    total_cost = plugin.get_total_cost()
    budget = config.budget_limit
    remaining = budget - total_cost
    percentage = (total_cost / budget) * 100 if budget > 0 else 0

    print(f"  Budget Limit: ${budget:.4f}")
    print(f"  Total Spent: ${total_cost:.4f}")
    print(f"  Remaining: ${remaining:.4f}")
    print(f"  Used: {percentage:.1f}%")

    if plugin.is_over_budget():
        print("  Status: ⚠️  OVER BUDGET")
    elif percentage >= config.alert_threshold:
        print("  Status: ⚠️  APPROACHING LIMIT")
    else:
        print("  Status: ✅ Within Budget")

    print("\n" + "=" * 60)
    print("Example completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()

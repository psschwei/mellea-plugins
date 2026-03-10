"""Example usage of the Dynamic Model Router plugin."""

import logging

from mellea import start_session

from .config import RouterConfig
from .router import DynamicModelRouter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# Suppress noisy loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("fancy_logger").setLevel(logging.WARNING)


def example_basic_routing():
    """Example 1: Basic routing with default configuration."""
    print("\n" + "=" * 80)
    print("Example 1: Basic Routing")
    print("=" * 80 + "\n")

    config = RouterConfig(
        tier1_models=["llama3.2:3b"],
        tier2_models=["llama3.1:8b"],
        tier3_models=["llama3.1:70b"],
        session_budget_usd=0.50,
    )

    router = DynamicModelRouter(config)

    with start_session(backend_name="ollama", plugins=[router]) as m:
        # Simple query → should route to Tier 1
        print("\n[Query 1] Simple factual question:")
        result = m.instruct("What is the capital of France?")
        print(f"Response: {result.value}")

        # Moderate query → should route to Tier 2
        print("\n[Query 2] Moderate complexity:")
        result = m.instruct(
            "Explain the difference between supervised and unsupervised learning "
            "in machine learning. Provide examples of each."
        )
        print(f"Response: {result.value[:200]}...")

        # Complex query → should route to Tier 3
        print("\n[Query 3] High complexity:")
        result = m.instruct("""
            Design a distributed system architecture for a real-time
            collaborative document editor like Google Docs. Consider:
            1. Conflict resolution strategies
            2. Operational transformation vs CRDT
            3. Scalability to millions of concurrent users
            4. Network partition handling
            Provide a detailed technical design with trade-offs.
        """)
        print(f"Response: {result.value[:200]}...")

    # Print routing report
    print("\n" + "=" * 80)
    print("Routing Report")
    print("=" * 80)
    report = router.get_routing_report()
    print(f"\nTotal Requests: {report['metrics']['total_requests']}")
    print(f"Tier Distribution:")
    print(f"  Tier 1: {report['metrics']['tier_distribution']['tier1']} "
          f"({report['metrics']['tier_percentages']['tier1']:.1f}%)")
    print(f"  Tier 2: {report['metrics']['tier_distribution']['tier2']} "
          f"({report['metrics']['tier_percentages']['tier2']:.1f}%)")
    print(f"  Tier 3: {report['metrics']['tier_distribution']['tier3']} "
          f"({report['metrics']['tier_percentages']['tier3']:.1f}%)")
    print(f"\nCost:")
    print(f"  Total: ${report['metrics']['total_cost_usd']:.4f}")
    print(f"  Average per request: ${report['metrics']['avg_cost_per_request']:.4f}")
    print(f"  Budget utilization: {report['budget']['utilization_pct']:.1f}%")


def example_budget_enforcement():
    """Example 2: Strict budget enforcement."""
    print("\n" + "=" * 80)
    print("Example 2: Budget Enforcement")
    print("=" * 80 + "\n")

    config = RouterConfig(
        tier1_models=["llama3.2:3b"],
        tier2_models=["llama3.1:8b"],
        tier3_models=["llama3.1:70b"],
        session_budget_usd=0.01,  # Very tight budget
        budget_enforcement="downgrade",  # Auto-downgrade when approaching limit
    )

    router = DynamicModelRouter(config)

    with start_session(backend_name="ollama", plugins=[router]) as m:
        for i in range(5):
            print(f"\n[Query {i+1}]")
            try:
                result = m.instruct(
                    f"Explain concept {i+1} in detail with examples and use cases."
                )
                print(f"Response: {result.value[:100]}...")
            except Exception as e:
                print(f"Error: {e}")
                break

    report = router.get_routing_report()
    print(f"\nBudget Status:")
    print(f"  Spent: ${report['budget']['spent_usd']:.4f}")
    print(f"  Remaining: ${report['budget']['remaining_usd']:.4f}")
    print(f"  Budget exceeded count: {report['metrics']['budget_exceeded_count']}")


def example_complexity_analysis():
    """Example 3: Detailed complexity analysis."""
    print("\n" + "=" * 80)
    print("Example 3: Complexity Analysis")
    print("=" * 80 + "\n")

    from .complexity_analyzer import ComplexityAnalyzer

    analyzer = ComplexityAnalyzer()

    test_prompts = [
        "What is 2+2?",
        "Explain quantum entanglement in simple terms.",
        """
        Write a Python function that implements quicksort:
        ```python
        def quicksort(arr):
            # Your implementation here
            pass
        ```
        Include time complexity analysis.
        """,
        """
        Design a microservices architecture for an e-commerce platform.
        Consider:
        1. Service boundaries
        2. Data consistency
        3. API gateway patterns
        4. Event-driven communication
        Provide detailed diagrams and code examples.
        """,
    ]

    for i, prompt in enumerate(test_prompts, 1):
        print(f"\n[Prompt {i}]")
        print(f"Text: {prompt[:80]}...")
        explanation = analyzer.get_explanation(prompt)
        print(f"\nComplexity Score: {explanation['total_score']:.3f}")
        print("Breakdown:")
        for factor, details in explanation['breakdown'].items():
            print(f"  {factor}: {details['score']:.3f} "
                  f"(weight: {details['weight']:.2f}, "
                  f"contribution: {details['contribution']:.3f})")


def example_cost_optimized():
    """Example 4: Cost-optimized routing."""
    print("\n" + "=" * 80)
    print("Example 4: Cost-Optimized Routing")
    print("=" * 80 + "\n")

    config = RouterConfig(
        tier1_models=["llama3.2:3b"],
        tier2_models=["llama3.1:8b"],
        tier3_models=["llama3.1:70b"],
        routing_strategy="cost",  # Always use cheapest model
        session_budget_usd=1.00,
    )

    router = DynamicModelRouter(config)

    with start_session(backend_name="ollama", plugins=[router]) as m:
        # Even complex queries will use Tier 1 in cost mode
        result = m.instruct("""
            Implement a complete REST API for a blog platform with
            authentication, authorization, CRUD operations, and pagination.
            Include database schema, API endpoints, and error handling.
        """)
        print(f"Response: {result.value[:200]}...")

    report = router.get_routing_report()
    print(f"\nRouting Strategy: cost-optimized")
    print(f"All requests routed to Tier 1: "
          f"{report['metrics']['tier_distribution']['tier1']} / "
          f"{report['metrics']['total_requests']}")
    print(f"Total cost: ${report['metrics']['total_cost_usd']:.4f}")


def example_latency_optimized():
    """Example 5: Latency-optimized routing."""
    print("\n" + "=" * 80)
    print("Example 5: Latency-Optimized Routing")
    print("=" * 80 + "\n")

    config = RouterConfig(
        tier1_models=["llama3.2:3b"],
        tier2_models=["llama3.1:8b"],
        tier3_models=["llama3.1:70b"],
        routing_strategy="latency",  # Prioritize speed
        max_latency_ms=1000,  # Never use models slower than 1 second
        session_budget_usd=1.00,
    )

    router = DynamicModelRouter(config)

    with start_session(backend_name="ollama", plugins=[router]) as m:
        import time

        queries = [
            "Quick fact check: What year did WWII end?",
            "Summarize this in one sentence: The quick brown fox jumps over the lazy dog.",
            "Translate 'Hello' to Spanish",
        ]

        for query in queries:
            start = time.time()
            result = m.instruct(query)
            elapsed = time.time() - start
            print(f"\nQuery: {query}")
            print(f"Response: {result.value}")
            print(f"Latency: {elapsed*1000:.0f}ms")

    report = router.get_routing_report()
    print(f"\nRouting Strategy: latency-optimized")
    print(f"Tier 1 usage: {report['metrics']['tier_percentages']['tier1']:.1f}%")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("Dynamic Model Router - Examples")
    print("=" * 80)

    # Run examples
    example_basic_routing()
    example_budget_enforcement()
    example_complexity_analysis()
    example_cost_optimized()
    example_latency_optimized()

    print("\n" + "=" * 80)
    print("All examples completed!")
    print("=" * 80 + "\n")

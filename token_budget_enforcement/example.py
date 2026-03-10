"""Example usage of the Token Budget Enforcement Plugin."""

import logging

from mellea import start_session

from .config import BudgetConfig
from .plugin import BudgetExceededError, TokenBudgetEnforcer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# Suppress noisy loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("fancy_logger").setLevel(logging.WARNING)


def example_strict_mode():
    """Example 1: Strict mode - block requests when budget exceeded."""
    print("\n" + "=" * 80)
    print("Example 1: Strict Mode (Default)")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=500,  # Very low limit for demo
        request_token_limit=200,
        enforcement_mode="strict",
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        # First request should work
        print("[Query 1] Small request:")
        try:
            result = m.instruct("What is 2+2?")
            print(f"✓ Response: {result.value}")
        except BudgetExceededError as e:
            print(f"✗ BLOCKED: {e}")

        # Check budget status
        status = plugin.get_budget_status()
        print(f"\nBudget status: {status.session_tokens_used}/{config.session_token_limit} tokens used")

        # Second request might exceed budget
        print("\n[Query 2] Larger request:")
        try:
            result = m.instruct("Explain quantum computing in detail with examples")
            print(f"✓ Response: {result.value[:100]}...")
        except BudgetExceededError as e:
            print(f"✗ BLOCKED: {e}")
            print(f"  Budget status: {e.budget_status.session_tokens_used} tokens used")

    # Print final report
    print("\n" + "-" * 80)
    print("Usage Report:")
    print("-" * 80)
    report = plugin.get_usage_report()
    print(f"Total requests: {report['metrics']['total_requests']}")
    print(f"Total tokens: {report['metrics']['total_tokens_used']}")
    print(f"Blocked requests: {report['metrics']['blocked_requests']}")
    print(f"Budget utilization: {report['budget']['utilization_pct']}%")


def example_warn_mode():
    """Example 2: Warn mode - log warnings but continue."""
    print("\n" + "=" * 80)
    print("Example 2: Warn Mode")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=300,
        enforcement_mode="warn",
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        print("[Query 1] Request that exceeds budget:")
        result = m.instruct("Write a long essay about machine learning")
        print(f"✓ Processed (warning logged)")
        print(f"  Response: {result.value[:100]}...")

        print("\n[Query 2] Another request:")
        result = m.instruct("What is Python?")
        print(f"✓ Processed")
        print(f"  Response: {result.value[:100]}...")

    report = plugin.get_usage_report()
    print(f"\nWarned requests: {report['metrics']['warned_requests']}")


def example_soft_mode():
    """Example 3: Soft mode - allow small overages."""
    print("\n" + "=" * 80)
    print("Example 3: Soft Mode (10% Overage Allowed)")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=500,
        enforcement_mode="soft",
        soft_limit_multiplier=1.1,  # Allow 10% overage
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        # Make several requests to approach limit
        for i in range(5):
            print(f"\n[Query {i+1}]")
            try:
                result = m.instruct(f"Tell me about topic {i}")
                status = plugin.get_budget_status()
                print(f"✓ Response received")
                print(f"  Tokens used: {status.session_tokens_used}/{config.session_token_limit}")
            except BudgetExceededError as e:
                print(f"✗ BLOCKED: {e}")
                break

    report = plugin.get_usage_report()
    print(f"\nFinal usage: {report['budget']['session_used']} tokens")
    print(f"Limit: {config.session_token_limit} (soft limit: {int(config.session_token_limit * 1.1)})")


def example_request_limit():
    """Example 4: Per-request token limit."""
    print("\n" + "=" * 80)
    print("Example 4: Per-Request Token Limit")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=10000,  # High session limit
        request_token_limit=100,    # Low per-request limit
        enforcement_mode="strict",
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        print("[Query 1] Small request (should work):")
        try:
            result = m.instruct("Hi")
            print(f"✓ Response: {result.value}")
        except BudgetExceededError as e:
            print(f"✗ BLOCKED: {e}")

        print("\n[Query 2] Large request (should be blocked):")
        try:
            result = m.instruct(
                "Write a comprehensive 1000-word essay about the history of "
                "artificial intelligence, including key milestones, important "
                "researchers, and future directions."
            )
            print(f"✓ Response: {result.value[:100]}...")
        except BudgetExceededError as e:
            print(f"✗ BLOCKED: Request exceeds per-request token limit")


def example_budget_alerts():
    """Example 5: Budget alerts when approaching limit."""
    print("\n" + "=" * 80)
    print("Example 5: Budget Alerts")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=1000,
        enforcement_mode="strict",
        enable_budget_alerts=False,  # Would need webhook in production
        alert_threshold_pct=80.0,
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        # Make requests to approach 80% threshold
        for i in range(10):
            try:
                result = m.instruct(f"Question {i}: What is machine learning?")
                status = plugin.get_budget_status()
                usage_pct = (status.session_tokens_used / config.session_token_limit) * 100

                print(f"[Query {i+1}] Usage: {usage_pct:.1f}%")

                if status.alert_triggered:
                    print("  ⚠️  ALERT: Approaching budget limit!")

                if usage_pct >= 90:
                    print("  ⚠️  WARNING: 90% budget consumed!")

            except BudgetExceededError as e:
                print(f"[Query {i+1}] ✗ BLOCKED: Budget exhausted")
                break

    report = plugin.get_usage_report()
    print(f"\nAlerts sent: {report['metrics']['alerts_sent']}")


def example_cost_tracking():
    """Example 6: Track estimated costs alongside tokens."""
    print("\n" + "=" * 80)
    print("Example 6: Cost Tracking")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=5000,
        enforcement_mode="warn",
        enable_cost_tracking=True,
        cost_per_1k_tokens=0.002,  # $0.002 per 1K tokens
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        queries = [
            "What is Python?",
            "Explain machine learning",
            "Write a short poem",
        ]

        for i, query in enumerate(queries, 1):
            print(f"\n[Query {i}] {query}")
            result = m.instruct(query)
            print(f"✓ Response: {result.value[:50]}...")

    # Print cost report
    print("\n" + "-" * 80)
    print("Cost Report:")
    print("-" * 80)
    report = plugin.get_usage_report()
    print(f"Total tokens: {report['metrics']['total_tokens_used']}")
    print(f"Total cost: ${report['metrics']['total_cost_usd']:.4f}")
    print(f"Avg cost per request: ${report['metrics']['total_cost_usd'] / report['metrics']['total_requests']:.4f}")


def example_token_breakdown():
    """Example 7: Detailed token breakdown (input/output/system)."""
    print("\n" + "=" * 80)
    print("Example 7: Token Breakdown")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=10000,
        count_input_tokens=True,
        count_output_tokens=True,
        count_system_tokens=True,
        enable_detailed_logging=True,
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        result = m.instruct("Explain quantum computing")
        print(f"Response: {result.value[:100]}...")

    # Print detailed breakdown
    print("\n" + "-" * 80)
    print("Token Breakdown:")
    print("-" * 80)
    report = plugin.get_usage_report()
    print(f"Input tokens: {report['metrics']['total_input_tokens']}")
    print(f"Output tokens: {report['metrics']['total_output_tokens']}")
    print(f"System tokens: {report['metrics']['total_system_tokens']}")
    print(f"Total tokens: {report['metrics']['total_tokens_used']}")


def example_grace_period():
    """Example 8: Grace period allows small overages."""
    print("\n" + "=" * 80)
    print("Example 8: Grace Period")
    print("=" * 80 + "\n")

    config = BudgetConfig(
        session_token_limit=500,
        enforcement_mode="strict",
        grace_period_tokens=100,  # Allow 100 extra tokens
    )

    plugin = TokenBudgetEnforcer(config)

    with start_session(backend="ollama", plugins=[plugin]) as m:
        # Make requests to exceed limit but stay within grace period
        for i in range(10):
            try:
                result = m.instruct(f"Question {i}")
                status = plugin.get_budget_status()
                print(f"[Query {i+1}] Tokens: {status.session_tokens_used}/{config.session_token_limit}")

                if status.session_tokens_used > config.session_token_limit:
                    print("  ℹ️  Using grace period tokens")

            except BudgetExceededError as e:
                print(f"[Query {i+1}] ✗ BLOCKED: Grace period exhausted")
                break


def example_estimation_methods():
    """Example 9: Different token estimation methods."""
    print("\n" + "=" * 80)
    print("Example 9: Token Estimation Methods")
    print("=" * 80 + "\n")

    test_prompt = "Explain machine learning in detail"

    for method in ["conservative", "accurate", "optimistic"]:
        print(f"\n[Method: {method}]")
        config = BudgetConfig(
            session_token_limit=1000,
            token_estimation_method=method,
            enforcement_mode="warn",
        )

        plugin = TokenBudgetEnforcer(config)

        with start_session(backend="ollama", plugins=[plugin]) as m:
            result = m.instruct(test_prompt)

        report = plugin.get_usage_report()
        print(f"  Estimated tokens: {report['metrics']['total_tokens_used']}")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("Token Budget Enforcement Plugin - Examples")
    print("=" * 80)

    # Run examples
    example_strict_mode()
    example_warn_mode()
    example_soft_mode()
    example_request_limit()
    example_budget_alerts()
    example_cost_tracking()
    example_token_breakdown()
    example_grace_period()
    example_estimation_methods()

    print("\n" + "=" * 80)
    print("All examples completed!")
    print("=" * 80 + "\n")

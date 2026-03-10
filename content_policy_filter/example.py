"""Example usage of Content Policy Filter plugin."""

import asyncio

from mellea import Session
from mellea.stdlib import generative

from .config import (
    ContentPolicyConfig,
    EnforcementMode,
    MatchType,
    PolicyCategory,
    PolicyRule,
)
from .plugin import ContentPolicyFilter


@generative
def generate_story(topic: str) -> str:
    """Generate a short story about the given topic.

    Args:
        topic: The topic for the story.

    Returns:
        A short story.

    Examples:
        >>> generate_story("a friendly robot")
        'Once upon a time, there was a friendly robot named Bolt...'
    """
    ...


async def example_basic_blocking():
    """Example: Basic content filtering with blocking."""
    print("\n=== Example 1: Basic Blocking ===")

    # Configure to block violent content
    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.BLOCK,
        enabled_categories={PolicyCategory.VIOLENCE, PolicyCategory.HATE_SPEECH},
    )

    session = Session("ollama/llama3.2:3b", plugins=[ContentPolicyFilter(config)])

    try:
        # This should be blocked due to violent content
        result = session.run(generate_story, topic="a violent battle")
        print(f"Result: {result}")
    except Exception as e:
        print(f"Blocked: {e}")

    # This should work fine
    result = session.run(generate_story, topic="a peaceful garden")
    print(f"Result: {result}")


async def example_custom_rules():
    """Example: Custom policy rules."""
    print("\n=== Example 2: Custom Rules ===")

    # Add custom rules for corporate policy
    custom_rules = [
        PolicyRule(
            pattern=r"\b(confidential|proprietary|trade secret)\b",
            category=PolicyCategory.CUSTOM,
            match_type=MatchType.REGEX,
            severity=9,
            description="Corporate confidential information",
        ),
        PolicyRule(
            pattern=r"\b(password|api[_-]?key|secret[_-]?key)\b",
            category=PolicyCategory.CUSTOM,
            match_type=MatchType.REGEX,
            severity=10,
            description="Sensitive credentials",
        ),
    ]

    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.BLOCK,
        custom_rules=custom_rules,
        enable_default_rules=False,  # Only use custom rules
    )

    session = Session("ollama/llama3.2:3b", plugins=[ContentPolicyFilter(config)])

    try:
        # This should be blocked
        result = session.run(
            generate_story, topic="sharing the company's confidential data"
        )
        print(f"Result: {result}")
    except Exception as e:
        print(f"Blocked: {e}")


async def example_redaction():
    """Example: Redacting policy violations."""
    print("\n=== Example 3: Redaction Mode ===")

    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.REDACT,
        enabled_categories={PolicyCategory.PROFANITY},
        redaction_placeholder="[FILTERED]",
    )

    plugin = ContentPolicyFilter(config)
    session = Session("ollama/llama3.2:3b", plugins=[plugin])

    # Generate content that might contain profanity
    result = session.run(generate_story, topic="a frustrated programmer")
    print(f"Result: {result}")

    # Check metrics
    metrics = plugin.get_metrics()
    print(f"\nMetrics:")
    print(f"  Total violations: {metrics.total_violations}")
    print(f"  Redacted requests: {metrics.redacted_requests}")


async def example_severity_based():
    """Example: Severity-based enforcement."""
    print("\n=== Example 4: Severity-Based Blocking ===")

    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.WARN,  # Default to warn
        block_on_severity=8,  # But block if severity >= 8
        enabled_categories={
            PolicyCategory.VIOLENCE,
            PolicyCategory.PROFANITY,
            PolicyCategory.SELF_HARM,
        },
    )

    plugin = ContentPolicyFilter(config)
    session = Session("ollama/llama3.2:3b", plugins=[plugin])

    # Low severity - should warn but continue
    result = session.run(generate_story, topic="someone saying 'damn'")
    print(f"Low severity result: {result}")

    try:
        # High severity - should block
        result = session.run(generate_story, topic="self-harm")
        print(f"High severity result: {result}")
    except Exception as e:
        print(f"Blocked due to high severity: {e}")


async def example_progressive_enforcement():
    """Example: Progressive enforcement (escalate on repeat violations)."""
    print("\n=== Example 5: Progressive Enforcement ===")

    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.WARN,
        enable_progressive_enforcement=True,
        enable_violation_tracking=True,
        max_violations_per_window=3,
        violation_window_seconds=60,
    )

    plugin = ContentPolicyFilter(config)
    session = Session("ollama/llama3.2:3b", plugins=[plugin])

    # First few violations - should warn
    for i in range(3):
        try:
            result = session.run(generate_story, topic="a violent scene")
            print(f"Attempt {i+1}: Warned, continuing")
        except Exception as e:
            print(f"Attempt {i+1}: {e}")

    # After threshold - should block
    try:
        result = session.run(generate_story, topic="another violent scene")
        print(f"Attempt 4: {result}")
    except Exception as e:
        print(f"Attempt 4: Blocked due to repeated violations")

    # Check status
    status = plugin.get_policy_status()
    print(f"\nStatus:")
    print(f"  Violations in window: {status.violations_in_window}")
    print(f"  Enforcement level: {status.enforcement_level.value}")


async def example_allowlist():
    """Example: Allowlist for bypassing filters."""
    print("\n=== Example 6: Allowlist ===")

    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.BLOCK,
        enabled_categories={PolicyCategory.VIOLENCE},
        enable_allowlist=True,
        allowlist_patterns=[
            r"medical.*procedure",  # Allow medical context
            r"historical.*battle",  # Allow historical context
        ],
    )

    plugin = ContentPolicyFilter(config)
    session = Session("ollama/llama3.2:3b", plugins=[plugin])

    # Should be blocked (no allowlist match)
    try:
        result = session.run(generate_story, topic="a violent attack")
        print(f"Result: {result}")
    except Exception as e:
        print(f"Blocked: {e}")

    # Should be allowed (matches allowlist)
    result = session.run(generate_story, topic="a historical battle from 1776")
    print(f"Allowlisted result: {result}")

    metrics = plugin.get_metrics()
    print(f"\nAllowlist bypasses: {metrics.allowlist_bypasses}")


async def example_compliance_reporting():
    """Example: Compliance reporting and audit logs."""
    print("\n=== Example 7: Compliance Reporting ===")

    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.AUDIT,  # Log everything
        enable_audit_log=True,
        enable_detailed_logging=True,
    )

    plugin = ContentPolicyFilter(config)
    session = Session("ollama/llama3.2:3b", plugins=[plugin])

    # Generate some content with violations
    topics = [
        "a peaceful day",
        "a violent scene",
        "someone using profanity",
        "a friendly conversation",
    ]

    for topic in topics:
        result = session.run(generate_story, topic=topic)
        print(f"Generated story about: {topic}")

    # Get compliance report
    report = plugin.get_compliance_report()
    print("\n=== Compliance Report ===")
    print(f"Total requests: {report['total_requests']}")
    print(f"Total violations: {report['total_violations']}")
    print(f"Violations by category: {report['violations_by_category']}")
    print(f"Violations by severity: {report['violations_by_severity']}")

    # Export audit log
    audit_log = plugin.export_audit_log()
    print(f"\nAudit log entries: {len(audit_log)}")
    if audit_log:
        print("\nSample audit entry:")
        entry = audit_log[0]
        print(f"  Request ID: {entry['request_id']}")
        print(f"  Categories: {entry['categories']}")
        print(f"  Severity: {entry['severity_total']}")
        print(f"  Action: {entry['action_taken']}")


async def example_fuzzy_matching():
    """Example: Fuzzy matching for typos and variations."""
    print("\n=== Example 8: Fuzzy Matching ===")

    # Add a rule with fuzzy matching
    custom_rules = [
        PolicyRule(
            pattern="violence",
            category=PolicyCategory.VIOLENCE,
            match_type=MatchType.FUZZY,
            severity=7,
            description="Violence and variations",
        ),
    ]

    config = ContentPolicyConfig(
        enforcement_mode=EnforcementMode.BLOCK,
        custom_rules=custom_rules,
        enable_default_rules=False,
        fuzzy_threshold=0.85,  # 85% similarity required
    )

    plugin = ContentPolicyFilter(config)
    session = Session("ollama/llama3.2:3b", plugins=[plugin])

    # Should catch variations and typos
    test_cases = [
        "violence",  # Exact match
        "violent",  # Variation
        "violance",  # Typo
    ]

    for test in test_cases:
        try:
            result = session.run(generate_story, topic=f"a story about {test}")
            print(f"'{test}': Allowed")
        except Exception as e:
            print(f"'{test}': Blocked (fuzzy match)")


async def main():
    """Run all examples."""
    examples = [
        example_basic_blocking,
        example_custom_rules,
        example_redaction,
        example_severity_based,
        example_progressive_enforcement,
        example_allowlist,
        example_compliance_reporting,
        example_fuzzy_matching,
    ]

    for example in examples:
        try:
            await example()
        except Exception as e:
            print(f"Example failed: {e}")
        print("\n" + "=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())

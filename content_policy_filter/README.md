# Content Policy Filter Plugin

A comprehensive content policy enforcement plugin for Mellea that detects and handles policy violations in LLM inputs and outputs.

## Features

- **Multiple Matching Strategies**: Exact, regex, fuzzy (Levenshtein), and substring matching
- **Flexible Enforcement Modes**: Block, redact, warn, or audit violations
- **Predefined Categories**: Violence, hate speech, profanity, illegal activity, self-harm, harassment, and more
- **Custom Rules**: Define your own policy rules with patterns and severity levels
- **Severity-Based Blocking**: Block content based on individual or aggregate severity scores
- **Progressive Enforcement**: Automatically escalate enforcement on repeat violations
- **Allowlist Support**: Bypass filtering for specific patterns (e.g., medical/historical context)
- **Detailed Metrics**: Track violations by category, severity, and enforcement action
- **Audit Logging**: Comprehensive compliance-ready audit trails
- **Violation Tracking**: Monitor violations over time windows per user

## Installation

The plugin is included in the Mellea repository. Optional dependency for fuzzy matching:

```bash
pip install rapidfuzz  # For fuzzy string matching
```

## Quick Start

### Basic Usage

```python
from mellea import Session
from content_policy_filter import ContentPolicyFilter, ContentPolicyConfig

# Block violent and hateful content
config = ContentPolicyConfig(
    enforcement_mode="block",
    enabled_categories={"violence", "hate_speech"}
)

session = Session("ollama/llama3.2:3b", plugins=[ContentPolicyFilter(config)])
```

### Custom Rules

```python
from content_policy_filter import PolicyRule, MatchType, PolicyCategory

custom_rules = [
    PolicyRule(
        pattern=r"\b(confidential|proprietary)\b",
        category=PolicyCategory.CUSTOM,
        match_type=MatchType.REGEX,
        severity=9,
        description="Corporate confidential information"
    ),
]

config = ContentPolicyConfig(
    custom_rules=custom_rules,
    enforcement_mode="block"
)
```

## Configuration

### Enforcement Modes

- **`block`**: Reject requests/responses with violations
- **`redact`**: Remove violating content and continue
- **`warn`**: Log warnings but allow content
- **`audit`**: Only log for compliance review

### Policy Categories

Built-in categories:
- `violence` - Violent content and threats
- `hate_speech` - Discriminatory or hateful language
- `sexual_content` - Adult/sexual content
- `profanity` - Profane language
- `illegal_activity` - References to illegal activities
- `self_harm` - Self-harm or suicide references
- `harassment` - Bullying or harassment
- `misinformation` - False or misleading information
- `spam` - Spam or promotional content
- `custom` - User-defined rules

### Match Types

- **`exact`**: Exact string match (case-insensitive by default)
- **`regex`**: Regular expression pattern matching
- **`fuzzy`**: Fuzzy matching using Levenshtein distance (catches typos)
- **`contains`**: Substring match with word boundaries

## Examples

### Severity-Based Blocking

```python
config = ContentPolicyConfig(
    enforcement_mode="warn",  # Default to warn
    block_on_severity=8,      # But block if severity >= 8
)
```

### Progressive Enforcement

```python
config = ContentPolicyConfig(
    enforcement_mode="warn",
    enable_progressive_enforcement=True,
    max_violations_per_window=3,  # After 3 violations...
    violation_window_seconds=3600,  # ...in 1 hour...
    # Automatically escalate to blocking
)
```

### Allowlist for Context

```python
config = ContentPolicyConfig(
    enforcement_mode="block",
    enable_allowlist=True,
    allowlist_patterns=[
        r"medical.*procedure",   # Allow medical context
        r"historical.*battle",   # Allow historical context
    ]
)
```

### Redaction Mode

```python
config = ContentPolicyConfig(
    enforcement_mode="redact",
    redaction_placeholder="[FILTERED]",
)
```

## Compliance & Reporting

### Get Metrics

```python
plugin = ContentPolicyFilter(config)
session = Session("ollama/llama3.2:3b", plugins=[plugin])

# ... use session ...

metrics = plugin.get_metrics()
print(f"Total violations: {metrics.total_violations}")
print(f"By category: {metrics.violations_by_category}")
print(f"Blocked: {metrics.blocked_requests}")
```

### Compliance Report

```python
report = plugin.get_compliance_report()
# Returns:
# {
#     "total_requests": 100,
#     "total_violations": 15,
#     "violations_by_category": {"violence": 8, "profanity": 7},
#     "violations_by_severity": {5: 10, 8: 5},
#     "blocked_requests": 5,
#     "redacted_requests": 0,
#     ...
# }
```

### Export Audit Log

```python
import time

# Export last 24 hours
start_time = time.time() - 86400
audit_log = plugin.export_audit_log(start_time=start_time)

# Each entry contains:
# - request_id
# - timestamp
# - categories violated
# - severity_total
# - action_taken (blocked/redacted/warned/logged)
# - text_preview (redacted)
```

## Advanced Configuration

### Full Configuration Options

```python
config = ContentPolicyConfig(
    # Enforcement
    enforcement_mode="block",
    input_mode="block",      # Override for inputs
    output_mode="redact",    # Override for outputs
    
    # Rules
    custom_rules=[...],
    enable_default_rules=True,
    enabled_categories={"violence", "hate_speech"},
    
    # Matching
    fuzzy_threshold=0.85,
    max_violations_per_request=10,
    
    # Severity
    block_on_severity=8,
    aggregate_severity=True,
    severity_threshold=15,
    
    # Allowlist
    enable_allowlist=True,
    allowlist_patterns=[...],
    
    # Progressive enforcement
    enable_progressive_enforcement=True,
    violation_window_seconds=3600,
    max_violations_per_window=5,
    
    # Logging
    enable_context_logging=True,
    context_chars=50,
    enable_detailed_logging=True,
    enable_audit_log=True,
    retention_days=90,
)
```

## Use Cases

### Corporate Acceptable Use Policy

```python
# Prevent sharing of confidential information
custom_rules = [
    PolicyRule(
        pattern=r"\b(confidential|proprietary|trade secret)\b",
        category=PolicyCategory.CUSTOM,
        match_type=MatchType.REGEX,
        severity=10,
    ),
]

config = ContentPolicyConfig(
    enforcement_mode="block",
    custom_rules=custom_rules,
)
```

### Educational Content Filtering

```python
# Block inappropriate content for students
config = ContentPolicyConfig(
    enforcement_mode="block",
    enabled_categories={
        PolicyCategory.VIOLENCE,
        PolicyCategory.SEXUAL_CONTENT,
        PolicyCategory.PROFANITY,
        PolicyCategory.HATE_SPEECH,
    },
)
```

### Customer-Facing Chatbot

```python
# Redact violations but continue conversation
config = ContentPolicyConfig(
    enforcement_mode="redact",
    enabled_categories={
        PolicyCategory.PROFANITY,
        PolicyCategory.HARASSMENT,
    },
    redaction_placeholder="[inappropriate content removed]",
)
```

### Compliance Auditing

```python
# Log everything for review
config = ContentPolicyConfig(
    enforcement_mode="audit",
    enable_audit_log=True,
    enable_detailed_logging=True,
    retention_days=365,  # Keep for 1 year
)
```

## Hooks Used

- **`component_pre_create`**: Scans component inputs before execution
- **`generation_post_call`**: Scans LLM outputs for policy violations

## Performance Considerations

- Regex patterns are pre-compiled for efficiency
- Fuzzy matching is more expensive (use sparingly)
- Consider `max_violations_per_request` to limit processing
- Audit logs are automatically pruned based on `retention_days`

## Testing

Run the example script:

```bash
python -m content_policy_filter.example
```

Or run specific examples:

```python
from content_policy_filter.example import example_basic_blocking
import asyncio

asyncio.run(example_basic_blocking())
```

## Contributing

To add new default rules or categories:

1. Add the category to `PolicyCategory` enum in `config.py`
2. Add rules to `get_default_rules()` in `detector.py`
3. Update documentation

## License

Same as Mellea project.

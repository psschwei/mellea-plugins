# Token Budget Enforcement Plugin

A production-grade plugin that prevents runaway costs by enforcing token usage limits at multiple levels: per-request, per-session, per-user, and globally.

## Overview

This plugin demonstrates how Mellea's hook system enables sophisticated cost control without modifying application code. The enforcer tracks token usage in real-time and blocks or warns when configured limits are exceeded.

## Features

### 1. **Multi-Level Budget Limits**
- **Per-Request**: Limit tokens for individual requests (prevent single expensive queries)
- **Per-Session**: Limit total tokens across a session (prevent runaway conversations)
- **Per-User Daily**: Limit tokens per user per day (fair usage enforcement)
- **Per-User Monthly**: Limit tokens per user per month (subscription tiers)
- **Global Daily**: Limit total tokens across all users (cost ceiling)

### 2. **Flexible Enforcement Modes**

**Strict Mode** (default):
- Blocks requests that would exceed budget
- Returns detailed error with budget status
- Prevents any overage

**Warn Mode**:
- Logs warnings but allows requests to proceed
- Useful for monitoring without disruption
- Gradual rollout of budget policies

**Soft Mode**:
- Allows small overages (configurable multiplier)
- Provides buffer for edge cases
- Balances strictness with usability

### 3. **Grace Period**
- Allow small overages even in strict mode
- Prevents blocking requests that barely exceed limit
- Configurable grace period tokens (e.g., 100 tokens)

### 4. **Token Estimation**
Three estimation strategies for pre-generation budget checks:

**Conservative** (default):
- Overestimates by 50% to be safe
- Prevents unexpected budget exhaustion
- Best for strict cost control

**Accurate**:
- Uses tiktoken or similar for precise estimation
- Balances accuracy and safety
- Recommended for most use cases

**Optimistic**:
- Underestimates by 20% to allow more requests
- Useful when limits are very conservative
- Risk of occasional overages

### 5. **Detailed Token Tracking**
- Separate tracking for input, output, and system tokens
- Configurable which token types count toward budget
- Actual token counts from backend (when available)
- Fallback to estimation when backend doesn't provide counts

### 6. **Cost Tracking**
- Estimate costs alongside token usage
- Configurable cost per 1K tokens
- Per-user, per-model cost attribution
- Detailed cost reports

### 7. **Budget Alerts**
- Configurable alert threshold (e.g., 80% of budget)
- Webhook integration for real-time notifications
- Prevents surprise budget exhaustion
- Proactive cost management

### 8. **Automatic Budget Resets**
- **Session**: Reset per session (default)
- **Daily**: Reset at midnight UTC
- **Monthly**: Reset on 1st of month
- **Never**: Cumulative tracking

### 9. **Comprehensive Reporting**
- Real-time budget status
- Detailed usage reports
- Token breakdown by user, model, request
- Historical usage tracking

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  Application Code (unchanged)                               │
│  m.instruct("Long prompt...")                               │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  generation_pre_call Hook                                   │
│  1. Estimate token usage for request                        │
│  2. Check against all configured limits                     │
│  3. Block if any limit would be exceeded (strict mode)      │
│  4. Send alert if approaching threshold                     │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  Backend.generate_from_context()                            │
│  Request proceeds if budget allows                          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  generation_post_call Hook                                  │
│  1. Extract actual token counts from response               │
│  2. Update all budget counters                              │
│  3. Track usage by user, model, request                     │
│  4. Calculate costs if enabled                              │
└─────────────────────────────────────────────────────────────┘
```

## Usage

### Basic Usage (Session Limit)

```python
from mellea import start_session
from token_budget_enforcement import TokenBudgetEnforcer, BudgetConfig

# Configure a simple session budget
config = BudgetConfig(
    session_token_limit=10000,  # 10K tokens per session
    enforcement_mode="strict"
)

enforcer = TokenBudgetEnforcer(config)

with start_session(backend="ollama", plugins=[enforcer]) as m:
    # Make requests until budget exhausted
    try:
        for i in range(100):
            result = m.instruct(f"Question {i}")
            print(result.value)
    except BudgetExceededError as e:
        print(f"Budget exhausted: {e}")
        print(f"Tokens used: {e.budget_status.session_tokens_used}")
```

### Per-Request Limit

```python
# Prevent individual expensive queries
config = BudgetConfig(
    session_token_limit=100000,  # High session limit
    request_token_limit=2000,    # But limit each request
    enforcement_mode="strict"
)

enforcer = TokenBudgetEnforcer(config)

with start_session(backend="ollama", plugins=[enforcer]) as m:
    # This will be blocked if it exceeds 2000 tokens
    try:
        result = m.instruct("Write a 10,000 word essay...")
    except BudgetExceededError as e:
        print(f"Request too large: {e}")
```

### Warn Mode (Monitoring)

```python
# Monitor usage without blocking
config = BudgetConfig(
    session_token_limit=5000,
    enforcement_mode="warn"  # Log warnings but continue
)

enforcer = TokenBudgetEnforcer(config)

with start_session(backend="ollama", plugins=[enforcer]) as m:
    # All requests proceed, warnings logged
    for i in range(10):
        result = m.instruct(f"Query {i}")
    
    # Check what would have been blocked
    report = enforcer.get_usage_report()
    print(f"Warned requests: {report['metrics']['warned_requests']}")
```

### Soft Mode (Allow Small Overages)

```python
# Allow 10% overage
config = BudgetConfig(
    session_token_limit=10000,
    enforcement_mode="soft",
    soft_limit_multiplier=1.1  # Allow up to 11,000 tokens
)

enforcer = TokenBudgetEnforcer(config)
```

### Per-User Daily Limits

```python
# Enforce fair usage per user
config = BudgetConfig(
    enable_per_user_tracking=True,
    user_daily_limit=50000,  # 50K tokens per user per day
    reset_period="daily"
)

enforcer = TokenBudgetEnforcer(config)

# User ID would be extracted from context in production
with start_session(backend="ollama", plugins=[enforcer]) as m:
    result = m.instruct("User query")
```

### Global Daily Limit

```python
# Set a cost ceiling for entire application
config = BudgetConfig(
    global_daily_limit=1000000,  # 1M tokens per day across all users
    reset_period="daily",
    enforcement_mode="strict"
)

enforcer = TokenBudgetEnforcer(config)
```

### Budget Alerts

```python
# Get notified when approaching limit
config = BudgetConfig(
    session_token_limit=10000,
    enable_budget_alerts=True,
    alert_threshold_pct=80.0,  # Alert at 80%
    alert_webhook="https://your-webhook.com/budget-alert"
)

enforcer = TokenBudgetEnforcer(config)

with start_session(backend="ollama", plugins=[enforcer]) as m:
    # Alert sent when 8000 tokens consumed
    for i in range(100):
        result = m.instruct(f"Query {i}")
        
        status = enforcer.get_budget_status()
        if status.alert_triggered:
            print("⚠️  Budget alert triggered!")
```

### Cost Tracking

```python
# Track estimated costs alongside tokens
config = BudgetConfig(
    session_token_limit=50000,
    enable_cost_tracking=True,
    cost_per_1k_tokens=0.002  # $0.002 per 1K tokens
)

enforcer = TokenBudgetEnforcer(config)

with start_session(backend="ollama", plugins=[enforcer]) as m:
    for i in range(10):
        result = m.instruct(f"Query {i}")
    
    report = enforcer.get_usage_report()
    print(f"Total cost: ${report['metrics']['total_cost_usd']:.4f}")
```

### Token Breakdown

```python
# Track input/output/system tokens separately
config = BudgetConfig(
    session_token_limit=10000,
    count_input_tokens=True,
    count_output_tokens=True,
    count_system_tokens=False,  # Don't count system prompt
    enable_detailed_logging=True
)

enforcer = TokenBudgetEnforcer(config)

with start_session(backend="ollama", plugins=[enforcer]) as m:
    result = m.instruct("Query")
    
    report = enforcer.get_usage_report()
    print(f"Input: {report['metrics']['total_input_tokens']}")
    print(f"Output: {report['metrics']['total_output_tokens']}")
    print(f"System: {report['metrics']['total_system_tokens']}")
```

### Grace Period

```python
# Allow small overages in strict mode
config = BudgetConfig(
    session_token_limit=10000,
    enforcement_mode="strict",
    grace_period_tokens=500  # Allow up to 10,500 tokens
)

enforcer = TokenBudgetEnforcer(config)
```

### Custom Estimation Method

```python
# Use different estimation strategies
config = BudgetConfig(
    session_token_limit=10000,
    token_estimation_method="conservative"  # or "accurate", "optimistic"
)

enforcer = TokenBudgetEnforcer(config)
```

## Real-World Use Cases

### Free Tier Limits

```python
# Implement free tier with 1000 tokens/day
config = BudgetConfig(
    enable_per_user_tracking=True,
    user_daily_limit=1000,
    reset_period="daily",
    enforcement_mode="strict"
)
```

### Department Budget Controls

```python
# Allocate budget to departments
config = BudgetConfig(
    session_token_limit=100000,  # Per department session
    enable_cost_tracking=True,
    cost_per_1k_tokens=0.002
)
```

### Preventing Accidental Expensive Operations

```python
# Catch runaway requests early
config = BudgetConfig(
    request_token_limit=5000,  # Max 5K per request
    enforcement_mode="strict"
)
```

### Development/Testing Environments

```python
# Monitor usage without blocking
config = BudgetConfig(
    session_token_limit=50000,
    enforcement_mode="warn",
    enable_detailed_logging=True
)
```

### Production Cost Control

```python
# Comprehensive production setup
config = BudgetConfig(
    session_token_limit=100000,
    request_token_limit=10000,
    user_daily_limit=500000,
    global_daily_limit=10000000,
    enforcement_mode="soft",
    soft_limit_multiplier=1.05,
    enable_budget_alerts=True,
    alert_threshold_pct=85.0,
    enable_cost_tracking=True,
    reset_period="daily"
)
```

## Budget Status API

```python
# Get current budget status
status = enforcer.get_budget_status()

print(f"Session tokens used: {status.session_tokens_used}")
print(f"Session tokens remaining: {status.session_tokens_remaining}")
print(f"Budget exhausted: {status.budget_exhausted}")
print(f"Alert triggered: {status.alert_triggered}")
print(f"Total cost: ${status.total_cost_usd:.4f}")
```

## Usage Report API

```python
# Get detailed usage report
report = enforcer.get_usage_report()

print(f"Total requests: {report['metrics']['total_requests']}")
print(f"Total tokens: {report['metrics']['total_tokens_used']}")
print(f"Avg tokens/request: {report['metrics']['avg_tokens_per_request']}")
print(f"Peak tokens/request: {report['metrics']['peak_tokens_per_request']}")
print(f"Blocked requests: {report['metrics']['blocked_requests']}")
print(f"Total cost: ${report['metrics']['total_cost_usd']:.4f}")

# By user
print(f"Tokens by user: {report['by_user']}")

# By model
print(f"Tokens by model: {report['by_model']}")

# Recent usage
for usage in report['recent_usage']:
    print(f"Request {usage['request_id']}: {usage['total_tokens']} tokens")
```

## Performance Characteristics

### Overhead
- Token estimation: ~1-2ms per request
- Budget checks: <1ms per request
- Usage tracking: <1ms per request
- Total overhead: ~2-4ms per request (negligible)

### Accuracy
- Conservative estimation: ~150% of actual (safe)
- Accurate estimation: ~100% of actual (with tiktoken)
- Optimistic estimation: ~80% of actual (risky)

### Memory Usage
- Minimal: ~1KB per request in history
- Configurable history retention
- Automatic cleanup on budget resets

## Testing

```bash
# Run the example
uv run python token_budget_enforcement/example.py

# Run tests (if implemented)
uv run pytest token_budget_enforcement/test_enforcer.py -v
```

## Configuration Reference

See `config.py` for full configuration options including:
- All budget limit types
- Enforcement modes
- Token estimation methods
- Alert configuration
- Cost tracking settings
- Reset periods

## Best Practices

1. **Start with Warn Mode**: Monitor usage before enforcing strict limits
2. **Use Soft Mode in Production**: Allow small overages for better UX
3. **Set Request Limits**: Prevent individual expensive queries
4. **Enable Alerts**: Get notified before budget exhaustion
5. **Track Costs**: Understand actual spending patterns
6. **Use Grace Periods**: Avoid blocking requests that barely exceed limits
7. **Reset Appropriately**: Choose reset period based on use case
8. **Monitor Reports**: Regularly review usage patterns

## Common Patterns

### Subscription Tiers

```python
# Free tier
free_config = BudgetConfig(user_daily_limit=1000)

# Pro tier
pro_config = BudgetConfig(user_daily_limit=100000)

# Enterprise tier
enterprise_config = BudgetConfig(user_daily_limit=None)  # Unlimited
```

### Cost Centers

```python
# Track spending by department/project
config = BudgetConfig(
    session_token_limit=100000,
    enable_cost_tracking=True,
    enable_detailed_logging=True
)

# Extract cost reports per session
report = enforcer.get_usage_report()
allocate_cost_to_department(report['metrics']['total_cost_usd'])
```

### Rate Limiting

```python
# Combine with request limits for rate limiting
config = BudgetConfig(
    request_token_limit=1000,  # Max 1K per request
    user_daily_limit=50000,    # Max 50K per day
    enforcement_mode="strict"
)
```

## License

Same as Mellea (MIT)

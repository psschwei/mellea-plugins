# Cost Tracker Plugin

Monitor and report LLM spending across sessions with detailed breakdowns by user, model, and component, plus budget management and cost forecasting.

## Features

- **Real-time Cost Tracking**: Monitor spending as it happens
- **Multi-dimensional Breakdowns**: Track costs by user, session, model, and component
- **Budget Management**: Set limits and receive alerts when approaching or exceeding budget
- **Cost Forecasting**: Predict future spending based on historical usage
- **Multiple Export Formats**: JSON, CSV, or text reports
- **Auto-export**: Automatically save cost data at intervals
- **Flexible Pricing**: Configure model-specific costs or use defaults
- **Token Usage Tracking**: Monitor input, output, and total token consumption
- **Budget Enforcement**: Optionally block requests when budget is exceeded

## Installation

The cost tracker plugin is included with Mellea. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession
from cost_tracker import CostTrackerPlugin, CostTrackerConfig

# Configure cost tracker
config = CostTrackerConfig(
    budget_limit=10.0,  # $10 budget
    alert_threshold=80.0,  # Alert at 80%
    track_by_model=True
)

# Create plugin and session
plugin = CostTrackerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Use session normally
@session.generative
def summarize_text(text: str) -> str:
    """Summarize the given text."""
    ...

result = summarize_text("Long text here...")

# Get cost report
report = plugin.get_report()
print(report)
print(f"Total cost: ${plugin.get_total_cost():.4f}")
```

## Configuration

### CostTrackerConfig

```python
@dataclass
class CostTrackerConfig:
    """Configuration for cost tracking.
    
    Attributes:
        enabled: Enable cost tracking (default: True)
        track_by_user: Track costs per user (default: False)
        track_by_session: Track costs per session (default: True)
        track_by_model: Track costs per model (default: True)
        track_by_component: Track costs per component/function (default: False)
        default_input_cost_per_1k: Default cost per 1k input tokens in USD (default: 0.01)
        default_output_cost_per_1k: Default cost per 1k output tokens in USD (default: 0.03)
        model_costs: Model-specific pricing overrides (default: {})
        budget_limit: Maximum budget in USD, 0 = unlimited (default: 0.0)
        budget_period: Budget period - session, daily, weekly, monthly (default: session)
        alert_threshold: Alert when cost reaches this percentage of budget (default: 80.0)
        alert_on_threshold: Enable budget threshold alerts (default: True)
        alert_on_overage: Alert when budget is exceeded (default: True)
        block_on_overage: Block requests when budget exceeded (default: False)
        currency: Currency symbol for display (default: USD)
        decimal_places: Decimal places for cost display (default: 4)
        include_free_models: Include free/local models in tracking (default: True)
        export_format: Export format - json, csv, text (default: json)
        auto_export_interval: Seconds between auto-exports, 0 = disabled (default: 0.0)
        export_path: Path for cost exports (default: None)
        report_on_cleanup: Generate report on session cleanup (default: True)
        forecast_enabled: Enable cost forecasting (default: False)
        forecast_window: Days to forecast (default: 7)
        tags: Custom tags for cost attribution (default: {})
    """
```

## Usage Examples

### Basic Cost Tracking

```python
from cost_tracker import CostTrackerPlugin, CostTrackerConfig

config = CostTrackerConfig(
    track_by_model=True,
    track_by_component=True
)

plugin = CostTrackerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Use session normally, costs are tracked automatically
```

### Budget Management

```python
# Set budget with alerts
config = CostTrackerConfig(
    budget_limit=50.0,  # $50 budget
    alert_threshold=80.0,  # Alert at $40 (80%)
    alert_on_threshold=True,
    alert_on_overage=True,
    block_on_overage=False  # Don't block, just alert
)

plugin = CostTrackerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Check budget status
if plugin.is_over_budget():
    print("⚠️ Over budget!")
```

### Budget Enforcement

```python
# Block requests when budget exceeded
config = CostTrackerConfig(
    budget_limit=10.0,
    block_on_overage=True  # Raise error when exceeded
)

plugin = CostTrackerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Requests will raise RuntimeError when budget exceeded
```

### Custom Model Pricing

```python
# Configure model-specific costs
config = CostTrackerConfig(
    model_costs={
        "gpt-4": {
            "input": 0.03,   # $0.03 per 1k input tokens
            "output": 0.06   # $0.06 per 1k output tokens
        },
        "gpt-3.5-turbo": {
            "input": 0.001,  # $0.001 per 1k input tokens
            "output": 0.002  # $0.002 per 1k output tokens
        },
        "claude-3-opus": {
            "input": 0.015,
            "output": 0.075
        }
    }
)

plugin = CostTrackerPlugin(config)
```

### Cost Forecasting

```python
# Enable cost forecasting
config = CostTrackerConfig(
    forecast_enabled=True,
    forecast_window=7  # Forecast 7 days ahead
)

plugin = CostTrackerPlugin(config)
session = MelleaSession(plugins=[plugin])

# ... use session ...

# Get forecast
forecast = plugin.get_forecast()
print(f"Daily average: ${forecast['daily_average']:.4f}")
print(f"7-day forecast: ${forecast['forecast_cost']:.4f}")
```

### Multi-dimensional Tracking

```python
# Track by user, model, and component
config = CostTrackerConfig(
    track_by_user=True,
    track_by_model=True,
    track_by_component=True
)

plugin = CostTrackerPlugin(config)
session = MelleaSession(plugins=[plugin])

# ... use session ...

# Get breakdowns
by_user = plugin.get_cost_by_user()
by_model = plugin.get_cost_by_model()
by_component = plugin.get_cost_by_component()

print("Cost by user:", by_user)
print("Cost by model:", by_model)
print("Cost by component:", by_component)
```

### Auto-export

```python
# Automatically export cost data
config = CostTrackerConfig(
    auto_export_interval=300.0,  # Export every 5 minutes
    export_path="/var/log/mellea/costs.json",
    export_format="json"
)

plugin = CostTrackerPlugin(config)
# Cost data will be automatically exported
```

### Custom Tags

```python
# Add custom tags for cost attribution
config = CostTrackerConfig(
    tags={
        "department": "engineering",
        "project": "chatbot-v2",
        "environment": "production"
    }
)

plugin = CostTrackerPlugin(config)
```

## Report Formats

### Text Format

```python
report = plugin.get_report(format="text")
print(report)
```

**Example Output:**
```
Cost Tracker Report
==================================================

Total Cost: $12.3456 USD
Total Entries: 150

Token Usage:
  Input: 50,000
  Output: 25,000
  Total: 75,000

Budget:
  Limit: $50.0000
  Used: $12.3456
  Remaining: $37.6544
  Percentage: 24.7%

Cost by Model:
  gpt-4: $8.5000
  gpt-3.5-turbo: $3.8456

Cost by Component:
  summarize_text: $6.2000
  analyze_sentiment: $4.1456
  extract_keywords: $2.0000
```

### JSON Format

```python
report = plugin.get_report(format="json")
print(report)
```

**Example Output:**
```json
{
  "total_cost": 12.3456,
  "currency": "USD",
  "total_entries": 150,
  "token_usage": {
    "input": 50000,
    "output": 25000,
    "total": 75000
  },
  "budget": {
    "limit": 50.0,
    "used": 12.3456,
    "remaining": 37.6544,
    "percentage": 24.69
  },
  "by_model": {
    "gpt-4": 8.5,
    "gpt-3.5-turbo": 3.8456
  },
  "by_component": {
    "summarize_text": 6.2,
    "analyze_sentiment": 4.1456,
    "extract_keywords": 2.0
  },
  "forecast": {
    "daily_average": 1.7636,
    "forecast_days": 7,
    "forecast_cost": 12.3452,
    "forecast_date": "2024-01-22T10:30:00"
  }
}
```

### CSV Format

```python
report = plugin.get_report(format="csv")
print(report)
```

**Example Output:**
```csv
timestamp,model_id,input_tokens,output_tokens,total_tokens,input_cost,output_cost,total_cost,user_id,session_id,component
1705920000.123,gpt-4,100,50,150,0.0030,0.0030,0.0060,user123,session456,summarize_text
1705920001.456,gpt-3.5-turbo,200,100,300,0.0002,0.0002,0.0004,user123,session456,analyze_sentiment
```

## Use Cases

### 1. Department Budget Controls

Track and limit spending by department:

```python
config = CostTrackerConfig(
    budget_limit=1000.0,  # $1000/month
    budget_period="monthly",
    track_by_user=True,
    alert_threshold=90.0,
    tags={"department": "ml-research"}
)

plugin = CostTrackerPlugin(config)
```

### 2. Cost Center Allocation

Attribute costs to specific projects:

```python
config = CostTrackerConfig(
    track_by_component=True,
    export_format="csv",
    auto_export_interval=3600.0,  # Hourly exports
    export_path="/billing/costs.csv",
    tags={
        "cost_center": "CC-1234",
        "project": "customer-support-bot"
    }
)

plugin = CostTrackerPlugin(config)
```

### 3. Free Tier Limits

Enforce free tier token limits:

```python
config = CostTrackerConfig(
    budget_limit=0.10,  # $0.10 for free tier
    block_on_overage=True,  # Block when exceeded
    alert_threshold=80.0,
    track_by_user=True
)

plugin = CostTrackerPlugin(config)
```

### 4. Cost Optimization Analysis

Identify expensive operations:

```python
config = CostTrackerConfig(
    track_by_model=True,
    track_by_component=True,
    export_format="json",
    report_on_cleanup=True
)

plugin = CostTrackerPlugin(config)

# ... use session ...

# Analyze costs
by_component = plugin.get_cost_by_component()
most_expensive = max(by_component.items(), key=lambda x: x[1])
print(f"Most expensive component: {most_expensive[0]} (${most_expensive[1]:.4f})")
```

### 5. Billing Customers

Track costs for customer billing:

```python
config = CostTrackerConfig(
    track_by_user=True,
    track_by_session=True,
    export_format="csv",
    auto_export_interval=3600.0,
    export_path="/billing/customer_costs.csv",
    tags={"customer_id": "CUST-123"}
)

plugin = CostTrackerPlugin(config)
```

## API Reference

### CostTrackerPlugin

#### Methods

- `get_report(format: str | None = None) -> str`: Get cost report
- `get_total_cost() -> float`: Get total cost
- `get_cost_by_model() -> dict[str, float]`: Get costs by model
- `get_cost_by_user() -> dict[str, float]`: Get costs by user
- `get_cost_by_component() -> dict[str, float]`: Get costs by component
- `get_forecast() -> dict[str, Any]`: Get cost forecast
- `is_over_budget() -> bool`: Check if over budget
- `get_stats() -> dict[str, Any]`: Get tracker statistics
- `reset() -> None`: Reset all tracking data

## Monitoring & Alerts

### Budget Alerts

The plugin automatically logs warnings when:
- Cost reaches alert threshold (default 80% of budget)
- Cost exceeds budget limit

```python
config = CostTrackerConfig(
    budget_limit=100.0,
    alert_threshold=80.0,  # Alert at $80
    alert_on_threshold=True,
    alert_on_overage=True
)
```

### Budget Enforcement

Optionally block requests when budget is exceeded:

```python
config = CostTrackerConfig(
    budget_limit=50.0,
    block_on_overage=True  # Raises RuntimeError
)

try:
    result = my_function()
except RuntimeError as e:
    print(f"Budget exceeded: {e}")
```

## Best Practices

1. **Set Realistic Budgets**: Base limits on historical usage patterns
2. **Enable Alerts**: Get notified before exceeding budget
3. **Track by Component**: Identify expensive operations
4. **Use Custom Pricing**: Configure accurate model costs
5. **Export Regularly**: Save cost data for analysis
6. **Monitor Forecasts**: Plan for future spending
7. **Tag Appropriately**: Use tags for cost attribution
8. **Review Reports**: Regularly analyze spending patterns

## Performance Considerations

- **Overhead**: Minimal (<0.1% for most workloads)
- **Memory**: Stores all cost entries in memory
- **Storage**: Consider auto-export for long-running sessions

## Troubleshooting

### Costs Not Tracking

- Check `enabled=True` in config
- Verify backend returns usage information
- Ensure plugin is added to session

### Inaccurate Costs

- Update `model_costs` with correct pricing
- Verify token counts from backend
- Check that model_id matches configuration

### Budget Not Enforcing

- Verify `block_on_overage=True`
- Check that `budget_limit > 0`
- Ensure costs are being tracked

### Missing Breakdowns

- Enable tracking: `track_by_user=True`, etc.
- Verify identifiers are being passed
- Check that data exists for breakdown

## Integration with Other Plugins

### With Token Budget Enforcement

```python
from token_budget_enforcement import TokenBudgetPlugin, TokenBudgetConfig
from cost_tracker import CostTrackerPlugin, CostTrackerConfig

# Enforce both token and cost budgets
token_budget = TokenBudgetPlugin(TokenBudgetConfig(max_tokens=10000))
cost_tracker = CostTrackerPlugin(CostTrackerConfig(budget_limit=10.0))

session = MelleaSession(plugins=[token_budget, cost_tracker])
```

### With Telemetry Collector

```python
from telemetry_collector import TelemetryCollectorPlugin, TelemetryConfig
from cost_tracker import CostTrackerPlugin, CostTrackerConfig

# Combine metrics and cost tracking
telemetry = TelemetryCollectorPlugin(TelemetryConfig(backend="prometheus"))
cost_tracker = CostTrackerPlugin(CostTrackerConfig(track_by_model=True))

session = MelleaSession(plugins=[telemetry, cost_tracker])
```

### With Audit Logger

```python
from audit_logger import AuditLoggerPlugin, AuditLoggerConfig
from cost_tracker import CostTrackerPlugin, CostTrackerConfig

# Audit trails with cost tracking
audit = AuditLoggerPlugin(AuditLoggerConfig(log_performance_metrics=True))
cost_tracker = CostTrackerPlugin(CostTrackerConfig(export_format="json"))

session = MelleaSession(plugins=[audit, cost_tracker])
```

## Limitations

- **In-Memory Storage**: Cost data lost on crash (use auto-export)
- **No Cross-Session Aggregation**: Each session tracks independently
- **Estimated Costs**: Based on token counts, may not match actual billing
- **No Real-time Billing**: Does not integrate with provider billing APIs

## Contributing

To improve this plugin:
1. Add real-time billing API integration
2. Implement persistent storage
3. Add more sophisticated forecasting
4. Improve cost estimation accuracy
5. Add budget period enforcement (daily, weekly, monthly)

See [CONTRIBUTING.md](../CONTRIBUTING.md) for guidelines.

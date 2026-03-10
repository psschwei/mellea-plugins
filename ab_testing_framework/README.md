# A/B Testing Framework Plugin

Compare model outputs for quality and cost optimization through systematic experimentation.

## Features

- **Traffic Splitting**: Multiple strategies (equal, weighted, champion/challenger, gradual rollout)
- **Statistical Analysis**: Automatic significance testing with configurable confidence levels
- **Quality Metrics**: Track latency, cost, quality scores, and user feedback
- **LLM-as-Judge**: Optional LLM-based quality evaluation
- **Auto Winner Selection**: Automatically determine winner when statistically significant
- **Gradual Rollout**: Incrementally increase traffic to challenger variant
- **Deterministic Assignment**: Consistent variant assignment based on input hash
- **Multiple Export Formats**: JSON, CSV, and text reports
- **Real-time Tracking**: Monitor test progress and metrics in real-time
- **Cost Comparison**: Track and compare costs between variants

## Quick Start

```python
from mellea import Session, generative
from ab_testing_framework import (
    ABTestingPlugin,
    ABTestConfig,
    TrafficSplitStrategy,
)

# Configure A/B test
config = ABTestConfig(
    test_name="gpt4_vs_claude",
    variant_a_model="gpt-4",
    variant_b_model="claude-3",
    traffic_split_strategy=TrafficSplitStrategy.EQUAL,
    auto_winner_selection=True,
)

# Create plugin
plugin = ABTestingPlugin(config)

# Use in session
session = Session(
    backend="gpt-4",  # Will be overridden by plugin
    plugins=[plugin],
)

@generative
def summarize(text: str) -> str:
    """Summarize the text."""
    ...

# Use normally - traffic is automatically split
summary = summarize("Long text here...")

# Get results
results = plugin.get_results()
print(results)
```

## Configuration

### ABTestConfig

```python
@dataclass
class ABTestConfig:
    # Test Definition
    enabled: bool = True
    test_name: str = "default_test"
    variant_a_model: str = ""  # Required
    variant_b_model: str = ""  # Required
    
    # Traffic Splitting
    traffic_split_strategy: TrafficSplitStrategy = TrafficSplitStrategy.EQUAL
    variant_a_weight: float = 0.5
    variant_b_weight: float = 0.5
    
    # Statistical Analysis
    min_sample_size: int = 100
    confidence_level: float = 0.95
    winner_selection_threshold: float = 0.05
    
    # Quality Tracking
    track_quality_metrics: bool = True
    quality_metric_types: list[str] = ["latency", "cost"]
    use_llm_judge: bool = False
    llm_judge_model: str | None = None
    llm_judge_criteria: list[str] = ["relevance", "coherence", "accuracy"]
    
    # User Feedback
    track_user_feedback: bool = False
    
    # Winner Selection
    auto_winner_selection: bool = False
    
    # Gradual Rollout
    gradual_rollout_increment: float = 0.1
    gradual_rollout_interval: int = 24  # hours
    
    # Export & Logging
    export_results: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    export_interval: float = 0.0  # 0 = on cleanup only
    log_variant_assignments: bool = True
    
    # Advanced
    deterministic_assignment: bool = False
    track_cost_comparison: bool = True
    track_latency_comparison: bool = True
    diversity_maximization: bool = False
```

### Traffic Split Strategies

```python
class TrafficSplitStrategy(Enum):
    EQUAL = "equal"                          # 50/50 split
    WEIGHTED = "weighted"                    # Custom weights
    CHAMPION_CHALLENGER = "champion_challenger"  # 90/10 split
    GRADUAL_ROLLOUT = "gradual_rollout"     # Gradually increase B
```

## Usage Examples

### Basic A/B Test

```python
config = ABTestConfig(
    test_name="model_comparison",
    variant_a_model="gpt-3.5-turbo",
    variant_b_model="gpt-4",
    traffic_split_strategy=TrafficSplitStrategy.EQUAL,
)

plugin = ABTestingPlugin(config)
session = Session(backend="gpt-3.5-turbo", plugins=[plugin])

# Traffic is automatically split 50/50
```

### Champion/Challenger Test

```python
config = ABTestConfig(
    test_name="new_model_test",
    variant_a_model="gpt-4",  # Champion (90%)
    variant_b_model="gpt-4-turbo",  # Challenger (10%)
    traffic_split_strategy=TrafficSplitStrategy.CHAMPION_CHALLENGER,
    variant_a_weight=0.9,
    variant_b_weight=0.1,
)

plugin = ABTestingPlugin(config)
# 90% of traffic goes to champion, 10% to challenger
```

### Gradual Rollout

```python
config = ABTestConfig(
    test_name="gradual_migration",
    variant_a_model="old-model",
    variant_b_model="new-model",
    traffic_split_strategy=TrafficSplitStrategy.GRADUAL_ROLLOUT,
    gradual_rollout_increment=0.1,  # Increase by 10%
    gradual_rollout_interval=24,    # Every 24 hours
)

plugin = ABTestingPlugin(config)
# Traffic to B increases by 10% every 24 hours
```

### Auto Winner Selection

```python
config = ABTestConfig(
    test_name="auto_winner",
    variant_a_model="model-a",
    variant_b_model="model-b",
    auto_winner_selection=True,
    min_sample_size=100,
    winner_selection_threshold=0.05,  # p < 0.05
)

plugin = ABTestingPlugin(config)

# After 100+ samples per variant, winner is automatically determined
# if difference is statistically significant (p < 0.05)

winner_info = plugin.get_winner()
if winner_info:
    variant, confidence = winner_info
    print(f"Winner: Variant {variant} (confidence: {confidence:.1%})")
```

### Deterministic Assignment

```python
config = ABTestConfig(
    test_name="deterministic_test",
    variant_a_model="model-a",
    variant_b_model="model-b",
    deterministic_assignment=True,  # Same input → same variant
)

plugin = ABTestingPlugin(config)

# Same input will always get the same variant
# Useful for reproducibility and debugging
```

### With LLM Judge

```python
config = ABTestConfig(
    test_name="quality_test",
    variant_a_model="fast-model",
    variant_b_model="quality-model",
    use_llm_judge=True,
    llm_judge_model="gpt-4",
    llm_judge_criteria=["relevance", "coherence", "accuracy"],
)

plugin = ABTestingPlugin(config)

# Outputs are evaluated by GPT-4 for quality
# (Note: LLM judge integration is a placeholder - implement as needed)
```

### Custom Weights

```python
config = ABTestConfig(
    test_name="weighted_test",
    variant_a_model="model-a",
    variant_b_model="model-b",
    traffic_split_strategy=TrafficSplitStrategy.WEIGHTED,
    variant_a_weight=0.7,  # 70% to A
    variant_b_weight=0.3,  # 30% to B
)

plugin = ABTestingPlugin(config)
```

## Use Cases

### 1. Model Evaluation

Compare two models to determine which performs better:

```python
config = ABTestConfig(
    test_name="model_eval",
    variant_a_model="gpt-4",
    variant_b_model="claude-3",
    min_sample_size=200,
    auto_winner_selection=True,
)
```

### 2. Cost Optimization

Test if a cheaper model provides acceptable quality:

```python
config = ABTestConfig(
    test_name="cost_optimization",
    variant_a_model="gpt-4",  # Expensive
    variant_b_model="gpt-3.5-turbo",  # Cheaper
    track_cost_comparison=True,
    track_quality_metrics=True,
)

# Analyze cost vs quality tradeoff
results = plugin.get_results()
print(f"Cost savings: {results['cost']['percent_change']:.1f}%")
```

### 3. Gradual Migration

Safely migrate to a new model:

```python
config = ABTestConfig(
    test_name="migration",
    variant_a_model="old-model",
    variant_b_model="new-model",
    traffic_split_strategy=TrafficSplitStrategy.GRADUAL_ROLLOUT,
    gradual_rollout_increment=0.1,
    gradual_rollout_interval=24,
)

# Traffic gradually shifts to new model
# Monitor for issues before full rollout
```

### 4. Prompt Engineering

Test different prompts with the same model:

```python
# Use two different system prompts
config = ABTestConfig(
    test_name="prompt_test",
    variant_a_model="gpt-4",  # With prompt A
    variant_b_model="gpt-4",  # With prompt B
    deterministic_assignment=True,
)

# Modify prompts in your @generative functions
# based on which variant is selected
```

### 5. Performance Testing

Compare latency and throughput:

```python
config = ABTestConfig(
    test_name="performance",
    variant_a_model="fast-model",
    variant_b_model="slow-model",
    track_latency_comparison=True,
    min_sample_size=500,
)

results = plugin.get_results()
print(f"Latency difference: {results['latency']['difference']:.3f}s")
```

## API Reference

### ABTestingPlugin

```python
class ABTestingPlugin(MelleaPlugin):
    def __init__(self, config: ABTestConfig | None = None)
    def get_results(self) -> dict[str, Any]
    def export_results(self, format: str | None = None) -> str
    def get_winner(self) -> tuple[str, float] | None
    def reset(self) -> None
```

### ABTestFramework

```python
class ABTestFramework:
    def __init__(self, config: ABTestConfig | None = None)
    def assign_variant(self, input_text: str | None = None) -> tuple[Literal["A", "B"], str]
    def record_result(
        self,
        variant: Literal["A", "B"],
        model_id: str,
        latency: float,
        cost: float = 0.0,
        quality_score: float | None = None,
        user_feedback: float | None = None,
        input_text: str | None = None,
        **metadata: Any,
    ) -> None
    def get_results(self) -> dict[str, Any]
    def export_results(self, format: str | None = None) -> str
    def reset(self) -> None
```

## Hooks Used

- `generation_pre_call`: Assign variant and override model
- `generation_post_call`: Record test results
- `session_cleanup`: Export final results

## Best Practices

### 1. Sufficient Sample Size

```python
# Don't conclude too early
config = ABTestConfig(
    min_sample_size=100,  # At least 100 samples per variant
)
```

### 2. Statistical Significance

```python
# Use appropriate confidence level
config = ABTestConfig(
    confidence_level=0.95,  # 95% confidence
    winner_selection_threshold=0.05,  # p < 0.05
)
```

### 3. Gradual Rollout for Safety

```python
# Start small, increase gradually
config = ABTestConfig(
    traffic_split_strategy=TrafficSplitStrategy.GRADUAL_ROLLOUT,
    gradual_rollout_increment=0.1,  # 10% at a time
    gradual_rollout_interval=24,    # Wait 24h between increases
)
```

### 4. Track Multiple Metrics

```python
# Don't optimize for just one metric
config = ABTestConfig(
    track_latency_comparison=True,
    track_cost_comparison=True,
    track_quality_metrics=True,
)
```

### 5. Use Deterministic Assignment for Debugging

```python
# Reproducible results for debugging
config = ABTestConfig(
    deterministic_assignment=True,
)
```

## Troubleshooting

### Issue: Not Enough Samples

**Solution**: Lower min_sample_size or run more requests

```python
config = ABTestConfig(
    min_sample_size=50,  # Lower threshold
)
```

### Issue: No Winner Determined

**Solution**: Check if difference is statistically significant

```python
results = plugin.get_results()
sig = results['statistical_significance']
print(f"P-value: {sig['p_value']}")
print(f"Significant: {sig['significant']}")
```

### Issue: Uneven Traffic Split

**Solution**: Verify weights sum to 1.0

```python
config = ABTestConfig(
    variant_a_weight=0.6,
    variant_b_weight=0.4,  # Must sum to 1.0
)
```

### Issue: Results Not Exporting

**Solution**: Enable export and check format

```python
config = ABTestConfig(
    export_results=True,
    export_format="json",
)
```

## Integration Examples

### With Latency Monitor

```python
from ab_testing_framework import ABTestingPlugin
from latency_monitor import LatencyMonitorPlugin

ab_plugin = ABTestingPlugin(config)
latency_plugin = LatencyMonitorPlugin()

session = Session(
    backend="gpt-4",
    plugins=[ab_plugin, latency_plugin],
)

# Track both A/B test results and latency metrics
```

### With Cost Tracker

```python
from ab_testing_framework import ABTestingPlugin
from cost_tracker import CostTrackerPlugin

ab_plugin = ABTestingPlugin(config)
cost_plugin = CostTrackerPlugin()

session = Session(
    backend="gpt-4",
    plugins=[ab_plugin, cost_plugin],
)

# Compare costs between variants and track total spending
```

### With Telemetry Collector

```python
from ab_testing_framework import ABTestingPlugin
from telemetry_collector import TelemetryCollectorPlugin

ab_plugin = ABTestingPlugin(config)
telemetry_plugin = TelemetryCollectorPlugin()

session = Session(
    backend="gpt-4",
    plugins=[ab_plugin, telemetry_plugin],
)

# Send A/B test metrics to monitoring systems
```

## Performance Considerations

- **Overhead**: Minimal (<1ms per request)
- **Memory**: O(n) where n is number of test results
- **CPU**: Statistical calculations are O(n log n) but infrequent
- **Recommended sample size**: 100-1000 per variant for most use cases

## Statistical Methods

The framework uses a simplified t-test for statistical significance. For production use, consider:

1. **Welch's t-test**: For unequal variances
2. **Mann-Whitney U test**: For non-normal distributions
3. **Bayesian A/B testing**: For continuous monitoring
4. **Sequential testing**: For early stopping

## Export Formats

### JSON

```json
{
  "test_name": "model_comparison",
  "variant_a_model": "gpt-4",
  "variant_b_model": "claude-3",
  "latency": {
    "A": {"mean": 1.234},
    "B": {"mean": 1.456}
  },
  "statistical_significance": {
    "p_value": 0.023,
    "significant": true
  }
}
```

### CSV

```csv
variant,model_id,latency,cost,quality_score,timestamp
A,gpt-4,1.234,0.01,,1234567890.123
B,claude-3,1.456,0.015,,1234567891.234
```

### Text

```
A/B Test Results: model_comparison
============================================================
Variant A: gpt-4
Variant B: claude-3
Duration: 2.5 hours
Sample Sizes: A=150, B=145

Latency Comparison:
  Variant A: 1.234s
  Variant B: 1.456s
  Difference: 0.222s (+18.0%)
```

## License

Same as Mellea project.

# Multi-Model Ensemble Plugin

Combine outputs from multiple models using various voting strategies to improve accuracy, robustness, and reduce model bias.

## Features

- **Multiple Voting Strategies**: Majority, weighted, confidence-based, quality-based, unanimous, best-of-n
- **Parallel Execution**: Run models concurrently for faster results
- **Cost Optimization**: Consider model costs in selection decisions
- **Quality Assessment**: Score and compare output quality
- **Confidence Weighting**: Weight outputs by model confidence
- **Diversity Maximization**: Prefer diverse outputs when appropriate
- **Fallback Support**: Automatic fallback to backup model if ensemble fails
- **Result Caching**: Cache ensemble results to reduce costs
- **Agreement Tracking**: Monitor how often models agree
- **Performance Metrics**: Track which models are selected most often

## Quick Start

```python
from mellea import Session
from multi_model_ensemble import MultiModelEnsemblePlugin, MultiModelEnsembleConfig

# Create configuration
config = MultiModelEnsembleConfig(
    model_ids=[
        "ollama/llama3.2:1b",
        "ollama/llama3.2:3b",
        "ollama/qwen2.5:3b"
    ],
    voting_strategy="majority",
    parallel_execution=True
)

# Create plugin
plugin = MultiModelEnsemblePlugin(config)

# Use with session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin]
)

# Your generations will use ensemble automatically
# Get statistics
stats = plugin.get_stats()
print(f"Agreement: {stats.get('avg_agreement', 0):.2f}")
```

## Configuration

### Basic Configuration

```python
from multi_model_ensemble import MultiModelEnsembleConfig

config = MultiModelEnsembleConfig(
    enabled=True,                    # Enable ensemble
    model_ids=[                      # Models to use
        "model1",
        "model2",
        "model3"
    ],
    voting_strategy="majority",      # Voting strategy
    parallel_execution=True,         # Run in parallel
)
```

### Voting Strategies

#### Majority Voting

Simple majority vote - most common output wins:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority"
)
```

#### Weighted Voting

Weight votes by model preference:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="weighted",
    model_weights={
        "model1": 2.0,  # Double weight
        "model2": 1.0,
        "model3": 1.0,
    }
)
```

#### Confidence-Based

Select output with highest confidence:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="confidence",
    require_confidence=True,
    min_confidence=0.7
)
```

#### Quality-Based

Select output with highest quality score:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="quality",
    enable_quality_scoring=True
)
```

#### Unanimous

Require all models to agree:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="unanimous",
    log_disagreements=True
)
```

#### Best-of-N

Select best output considering multiple factors:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="best_of_n",
    confidence_weighted=True,
    enable_quality_scoring=True,
    cost_aware=True
)
```

### Cost Optimization

```python
config = MultiModelEnsembleConfig(
    model_ids=["cheap_model", "expensive_model", "medium_model"],
    voting_strategy="best_of_n",
    cost_aware=True,
    max_cost_per_request=0.01,
    prefer_cheaper_models=True
)
```

### Fallback Configuration

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2"],
    voting_strategy="majority",
    enable_fallback=True,
    fallback_model="reliable_model",
    min_successful_models=2
)
```

### Caching

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority",
    cache_results=True,
    cache_ttl=3600.0  # 1 hour
)
```

### Metrics and Logging

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority",
    track_metrics=True,
    track_agreement=True,
    track_performance=True,
    log_decisions=True,
    log_disagreements=True,
    log_details=True
)
```

## Usage Examples

### Example 1: Basic Majority Voting

```python
from mellea import Session, generative
from multi_model_ensemble import MultiModelEnsemblePlugin, MultiModelEnsembleConfig

@generative
def answer_question(question: str) -> str:
    """Answer a question."""
    ...

config = MultiModelEnsembleConfig(
    model_ids=[
        "ollama/llama3.2:1b",
        "ollama/llama3.2:1b",
        "ollama/llama3.2:1b"
    ],
    voting_strategy="majority"
)

plugin = MultiModelEnsemblePlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

result = session.run(answer_question, question="What is 2+2?")
print(result)  # Most common answer from 3 models
```

### Example 2: Weighted Voting

```python
config = MultiModelEnsembleConfig(
    model_ids=[
        "ollama/llama3.2:1b",
        "ollama/llama3.2:3b",
        "ollama/qwen2.5:3b"
    ],
    voting_strategy="weighted",
    model_weights={
        "ollama/llama3.2:3b": 2.0,  # Prefer larger model
        "ollama/llama3.2:1b": 1.0,
        "ollama/qwen2.5:3b": 1.5
    }
)

plugin = MultiModelEnsemblePlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

result = session.run(answer_question, question="Explain quantum computing")
```

### Example 3: Direct Ensemble Usage

```python
from multi_model_ensemble.plugin import generate_with_ensemble

async def my_generate(prompt: str, model: str, **kwargs):
    # Your generation logic
    return "output"

result = await generate_with_ensemble(
    prompt="What is 2+2?",
    model_ids=["model1", "model2", "model3"],
    generate_fn=my_generate,
    voting_strategy="majority"
)
print(result)
```

### Example 4: Cost-Aware Ensemble

```python
config = MultiModelEnsembleConfig(
    model_ids=[
        "cheap_model",
        "expensive_model",
        "medium_model"
    ],
    voting_strategy="best_of_n",
    cost_aware=True,
    prefer_cheaper_models=True,
    max_cost_per_request=0.01
)

plugin = MultiModelEnsemblePlugin(config)
session = Session(backend="cheap_model", plugins=[plugin])

# Ensemble will prefer cheaper models when quality is similar
result = session.run(answer_question, question="What is the capital of France?")
```

### Example 5: High-Stakes Unanimous Voting

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="unanimous",
    log_disagreements=True
)

plugin = MultiModelEnsemblePlugin(config)
session = Session(backend="model1", plugins=[plugin])

try:
    result = session.run(answer_question, question="Medical diagnosis question")
    print("All models agree:", result)
except RuntimeError as e:
    print("Models disagree - manual review required")
```

## Use Cases

### 1. High-Stakes Decisions

Use unanimous voting for critical applications:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="unanimous",
    log_disagreements=True
)
# Medical, legal, financial decisions
```

### 2. Reducing Model Bias

Combine diverse models to reduce bias:

```python
config = MultiModelEnsembleConfig(
    model_ids=[
        "provider1/model",
        "provider2/model",
        "provider3/model"
    ],
    voting_strategy="majority",
    maximize_diversity=True
)
```

### 3. Improving Accuracy

Use multiple models for better accuracy:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="confidence",
    require_confidence=True,
    min_confidence=0.8
)
```

### 4. Cost Optimization

Balance cost and quality:

```python
config = MultiModelEnsembleConfig(
    model_ids=["cheap", "medium", "expensive"],
    voting_strategy="best_of_n",
    cost_aware=True,
    prefer_cheaper_models=True
)
```

### 5. Robustness to Failures

Automatic failover if models fail:

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2"],
    voting_strategy="majority",
    enable_fallback=True,
    fallback_model="reliable_model",
    min_successful_models=1
)
```

## API Reference

### MultiModelEnsembleConfig

Configuration dataclass for the ensemble.

**Key Attributes:**
- `enabled` (bool): Enable ensemble (default: True)
- `model_ids` (list[str]): List of model IDs to use (required)
- `voting_strategy` (str): Voting strategy - majority, weighted, confidence, quality, unanimous, best_of_n (default: majority)
- `parallel_execution` (bool): Execute models in parallel (default: True)
- `model_weights` (dict): Weights for weighted voting (default: {})
- `cost_aware` (bool): Consider costs in selection (default: False)
- `enable_fallback` (bool): Use fallback on failure (default: True)
- `cache_results` (bool): Cache ensemble results (default: False)

### MultiModelEnsemblePlugin

Main plugin class.

**Methods:**
- `get_stats() -> dict`: Get ensemble statistics
- `reset()`: Reset statistics

**Hooks Used:**
- `generation_pre_call`: Prepare for ensemble
- `generation_post_call`: Apply voting strategy
- `session_cleanup`: Export statistics

### MultiModelEnsemble

Core ensemble class (used internally by plugin).

**Methods:**
- `generate(prompt, generate_fn, **kwargs) -> EnsembleResult`: Generate with ensemble
- `get_stats() -> dict`: Get statistics
- `reset()`: Reset statistics

### EnsembleResult

Result from ensemble voting.

**Attributes:**
- `selected_output` (str): The selected output
- `selected_model` (str): Model that produced the output
- `all_responses` (list): All model responses
- `voting_details` (dict): Voting process details
- `agreement_score` (float): How much models agreed (0-1)
- `diversity_score` (float): How diverse outputs were (0-1)
- `total_cost` (float): Total cost across all models
- `total_latency` (float): Total time taken

## Statistics Format

```json
{
  "total_requests": 100,
  "cache_hits": 20,
  "cache_hit_rate": 0.2,
  "avg_agreement": 0.85,
  "min_agreement": 0.33,
  "max_agreement": 1.0,
  "avg_diversity": 0.15,
  "model_performance": {
    "model1": {
      "selected": 45,
      "total": 100,
      "selection_rate": 0.45
    },
    "model2": {
      "selected": 35,
      "total": 100,
      "selection_rate": 0.35
    },
    "model3": {
      "selected": 20,
      "total": 100,
      "selection_rate": 0.20
    }
  }
}
```

## Best Practices

### 1. Choose Appropriate Strategy

```python
# Simple tasks: majority voting
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority"
)

# High-stakes: unanimous voting
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="unanimous"
)

# Complex tasks: best-of-n with multiple factors
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="best_of_n",
    confidence_weighted=True,
    enable_quality_scoring=True
)
```

### 2. Use Diverse Models

```python
# Mix different model families
config = MultiModelEnsembleConfig(
    model_ids=[
        "ollama/llama3.2:3b",
        "ollama/qwen2.5:3b",
        "ollama/mistral:7b"
    ],
    voting_strategy="majority"
)
```

### 3. Enable Caching for Repeated Queries

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority",
    cache_results=True,
    cache_ttl=3600.0  # 1 hour
)
```

### 4. Monitor Agreement Rates

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority",
    track_agreement=True,
    log_disagreements=True
)

# Check agreement regularly
stats = plugin.get_stats()
if stats.get('avg_agreement', 1.0) < 0.7:
    print("Warning: Low agreement between models")
```

### 5. Use Fallback for Reliability

```python
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2"],
    voting_strategy="majority",
    enable_fallback=True,
    fallback_model="reliable_model",
    min_successful_models=2
)
```

## Troubleshooting

### Issue: Models Always Disagree

**Problem**: Agreement score is consistently low.

**Solution**:
```python
# Use more models or switch to best-of-n
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3", "model4", "model5"],
    voting_strategy="best_of_n",  # Instead of unanimous
    log_disagreements=True
)
```

### Issue: High Costs

**Problem**: Ensemble is too expensive.

**Solution**:
```python
# Enable cost awareness and caching
config = MultiModelEnsembleConfig(
    model_ids=["cheap1", "cheap2", "medium"],
    voting_strategy="best_of_n",
    cost_aware=True,
    prefer_cheaper_models=True,
    cache_results=True,
    cache_ttl=3600.0
)
```

### Issue: Slow Performance

**Problem**: Ensemble takes too long.

**Solution**:
```python
# Enable parallel execution and reduce timeout
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority",
    parallel_execution=True,  # Ensure this is True
    timeout_per_model=10.0  # Reduce timeout
)
```

### Issue: Ensemble Fails Frequently

**Problem**: Not enough models succeed.

**Solution**:
```python
# Lower minimum and add fallback
config = MultiModelEnsembleConfig(
    model_ids=["model1", "model2", "model3"],
    voting_strategy="majority",
    min_successful_models=1,  # Lower requirement
    enable_fallback=True,
    fallback_model="reliable_model"
)
```

## Integration Examples

### With Output Quality Scorer

```python
from output_quality_scorer import OutputQualityScorerPlugin
from multi_model_ensemble import MultiModelEnsemblePlugin

# Ensemble generates, quality scorer validates
ensemble = MultiModelEnsemblePlugin(
    MultiModelEnsembleConfig(
        model_ids=["model1", "model2", "model3"],
        voting_strategy="quality",
        enable_quality_scoring=True
    )
)
quality_scorer = OutputQualityScorerPlugin()

session = Session(
    backend="model1",
    plugins=[ensemble, quality_scorer]
)
```

### With Cost Tracker

```python
from cost_tracker import CostTrackerPlugin
from multi_model_ensemble import MultiModelEnsemblePlugin

# Track costs across ensemble
cost_tracker = CostTrackerPlugin()
ensemble = MultiModelEnsemblePlugin(
    MultiModelEnsembleConfig(
        model_ids=["model1", "model2", "model3"],
        voting_strategy="best_of_n",
        cost_aware=True
    )
)

session = Session(
    backend="model1",
    plugins=[cost_tracker, ensemble]
)
```

### With Fallback Router

```python
from fallback_router import FallbackRouterPlugin
from multi_model_ensemble import MultiModelEnsemblePlugin

# Ensemble with additional fallback routing
ensemble = MultiModelEnsemblePlugin(
    MultiModelEnsembleConfig(
        model_ids=["model1", "model2"],
        voting_strategy="majority",
        enable_fallback=True,
        fallback_model="model3"
    )
)
fallback = FallbackRouterPlugin()

session = Session(
    backend="model1",
    plugins=[ensemble, fallback]
)
```

## Performance Considerations

- **Latency**: Parallel execution reduces latency but increases resource usage
- **Cost**: Ensemble multiplies costs by number of models
- **Accuracy**: More models generally improve accuracy
- **Agreement**: High agreement indicates consistent outputs
- **Diversity**: Some diversity is good for reducing bias

## Security Considerations

- **Model Selection**: Ensure all models are trusted
- **Cost Limits**: Set max_cost_per_request to prevent runaway costs
- **Timeout**: Set appropriate timeouts to prevent hanging
- **Fallback**: Ensure fallback model is reliable

## Contributing

To improve this plugin:
1. Add new voting strategies
2. Improve quality scoring algorithms
3. Add support for streaming responses
4. Enhance cost estimation
5. Add visualization of ensemble decisions

## License

This plugin is part of the Mellea project and follows the same license.

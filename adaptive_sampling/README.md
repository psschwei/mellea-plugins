# Adaptive Sampling Plugin

Dynamically adjust sampling parameters (temperature, top_p, top_k) based on task complexity to balance creativity and accuracy.

## Features

- **Automatic Complexity Detection**: Analyze prompts to determine task complexity
- **Dynamic Parameter Adjustment**: Adjust temperature, top_p, and top_k based on complexity
- **Multiple Detection Methods**: Heuristic, learned, or hybrid complexity detection
- **Historical Learning**: Learn optimal parameters from past performance
- **Task-Specific Profiles**: Cache parameters for specific task types
- **Hallucination Reduction**: Adjust parameters to reduce hallucinations
- **Consistency Improvement**: Tune parameters for more consistent outputs
- **Manual Overrides**: Set custom parameters for specific prompt patterns
- **A/B Testing**: Test different parameter strategies
- **Reinforcement Learning**: Optional RL-based parameter optimization
- **Performance Tracking**: Monitor quality and latency by complexity level

## Quick Start

```python
from mellea import Session
from adaptive_sampling import AdaptiveSamplingPlugin, AdaptiveSamplingConfig

# Create configuration
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    enable_learning=True,
    reduce_hallucinations=True
)

# Create plugin
plugin = AdaptiveSamplingPlugin(config)

# Use with session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin]
)

# Sampling parameters will be adjusted automatically based on task complexity
```

## Configuration

### Basic Configuration

```python
from adaptive_sampling import AdaptiveSamplingConfig

config = AdaptiveSamplingConfig(
    enabled=True,                    # Enable adaptive sampling
    detect_complexity=True,          # Auto-detect task complexity
    complexity_method="heuristic",   # Detection method
)
```

### Complexity-Based Parameters

```python
config = AdaptiveSamplingConfig(
    # Simple tasks (factual questions)
    simple_temperature=0.3,
    simple_top_p=0.8,
    simple_top_k=20,
    
    # Medium tasks (explanations)
    medium_temperature=0.7,
    medium_top_p=0.9,
    medium_top_k=40,
    
    # Complex tasks (analysis)
    complex_temperature=0.9,
    complex_top_p=0.95,
    complex_top_k=50,
    
    # Creative tasks (stories, poems)
    creative_temperature=1.0,
    creative_top_p=0.95,
    creative_top_k=50,
)
```

### Complexity Thresholds

```python
config = AdaptiveSamplingConfig(
    simple_threshold=0.3,    # Max score for simple
    medium_threshold=0.6,    # Max score for medium
    complex_threshold=0.85,  # Max score for complex
)
```

### Historical Learning

```python
config = AdaptiveSamplingConfig(
    enable_learning=True,
    learning_rate=0.1,              # Rate of adjustment
    min_samples_for_learning=10,    # Min samples before learning
    track_performance=True,
)
```

### Hallucination Reduction

```python
config = AdaptiveSamplingConfig(
    reduce_hallucinations=True,
    hallucination_penalty=0.2,      # Reduce temp by 20%
)
```

### Consistency Improvement

```python
config = AdaptiveSamplingConfig(
    improve_consistency=True,
    consistency_weight=0.3,         # Reduce temp/top_p by 30%
)
```

### Task-Specific Profiles

```python
config = AdaptiveSamplingConfig(
    enable_task_profiles=True,
    task_profile_cache_size=100,    # Cache up to 100 profiles
)
```

### Manual Overrides

```python
config = AdaptiveSamplingConfig(
    allow_manual_override=True,
    override_duration=300.0,        # Override lasts 5 minutes
)
```

## Usage Examples

### Example 1: Basic Adaptive Sampling

```python
from mellea import Session, generative
from adaptive_sampling import AdaptiveSamplingPlugin, AdaptiveSamplingConfig

@generative
def answer_question(question: str) -> str:
    """Answer a question."""
    ...

config = AdaptiveSamplingConfig(
    detect_complexity=True,
    log_adjustments=True
)

plugin = AdaptiveSamplingPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Simple question - low temperature
result = session.run(answer_question, question="What is 2+2?")

# Complex question - higher temperature
result = session.run(answer_question, question="Explain quantum entanglement")
```

### Example 2: Learning from Performance

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    enable_learning=True,
    learning_rate=0.2,
    track_performance=True
)

plugin = AdaptiveSamplingPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use the system - it learns optimal parameters over time
for i in range(10):
    result = session.run(answer_question, question=f"Question {i}")
    
    # Optionally provide feedback
    plugin.sampler.record_performance(
        prompt=f"Question {i}",
        parameters=plugin.sampler.get_parameters(f"Question {i}"),
        quality_score=0.9,
        latency=0.5
    )
```

### Example 3: Manual Overrides

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    allow_manual_override=True
)

plugin = AdaptiveSamplingPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Set override for math questions
plugin.set_manual_override(
    prompt_pattern="calculate",
    temperature=0.1,
    top_p=0.7,
    top_k=10
)

# This will use the override
result = session.run(answer_question, question="Calculate 123 + 456")
```

### Example 4: Task-Specific Profiles

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    enable_task_profiles=True
)

plugin = AdaptiveSamplingPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Use task_type to cache profiles
result = session.run(
    answer_question,
    question="What is 2+2?",
    task_type="math"  # Parameters cached for "math" tasks
)
```

### Example 5: Standalone Hooks

```python
from adaptive_sampling.plugin import (
    adjust_temperature_by_length,
    reduce_temperature_for_math,
    increase_temperature_for_creative
)

# Use simple hooks without full plugin
session = Session(
    backend="ollama/llama3.2:1b",
    hooks=[
        adjust_temperature_by_length,
        reduce_temperature_for_math,
        increase_temperature_for_creative
    ]
)
```

## Use Cases

### 1. Balancing Creativity and Accuracy

Automatically adjust parameters based on task needs:

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    simple_temperature=0.2,      # Factual accuracy
    creative_temperature=1.2,    # Creative freedom
)
```

### 2. Reducing Hallucinations

Lower temperature for factual tasks:

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    reduce_hallucinations=True,
    hallucination_penalty=0.3
)
```

### 3. Improving Consistency

Get more consistent outputs:

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    improve_consistency=True,
    consistency_weight=0.4
)
```

### 4. Task-Specific Optimization

Optimize parameters per task type:

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    enable_task_profiles=True,
    enable_learning=True
)
```

### 5. Production Optimization

Learn optimal parameters over time:

```python
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    enable_learning=True,
    track_performance=True,
    complexity_method="hybrid"
)
```

## API Reference

### AdaptiveSamplingConfig

Configuration dataclass for the sampler.

**Key Attributes:**
- `enabled` (bool): Enable adaptive sampling (default: True)
- `detect_complexity` (bool): Auto-detect complexity (default: True)
- `complexity_method` (str): Detection method - heuristic, learned, hybrid (default: heuristic)
- `simple_temperature` (float): Temperature for simple tasks (default: 0.3)
- `medium_temperature` (float): Temperature for medium tasks (default: 0.7)
- `complex_temperature` (float): Temperature for complex tasks (default: 0.9)
- `creative_temperature` (float): Temperature for creative tasks (default: 1.0)
- `enable_learning` (bool): Learn from performance (default: True)
- `reduce_hallucinations` (bool): Adjust to reduce hallucinations (default: True)
- `improve_consistency` (bool): Adjust for consistency (default: False)

### AdaptiveSamplingPlugin

Main plugin class.

**Methods:**
- `get_stats() -> dict`: Get sampler statistics
- `set_manual_override(pattern, temp, top_p, top_k)`: Set manual override
- `reset()`: Reset statistics

**Hooks Used:**
- `generation_pre_call`: Adjust parameters before generation
- `component_post_success`: Record performance after generation
- `session_cleanup`: Export statistics

### AdaptiveSampler

Core sampler class (used internally by plugin).

**Methods:**
- `get_parameters(prompt, task_type) -> SamplingParameters`: Get adaptive parameters
- `record_performance(...)`: Record generation performance
- `set_manual_override(...)`: Set manual parameter override
- `get_stats() -> dict`: Get statistics
- `reset()`: Reset statistics

### ComplexityLevel

Enum for complexity levels.

**Values:**
- `SIMPLE`: Simple factual questions
- `MEDIUM`: Explanatory questions
- `COMPLEX`: Analytical questions
- `CREATIVE`: Creative tasks

## Complexity Detection

### Heuristic Method

Rule-based detection using:
- Prompt length
- Question type (what/when/where vs why/how/explain)
- Creative indicators (create, write, imagine)
- Math/code indicators

### Learned Method

Uses historical performance data to detect complexity based on similar prompts.

### Hybrid Method

Combines heuristic and learned methods, using the one with higher confidence.

## Statistics Format

```json
{
  "total_requests": 100,
  "parameter_adjustments": 15,
  "performance_records": 50,
  "task_profiles_cached": 10,
  "complexity_distribution": {
    "simple": 40,
    "medium": 35,
    "complex": 20,
    "creative": 5
  },
  "avg_quality_by_complexity": {
    "simple": 0.95,
    "medium": 0.88,
    "complex": 0.82,
    "creative": 0.75
  }
}
```

## Best Practices

### 1. Start with Defaults

```python
# Use default configuration first
config = AdaptiveSamplingConfig()
plugin = AdaptiveSamplingPlugin(config)
```

### 2. Enable Learning for Production

```python
config = AdaptiveSamplingConfig(
    enable_learning=True,
    track_performance=True,
    min_samples_for_learning=20
)
```

### 3. Use Task Types for Consistency

```python
# Always provide task_type for similar tasks
result = session.run(
    answer_question,
    question="Math question",
    task_type="math"
)
```

### 4. Monitor Statistics

```python
# Regularly check statistics
stats = plugin.get_stats()
if stats['parameter_adjustments'] > 0:
    print("Learning is working!")
```

### 5. Tune Thresholds for Your Use Case

```python
# Adjust thresholds based on your needs
config = AdaptiveSamplingConfig(
    simple_threshold=0.2,    # More tasks classified as simple
    medium_threshold=0.5,
    complex_threshold=0.8
)
```

## Troubleshooting

### Issue: Parameters Not Adjusting

**Problem**: Same parameters used for all tasks.

**Solution**:
```python
# Ensure complexity detection is enabled
config = AdaptiveSamplingConfig(
    detect_complexity=True,
    log_adjustments=True,  # See what's happening
    log_complexity=True
)
```

### Issue: Too Conservative/Creative

**Problem**: Outputs too conservative or too creative.

**Solution**:
```python
# Adjust temperature ranges
config = AdaptiveSamplingConfig(
    simple_temperature=0.4,    # Increase for more variety
    complex_temperature=0.8,   # Decrease for more focus
)
```

### Issue: Inconsistent Outputs

**Problem**: Same prompt gives different outputs.

**Solution**:
```python
# Enable consistency improvement
config = AdaptiveSamplingConfig(
    improve_consistency=True,
    consistency_weight=0.5  # Strong consistency
)
```

### Issue: Learning Not Working

**Problem**: No parameter adjustments.

**Solution**:
```python
# Check minimum samples
config = AdaptiveSamplingConfig(
    enable_learning=True,
    min_samples_for_learning=5,  # Lower threshold
    track_performance=True
)

# Ensure you're recording performance
plugin.sampler.record_performance(...)
```

## Integration Examples

### With Output Quality Scorer

```python
from output_quality_scorer import OutputQualityScorerPlugin
from adaptive_sampling import AdaptiveSamplingPlugin

# Adaptive sampling adjusts parameters, quality scorer validates
adaptive = AdaptiveSamplingPlugin()
quality = OutputQualityScorerPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[adaptive, quality]
)
```

### With Hallucination Detector

```python
from hallucination_detector import HallucinationDetectorPlugin
from adaptive_sampling import AdaptiveSamplingPlugin

# Adaptive sampling reduces hallucinations, detector validates
adaptive = AdaptiveSamplingPlugin(
    AdaptiveSamplingConfig(reduce_hallucinations=True)
)
hallucination = HallucinationDetectorPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[adaptive, hallucination]
)
```

### With Cost Tracker

```python
from cost_tracker import CostTrackerPlugin
from adaptive_sampling import AdaptiveSamplingPlugin

# Track costs while optimizing parameters
cost = CostTrackerPlugin()
adaptive = AdaptiveSamplingPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[cost, adaptive]
)
```

## Performance Considerations

- **Overhead**: Minimal overhead per request (~1ms for complexity detection)
- **Memory**: Stores up to 1000 performance records by default
- **Learning**: Requires minimum samples before adjustments
- **Caching**: Task profiles reduce repeated complexity detection

## Security Considerations

- **Parameter Bounds**: All parameters validated within safe ranges
- **Override Duration**: Manual overrides expire automatically
- **Learning Rate**: Limited to prevent extreme adjustments

## Contributing

To improve this plugin:
1. Add new complexity detection methods
2. Improve learning algorithms
3. Add more sophisticated RL strategies
4. Enhance task type detection
5. Add visualization of parameter evolution

## License

This plugin is part of the Mellea project and follows the same license.

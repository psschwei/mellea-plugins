# Output Quality Scorer Plugin

Rate LLM response quality using heuristics, LLM-as-judge, or hybrid approaches.

## Features

- **Multiple Scoring Methods**: Heuristic, LLM-as-judge, hybrid, or user feedback
- **Multi-Dimensional Scoring**: Relevance, coherence, accuracy, and more
- **Heuristic Checks**: Length, completeness, formatting, grammar, repetition
- **Quality Thresholds**: Configurable minimum quality requirements
- **Low-Quality Handling**: Flag, block, or retry low-quality responses
- **Quality Trends**: Track quality over time with configurable window
- **User Feedback Integration**: Incorporate user ratings into scores
- **Automatic Reporting**: Periodic quality reports
- **Multiple Export Formats**: JSON, CSV, and text reports

## Quick Start

```python
from mellea import Session, generative
from output_quality_scorer import (
    OutputQualityScorerPlugin,
    OutputQualityScorerConfig,
    ScoringMethod,
)

# Configure quality scoring
config = OutputQualityScorerConfig(
    scoring_method=ScoringMethod.HEURISTIC,
    min_quality_threshold=0.5,
    flag_low_quality=True,
)

# Create plugin
plugin = OutputQualityScorerPlugin(config)

# Use in session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin],
)

@generative
def answer_question(question: str) -> str:
    """Answer the question."""
    ...

# Responses are automatically scored
answer = answer_question("What is the capital of France?")

# Get statistics
stats = plugin.get_stats()
print(f"Average quality: {stats['average_score']:.2f}")
```

## Configuration

### OutputQualityScorerConfig

```python
@dataclass
class OutputQualityScorerConfig:
    # Basic Settings
    enabled: bool = True
    scoring_method: ScoringMethod = ScoringMethod.HEURISTIC
    
    # LLM Judge
    llm_judge_model: str | None = None
    judge_criteria: list[str] = ["relevance", "coherence", "accuracy"]
    
    # Score Weights
    relevance_weight: float = 0.4
    coherence_weight: float = 0.3
    accuracy_weight: float = 0.3
    
    # Quality Thresholds
    min_quality_threshold: float = 0.5
    
    # Response Handling
    block_low_quality: bool = False
    flag_low_quality: bool = True
    auto_retry_low_quality: bool = False
    max_retries: int = 2
    
    # Quality Tracking
    track_quality_trends: bool = True
    trend_window_size: int = 100
    
    # User Feedback
    user_feedback_enabled: bool = False
    feedback_weight: float = 0.5
    
    # Heuristic Checks
    heuristic_checks: list[str] = [
        "length", "completeness", "formatting", "repetition"
    ]
    min_length: int = 10
    max_length: int = 10000
    check_completeness: bool = True
    check_formatting: bool = True
    check_grammar: bool = False
    penalize_repetition: bool = True
    repetition_threshold: float = 0.3
    
    # Logging & Export
    log_scores: bool = True
    log_details: bool = False
    export_scores: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    auto_report_interval: float = 0.0
```

### Scoring Methods

```python
class ScoringMethod(Enum):
    HEURISTIC = "heuristic"        # Rule-based checks
    LLM_JUDGE = "llm_judge"        # Use LLM to judge
    HYBRID = "hybrid"              # Combine both
    USER_FEEDBACK = "user_feedback" # Based on user ratings
```

## Usage Examples

### Basic Heuristic Scoring

```python
config = OutputQualityScorerConfig(
    scoring_method=ScoringMethod.HEURISTIC,
    min_quality_threshold=0.5,
)

plugin = OutputQualityScorerPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Responses are automatically scored
```

### Block Low-Quality Responses

```python
config = OutputQualityScorerConfig(
    min_quality_threshold=0.7,
    block_low_quality=True,  # Block responses below threshold
)

plugin = OutputQualityScorerPlugin(config)

# Low-quality responses will be blocked (return None)
```

### Auto-Retry on Low Quality

```python
config = OutputQualityScorerConfig(
    auto_retry_low_quality=True,
    max_retries=2,
    min_quality_threshold=0.6,
)

plugin = OutputQualityScorerPlugin(config)

# Automatically retry up to 2 times if quality is low
```

### LLM-as-Judge Scoring

```python
config = OutputQualityScorerConfig(
    scoring_method=ScoringMethod.LLM_JUDGE,
    llm_judge_model="gpt-4",
    judge_criteria=["relevance", "coherence", "accuracy"],
)

plugin = OutputQualityScorerPlugin(config)

# Responses are judged by GPT-4
# Note: LLM judge is a placeholder - implement as needed
```

### Hybrid Scoring

```python
config = OutputQualityScorerConfig(
    scoring_method=ScoringMethod.HYBRID,
    llm_judge_model="gpt-4",
    heuristic_checks=["length", "completeness", "repetition"],
)

plugin = OutputQualityScorerPlugin(config)

# Combines heuristic and LLM judge scores
```

### Custom Heuristic Checks

```python
config = OutputQualityScorerConfig(
    heuristic_checks=["length", "completeness", "formatting", "grammar"],
    check_grammar=True,
    min_length=50,
    max_length=5000,
)

plugin = OutputQualityScorerPlugin(config)

# Custom set of quality checks
```

### User Feedback Integration

```python
config = OutputQualityScorerConfig(
    user_feedback_enabled=True,
    feedback_weight=0.5,  # 50% weight to user feedback
)

plugin = OutputQualityScorerPlugin(config)

# User feedback is incorporated into quality scores
```

### Quality Trend Tracking

```python
config = OutputQualityScorerConfig(
    track_quality_trends=True,
    trend_window_size=200,  # Track last 200 scores
)

plugin = OutputQualityScorerPlugin(config)

# Get quality trend
trend = plugin.get_quality_trend()
print(f"Recent scores: {trend[-10:]}")
```

## Use Cases

### 1. Content Moderation

Ensure generated content meets quality standards:

```python
config = OutputQualityScorerConfig(
    min_quality_threshold=0.7,
    flag_low_quality=True,
    heuristic_checks=["length", "completeness", "formatting"],
)
```

### 2. Training Data Curation

Filter high-quality responses for training:

```python
config = OutputQualityScorerConfig(
    min_quality_threshold=0.8,
    track_quality_trends=True,
    export_scores=True,
)

# Export high-quality responses for training
```

### 3. Model Comparison

Compare quality across different models:

```python
config = OutputQualityScorerConfig(
    scoring_method=ScoringMethod.HYBRID,
    llm_judge_model="gpt-4",
    track_quality_trends=True,
)

# Track quality differences between models
```

### 4. Quality Assurance Automation

Automatically flag low-quality outputs:

```python
config = OutputQualityScorerConfig(
    min_quality_threshold=0.6,
    flag_low_quality=True,
    auto_retry_low_quality=True,
    max_retries=2,
)
```

### 5. User Experience Optimization

Ensure responses meet user expectations:

```python
config = OutputQualityScorerConfig(
    user_feedback_enabled=True,
    feedback_weight=0.6,
    track_quality_trends=True,
)

# Incorporate user feedback to improve quality
```

## API Reference

### OutputQualityScorerPlugin

```python
class OutputQualityScorerPlugin(MelleaPlugin):
    def __init__(self, config: OutputQualityScorerConfig | None = None)
    def get_stats(self) -> dict[str, Any]
    def get_quality_trend(self) -> list[float]
    def export_results(self, format: str | None = None) -> str
    def reset(self) -> None
```

### OutputQualityScorer

```python
class OutputQualityScorer:
    def __init__(self, config: OutputQualityScorerConfig | None = None)
    def score(
        self,
        response: str,
        prompt: str | None = None,
        context: str | None = None,
        user_feedback: float | None = None,
        **metadata: Any,
    ) -> QualityScore
    def get_stats(self) -> dict[str, Any]
    def get_quality_trend(self) -> list[float]
    def export_results(self, format: str | None = None) -> str
    def reset(self) -> None
```

### QualityScore

```python
@dataclass
class QualityScore:
    overall_score: float
    relevance_score: float | None
    coherence_score: float | None
    accuracy_score: float | None
    user_feedback_score: float | None
    heuristic_scores: dict[str, float]
    is_low_quality: bool
    reasons: list[str]
    timestamp: float
    metadata: dict[str, Any]
```

## Hooks Used

- `generation_pre_call`: Store prompt for relevance checking
- `generation_post_call`: Score response quality
- `component_post_success`: Score component output quality
- `session_cleanup`: Export quality statistics

## Heuristic Checks

### 1. Length Check

Ensures response is appropriate length:

```python
# Too short or too long responses score lower
min_length: int = 10
max_length: int = 10000
```

### 2. Completeness Check

Checks if response appears complete:

```python
# Looks for proper ending punctuation
# Detects truncation indicators
check_completeness: bool = True
```

### 3. Formatting Check

Validates response formatting:

```python
# Checks capitalization, whitespace
# Proper sentence structure
check_formatting: bool = True
```

### 4. Grammar Check

Basic grammar validation:

```python
# Detects common grammar errors
# Simplified check (use proper checker in production)
check_grammar: bool = False
```

### 5. Repetition Check

Penalizes excessive repetition:

```python
# Calculates word frequency
# Flags high repetition ratios
penalize_repetition: bool = True
repetition_threshold: float = 0.3
```

### 6. Relevance Check

Measures relevance to prompt:

```python
# Word overlap between prompt and response
# Requires prompt to be provided
```

### 7. Coherence Check

Assesses response coherence:

```python
# Checks for transition words
# Sentence length variation
```

## Best Practices

### 1. Set Realistic Thresholds

```python
# Don't set thresholds too high
config = OutputQualityScorerConfig(
    min_quality_threshold=0.5,  # Not 0.9
)
```

### 2. Use Appropriate Scoring Method

```python
# Heuristic for speed, LLM judge for accuracy
config = OutputQualityScorerConfig(
    scoring_method=ScoringMethod.HEURISTIC,  # Fast
    # scoring_method=ScoringMethod.LLM_JUDGE,  # Accurate but slow
)
```

### 3. Don't Block Everything

```python
# Flag instead of blocking
config = OutputQualityScorerConfig(
    block_low_quality=False,
    flag_low_quality=True,
)
```

### 4. Track Quality Trends

```python
# Monitor quality over time
config = OutputQualityScorerConfig(
    track_quality_trends=True,
    trend_window_size=100,
)
```

### 5. Use Retry Sparingly

```python
# Only retry a few times
config = OutputQualityScorerConfig(
    auto_retry_low_quality=True,
    max_retries=2,  # Not 10
)
```

## Troubleshooting

### Issue: Too Many Low-Quality Flags

**Solution**: Lower threshold or adjust checks

```python
config = OutputQualityScorerConfig(
    min_quality_threshold=0.3,  # Lower threshold
    heuristic_checks=["length", "completeness"],  # Fewer checks
)
```

### Issue: Missing Low-Quality Responses

**Solution**: Increase sensitivity

```python
config = OutputQualityScorerConfig(
    min_quality_threshold=0.7,  # Higher threshold
    heuristic_checks=[
        "length", "completeness", "formatting",
        "grammar", "repetition"
    ],  # More checks
)
```

### Issue: Scoring Too Slow

**Solution**: Use heuristic method only

```python
config = OutputQualityScorerConfig(
    scoring_method=ScoringMethod.HEURISTIC,  # Fast
    heuristic_checks=["length", "completeness"],  # Minimal checks
)
```

### Issue: All Responses Blocked

**Solution**: Disable blocking or lower threshold

```python
config = OutputQualityScorerConfig(
    block_low_quality=False,  # Don't block
    min_quality_threshold=0.3,  # Lower threshold
)
```

## Integration Examples

### With Hallucination Detector

```python
from output_quality_scorer import OutputQualityScorerPlugin
from hallucination_detector import HallucinationDetectorPlugin

quality_plugin = OutputQualityScorerPlugin(config)
hallucination_plugin = HallucinationDetectorPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[quality_plugin, hallucination_plugin],
)

# Both quality and hallucination checking
```

### With A/B Testing

```python
from output_quality_scorer import OutputQualityScorerPlugin
from ab_testing_framework import ABTestingPlugin

quality_plugin = OutputQualityScorerPlugin(config)
ab_plugin = ABTestingPlugin(ab_config)

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[quality_plugin, ab_plugin],
)

# Compare quality across model variants
```

### With Audit Logger

```python
from output_quality_scorer import OutputQualityScorerPlugin
from audit_logger import AuditLoggerPlugin

quality_plugin = OutputQualityScorerPlugin(config)
audit_plugin = AuditLoggerPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[quality_plugin, audit_plugin],
)

# Log quality scores for audit
```

## Performance Considerations

- **Overhead**: Low for heuristics (<1ms), higher for LLM judge
- **Memory**: O(window_size) for trend tracking
- **CPU**: Heuristic checks are O(n) where n is response length
- **Latency**: LLM judge adds significant latency (additional LLM call)
- **Recommended**: Use heuristics for real-time, LLM judge for batch processing

## Scoring Weights

Customize weights for different criteria:

```python
config = OutputQualityScorerConfig(
    relevance_weight=0.5,   # 50% weight
    coherence_weight=0.3,   # 30% weight
    accuracy_weight=0.2,    # 20% weight
)

# Weights are automatically normalized to sum to 1.0
```

## Export Formats

### JSON

```json
{
  "total_scores": 100,
  "low_quality_count": 15,
  "low_quality_rate": 0.15,
  "average_score": 0.72,
  "quality_trend": [0.8, 0.7, 0.75, ...]
}
```

### CSV

```csv
timestamp,overall_score,relevance,coherence,is_low_quality
1234567890.123,0.75,0.8,0.7,false
1234567891.234,0.45,0.5,0.4,true
```

### Text

```
Output Quality Scoring Statistics
==================================================
Total Scores: 100
Low Quality Count: 15
Low Quality Rate: 15.0%
Average Score: 0.720
```

## License

Same as Mellea project.

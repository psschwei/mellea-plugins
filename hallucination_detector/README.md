# Hallucination Detector Plugin

Flag potentially incorrect LLM responses using multiple detection strategies.

## Features

- **Consistency Checking**: Compare multiple generations to detect inconsistencies
- **Confidence Scoring**: Calculate overall confidence in response accuracy
- **Uncertainty Quantification**: Detect hedging language and uncertain statements
- **Contradiction Detection**: Identify internal contradictions within responses
- **Citation Validation**: Verify presence and format of citations
- **Unsupported Claims**: Flag claims not supported by provided context
- **Human Review Flagging**: Automatically flag low-confidence responses for review
- **Configurable Thresholds**: Adjust sensitivity for different use cases
- **Auto-Retry**: Automatically retry on hallucination detection
- **Block on Detection**: Optionally block responses flagged as hallucinations
- **Multiple Export Formats**: JSON and text statistics

## Quick Start

```python
from mellea import Session, generative
from hallucination_detector import (
    HallucinationDetectorPlugin,
    HallucinationDetectorConfig,
)

# Configure detection
config = HallucinationDetectorConfig(
    consistency_checking=True,
    confidence_threshold=0.5,
    log_detections=True,
)

# Create plugin
plugin = HallucinationDetectorPlugin(config)

# Use in session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin],
)

@generative
def answer_question(question: str) -> str:
    """Answer the question factually."""
    ...

# Responses are automatically checked
answer = answer_question("What is the capital of France?")

# Get statistics
stats = plugin.get_stats()
print(f"Detection rate: {stats['detection_rate']:.1%}")
```

## Configuration

### HallucinationDetectorConfig

```python
@dataclass
class HallucinationDetectorConfig:
    # Basic Settings
    enabled: bool = True
    
    # Consistency Checking
    consistency_checking: bool = True
    num_consistency_samples: int = 3
    consistency_threshold: float = 0.7
    
    # Confidence Scoring
    confidence_scoring: bool = True
    confidence_threshold: float = 0.5
    
    # Fact Verification
    fact_verification: bool = False
    knowledge_base_path: str | None = None
    
    # Citation Validation
    citation_validation: bool = False
    require_citations: bool = False
    
    # Uncertainty Quantification
    uncertainty_quantification: bool = True
    uncertainty_phrases: list[str] = [
        "I think", "maybe", "possibly", "might",
        "could be", "perhaps", "I'm not sure", "I believe"
    ]
    
    # Human Review
    human_review_flagging: bool = False
    human_review_threshold: float = 0.3
    
    # LLM Judge
    use_llm_judge: bool = False
    llm_judge_model: str | None = None
    
    # Detection Options
    semantic_similarity_method: Literal["cosine", "jaccard"] = "cosine"
    flag_contradictions: bool = True
    flag_unsupported_claims: bool = True
    
    # Logging
    log_detections: bool = True
    log_details: bool = False
    
    # Response Handling
    block_on_detection: bool = False
    auto_retry_on_detection: bool = False
    max_retries: int = 2
    
    # Export
    export_detections: bool = True
    export_format: Literal["json", "text"] = "json"
```

## Usage Examples

### Basic Detection

```python
config = HallucinationDetectorConfig(
    consistency_checking=True,
    confidence_threshold=0.5,
)

plugin = HallucinationDetectorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Responses are automatically checked
```

### Block Hallucinated Responses

```python
config = HallucinationDetectorConfig(
    confidence_threshold=0.7,
    block_on_detection=True,  # Block low-confidence responses
)

plugin = HallucinationDetectorPlugin(config)

# Low-confidence responses will be blocked (return None)
```

### Auto-Retry on Detection

```python
config = HallucinationDetectorConfig(
    auto_retry_on_detection=True,
    max_retries=2,
)

plugin = HallucinationDetectorPlugin(config)

# Automatically retry up to 2 times if hallucination detected
```

### Human Review Flagging

```python
config = HallucinationDetectorConfig(
    human_review_flagging=True,
    human_review_threshold=0.3,  # Flag if confidence < 0.3
)

plugin = HallucinationDetectorPlugin(config)

# Low-confidence responses are flagged for human review
```

### Citation Validation

```python
config = HallucinationDetectorConfig(
    citation_validation=True,
    require_citations=True,
)

plugin = HallucinationDetectorPlugin(config)

# Responses without citations will be flagged
```

### Custom Uncertainty Phrases

```python
config = HallucinationDetectorConfig(
    uncertainty_quantification=True,
    uncertainty_phrases=[
        "I think",
        "probably",
        "it seems",
        "appears to be",
    ],
)

plugin = HallucinationDetectorPlugin(config)

# Custom phrases indicate uncertainty
```

### Strict Detection

```python
config = HallucinationDetectorConfig(
    consistency_checking=True,
    consistency_threshold=0.8,  # High threshold
    confidence_threshold=0.7,   # High confidence required
    flag_contradictions=True,
    flag_unsupported_claims=True,
    block_on_detection=True,
)

plugin = HallucinationDetectorPlugin(config)

# Very strict detection - blocks most uncertain responses
```

## Use Cases

### 1. High-Stakes Applications

For medical, legal, or financial applications where accuracy is critical:

```python
config = HallucinationDetectorConfig(
    consistency_checking=True,
    confidence_threshold=0.8,
    block_on_detection=True,
    human_review_flagging=True,
    human_review_threshold=0.5,
)
```

### 2. Fact-Checking Systems

For systems that need to verify factual accuracy:

```python
config = HallucinationDetectorConfig(
    consistency_checking=True,
    citation_validation=True,
    require_citations=True,
    flag_unsupported_claims=True,
)
```

### 3. Educational Content

For educational applications where accuracy matters:

```python
config = HallucinationDetectorConfig(
    consistency_checking=True,
    confidence_threshold=0.6,
    uncertainty_quantification=True,
    log_detections=True,
)
```

### 4. Customer Support

For customer-facing applications with quality assurance:

```python
config = HallucinationDetectorConfig(
    consistency_checking=True,
    confidence_threshold=0.5,
    auto_retry_on_detection=True,
    max_retries=2,
)
```

### 5. Research Assistance

For research tools that need citation validation:

```python
config = HallucinationDetectorConfig(
    citation_validation=True,
    require_citations=True,
    flag_unsupported_claims=True,
    human_review_flagging=True,
)
```

## API Reference

### HallucinationDetectorPlugin

```python
class HallucinationDetectorPlugin(MelleaPlugin):
    def __init__(self, config: HallucinationDetectorConfig | None = None)
    def get_stats(self) -> dict[str, Any]
    def export_results(self, format: str | None = None) -> str
    def reset(self) -> None
```

### HallucinationDetector

```python
class HallucinationDetector:
    def __init__(self, config: HallucinationDetectorConfig | None = None)
    def detect(
        self,
        response: str,
        consistency_samples: list[str] | None = None,
        context: str | None = None,
        citations: list[str] | None = None,
        **metadata: Any,
    ) -> HallucinationResult
    def get_stats(self) -> dict[str, Any]
    def export_results(self, format: str | None = None) -> str
    def reset(self) -> None
```

### HallucinationResult

```python
@dataclass
class HallucinationResult:
    is_hallucination: bool
    confidence: float
    reasons: list[str]
    consistency_score: float | None
    uncertainty_score: float | None
    contradiction_detected: bool
    unsupported_claims: list[str]
    requires_human_review: bool
    metadata: dict[str, Any]
```

## Hooks Used

- `generation_post_call`: Check responses for hallucinations
- `session_cleanup`: Export detection statistics

## Detection Strategies

### 1. Consistency Checking

Generates multiple responses and compares them for consistency:

```python
# If responses are inconsistent, flags as potential hallucination
consistency_score = similarity(response1, response2, response3)
if consistency_score < threshold:
    flag_as_hallucination()
```

### 2. Uncertainty Quantification

Detects hedging language that indicates uncertainty:

```python
# Counts uncertainty phrases
uncertainty_phrases = ["I think", "maybe", "possibly"]
uncertainty_score = count_phrases(response) / word_count
```

### 3. Contradiction Detection

Identifies internal contradictions:

```python
# Looks for contradictory statements
if "not" in sentence1 and same_topic(sentence1, sentence2):
    flag_contradiction()
```

### 4. Citation Validation

Verifies citations are present and properly formatted:

```python
# Checks for citation patterns
patterns = [r"\[\d+\]", r"\([A-Z][a-z]+ \d{4}\)"]
if require_citations and not found_citations:
    flag_missing_citations()
```

### 5. Unsupported Claims

Flags claims not supported by context:

```python
# Compares claims to provided context
if claim_words not in context_words:
    flag_unsupported_claim()
```

## Best Practices

### 1. Set Appropriate Thresholds

```python
# Don't set thresholds too high
config = HallucinationDetectorConfig(
    confidence_threshold=0.5,  # Not 0.9
    consistency_threshold=0.7,  # Not 0.95
)
```

### 2. Use Consistency Checking

```python
# Most effective detection method
config = HallucinationDetectorConfig(
    consistency_checking=True,
    num_consistency_samples=3,
)
```

### 3. Don't Block Everything

```python
# Log and flag, but don't always block
config = HallucinationDetectorConfig(
    block_on_detection=False,
    log_detections=True,
    human_review_flagging=True,
)
```

### 4. Use Auto-Retry Sparingly

```python
# Only retry a few times
config = HallucinationDetectorConfig(
    auto_retry_on_detection=True,
    max_retries=2,  # Not 10
)
```

### 5. Monitor Detection Rates

```python
# Regularly check statistics
stats = plugin.get_stats()
if stats['detection_rate'] > 0.5:
    # Detection rate too high - adjust thresholds
    pass
```

## Troubleshooting

### Issue: Too Many False Positives

**Solution**: Lower thresholds or disable strict checks

```python
config = HallucinationDetectorConfig(
    confidence_threshold=0.3,  # Lower threshold
    flag_contradictions=False,  # Disable if too strict
)
```

### Issue: Missing Real Hallucinations

**Solution**: Increase sensitivity

```python
config = HallucinationDetectorConfig(
    consistency_checking=True,
    num_consistency_samples=5,  # More samples
    confidence_threshold=0.6,  # Higher threshold
)
```

### Issue: Consistency Checking Too Slow

**Solution**: Reduce number of samples

```python
config = HallucinationDetectorConfig(
    num_consistency_samples=2,  # Fewer samples
)
```

### Issue: All Responses Blocked

**Solution**: Disable blocking or lower threshold

```python
config = HallucinationDetectorConfig(
    block_on_detection=False,  # Don't block
    confidence_threshold=0.3,  # Lower threshold
)
```

## Integration Examples

### With Output Validation

```python
from hallucination_detector import HallucinationDetectorPlugin
from output_validation import OutputValidationPlugin

hallucination_plugin = HallucinationDetectorPlugin(config)
validation_plugin = OutputValidationPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[hallucination_plugin, validation_plugin],
)

# Both plugins check output quality
```

### With Audit Logger

```python
from hallucination_detector import HallucinationDetectorPlugin
from audit_logger import AuditLoggerPlugin

hallucination_plugin = HallucinationDetectorPlugin(config)
audit_plugin = AuditLoggerPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[hallucination_plugin, audit_plugin],
)

# Hallucination detections are logged for audit
```

### With Retry with Backoff

```python
from hallucination_detector import HallucinationDetectorPlugin
from retry_with_backoff import RetryWithBackoffPlugin

hallucination_plugin = HallucinationDetectorPlugin(
    HallucinationDetectorConfig(auto_retry_on_detection=True)
)
retry_plugin = RetryWithBackoffPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[hallucination_plugin, retry_plugin],
)

# Automatic retry on hallucination detection
```

## Performance Considerations

- **Overhead**: Moderate (consistency checking requires multiple generations)
- **Memory**: O(n) where n is number of consistency samples
- **CPU**: Similarity calculations are O(n²) for word-based methods
- **Latency**: Consistency checking adds latency (multiple generations)
- **Recommended**: Use consistency checking selectively for critical responses

## Limitations

1. **Simplified Detection**: Uses heuristics, not deep semantic understanding
2. **No Ground Truth**: Cannot verify factual accuracy without knowledge base
3. **Language Dependent**: Uncertainty phrases are English-specific
4. **False Positives**: May flag valid uncertain responses
5. **False Negatives**: May miss subtle hallucinations

## Future Enhancements

- Embedding-based semantic similarity
- Integration with fact-checking APIs
- Multi-language support
- LLM-as-judge implementation
- Knowledge base integration
- Advanced contradiction detection

## License

Same as Mellea project.

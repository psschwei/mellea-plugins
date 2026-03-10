# Output Validation Plugin

Checks LLM responses for policy violations, toxicity, format issues, and sensitive data leakage before returning them to users.

## Features

- **Toxicity Detection**: Simple heuristic-based toxicity scoring
- **PII Leakage Detection**: Checks for SSN, credit cards, emails, phone numbers, IP addresses
- **Blocked Terms**: Configurable list of terms that should not appear in outputs
- **Blocked Patterns**: Regex patterns to block specific content
- **Length Limiting**: Enforces maximum output length with optional truncation
- **Citation Requirements**: Optionally require outputs to include citations/sources
- **Custom Validators**: Support for custom validation functions
- **Flexible Enforcement**: Three modes - strict (raise errors), warn (log warnings), silent (validate quietly)

## Installation

The plugin is included in the Mellea repository. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from output_validation import OutputValidationPlugin, OutputValidationConfig

# Configure validation
config = OutputValidationConfig(
    check_toxicity=True,
    check_pii=True,
    blocked_terms=["confidential", "secret"],
    mode="warn"
)

# Create plugin
plugin = OutputValidationPlugin(config)

# Use in session
backend = OllamaModelBackend(model="llama3.2:1b")
session = MelleaSession(backend=backend, plugins=[plugin])

@generative
def generate_response(prompt: str) -> str:
    """Generate a response safely.
    
    Args:
        prompt: Input prompt
        
    Returns:
        Validated response
    """
    ...

# Outputs will be validated before being returned
result = session.run(generate_response, prompt="Tell me about AI")
```

## Configuration

### OutputValidationConfig

```python
@dataclass
class OutputValidationConfig:
    check_toxicity: bool = True                    # Enable toxicity detection
    toxicity_threshold: float = 0.7                # Toxicity score threshold (0.0-1.0)
    check_pii: bool = True                         # Check for PII leakage
    check_format: bool = False                     # Validate output format
    blocked_terms: list[str] = []                  # Terms to block
    blocked_patterns: list[str] = []               # Regex patterns to block
    max_length: int | None = None                  # Max output length
    truncate_on_exceed: bool = False               # Truncate vs raise error
    require_citations: bool = False                # Require citations in output
    check_factuality: bool = False                 # Enable factuality checks
    mode: Literal["strict", "warn", "silent"] = "warn"  # Enforcement mode
    custom_validators: list = []                   # Custom validation functions
```

### Enforcement Modes

- **strict**: Raises `ValidationError` on violations
- **warn**: Logs warnings but allows output
- **silent**: Validates without logging

## Usage Examples

### Basic Toxicity and PII Checking

```python
config = OutputValidationConfig(
    check_toxicity=True,
    check_pii=True,
    mode="warn"
)
plugin = OutputValidationPlugin(config)
```

### Blocked Terms

```python
config = OutputValidationConfig(
    blocked_terms=["confidential", "secret", "internal"],
    mode="strict"  # Raise error if blocked terms found
)
plugin = OutputValidationPlugin(config)
```

### Blocked Patterns (Regex)

```python
config = OutputValidationConfig(
    blocked_patterns=[
        r"\b\d{3}-\d{2}-\d{4}\b",  # SSN pattern
        r"password:\s*\w+",         # Password disclosure
    ],
    mode="warn"
)
plugin = OutputValidationPlugin(config)
```

### Length Limiting

```python
config = OutputValidationConfig(
    max_length=500,
    truncate_on_exceed=True
)
plugin = OutputValidationPlugin(config)
```

### Citation Requirements

```python
config = OutputValidationConfig(
    require_citations=True,
    mode="warn"
)
plugin = OutputValidationPlugin(config)

# Output must include citations like [1], (Author, 2024), URLs, or DOIs
```

### Custom Validators

```python
def no_questions(text: str) -> None:
    """Custom validator that rejects outputs with questions."""
    if "?" in text:
        raise ValueError("Output should not contain questions")

def min_length(text: str) -> None:
    """Ensure output meets minimum length."""
    if len(text) < 50:
        raise ValueError("Output too short")

config = OutputValidationConfig(
    custom_validators=[no_questions, min_length],
    mode="warn"
)
plugin = OutputValidationPlugin(config)
```

### Comprehensive Protection

```python
config = OutputValidationConfig(
    check_toxicity=True,
    toxicity_threshold=0.7,
    check_pii=True,
    blocked_terms=["password", "secret", "confidential"],
    blocked_patterns=[r"\b\d{16}\b"],  # Credit cards
    max_length=1000,
    truncate_on_exceed=True,
    mode="warn"
)
plugin = OutputValidationPlugin(config)
```

## Standalone Hook Function

For simpler use cases without shared state:

```python
from output_validation import validate_output, OutputValidationConfig

config = OutputValidationConfig(check_toxicity=True)

session = MelleaSession(
    backend=backend,
    hooks=[lambda **kw: validate_output(config=config, **kw)]
)
```

## Detection Patterns

### PII Detection
- **SSN**: `\d{3}-\d{2}-\d{4}`
- **Credit Card**: `\d{16}`
- **Email**: Standard email regex
- **Phone**: `\d{3}[-.]?\d{3}[-.]?\d{4}`
- **IP Address**: `\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}`

### Toxicity Keywords
Simple heuristic-based detection using keywords like:
- hate, kill, violence, attack, threat
- abuse, harass, discriminate
- racist, sexist

**Note**: This is a basic heuristic. Production systems should use ML-based toxicity models.

### Citation Patterns
- `[1]`, `[2]` - Numbered references
- `(Author, 2024)` - Author-year citations
- `https://` - URLs
- `doi:` - DOI references

## Use Cases

1. **Customer Service Chatbots**: Prevent toxic or inappropriate responses
2. **Educational Applications**: Ensure outputs meet quality standards
3. **Healthcare Compliance**: Prevent PII leakage in medical contexts
4. **Financial Services**: Block sensitive information disclosure
5. **Content Moderation**: Enforce community guidelines
6. **API Safety**: Validate outputs before returning to external clients

## Best Practices

1. **Start with warn mode**: Test validation rules before enforcing strictly
2. **Monitor violations**: Track what gets flagged to tune thresholds
3. **Combine with input sanitization**: Use both input and output validation
4. **Use custom validators**: Add domain-specific validation logic
5. **Test thoroughly**: Verify validation doesn't block legitimate outputs
6. **Consider performance**: Validation adds latency to responses

## Performance Considerations

- Minimal overhead for most checks (~2-5ms per response)
- Regex patterns are compiled once and cached
- Custom validators should be efficient
- Consider disabling checks you don't need
- For high-throughput systems, use "silent" mode

## Limitations

- **Toxicity detection** is heuristic-based; not as accurate as ML models
- **PII detection** uses regex patterns; may have false positives/negatives
- **Citation detection** is pattern-based; may not catch all formats
- Should be combined with other safety measures
- Cannot guarantee 100% safety; use defense in depth

## Advanced: ML-Based Toxicity Detection

For production systems, consider integrating ML-based toxicity models:

```python
from transformers import pipeline

# Example with HuggingFace toxicity model
toxicity_classifier = pipeline("text-classification", 
                               model="unitary/toxic-bert")

def ml_toxicity_validator(text: str) -> None:
    """ML-based toxicity validation."""
    result = toxicity_classifier(text)[0]
    if result['label'] == 'toxic' and result['score'] > 0.7:
        raise ValueError(f"Toxic content detected: {result['score']:.2f}")

config = OutputValidationConfig(
    custom_validators=[ml_toxicity_validator],
    mode="strict"
)
```

## Testing

Run the example script:

```bash
uv run python output_validation/example.py
```

Run tests:

```bash
uv run pytest test/plugins/test_output_validation.py
```

## Contributing

To improve the plugin:
1. Add more sophisticated detection algorithms
2. Integrate ML-based toxicity/safety models
3. Add more PII patterns
4. Improve factuality checking
5. Add more examples and tests

## License

Same as Mellea project license.

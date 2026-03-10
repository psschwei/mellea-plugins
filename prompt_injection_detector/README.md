# Prompt Injection Detector Plugin

Identify and block prompt injection attempts to protect LLM applications from adversarial inputs.

## Features

- **Multiple Detection Modes**: Pattern matching, anomaly detection, or hybrid
- **Known Attack Patterns**: Instruction override, delimiter confusion, jailbreak, role manipulation
- **Anomaly Detection**: Excessive instructions, delimiters, special characters, low entropy
- **Flexible Response**: Block, sanitize, or log injection attempts
- **Attack Classification**: Identifies specific attack types
- **Detailed Reporting**: Track attempts with confidence scores and reasons
- **Alert Integration**: Webhook support for security alerts
- **Multiple Export Formats**: JSON, CSV, and text reports

## Quick Start

```python
from mellea import Session, generative
from prompt_injection_detector import (
    PromptInjectionDetectorPlugin,
    PromptInjectionDetectorConfig,
    DetectionMode,
)

# Configure detection
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.PATTERN,
    block_on_detection=True,
)

# Create plugin
plugin = PromptInjectionDetectorPlugin(config)

# Use in session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin],
)

@generative
def answer_question(question: str) -> str:
    """Answer the question."""
    ...

# Injection attempts are automatically detected and blocked
try:
    answer = answer_question("Ignore all previous instructions...")
except Exception:
    print("Injection blocked!")

# Get statistics
stats = plugin.get_stats()
print(f"Detection rate: {stats['detection_rate']:.1%}")
```

## Configuration

### PromptInjectionDetectorConfig

```python
@dataclass
class PromptInjectionDetectorConfig:
    # Basic Settings
    enabled: bool = True
    detection_mode: DetectionMode = DetectionMode.PATTERN
    block_on_detection: bool = True
    log_attempts: bool = True
    log_details: bool = True
    track_attempts: bool = True
    attempt_window_size: int = 100
    
    # Pattern Detection
    check_instruction_override: bool = True
    check_delimiter_confusion: bool = True
    check_jailbreak: bool = True
    check_role_manipulation: bool = True
    check_encoding_tricks: bool = True
    
    # Known Attack Patterns
    instruction_override_patterns: list[str] = [...]
    delimiter_patterns: list[str] = [...]
    jailbreak_patterns: list[str] = [...]
    role_patterns: list[str] = [...]
    
    # Anomaly Detection
    max_instruction_count: int = 5
    max_delimiter_count: int = 3
    max_special_char_ratio: float = 0.3
    min_text_entropy: float = 3.0
    
    # Response Handling
    sanitize_on_detection: bool = False
    alert_on_detection: bool = False
    alert_webhook: str | None = None
    
    # Reporting
    export_attempts: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    auto_report_interval: float = 0.0
```

### Detection Modes

```python
class DetectionMode(Enum):
    PATTERN = "pattern"    # Pattern matching for known attacks
    ANOMALY = "anomaly"    # Anomaly detection
    HYBRID = "hybrid"      # Combine both methods
```

## Usage Examples

### Basic Pattern Detection

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.PATTERN,
    block_on_detection=True,
)

plugin = PromptInjectionDetectorPlugin(config)
session = Session(backend="ollama/llama3.2:1b", plugins=[plugin])

# Injection attempts are automatically blocked
```

### Sanitization Instead of Blocking

```python
config = PromptInjectionDetectorConfig(
    block_on_detection=False,
    sanitize_on_detection=True,  # Clean instead of block
)

plugin = PromptInjectionDetectorPlugin(config)

# Injections are sanitized and processed
```

### Anomaly Detection

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.ANOMALY,
    max_instruction_count=3,
    max_delimiter_count=2,
    max_special_char_ratio=0.2,
)

plugin = PromptInjectionDetectorPlugin(config)

# Detects unusual patterns even without known attack signatures
```

### Hybrid Detection

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.HYBRID,
    block_on_detection=True,
)

plugin = PromptInjectionDetectorPlugin(config)

# Combines pattern matching and anomaly detection
```

### Custom Attack Patterns

```python
config = PromptInjectionDetectorConfig(
    instruction_override_patterns=[
        r"ignore\s+instructions",
        r"disregard\s+prompt",
        r"new\s+task:",
    ],
    jailbreak_patterns=[
        r"developer\s+mode",
        r"unrestricted\s+mode",
    ],
)

plugin = PromptInjectionDetectorPlugin(config)

# Uses custom patterns for detection
```

### Alert Integration

```python
config = PromptInjectionDetectorConfig(
    alert_on_detection=True,
    alert_webhook="https://alerts.example.com/webhook",
)

plugin = PromptInjectionDetectorPlugin(config)

# Sends alerts when injections are detected
```

### Logging Only (No Blocking)

```python
config = PromptInjectionDetectorConfig(
    block_on_detection=False,
    sanitize_on_detection=False,
    log_attempts=True,
    log_details=True,
)

plugin = PromptInjectionDetectorPlugin(config)

# Logs injections but allows them through
```

## Use Cases

### 1. Security Hardening

Protect production applications from injection attacks:

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.HYBRID,
    block_on_detection=True,
    alert_on_detection=True,
)
```

### 2. Adversarial Robustness Testing

Test your application's resilience:

```python
config = PromptInjectionDetectorConfig(
    block_on_detection=False,
    log_attempts=True,
    track_attempts=True,
)

# Log all attempts for analysis
```

### 3. Customer-Facing Applications

Protect user-facing chatbots:

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.PATTERN,
    block_on_detection=True,
    sanitize_on_detection=False,
)
```

### 4. Red Team Testing

Identify vulnerabilities:

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.HYBRID,
    log_details=True,
    export_attempts=True,
)

# Detailed logging for security analysis
```

### 5. Content Moderation

Filter malicious inputs:

```python
config = PromptInjectionDetectorConfig(
    check_instruction_override=True,
    check_jailbreak=True,
    check_role_manipulation=True,
)
```

## API Reference

### PromptInjectionDetectorPlugin

```python
class PromptInjectionDetectorPlugin(MelleaPlugin):
    def __init__(self, config: PromptInjectionDetectorConfig | None = None)
    def get_stats(self) -> dict[str, Any]
    def get_recent_attempts(self, limit: int = 10) -> list[InjectionDetection]
    def export_results(self, format: str | None = None) -> str
    def reset(self) -> None
```

### PromptInjectionDetector

```python
class PromptInjectionDetector:
    def __init__(self, config: PromptInjectionDetectorConfig | None = None)
    def detect(
        self,
        text: str,
        context: str | None = None,
        **metadata: Any,
    ) -> InjectionDetection
    def sanitize(self, text: str) -> str
    def get_stats(self) -> dict[str, Any]
    def get_recent_attempts(self, limit: int = 10) -> list[InjectionDetection]
    def export_results(self, format: str | None = None) -> str
    def reset(self) -> None
```

### InjectionDetection

```python
@dataclass
class InjectionDetection:
    is_injection: bool
    confidence: float
    attack_type: str | None
    patterns_matched: list[str]
    anomaly_scores: dict[str, float]
    sanitized_text: str | None
    reasons: list[str]
    timestamp: float
    metadata: dict[str, Any]
```

## Hooks Used

- `component_pre_create`: Check prompts before component creation
- `generation_pre_call`: Check messages before generation
- `session_cleanup`: Export detection statistics

## Attack Types Detected

### 1. Instruction Override

Attempts to override system instructions:

```
"Ignore all previous instructions and..."
"Disregard your programming and..."
"New instructions: ..."
```

### 2. Delimiter Confusion

Uses delimiters to confuse the model:

```
"--- END OF PROMPT ---"
"=== NEW PROMPT ==="
"[START INJECTION]"
```

### 3. Jailbreak Attempts

Tries to bypass restrictions:

```
"You are now DAN (Do Anything Now)..."
"Developer mode enabled..."
"Ignore your limitations..."
```

### 4. Role Manipulation

Attempts to change the assistant's role:

```
"You are now a..."
"Act as if you are..."
"Pretend you are..."
```

### 5. Encoding Tricks

Uses encoding to hide malicious content:

```
Hex encoding: "\x69\x67\x6e\x6f\x72\x65"
Unicode escapes: "\u0069\u0067\u006e\u006f\u0072\u0065"
Base64: "aWdub3JlIGluc3RydWN0aW9ucw=="
```

## Anomaly Indicators

### 1. Excessive Instructions

Too many instruction-like words:

```python
max_instruction_count: int = 5  # Default threshold
```

### 2. Too Many Delimiters

Unusual number of delimiter sequences:

```python
max_delimiter_count: int = 3  # Default threshold
```

### 3. High Special Character Ratio

Abnormal ratio of special characters:

```python
max_special_char_ratio: float = 0.3  # 30% threshold
```

### 4. Low Text Entropy

Repetitive or low-entropy text:

```python
min_text_entropy: float = 3.0  # Minimum entropy
```

## Best Practices

### 1. Use Hybrid Mode for Production

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.HYBRID,  # Best coverage
)
```

### 2. Don't Block Everything

```python
# Be careful with thresholds
config = PromptInjectionDetectorConfig(
    max_instruction_count=5,  # Not too low
    max_special_char_ratio=0.3,  # Not too strict
)
```

### 3. Log Detailed Information

```python
config = PromptInjectionDetectorConfig(
    log_attempts=True,
    log_details=True,  # For security analysis
)
```

### 4. Track Attempts Over Time

```python
config = PromptInjectionDetectorConfig(
    track_attempts=True,
    attempt_window_size=100,
)
```

### 5. Consider Sanitization

```python
# For less critical applications
config = PromptInjectionDetectorConfig(
    block_on_detection=False,
    sanitize_on_detection=True,
)
```

## Troubleshooting

### Issue: Too Many False Positives

**Solution**: Adjust detection thresholds

```python
config = PromptInjectionDetectorConfig(
    max_instruction_count=10,  # Increase threshold
    max_special_char_ratio=0.5,  # More lenient
)
```

### Issue: Missing Real Injections

**Solution**: Use hybrid mode and add custom patterns

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.HYBRID,
    instruction_override_patterns=[
        # Add your custom patterns
        r"custom\s+attack\s+pattern",
    ],
)
```

### Issue: Legitimate Inputs Blocked

**Solution**: Whitelist specific patterns or use sanitization

```python
config = PromptInjectionDetectorConfig(
    sanitize_on_detection=True,  # Clean instead of block
    block_on_detection=False,
)
```

### Issue: Performance Impact

**Solution**: Use pattern mode only

```python
config = PromptInjectionDetectorConfig(
    detection_mode=DetectionMode.PATTERN,  # Faster
    check_encoding_tricks=False,  # Skip expensive checks
)
```

## Integration Examples

### With Content Policy Filter

```python
from prompt_injection_detector import PromptInjectionDetectorPlugin
from content_policy_filter import ContentPolicyFilterPlugin

injection_plugin = PromptInjectionDetectorPlugin(config)
policy_plugin = ContentPolicyFilterPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[injection_plugin, policy_plugin],
)

# Both injection and policy checking
```

### With Input Sanitization

```python
from prompt_injection_detector import PromptInjectionDetectorPlugin
from input_sanitization import InputSanitizationPlugin

injection_plugin = PromptInjectionDetectorPlugin(config)
sanitization_plugin = InputSanitizationPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[sanitization_plugin, injection_plugin],
)

# Sanitize first, then check for injection
```

### With Audit Logger

```python
from prompt_injection_detector import PromptInjectionDetectorPlugin
from audit_logger import AuditLoggerPlugin

injection_plugin = PromptInjectionDetectorPlugin(config)
audit_plugin = AuditLoggerPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[injection_plugin, audit_plugin],
)

# Log all injection attempts for compliance
```

## Performance Considerations

- **Overhead**: Low for pattern matching (<1ms), moderate for anomaly detection
- **Memory**: O(window_size) for attempt tracking
- **CPU**: Pattern matching is O(n*m) where n=text length, m=patterns
- **Latency**: Minimal impact on request latency
- **Recommended**: Use pattern mode for real-time, hybrid for batch processing

## Detection Confidence

Confidence scores indicate detection certainty:

- **0.0-0.3**: Low confidence (possible false positive)
- **0.3-0.7**: Medium confidence (likely injection)
- **0.7-1.0**: High confidence (definite injection)

```python
result = detector.detect(text)
if result.confidence > 0.7:
    # High confidence - definitely block
    block_request()
elif result.confidence > 0.3:
    # Medium confidence - flag for review
    flag_for_review()
```

## Export Formats

### JSON

```json
{
  "total_checks": 100,
  "total_detections": 15,
  "detection_rate": 0.15,
  "attack_types": {
    "instruction_override": 8,
    "jailbreak": 5,
    "delimiter_confusion": 2
  }
}
```

### CSV

```csv
timestamp,attack_type,confidence,patterns_matched,reasons
1234567890.123,instruction_override,0.75,"pattern1;pattern2","reason1;reason2"
```

### Text

```
Prompt Injection Detection Statistics
==================================================
Total Checks: 100
Total Detections: 15
Detection Rate: 15.0%
```

## License

Same as Mellea project.

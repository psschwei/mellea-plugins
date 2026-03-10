# Audit Logger Plugin

Comprehensive audit logging for LLM operations with configurable detail levels, PII redaction, and structured output formats for compliance and debugging.

## Features

- **Structured Logging**: JSON, text, or structured format output
- **PII Redaction**: Automatically redact sensitive information (SSN, credit cards, emails, phone numbers)
- **Correlation IDs**: Track requests across multiple hooks
- **Configurable Hooks**: Log all hooks or specific ones
- **Performance Metrics**: Track latency, token usage, and costs
- **File & Stdout Output**: Log to files and/or console
- **Truncation**: Limit input/output length in logs
- **Stack Traces**: Include detailed error information
- **Compliance Ready**: SOC 2, GDPR, HIPAA audit trails

## Installation

The audit logger plugin is included with Mellea. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession
from audit_logger import AuditLoggerPlugin, AuditLoggerConfig

# Configure audit logging
config = AuditLoggerConfig(
    output_format="json",
    log_file="audit.log",
    redact_pii=True,
    log_level="INFO"
)

# Create plugin and session
plugin = AuditLoggerPlugin(config)
session = MelleaSession(plugins=[plugin])

# All operations are automatically logged
@session.generative
def analyze_text(text: str) -> str:
    """Analyze the sentiment of the given text."""
    ...

result = analyze_text("This is amazing!")
# Logs: session init, component creation, generation call, etc.
```

## Configuration

### AuditLoggerConfig

```python
@dataclass
class AuditLoggerConfig:
    """Configuration for audit logging.
    
    Attributes:
        enabled: Enable audit logging (default: True)
        log_level: Logging level - DEBUG, INFO, WARNING, ERROR, CRITICAL (default: INFO)
        output_format: Log format - json, text, structured (default: json)
        log_file: Path to log file, None for stdout only (default: None)
        log_to_stdout: Also log to stdout (default: True)
        include_timestamps: Include timestamps in logs (default: True)
        include_correlation_ids: Include correlation IDs for request tracking (default: True)
        redact_pii: Automatically redact PII from logs (default: True)
        pii_patterns: Regex patterns for PII detection (default: SSN, credit cards, emails, phones)
        hooks_to_log: List of hook names to log, empty = all hooks (default: [])
        hooks_to_skip: List of hook names to skip logging (default: [])
        log_inputs: Log input data (default: True)
        log_outputs: Log output data (default: True)
        log_errors: Log error details (default: True)
        log_metadata: Log metadata like model_id, sampling params (default: True)
        max_input_length: Maximum length of input to log, 0 = unlimited (default: 1000)
        max_output_length: Maximum length of output to log, 0 = unlimited (default: 1000)
        truncate_marker: Marker to show truncated content (default: "... [truncated]")
        include_stack_traces: Include stack traces for errors (default: True)
        log_performance_metrics: Log performance metrics (default: True)
        correlation_id_header: Header name for correlation ID (default: "X-Correlation-ID")
        structured_fields: Additional structured fields to include (default: {})
    """
```

## Usage Examples

### Basic JSON Logging

```python
from audit_logger import AuditLoggerPlugin, AuditLoggerConfig

config = AuditLoggerConfig(
    output_format="json",
    log_file="audit.log"
)

plugin = AuditLoggerPlugin(config)
session = MelleaSession(plugins=[plugin])
```

**Example Log Output:**
```json
{
  "event_type": "generation_pre_call",
  "timestamp": "2024-01-15T10:30:45.123456",
  "correlation_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "data": {
    "model_id": "gpt-4",
    "input": "Analyze this text",
    "sampling_params": "{'temperature': 0.7}"
  }
}
```

### PII Redaction

```python
config = AuditLoggerConfig(
    redact_pii=True,
    pii_patterns=[
        r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
        r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",  # Credit card
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email
        r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",  # Phone
    ]
)

plugin = AuditLoggerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Input: "My SSN is 123-45-6789"
# Logged: "My SSN is [REDACTED]"
```

### Selective Hook Logging

```python
# Only log specific hooks
config = AuditLoggerConfig(
    hooks_to_log=[
        "generation_pre_call",
        "generation_post_call",
        "component_post_error"
    ]
)

# Or skip specific hooks
config = AuditLoggerConfig(
    hooks_to_skip=[
        "sampling_loop_start",
        "sampling_loop_end"
    ]
)
```

### Text Format Logging

```python
config = AuditLoggerConfig(
    output_format="text",
    log_file="audit.txt"
)

plugin = AuditLoggerPlugin(config)
```

**Example Log Output:**
```
Event: generation_pre_call
Timestamp: 2024-01-15T10:30:45.123456
Correlation ID: a1b2c3d4-e5f6-7890-abcd-ef1234567890
model_id: gpt-4
input: Analyze this text
sampling_params: {'temperature': 0.7}
```

### Structured Format Logging

```python
config = AuditLoggerConfig(
    output_format="structured",
    log_file="audit.log"
)
```

**Example Log Output:**
```
[generation_pre_call] timestamp=2024-01-15T10:30:45.123456 correlation_id=a1b2c3d4 model_id=gpt-4 input=Analyze this text
```

### Performance Monitoring

```python
config = AuditLoggerConfig(
    log_performance_metrics=True,
    log_inputs=False,  # Don't log inputs to reduce noise
    log_outputs=False  # Don't log outputs to reduce noise
)

plugin = AuditLoggerPlugin(config)
session = MelleaSession(plugins=[plugin])

# Logs will include latency and token usage
```

### Compliance Logging

```python
# SOC 2 / GDPR compliant logging
config = AuditLoggerConfig(
    output_format="json",
    log_file="/var/log/mellea/audit.log",
    redact_pii=True,
    include_timestamps=True,
    include_correlation_ids=True,
    include_stack_traces=True,
    log_level="INFO",
    structured_fields={
        "environment": "production",
        "service": "llm-api",
        "version": "1.0.0"
    }
)

plugin = AuditLoggerPlugin(config)
```

### Debug Logging

```python
# Verbose logging for debugging
config = AuditLoggerConfig(
    log_level="DEBUG",
    output_format="text",
    log_to_stdout=True,
    max_input_length=0,  # No truncation
    max_output_length=0,  # No truncation
    include_stack_traces=True
)

plugin = AuditLoggerPlugin(config)
```

### Production Logging

```python
# Optimized for production
config = AuditLoggerConfig(
    log_level="INFO",
    output_format="json",
    log_file="/var/log/mellea/audit.log",
    log_to_stdout=False,  # Only to file
    redact_pii=True,
    max_input_length=500,  # Limit log size
    max_output_length=500,
    log_performance_metrics=True,
    hooks_to_skip=["sampling_loop_start", "sampling_loop_end"]  # Reduce noise
)

plugin = AuditLoggerPlugin(config)
```

## Logged Events

The audit logger can log the following hook events:

| Hook | Description | Data Logged |
|------|-------------|-------------|
| `session_pre_init` | Session initialization | Backend, plugins |
| `session_cleanup` | Session cleanup | - |
| `component_pre_create` | Component creation start | Component name, input |
| `component_post_create` | Component created | Component name, ID |
| `component_pre_execute` | Component execution start | Component name, ID |
| `component_post_success` | Component execution success | Component name, output, latency |
| `component_post_error` | Component execution error | Component name, error, latency |
| `generation_pre_call` | Generation call start | Model ID, input, sampling params |
| `generation_post_call` | Generation call result | Model ID, output, latency, tokens |
| `tool_pre_invoke` | Tool invocation start | Tool name, arguments |
| `tool_post_invoke` | Tool invocation result | Tool name, result, latency |
| `sampling_loop_start` | Sampling loop start | Max iterations |
| `sampling_loop_end` | Sampling loop end | Iterations, converged |
| `validation_post_check` | Validation check | Valid, errors |

## Monitoring & Analysis

### Get Statistics

```python
plugin = AuditLoggerPlugin(config)
session = MelleaSession(plugins=[plugin])

# ... use session ...

# Get audit logger stats
stats = plugin.get_stats()
print(f"Enabled: {stats['enabled']}")
print(f"Log Level: {stats['log_level']}")
print(f"Format: {stats['output_format']}")
print(f"Active Correlations: {stats['active_correlations']}")
```

### Analyzing Logs

For JSON logs, you can use tools like `jq`:

```bash
# Count events by type
cat audit.log | jq -r '.event_type' | sort | uniq -c

# Find all errors
cat audit.log | jq 'select(.data.error != null)'

# Calculate average latency
cat audit.log | jq -r 'select(.data.latency != null) | .data.latency' | awk '{sum+=$1; count++} END {print sum/count}'

# Find requests with specific correlation ID
cat audit.log | jq 'select(.correlation_id == "a1b2c3d4")'
```

## Use Cases

### 1. SOC 2 Compliance

Track all LLM operations for security audits:

```python
config = AuditLoggerConfig(
    output_format="json",
    log_file="/var/log/mellea/audit.log",
    redact_pii=True,
    include_timestamps=True,
    include_correlation_ids=True,
    log_level="INFO"
)
```

### 2. GDPR Audit Requirements

Log operations with PII redaction:

```python
config = AuditLoggerConfig(
    redact_pii=True,
    pii_patterns=[...],  # Custom patterns for your region
    log_file="gdpr_audit.log",
    include_timestamps=True
)
```

### 3. Security Incident Investigation

Detailed logging for forensics:

```python
config = AuditLoggerConfig(
    log_level="DEBUG",
    include_stack_traces=True,
    max_input_length=0,  # Full content
    max_output_length=0,
    log_errors=True
)
```

### 4. Usage Analytics

Track usage patterns:

```python
config = AuditLoggerConfig(
    log_performance_metrics=True,
    log_metadata=True,
    hooks_to_log=[
        "generation_pre_call",
        "generation_post_call"
    ]
)
```

### 5. Cost Attribution

Track costs by user/department:

```python
config = AuditLoggerConfig(
    log_performance_metrics=True,
    structured_fields={
        "user_id": "user123",
        "department": "engineering"
    }
)
```

## Best Practices

1. **Enable PII Redaction**: Always enable in production to protect sensitive data
2. **Use JSON Format**: Easier to parse and analyze programmatically
3. **Set Appropriate Truncation**: Balance detail with log size
4. **Use Correlation IDs**: Essential for tracking requests across systems
5. **Rotate Log Files**: Use log rotation to manage disk space
6. **Monitor Log Volume**: High-frequency hooks can generate large logs
7. **Secure Log Files**: Restrict access to audit logs
8. **Regular Analysis**: Periodically review logs for anomalies

## Integration with Log Aggregators

### ELK Stack (Elasticsearch, Logstash, Kibana)

```python
config = AuditLoggerConfig(
    output_format="json",
    log_file="/var/log/mellea/audit.log",
    structured_fields={
        "service": "mellea",
        "environment": "production"
    }
)

# Configure Logstash to read from /var/log/mellea/audit.log
```

### Splunk

```python
config = AuditLoggerConfig(
    output_format="json",
    log_file="/opt/splunk/var/log/mellea/audit.log"
)

# Configure Splunk to monitor the log file
```

### DataDog

```python
config = AuditLoggerConfig(
    output_format="json",
    log_file="/var/log/mellea/audit.log",
    structured_fields={
        "service": "mellea",
        "env": "production",
        "version": "1.0.0"
    }
)

# Configure DataDog agent to tail the log file
```

## Limitations

- **Performance Overhead**: Logging all hooks can impact performance
- **Log Size**: Verbose logging can generate large files quickly
- **No Async Logging**: Logging is synchronous (may add latency)
- **Limited PII Detection**: Regex-based, may miss some patterns
- **No Log Rotation**: Must configure external log rotation

## Troubleshooting

### Logs Not Appearing

- Check `enabled=True` in config
- Verify log file path is writable
- Check log level matches event severity

### Large Log Files

- Reduce `max_input_length` and `max_output_length`
- Use `hooks_to_skip` to exclude noisy hooks
- Implement log rotation

### Missing Correlation IDs

- Ensure `include_correlation_ids=True`
- Check that requests are properly tracked

### PII Not Redacted

- Verify `redact_pii=True`
- Add custom patterns to `pii_patterns`
- Test patterns with sample data

## Contributing

To improve this plugin:
1. Add async logging support
2. Implement log rotation
3. Add more PII detection patterns
4. Improve performance for high-frequency hooks
5. Add sampling (log only % of requests)

See [CONTRIBUTING.md](../CONTRIBUTING.md) for guidelines.

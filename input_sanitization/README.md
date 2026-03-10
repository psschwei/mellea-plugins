# Input Sanitization Plugin

Validates and cleans user inputs before processing to prevent security issues like injection attacks, XSS, and malformed data.

## Features

- **HTML/Script Tag Stripping**: Removes HTML and script tags to prevent XSS attacks
- **SQL Injection Prevention**: Detects and blocks SQL injection patterns
- **Command Injection Prevention**: Detects and blocks command injection patterns
- **Unicode Normalization**: Normalizes Unicode characters to prevent encoding attacks
- **Length Limits**: Enforces maximum input length with configurable truncation
- **Character Filtering**: Whitelist/blacklist character sets
- **Control Character Stripping**: Removes control characters (except newline/tab)
- **Flexible Enforcement**: Three modes - strict (raise errors), warn (log warnings), silent (sanitize quietly)

## Installation

The plugin is included in the Mellea repository. No additional installation required.

## Quick Start

```python
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaBackend
from input_sanitization import InputSanitizationPlugin, InputSanitizationConfig

# Configure sanitization
config = InputSanitizationConfig(
    strip_html=True,
    prevent_sql_injection=True,
    prevent_command_injection=True,
    mode="warn"
)

# Create plugin
plugin = InputSanitizationPlugin(config)

# Use in session
backend = OllamaBackend(model="llama3.2:1b")
session = MelleaSession(backend=backend, plugins=[plugin])

@generative
def process_user_input(text: str) -> str:
    """Process user input safely.
    
    Args:
        text: User-provided text
        
    Returns:
        Processed response
    """
    ...

# Malicious input will be sanitized
result = session.run(
    process_user_input,
    text="<script>alert('xss')</script>Hello"
)
```

## Configuration

### InputSanitizationConfig

```python
@dataclass
class InputSanitizationConfig:
    strip_html: bool = True                    # Remove HTML/XML tags
    prevent_sql_injection: bool = True         # Block SQL injection patterns
    prevent_command_injection: bool = True     # Block command injection patterns
    normalize_unicode: bool = True             # Normalize Unicode (NFC)
    max_length: int | None = 10000            # Max input length (None = unlimited)
    truncate_on_exceed: bool = True           # Truncate vs raise error
    allowed_chars: set[str] | None = None     # Whitelist (None = all allowed)
    blocked_chars: set[str] = field(default_factory=set)  # Blacklist
    strip_control_chars: bool = True          # Remove control chars
    mode: Literal["strict", "warn", "silent"] = "warn"  # Enforcement mode
```

### Enforcement Modes

- **strict**: Raises `SanitizationError` on violations
- **warn**: Logs warnings and sanitizes input
- **silent**: Sanitizes input without logging

## Usage Examples

### Basic HTML Stripping

```python
config = InputSanitizationConfig(
    strip_html=True,
    mode="warn"
)
plugin = InputSanitizationPlugin(config)

# Input: "<b>Hello</b> <script>alert('xss')</script>"
# Output: "Hello "
```

### SQL Injection Prevention

```python
config = InputSanitizationConfig(
    prevent_sql_injection=True,
    mode="strict"  # Raise error on detection
)
plugin = InputSanitizationPlugin(config)

# Input: "Alice'; DROP TABLE users; --"
# Raises: SanitizationError
```

### Command Injection Prevention

```python
config = InputSanitizationConfig(
    prevent_command_injection=True,
    mode="warn"
)
plugin = InputSanitizationPlugin(config)

# Input: "Alice; rm -rf /"
# Logs warning and removes pattern
```

### Length Limiting

```python
config = InputSanitizationConfig(
    max_length=100,
    truncate_on_exceed=True
)
plugin = InputSanitizationPlugin(config)

# Input: "A" * 200
# Output: "A" * 100 (truncated)
```

### Character Filtering

```python
# Whitelist only alphanumeric and spaces
config = InputSanitizationConfig(
    allowed_chars=set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ")
)

# Blacklist specific characters
config = InputSanitizationConfig(
    blocked_chars=set("<>\"'&")
)
```

### Comprehensive Protection

```python
config = InputSanitizationConfig(
    strip_html=True,
    prevent_sql_injection=True,
    prevent_command_injection=True,
    normalize_unicode=True,
    max_length=1000,
    truncate_on_exceed=True,
    strip_control_chars=True,
    mode="warn"
)
plugin = InputSanitizationPlugin(config)
```

## Standalone Hook Function

For simpler use cases without shared state:

```python
from input_sanitization import sanitize_input, InputSanitizationConfig

config = InputSanitizationConfig(strip_html=True)

session = MelleaSession(
    backend=backend,
    hooks=[lambda **kw: sanitize_input(config=config, **kw)]
)
```

## Security Patterns Detected

### SQL Injection
- UNION SELECT statements
- INSERT/UPDATE/DELETE/DROP commands
- SQL comments (-- and /* */)
- OR '1'='1' patterns
- Semicolon-based injection

### Command Injection
- Shell command chaining (;, &&, |)
- Backtick execution
- Command substitution $()
- File redirection
- Common dangerous commands (rm, cat /etc/passwd, curl, wget)

## Use Cases

1. **User-Generated Content**: Sanitize user inputs in chatbots and Q&A systems
2. **Prompt Injection Prevention**: Block attempts to manipulate LLM behavior
3. **XSS Prevention**: Remove script tags from user inputs
4. **Data Quality**: Enforce length limits and character restrictions
5. **Compliance**: Meet security requirements for handling user data
6. **API Security**: Validate inputs from external API calls

## Best Practices

1. **Start with warn mode**: Test sanitization rules before enforcing strictly
2. **Log violations**: Monitor for attack attempts
3. **Combine with other plugins**: Use with content policy filters and authorization
4. **Test thoroughly**: Verify sanitization doesn't break legitimate inputs
5. **Document rules**: Make sanitization policies clear to users
6. **Regular updates**: Keep injection patterns up to date

## Performance Considerations

- Minimal overhead for most inputs (~1-2ms per request)
- Regex compilation is cached for efficiency
- Recursive dictionary sanitization for complex inputs
- Consider disabling features you don't need

## Limitations

- Pattern-based detection may have false positives/negatives
- Cannot detect all sophisticated injection attempts
- Should be combined with other security measures
- May modify legitimate inputs that match patterns

## Testing

Run the example script:

```bash
uv run python input_sanitization/example.py
```

Run tests:

```bash
uv run pytest test/plugins/test_input_sanitization.py
```

## Contributing

To improve the plugin:
1. Add new injection patterns to `sanitizer.py`
2. Enhance detection algorithms
3. Add more configuration options
4. Improve performance
5. Add more examples and tests

## License

Same as Mellea project license.

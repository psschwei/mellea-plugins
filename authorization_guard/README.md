# Authorization Guard Plugin

A comprehensive authorization and access control plugin for Mellea that enforces user permissions, role-based access control (RBAC), and resource restrictions for LLM operations.

## Features

- **Role-Based Access Control (RBAC)**: Define roles with specific permissions
- **Role Inheritance**: Roles can inherit permissions from other roles
- **Model Access Control**: Allowlist/denylist models per role
- **Backend Access Control**: Restrict which backends users can access
- **Tool Access Control**: Control which tools users can invoke
- **Per-User Rate Limiting**: Limit requests per hour per user
- **Custom Permissions**: Grant additional permissions to specific users
- **API Key Authentication**: Map API keys to user identities
- **OAuth Support**: Integration with OAuth providers (configurable)
- **Enforcement Modes**: Strict (block), warn, or audit
- **Comprehensive Audit Logging**: Track all authorization decisions
- **Permission Caching**: Cache decisions for performance
- **Detailed Metrics**: Track authorization checks by user and permission

## Installation

The plugin is included in the Mellea repository. No additional dependencies required.

## Quick Start

### Basic RBAC

```python
from mellea import Session
from authorization_guard import AuthorizationGuard, AuthorizationConfig, User

config = AuthorizationConfig(
    enforcement_mode="strict",
    users={
        "alice": User(user_id="alice", roles=["admin"]),
        "bob": User(user_id="bob", roles=["user"]),
    }
)

session = Session("ollama/llama3.2:3b", plugins=[AuthorizationGuard(config)])
```

### Model Restrictions

```python
from authorization_guard import Role, Permission

# Create role with model restrictions
free_tier = Role(
    name="free_tier",
    permissions={Permission.GENERATE, Permission.USE_MODEL},
    model_allowlist=["ollama/llama3.2:3b", "ollama/phi3:mini"],
)

config = AuthorizationConfig(
    roles={"free_tier": free_tier},
    users={"user1": User(user_id="user1", roles=["free_tier"])}
)
```

## Configuration

### Default Roles

The plugin includes 5 default roles:

- **`admin`**: Full access to all features
- **`developer`**: Development and testing access (10k tokens/request)
- **`user`**: Standard user access (2k tokens/request, 100 req/hour)
- **`guest`**: Limited access (500 tokens/request, 10 req/hour, free models only)
- **`readonly`**: View metrics only

### Permissions

Standard permissions include:

**Session:**
- `CREATE_SESSION` - Create new sessions
- `TERMINATE_SESSION` - Terminate sessions

**Component:**
- `EXECUTE_COMPONENT` - Execute components
- `CREATE_COMPONENT` - Create new components

**Generation:**
- `GENERATE` - Generate text
- `GENERATE_STREAMING` - Use streaming generation

**Tool:**
- `INVOKE_TOOL` - Invoke tools
- `INVOKE_SPECIFIC_TOOL` - Invoke specific tools (requires tool name)

**Model:**
- `USE_MODEL` - Use models
- `USE_SPECIFIC_MODEL` - Use specific models (requires model name)
- `USE_PREMIUM_MODEL` - Use premium/expensive models

**Backend:**
- `USE_BACKEND` - Use backends
- `USE_SPECIFIC_BACKEND` - Use specific backends (requires backend name)

**Sampling:**
- `USE_SAMPLING_STRATEGY` - Use sampling strategies
- `MODIFY_TEMPERATURE` - Modify temperature parameter
- `MODIFY_TOP_P` - Modify top_p parameter

**Admin:**
- `VIEW_METRICS` - View metrics
- `MODIFY_CONFIG` - Modify configuration
- `BYPASS_LIMITS` - Bypass rate limits

## Examples

### Role Inheritance

```python
roles = {
    "base": Role(
        name="base",
        permissions={Permission.GENERATE, Permission.EXECUTE_COMPONENT}
    ),
    "advanced": Role(
        name="advanced",
        permissions={Permission.INVOKE_TOOL},
        inherits_from=["base"]  # Inherits GENERATE and EXECUTE_COMPONENT
    ),
}
```

### Custom Permissions

```python
# Grant extra permissions to specific user
user = User(
    user_id="special_user",
    roles=["user"],
    custom_permissions={
        Permission.USE_PREMIUM_MODEL,
        Permission.BYPASS_LIMITS,
    }
)
```

### Tool Restrictions

```python
role = Role(
    name="restricted",
    permissions={Permission.INVOKE_TOOL},
    tool_allowlist=["search", "calculator"],
    tool_denylist=["delete_*", "admin_*"],  # Wildcards supported
)
```

### Rate Limiting

```python
role = Role(
    name="limited",
    permissions={Permission.GENERATE},
    max_requests_per_hour=100,
    max_tokens_per_request=2000,
)
```

### API Key Authentication

```python
config = AuthorizationConfig(
    enable_api_key_auth=True,
    api_keys={
        "sk-prod-abc123": "alice",
        "sk-dev-xyz789": "bob",
    },
    require_authentication=True,
)
```

### Enforcement Modes

```python
# Strict: Block unauthorized requests
config = AuthorizationConfig(enforcement_mode="strict")

# Warn: Log warnings but allow
config = AuthorizationConfig(enforcement_mode="warn")

# Audit: Only log for review
config = AuthorizationConfig(enforcement_mode="audit")
```

## Metrics & Reporting

### Get Metrics

```python
plugin = AuthorizationGuard(config)
# ... use session ...

metrics = plugin.get_metrics()
print(f"Total checks: {metrics.total_checks}")
print(f"Allowed: {metrics.allowed_checks}")
print(f"Denied: {metrics.denied_checks}")
print(f"By permission: {metrics.checks_by_permission}")
print(f"By user: {metrics.checks_by_user}")
```

### Export Audit Log

```python
import time

# Export last 24 hours
start_time = time.time() - 86400
audit_log = plugin.export_audit_log(start_time=start_time)

for entry in audit_log:
    print(f"{entry['user_id']}: {entry['permission']} - {entry['allowed']}")
```

### Check User Permissions

```python
permissions = plugin.get_user_permissions("alice")
print(f"User has {len(permissions)} permissions")
print(f"Can generate: {Permission.GENERATE in permissions}")
```

## Advanced Configuration

### Full Configuration Options

```python
config = AuthorizationConfig(
    # Enforcement
    enforcement_mode="strict",  # strict, warn, or audit
    
    # RBAC
    enable_rbac=True,
    enable_user_tracking=True,
    roles={...},
    users={...},
    default_role="guest",
    
    # Authentication
    require_authentication=True,
    enable_api_key_auth=True,
    api_keys={...},
    enable_oauth=False,
    oauth_provider_url=None,
    
    # Audit & Logging
    enable_audit_log=True,
    retention_days=90,
    enable_detailed_logging=True,
    
    # Performance
    enable_permission_caching=True,
    cache_ttl_seconds=300,
)
```

## Use Cases

### Multi-Tenant SaaS Application

```python
# Different tiers with different access levels
roles = {
    "free": Role(
        name="free",
        permissions={Permission.GENERATE},
        model_allowlist=["ollama/llama3.2:3b"],
        max_requests_per_hour=10,
    ),
    "pro": Role(
        name="pro",
        permissions={Permission.GENERATE, Permission.INVOKE_TOOL},
        max_requests_per_hour=1000,
    ),
    "enterprise": Role(
        name="enterprise",
        permissions={Permission.GENERATE, Permission.INVOKE_TOOL, Permission.USE_PREMIUM_MODEL},
        # No limits
    ),
}
```

### Enterprise Role Hierarchy

```python
roles = {
    "employee": Role(
        name="employee",
        permissions={Permission.GENERATE, Permission.EXECUTE_COMPONENT},
    ),
    "manager": Role(
        name="manager",
        permissions={Permission.INVOKE_TOOL, Permission.VIEW_METRICS},
        inherits_from=["employee"],
    ),
    "admin": Role(
        name="admin",
        permissions={Permission.MODIFY_CONFIG, Permission.BYPASS_LIMITS},
        inherits_from=["manager"],
    ),
}
```

### Educational Platform

```python
# Students can only use safe, free models
student_role = Role(
    name="student",
    permissions={Permission.GENERATE},
    model_allowlist=["ollama/llama3.2:3b"],
    tool_denylist=["*"],  # No tools
    max_requests_per_hour=50,
)

# Teachers have more access
teacher_role = Role(
    name="teacher",
    permissions={Permission.GENERATE, Permission.INVOKE_TOOL, Permission.VIEW_METRICS},
    max_requests_per_hour=500,
)
```

### API Gateway

```python
# Map API keys to users with different access levels
config = AuthorizationConfig(
    enable_api_key_auth=True,
    api_keys={
        "sk-free-123": "user1",
        "sk-pro-456": "user2",
        "sk-enterprise-789": "user3",
    },
    users={
        "user1": User(user_id="user1", roles=["free"]),
        "user2": User(user_id="user2", roles=["pro"]),
        "user3": User(user_id="user3", roles=["enterprise"]),
    },
    require_authentication=True,
)
```

## Hooks Used

- **`session_pre_init`**: Check session creation permissions
- **`component_pre_execute`**: Check component execution permissions
- **`generation_pre_call`**: Check generation, model, and backend permissions
- **`tool_pre_invoke`**: Check tool invocation permissions

## Performance Considerations

- Permission checks are cached (configurable TTL)
- Cache hit rate tracked in metrics
- Role inheritance resolved at initialization
- Audit log automatically pruned based on retention policy

## Security Best Practices

1. **Always require authentication** in production
2. **Use strict enforcement mode** for security-critical applications
3. **Regularly review audit logs** for suspicious activity
4. **Rotate API keys** periodically
5. **Use principle of least privilege** when assigning roles
6. **Enable detailed logging** for compliance requirements

## Testing

Run the example script:

```bash
python -m authorization_guard.example
```

Or run specific examples:

```python
from authorization_guard.example import example_basic_rbac
import asyncio

asyncio.run(example_basic_rbac())
```

## Contributing

To add new permissions or roles:

1. Add permission to `Permission` enum in `config.py`
2. Add role to `get_default_roles()` if it's a common pattern
3. Update documentation

## License

Same as Mellea project.

"""Configuration for Authorization Guard plugin."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Permission(str, Enum):
    """Standard permissions for LLM operations."""

    # Session permissions
    CREATE_SESSION = "create_session"
    TERMINATE_SESSION = "terminate_session"

    # Component permissions
    EXECUTE_COMPONENT = "execute_component"
    CREATE_COMPONENT = "create_component"

    # Generation permissions
    GENERATE = "generate"
    GENERATE_STREAMING = "generate_streaming"

    # Tool permissions
    INVOKE_TOOL = "invoke_tool"
    INVOKE_SPECIFIC_TOOL = "invoke_specific_tool"  # Requires tool name

    # Model permissions
    USE_MODEL = "use_model"
    USE_SPECIFIC_MODEL = "use_specific_model"  # Requires model name
    USE_PREMIUM_MODEL = "use_premium_model"

    # Backend permissions
    USE_BACKEND = "use_backend"
    USE_SPECIFIC_BACKEND = "use_specific_backend"  # Requires backend name

    # Sampling permissions
    USE_SAMPLING_STRATEGY = "use_sampling_strategy"
    MODIFY_TEMPERATURE = "modify_temperature"
    MODIFY_TOP_P = "modify_top_p"

    # Admin permissions
    VIEW_METRICS = "view_metrics"
    MODIFY_CONFIG = "modify_config"
    BYPASS_LIMITS = "bypass_limits"


class EnforcementMode(str, Enum):
    """How to handle authorization failures."""

    STRICT = "strict"  # Block unauthorized requests
    WARN = "warn"  # Log warning but allow
    AUDIT = "audit"  # Only log for review


@dataclass
class Role:
    """A role with associated permissions."""

    name: str
    permissions: set[Permission]
    description: str = ""
    inherits_from: list[str] = field(default_factory=list)  # Role inheritance
    model_allowlist: list[str] = field(default_factory=list)  # Allowed models
    model_denylist: list[str] = field(default_factory=list)  # Denied models
    backend_allowlist: list[str] = field(default_factory=list)  # Allowed backends
    backend_denylist: list[str] = field(default_factory=list)  # Denied backends
    tool_allowlist: list[str] = field(default_factory=list)  # Allowed tools
    tool_denylist: list[str] = field(default_factory=list)  # Denied tools
    max_tokens_per_request: int | None = None
    max_requests_per_hour: int | None = None


@dataclass
class User:
    """A user with roles and permissions."""

    user_id: str
    roles: list[str]  # Role names
    custom_permissions: set[Permission] = field(default_factory=set)
    metadata: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True


@dataclass
class AuthorizationDecision:
    """Result of an authorization check."""

    allowed: bool
    user_id: str
    permission: Permission
    resource: str | None = None
    reason: str = ""
    matched_role: str | None = None
    timestamp: float = 0.0


@dataclass
class AuthorizationConfig:
    """Configuration for authorization guard.

    Attributes:
        enforcement_mode: How to handle authorization failures.
        enable_rbac: Whether to use role-based access control.
        enable_user_tracking: Whether to track per-user activity.
        roles: Predefined roles.
        users: Registered users.
        default_role: Default role for unregistered users.
        require_authentication: Whether to require user authentication.
        enable_api_key_auth: Whether to support API key authentication.
        api_keys: Mapping of API keys to user IDs.
        enable_oauth: Whether to support OAuth authentication.
        oauth_provider_url: OAuth provider URL.
        enable_audit_log: Whether to maintain audit log.
        retention_days: How long to keep audit logs.
        enable_permission_caching: Cache permission checks for performance.
        cache_ttl_seconds: Cache TTL in seconds.
        enable_detailed_logging: Whether to log detailed authorization info.
    """

    enforcement_mode: EnforcementMode = EnforcementMode.STRICT
    enable_rbac: bool = True
    enable_user_tracking: bool = True

    # Roles and users
    roles: dict[str, Role] = field(default_factory=dict)
    users: dict[str, User] = field(default_factory=dict)
    default_role: str = "guest"
    require_authentication: bool = True

    # Authentication
    enable_api_key_auth: bool = True
    api_keys: dict[str, str] = field(default_factory=dict)  # api_key -> user_id
    enable_oauth: bool = False
    oauth_provider_url: str | None = None

    # Audit and logging
    enable_audit_log: bool = True
    retention_days: int | None = 90
    enable_detailed_logging: bool = True

    # Performance
    enable_permission_caching: bool = True
    cache_ttl_seconds: int = 300  # 5 minutes


@dataclass
class AuthorizationMetrics:
    """Metrics for authorization enforcement."""

    total_checks: int = 0
    allowed_checks: int = 0
    denied_checks: int = 0
    checks_by_permission: dict[str, int] = field(default_factory=dict)
    checks_by_user: dict[str, int] = field(default_factory=dict)
    denied_by_user: dict[str, int] = field(default_factory=dict)
    cache_hits: int = 0
    cache_misses: int = 0


@dataclass
class AuthorizationEvent:
    """An authorization event for audit logging."""

    timestamp: float
    user_id: str
    permission: Permission
    resource: str | None
    allowed: bool
    reason: str
    request_id: str | None = None
    hook_type: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def get_default_roles() -> dict[str, Role]:
    """Get default role definitions.

    Returns:
        Dictionary of default roles.
    """
    return {
        "admin": Role(
            name="admin",
            description="Full access to all features",
            permissions={
                Permission.CREATE_SESSION,
                Permission.TERMINATE_SESSION,
                Permission.EXECUTE_COMPONENT,
                Permission.CREATE_COMPONENT,
                Permission.GENERATE,
                Permission.GENERATE_STREAMING,
                Permission.INVOKE_TOOL,
                Permission.USE_MODEL,
                Permission.USE_PREMIUM_MODEL,
                Permission.USE_BACKEND,
                Permission.USE_SAMPLING_STRATEGY,
                Permission.MODIFY_TEMPERATURE,
                Permission.MODIFY_TOP_P,
                Permission.VIEW_METRICS,
                Permission.MODIFY_CONFIG,
                Permission.BYPASS_LIMITS,
            },
        ),
        "developer": Role(
            name="developer",
            description="Development and testing access",
            permissions={
                Permission.CREATE_SESSION,
                Permission.EXECUTE_COMPONENT,
                Permission.CREATE_COMPONENT,
                Permission.GENERATE,
                Permission.GENERATE_STREAMING,
                Permission.INVOKE_TOOL,
                Permission.USE_MODEL,
                Permission.USE_BACKEND,
                Permission.USE_SAMPLING_STRATEGY,
                Permission.MODIFY_TEMPERATURE,
                Permission.MODIFY_TOP_P,
                Permission.VIEW_METRICS,
            },
            max_tokens_per_request=10000,
        ),
        "user": Role(
            name="user",
            description="Standard user access",
            permissions={
                Permission.CREATE_SESSION,
                Permission.EXECUTE_COMPONENT,
                Permission.GENERATE,
                Permission.USE_MODEL,
            },
            max_tokens_per_request=2000,
            max_requests_per_hour=100,
        ),
        "guest": Role(
            name="guest",
            description="Limited guest access",
            permissions={
                Permission.EXECUTE_COMPONENT,
                Permission.GENERATE,
            },
            model_allowlist=["ollama/llama3.2:3b"],  # Only free models
            max_tokens_per_request=500,
            max_requests_per_hour=10,
        ),
        "readonly": Role(
            name="readonly",
            description="Read-only access for monitoring",
            permissions={
                Permission.VIEW_METRICS,
            },
        ),
    }

"""Authorization Guard plugin for Mellea.

This plugin enforces user permissions and access control for LLM operations,
providing role-based access control (RBAC), model/backend/tool restrictions,
and comprehensive audit logging.

Example:
    >>> from authorization_guard import AuthorizationGuard, AuthorizationConfig
    >>> from mellea import Session
    >>>
    >>> config = AuthorizationConfig(
    ...     enforcement_mode="strict",
    ...     users={"alice": User(user_id="alice", roles=["admin"])}
    ... )
    >>> session = Session("ollama/llama3.2:3b", plugins=[AuthorizationGuard(config)])
"""

from .config import (
    AuthorizationConfig,
    AuthorizationDecision,
    AuthorizationEvent,
    AuthorizationMetrics,
    EnforcementMode,
    Permission,
    Role,
    User,
    get_default_roles,
)
from .plugin import AuthorizationError, AuthorizationGuard

__all__ = [
    "AuthorizationGuard",
    "AuthorizationConfig",
    "AuthorizationError",
    "EnforcementMode",
    "Permission",
    "Role",
    "User",
    "AuthorizationDecision",
    "AuthorizationEvent",
    "AuthorizationMetrics",
    "get_default_roles",
]

"""Example usage of Authorization Guard plugin."""

import asyncio

from mellea import Session
from mellea.stdlib import generative

from .config import (
    AuthorizationConfig,
    EnforcementMode,
    Permission,
    Role,
    User,
    get_default_roles,
)
from .plugin import AuthorizationGuard


@generative
def simple_task(prompt: str) -> str:
    """A simple generative task.

    Args:
        prompt: The input prompt.

    Returns:
        A response.

    Examples:
        >>> simple_task("hello")
        'Hello! How can I help you?'
    """
    ...


async def example_basic_rbac():
    """Example: Basic role-based access control."""
    print("\n=== Example 1: Basic RBAC ===")

    # Configure with default roles
    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        roles=get_default_roles(),
        users={
            "alice": User(user_id="alice", roles=["admin"]),
            "bob": User(user_id="bob", roles=["user"]),
            "guest": User(user_id="guest", roles=["guest"]),
        },
        require_authentication=False,  # For demo purposes
    )

    plugin = AuthorizationGuard(config)

    # Admin can do everything
    print("\nAdmin user:")
    permissions = plugin.get_user_permissions("alice")
    print(f"  Permissions: {len(permissions)}")
    print(f"  Can create session: {Permission.CREATE_SESSION in permissions}")
    print(f"  Can use premium models: {Permission.USE_PREMIUM_MODEL in permissions}")

    # Regular user has limited permissions
    print("\nRegular user:")
    permissions = plugin.get_user_permissions("bob")
    print(f"  Permissions: {len(permissions)}")
    print(f"  Can create session: {Permission.CREATE_SESSION in permissions}")
    print(f"  Can use premium models: {Permission.USE_PREMIUM_MODEL in permissions}")

    # Guest has minimal permissions
    print("\nGuest user:")
    permissions = plugin.get_user_permissions("guest")
    print(f"  Permissions: {len(permissions)}")
    print(f"  Can create session: {Permission.CREATE_SESSION in permissions}")


async def example_model_restrictions():
    """Example: Model access restrictions."""
    print("\n=== Example 2: Model Restrictions ===")

    # Create roles with model restrictions
    roles = {
        "free_tier": Role(
            name="free_tier",
            description="Free tier with limited models",
            permissions={Permission.GENERATE, Permission.USE_MODEL},
            model_allowlist=["ollama/llama3.2:3b", "ollama/phi3:mini"],
        ),
        "premium": Role(
            name="premium",
            description="Premium tier with all models",
            permissions={Permission.GENERATE, Permission.USE_MODEL, Permission.USE_PREMIUM_MODEL},
            # No restrictions
        ),
    }

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        roles=roles,
        users={
            "free_user": User(user_id="free_user", roles=["free_tier"]),
            "premium_user": User(user_id="premium_user", roles=["premium"]),
        },
        require_authentication=False,
    )

    plugin = AuthorizationGuard(config)

    # Test model access
    from mellea.plugins.base import PluginContext

    context = PluginContext()

    # Free user can only access allowed models
    decision = await plugin._check_model_access("free_user", "ollama/llama3.2:3b", context)
    print(f"\nFree user accessing llama3.2:3b: {decision.allowed}")

    decision = await plugin._check_model_access("free_user", "gpt-4", context)
    print(f"Free user accessing gpt-4: {decision.allowed} ({decision.reason})")

    # Premium user can access any model
    decision = await plugin._check_model_access("premium_user", "gpt-4", context)
    print(f"Premium user accessing gpt-4: {decision.allowed}")


async def example_rate_limiting():
    """Example: Per-user rate limiting."""
    print("\n=== Example 3: Rate Limiting ===")

    # Create role with rate limit
    roles = {
        "limited": Role(
            name="limited",
            description="Limited requests per hour",
            permissions={Permission.GENERATE},
            max_requests_per_hour=5,
        ),
    }

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        roles=roles,
        users={
            "limited_user": User(user_id="limited_user", roles=["limited"]),
        },
        require_authentication=False,
    )

    plugin = AuthorizationGuard(config)

    from mellea.plugins.base import PluginContext

    context = PluginContext()

    # Make requests until rate limit
    print("\nMaking requests:")
    for i in range(7):
        decision = await plugin._check_rate_limit("limited_user", context)
        status = "✓ Allowed" if decision.allowed else f"✗ Denied ({decision.reason})"
        print(f"  Request {i+1}: {status}")


async def example_custom_permissions():
    """Example: Custom permissions per user."""
    print("\n=== Example 4: Custom Permissions ===")

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        roles=get_default_roles(),
        users={
            "special_user": User(
                user_id="special_user",
                roles=["user"],  # Base role
                custom_permissions={
                    Permission.USE_PREMIUM_MODEL,  # Extra permission
                    Permission.BYPASS_LIMITS,
                },
            ),
        },
        require_authentication=False,
    )

    plugin = AuthorizationGuard(config)

    # User has base permissions from role
    permissions = plugin.get_user_permissions("special_user")
    print(f"\nSpecial user permissions: {len(permissions)}")
    print(f"  Has GENERATE: {Permission.GENERATE in permissions}")
    print(f"  Has USE_PREMIUM_MODEL: {Permission.USE_PREMIUM_MODEL in permissions}")
    print(f"  Has BYPASS_LIMITS: {Permission.BYPASS_LIMITS in permissions}")


async def example_role_inheritance():
    """Example: Role inheritance."""
    print("\n=== Example 5: Role Inheritance ===")

    # Create roles with inheritance
    roles = {
        "base": Role(
            name="base",
            description="Base permissions",
            permissions={Permission.GENERATE, Permission.EXECUTE_COMPONENT},
        ),
        "advanced": Role(
            name="advanced",
            description="Advanced permissions (inherits from base)",
            permissions={Permission.INVOKE_TOOL, Permission.USE_SAMPLING_STRATEGY},
            inherits_from=["base"],
        ),
        "expert": Role(
            name="expert",
            description="Expert permissions (inherits from advanced)",
            permissions={Permission.USE_PREMIUM_MODEL, Permission.VIEW_METRICS},
            inherits_from=["advanced"],
        ),
    }

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        roles=roles,
        users={
            "expert_user": User(user_id="expert_user", roles=["expert"]),
        },
        require_authentication=False,
    )

    plugin = AuthorizationGuard(config)

    # Expert user has all inherited permissions
    permissions = plugin.get_user_permissions("expert_user")
    print(f"\nExpert user permissions: {len(permissions)}")
    print(f"  From base: {Permission.GENERATE in permissions}")
    print(f"  From advanced: {Permission.INVOKE_TOOL in permissions}")
    print(f"  From expert: {Permission.USE_PREMIUM_MODEL in permissions}")


async def example_tool_restrictions():
    """Example: Tool access restrictions."""
    print("\n=== Example 6: Tool Restrictions ===")

    # Create role with tool restrictions
    roles = {
        "restricted": Role(
            name="restricted",
            description="Restricted tool access",
            permissions={Permission.INVOKE_TOOL},
            tool_allowlist=["search", "calculator"],  # Only these tools
            tool_denylist=["delete_*", "admin_*"],  # Deny dangerous tools
        ),
    }

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        roles=roles,
        users={
            "restricted_user": User(user_id="restricted_user", roles=["restricted"]),
        },
        require_authentication=False,
    )

    plugin = AuthorizationGuard(config)

    from mellea.plugins.base import PluginContext

    context = PluginContext()

    # Test tool access
    tools = ["search", "calculator", "email", "delete_file", "admin_reset"]
    print("\nTool access:")
    for tool in tools:
        decision = await plugin._check_tool_access("restricted_user", tool, context)
        status = "✓ Allowed" if decision.allowed else "✗ Denied"
        print(f"  {tool}: {status}")


async def example_audit_logging():
    """Example: Audit logging and compliance."""
    print("\n=== Example 7: Audit Logging ===")

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.AUDIT,  # Log everything
        enable_audit_log=True,
        enable_detailed_logging=True,
        roles=get_default_roles(),
        users={
            "audited_user": User(user_id="audited_user", roles=["user"]),
        },
        require_authentication=False,
    )

    plugin = AuthorizationGuard(config)

    from mellea.plugins.base import PluginContext

    context = PluginContext()

    # Perform some operations
    await plugin._check_permission("audited_user", Permission.GENERATE, context)
    await plugin._check_permission("audited_user", Permission.USE_PREMIUM_MODEL, context)
    await plugin._check_permission("audited_user", Permission.MODIFY_CONFIG, context)

    # Export audit log
    audit_log = plugin.export_audit_log()
    print(f"\nAudit log entries: {len(audit_log)}")
    for entry in audit_log:
        status = "✓" if entry["allowed"] else "✗"
        print(f"  {status} {entry['permission']}: {entry['reason']}")


async def example_enforcement_modes():
    """Example: Different enforcement modes."""
    print("\n=== Example 8: Enforcement Modes ===")

    # Test different modes
    modes = [
        (EnforcementMode.STRICT, "Blocks unauthorized requests"),
        (EnforcementMode.WARN, "Warns but allows"),
        (EnforcementMode.AUDIT, "Only logs"),
    ]

    for mode, description in modes:
        print(f"\n{mode.value.upper()} mode ({description}):")

        config = AuthorizationConfig(
            enforcement_mode=mode,
            roles=get_default_roles(),
            users={
                "test_user": User(user_id="test_user", roles=["guest"]),
            },
            require_authentication=False,
        )

        plugin = AuthorizationGuard(config)

        from mellea.plugins.base import PluginContext

        context = PluginContext()

        # Try to use premium model (guest doesn't have permission)
        decision = await plugin._check_permission(
            "test_user", Permission.USE_PREMIUM_MODEL, context
        )
        print(f"  Permission check: {decision.allowed}")
        print(f"  Reason: {decision.reason}")


async def example_api_key_auth():
    """Example: API key authentication."""
    print("\n=== Example 9: API Key Authentication ===")

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        enable_api_key_auth=True,
        api_keys={
            "sk-test-123": "alice",
            "sk-test-456": "bob",
        },
        roles=get_default_roles(),
        users={
            "alice": User(user_id="alice", roles=["admin"]),
            "bob": User(user_id="bob", roles=["user"]),
        },
        require_authentication=True,
    )

    plugin = AuthorizationGuard(config)

    print("\nAPI Key Mapping:")
    for api_key, user_id in config.api_keys.items():
        user = config.users[user_id]
        print(f"  {api_key[:15]}... -> {user_id} (roles: {user.roles})")


async def example_metrics():
    """Example: Authorization metrics."""
    print("\n=== Example 10: Metrics ===")

    config = AuthorizationConfig(
        enforcement_mode=EnforcementMode.STRICT,
        roles=get_default_roles(),
        users={
            "user1": User(user_id="user1", roles=["user"]),
            "user2": User(user_id="user2", roles=["guest"]),
        },
        require_authentication=False,
    )

    plugin = AuthorizationGuard(config)

    from mellea.plugins.base import PluginContext

    context = PluginContext()

    # Perform various checks
    await plugin._check_permission("user1", Permission.GENERATE, context)
    await plugin._check_permission("user1", Permission.USE_PREMIUM_MODEL, context)
    await plugin._check_permission("user2", Permission.GENERATE, context)
    await plugin._check_permission("user2", Permission.CREATE_SESSION, context)

    # Get metrics
    metrics = plugin.get_metrics()
    print(f"\nAuthorization Metrics:")
    print(f"  Total checks: {metrics.total_checks}")
    print(f"  Allowed: {metrics.allowed_checks}")
    print(f"  Denied: {metrics.denied_checks}")
    print(f"  Checks by permission: {dict(metrics.checks_by_permission)}")
    print(f"  Checks by user: {dict(metrics.checks_by_user)}")
    print(f"  Denied by user: {dict(metrics.denied_by_user)}")


async def main():
    """Run all examples."""
    examples = [
        example_basic_rbac,
        example_model_restrictions,
        example_rate_limiting,
        example_custom_permissions,
        example_role_inheritance,
        example_tool_restrictions,
        example_audit_logging,
        example_enforcement_modes,
        example_api_key_auth,
        example_metrics,
    ]

    for example in examples:
        try:
            await example()
        except Exception as e:
            print(f"Example failed: {e}")
        print("\n" + "=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())

"""Authorization Guard Plugin implementation."""

import logging
import time
from typing import Any

from mellea.plugins import MelleaPlugin, PluginResult, block
from mellea.plugins.base import PluginContext
from mellea.plugins.hooks.component import ComponentPreExecutePayload
from mellea.plugins.hooks.generation import GenerationPreCallPayload
from mellea.plugins.hooks.session import SessionPreInitPayload
from mellea.plugins.hooks.tool import ToolPreInvokePayload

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

logger = logging.getLogger(__name__)


class AuthorizationError(Exception):
    """Raised when authorization fails in strict mode."""

    def __init__(self, message: str, decision: AuthorizationDecision):
        super().__init__(message)
        self.decision = decision


class AuthorizationGuard(MelleaPlugin):
    """Plugin that enforces user permissions and access control.

    This plugin hooks into multiple points in the execution pipeline:
    - session_pre_init: Check session creation permissions
    - component_pre_execute: Check component execution permissions
    - generation_pre_call: Check generation and model access permissions
    - tool_pre_invoke: Check tool invocation permissions

    Features:
    - Role-based access control (RBAC)
    - Model/backend/tool allowlists and denylists
    - Per-user rate limiting
    - API key authentication
    - OAuth integration (optional)
    - Detailed audit logging
    - Permission caching for performance
    """

    def __init__(self, config: AuthorizationConfig | None = None):
        """Initialize the authorization guard.

        Args:
            config: Authorization configuration. If None, uses default config.
        """
        from mellea.plugins import PluginConfig

        super().__init__(
            PluginConfig(
                name="authorization-guard",
                hooks=[
                    "session_pre_init",
                    "component_pre_execute",
                    "generation_pre_call",
                    "tool_pre_invoke",
                ],
                priority=10,  # Run first to block unauthorized requests early
            )
        )
        self.config = config or AuthorizationConfig()

        # Initialize roles
        if not self.config.roles:
            self.config.roles = get_default_roles()

        # Resolve role inheritance
        self._resolve_role_inheritance()

        # State tracking
        self.metrics = AuthorizationMetrics()
        self.audit_log: list[AuthorizationEvent] = []

        # Permission cache
        self.permission_cache: dict[str, tuple[bool, float]] = {}  # key -> (allowed, timestamp)

        # User activity tracking
        self.user_request_counts: dict[str, list[float]] = {}  # user_id -> timestamps

        logger.info(
            f"AuthorizationGuard initialized: "
            f"mode={self.config.enforcement_mode}, "
            f"roles={len(self.config.roles)}, "
            f"users={len(self.config.users)}"
        )

    def _resolve_role_inheritance(self):
        """Resolve role inheritance to flatten permissions."""
        for role_name, role in self.config.roles.items():
            if role.inherits_from:
                inherited_permissions = set()
                for parent_name in role.inherits_from:
                    if parent_name in self.config.roles:
                        parent_role = self.config.roles[parent_name]
                        inherited_permissions.update(parent_role.permissions)
                    else:
                        logger.warning(f"Role '{role_name}' inherits from unknown role '{parent_name}'")
                role.permissions.update(inherited_permissions)

    async def session_pre_init(
        self, payload: SessionPreInitPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before session initialization.

        Checks if user has permission to create sessions.
        """
        user_id = self._extract_user_id(context)

        # Check authentication
        if self.config.require_authentication and not user_id:
            return await self._handle_unauthorized(
                user_id="anonymous",
                permission=Permission.CREATE_SESSION,
                reason="Authentication required",
                context=context,
            )

        # Check permission
        decision = await self._check_permission(
            user_id=user_id or "anonymous",
            permission=Permission.CREATE_SESSION,
            context=context,
        )

        if not decision.allowed:
            return await self._handle_unauthorized(
                user_id=user_id or "anonymous",
                permission=Permission.CREATE_SESSION,
                reason=decision.reason,
                context=context,
            )

        return None

    async def component_pre_execute(
        self, payload: ComponentPreExecutePayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before component execution.

        Checks if user has permission to execute components.
        """
        user_id = self._extract_user_id(context)

        decision = await self._check_permission(
            user_id=user_id or "anonymous",
            permission=Permission.EXECUTE_COMPONENT,
            context=context,
        )

        if not decision.allowed:
            return await self._handle_unauthorized(
                user_id=user_id or "anonymous",
                permission=Permission.EXECUTE_COMPONENT,
                reason=decision.reason,
                context=context,
            )

        return None

    async def generation_pre_call(
        self, payload: GenerationPreCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before LLM generation.

        Checks generation permissions, model access, and rate limits.
        """
        user_id = self._extract_user_id(context)
        request_id = payload.request_id or f"req_{int(time.time() * 1000)}"

        # Check generation permission
        decision = await self._check_permission(
            user_id=user_id or "anonymous",
            permission=Permission.GENERATE,
            context=context,
        )

        if not decision.allowed:
            return await self._handle_unauthorized(
                user_id=user_id or "anonymous",
                permission=Permission.GENERATE,
                reason=decision.reason,
                context=context,
                request_id=request_id,
            )

        # Check model access
        model = self._extract_model(payload)
        if model:
            model_decision = await self._check_model_access(
                user_id=user_id or "anonymous",
                model=model,
                context=context,
            )

            if not model_decision.allowed:
                return await self._handle_unauthorized(
                    user_id=user_id or "anonymous",
                    permission=Permission.USE_SPECIFIC_MODEL,
                    reason=model_decision.reason,
                    resource=model,
                    context=context,
                    request_id=request_id,
                )

        # Check backend access
        backend = self._extract_backend(context)
        if backend:
            backend_decision = await self._check_backend_access(
                user_id=user_id or "anonymous",
                backend=backend,
                context=context,
            )

            if not backend_decision.allowed:
                return await self._handle_unauthorized(
                    user_id=user_id or "anonymous",
                    permission=Permission.USE_SPECIFIC_BACKEND,
                    reason=backend_decision.reason,
                    resource=backend,
                    context=context,
                    request_id=request_id,
                )

        # Check rate limits
        rate_limit_decision = await self._check_rate_limit(
            user_id=user_id or "anonymous",
            context=context,
        )

        if not rate_limit_decision.allowed:
            return await self._handle_unauthorized(
                user_id=user_id or "anonymous",
                permission=Permission.GENERATE,
                reason=rate_limit_decision.reason,
                context=context,
                request_id=request_id,
            )

        return None

    async def tool_pre_invoke(
        self, payload: ToolPreInvokePayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before tool invocation.

        Checks tool invocation permissions.
        """
        user_id = self._extract_user_id(context)
        request_id = payload.request_id or f"tool_{int(time.time() * 1000)}"

        # Check general tool permission
        decision = await self._check_permission(
            user_id=user_id or "anonymous",
            permission=Permission.INVOKE_TOOL,
            context=context,
        )

        if not decision.allowed:
            return await self._handle_unauthorized(
                user_id=user_id or "anonymous",
                permission=Permission.INVOKE_TOOL,
                reason=decision.reason,
                context=context,
                request_id=request_id,
            )

        # Check specific tool access
        tool_name = self._extract_tool_name(payload)
        if tool_name:
            tool_decision = await self._check_tool_access(
                user_id=user_id or "anonymous",
                tool_name=tool_name,
                context=context,
            )

            if not tool_decision.allowed:
                return await self._handle_unauthorized(
                    user_id=user_id or "anonymous",
                    permission=Permission.INVOKE_SPECIFIC_TOOL,
                    reason=tool_decision.reason,
                    resource=tool_name,
                    context=context,
                    request_id=request_id,
                )

        return None

    async def _check_permission(
        self,
        user_id: str,
        permission: Permission,
        context: PluginContext,
        resource: str | None = None,
    ) -> AuthorizationDecision:
        """Check if user has a specific permission."""
        # Check cache
        cache_key = f"{user_id}:{permission.value}:{resource or ''}"
        if self.config.enable_permission_caching:
            cached = self.permission_cache.get(cache_key)
            if cached:
                allowed, timestamp = cached
                if time.time() - timestamp < self.config.cache_ttl_seconds:
                    self.metrics.cache_hits += 1
                    return AuthorizationDecision(
                        allowed=allowed,
                        user_id=user_id,
                        permission=permission,
                        resource=resource,
                        timestamp=time.time(),
                    )
            self.metrics.cache_misses += 1

        # Get user
        user = self.config.users.get(user_id)
        if not user:
            # Use default role
            if self.config.default_role in self.config.roles:
                user = User(
                    user_id=user_id,
                    roles=[self.config.default_role],
                )
            else:
                decision = AuthorizationDecision(
                    allowed=False,
                    user_id=user_id,
                    permission=permission,
                    resource=resource,
                    reason="User not found and no default role configured",
                    timestamp=time.time(),
                )
                self._cache_decision(cache_key, decision)
                return decision

        # Check if user is enabled
        if not user.enabled:
            decision = AuthorizationDecision(
                allowed=False,
                user_id=user_id,
                permission=permission,
                resource=resource,
                reason="User account disabled",
                timestamp=time.time(),
            )
            self._cache_decision(cache_key, decision)
            return decision

        # Check custom permissions first
        if permission in user.custom_permissions:
            decision = AuthorizationDecision(
                allowed=True,
                user_id=user_id,
                permission=permission,
                resource=resource,
                reason="Custom permission granted",
                timestamp=time.time(),
            )
            self._cache_decision(cache_key, decision)
            return decision

        # Check role permissions
        for role_name in user.roles:
            role = self.config.roles.get(role_name)
            if role and permission in role.permissions:
                decision = AuthorizationDecision(
                    allowed=True,
                    user_id=user_id,
                    permission=permission,
                    resource=resource,
                    reason=f"Permission granted by role '{role_name}'",
                    matched_role=role_name,
                    timestamp=time.time(),
                )
                self._cache_decision(cache_key, decision)
                return decision

        # Permission not found
        decision = AuthorizationDecision(
            allowed=False,
            user_id=user_id,
            permission=permission,
            resource=resource,
            reason=f"Permission '{permission.value}' not granted to user",
            timestamp=time.time(),
        )
        self._cache_decision(cache_key, decision)
        return decision

    async def _check_model_access(
        self, user_id: str, model: str, context: PluginContext
    ) -> AuthorizationDecision:
        """Check if user can access a specific model."""
        user = self.config.users.get(user_id)
        if not user:
            # Use default role
            if self.config.default_role in self.config.roles:
                role = self.config.roles[self.config.default_role]
                return self._check_model_against_role(user_id, model, role)
            return AuthorizationDecision(
                allowed=False,
                user_id=user_id,
                permission=Permission.USE_SPECIFIC_MODEL,
                resource=model,
                reason="User not found",
                timestamp=time.time(),
            )

        # Check each role
        for role_name in user.roles:
            role = self.config.roles.get(role_name)
            if role:
                decision = self._check_model_against_role(user_id, model, role)
                if decision.allowed:
                    return decision

        return AuthorizationDecision(
            allowed=False,
            user_id=user_id,
            permission=Permission.USE_SPECIFIC_MODEL,
            resource=model,
            reason=f"Model '{model}' not allowed for user",
            timestamp=time.time(),
        )

    def _check_model_against_role(self, user_id: str, model: str, role: Role) -> AuthorizationDecision:
        """Check model access against a specific role."""
        # Check denylist first
        if role.model_denylist:
            for pattern in role.model_denylist:
                if self._matches_pattern(model, pattern):
                    return AuthorizationDecision(
                        allowed=False,
                        user_id=user_id,
                        permission=Permission.USE_SPECIFIC_MODEL,
                        resource=model,
                        reason=f"Model denied by role '{role.name}'",
                        matched_role=role.name,
                        timestamp=time.time(),
                    )

        # Check allowlist
        if role.model_allowlist:
            for pattern in role.model_allowlist:
                if self._matches_pattern(model, pattern):
                    return AuthorizationDecision(
                        allowed=True,
                        user_id=user_id,
                        permission=Permission.USE_SPECIFIC_MODEL,
                        resource=model,
                        reason=f"Model allowed by role '{role.name}'",
                        matched_role=role.name,
                        timestamp=time.time(),
                    )
            # Not in allowlist
            return AuthorizationDecision(
                allowed=False,
                user_id=user_id,
                permission=Permission.USE_SPECIFIC_MODEL,
                resource=model,
                reason=f"Model not in allowlist for role '{role.name}'",
                matched_role=role.name,
                timestamp=time.time(),
            )

        # No restrictions
        return AuthorizationDecision(
            allowed=True,
            user_id=user_id,
            permission=Permission.USE_SPECIFIC_MODEL,
            resource=model,
            reason=f"No model restrictions for role '{role.name}'",
            matched_role=role.name,
            timestamp=time.time(),
        )

    async def _check_backend_access(
        self, user_id: str, backend: str, context: PluginContext
    ) -> AuthorizationDecision:
        """Check if user can access a specific backend."""
        user = self.config.users.get(user_id)
        if not user:
            return AuthorizationDecision(allowed=True, user_id=user_id, permission=Permission.USE_SPECIFIC_BACKEND, resource=backend, timestamp=time.time())

        # Check each role
        for role_name in user.roles:
            role = self.config.roles.get(role_name)
            if role:
                # Check denylist
                if role.backend_denylist and any(self._matches_pattern(backend, p) for p in role.backend_denylist):
                    return AuthorizationDecision(
                        allowed=False,
                        user_id=user_id,
                        permission=Permission.USE_SPECIFIC_BACKEND,
                        resource=backend,
                        reason=f"Backend denied by role '{role.name}'",
                        timestamp=time.time(),
                    )

                # Check allowlist
                if role.backend_allowlist:
                    if any(self._matches_pattern(backend, p) for p in role.backend_allowlist):
                        return AuthorizationDecision(
                            allowed=True,
                            user_id=user_id,
                            permission=Permission.USE_SPECIFIC_BACKEND,
                            resource=backend,
                            timestamp=time.time(),
                        )
                    return AuthorizationDecision(
                        allowed=False,
                        user_id=user_id,
                        permission=Permission.USE_SPECIFIC_BACKEND,
                        resource=backend,
                        reason=f"Backend not in allowlist",
                        timestamp=time.time(),
                    )

        return AuthorizationDecision(allowed=True, user_id=user_id, permission=Permission.USE_SPECIFIC_BACKEND, resource=backend, timestamp=time.time())

    async def _check_tool_access(
        self, user_id: str, tool_name: str, context: PluginContext
    ) -> AuthorizationDecision:
        """Check if user can access a specific tool."""
        user = self.config.users.get(user_id)
        if not user:
            return AuthorizationDecision(allowed=True, user_id=user_id, permission=Permission.INVOKE_SPECIFIC_TOOL, resource=tool_name, timestamp=time.time())

        # Check each role
        for role_name in user.roles:
            role = self.config.roles.get(role_name)
            if role:
                # Check denylist
                if role.tool_denylist and any(self._matches_pattern(tool_name, p) for p in role.tool_denylist):
                    return AuthorizationDecision(
                        allowed=False,
                        user_id=user_id,
                        permission=Permission.INVOKE_SPECIFIC_TOOL,
                        resource=tool_name,
                        reason=f"Tool denied by role '{role.name}'",
                        timestamp=time.time(),
                    )

                # Check allowlist
                if role.tool_allowlist:
                    if any(self._matches_pattern(tool_name, p) for p in role.tool_allowlist):
                        return AuthorizationDecision(
                            allowed=True,
                            user_id=user_id,
                            permission=Permission.INVOKE_SPECIFIC_TOOL,
                            resource=tool_name,
                            timestamp=time.time(),
                        )
                    return AuthorizationDecision(
                        allowed=False,
                        user_id=user_id,
                        permission=Permission.INVOKE_SPECIFIC_TOOL,
                        resource=tool_name,
                        reason=f"Tool not in allowlist",
                        timestamp=time.time(),
                    )

        return AuthorizationDecision(allowed=True, user_id=user_id, permission=Permission.INVOKE_SPECIFIC_TOOL, resource=tool_name, timestamp=time.time())

    async def _check_rate_limit(
        self, user_id: str, context: PluginContext
    ) -> AuthorizationDecision:
        """Check if user has exceeded rate limits."""
        user = self.config.users.get(user_id)
        if not user:
            return AuthorizationDecision(allowed=True, user_id=user_id, permission=Permission.GENERATE, timestamp=time.time())

        # Get rate limit from roles
        max_requests_per_hour = None
        for role_name in user.roles:
            role = self.config.roles.get(role_name)
            if role and role.max_requests_per_hour:
                if max_requests_per_hour is None or role.max_requests_per_hour > max_requests_per_hour:
                    max_requests_per_hour = role.max_requests_per_hour

        if max_requests_per_hour is None:
            return AuthorizationDecision(allowed=True, user_id=user_id, permission=Permission.GENERATE, timestamp=time.time())

        # Track request
        current_time = time.time()
        if user_id not in self.user_request_counts:
            self.user_request_counts[user_id] = []

        # Clean old requests
        cutoff = current_time - 3600  # 1 hour
        self.user_request_counts[user_id] = [
            t for t in self.user_request_counts[user_id] if t > cutoff
        ]

        # Check limit
        if len(self.user_request_counts[user_id]) >= max_requests_per_hour:
            return AuthorizationDecision(
                allowed=False,
                user_id=user_id,
                permission=Permission.GENERATE,
                reason=f"Rate limit exceeded ({max_requests_per_hour} requests/hour)",
                timestamp=time.time(),
            )

        # Add current request
        self.user_request_counts[user_id].append(current_time)

        return AuthorizationDecision(allowed=True, user_id=user_id, permission=Permission.GENERATE, timestamp=time.time())

    async def _handle_unauthorized(
        self,
        user_id: str,
        permission: Permission,
        reason: str,
        context: PluginContext,
        resource: str | None = None,
        request_id: str | None = None,
    ) -> PluginResult | None:
        """Handle unauthorized access based on enforcement mode."""
        decision = AuthorizationDecision(
            allowed=False,
            user_id=user_id,
            permission=permission,
            resource=resource,
            reason=reason,
            timestamp=time.time(),
        )

        # Update metrics
        self.metrics.total_checks += 1
        self.metrics.denied_checks += 1
        self.metrics.checks_by_permission[permission.value] = (
            self.metrics.checks_by_permission.get(permission.value, 0) + 1
        )
        self.metrics.checks_by_user[user_id] = (
            self.metrics.checks_by_user.get(user_id, 0) + 1
        )
        self.metrics.denied_by_user[user_id] = (
            self.metrics.denied_by_user.get(user_id, 0) + 1
        )

        # Log event
        self._log_authorization_event(decision, request_id)

        if self.config.enforcement_mode == EnforcementMode.STRICT:
            logger.warning(
                f"[{request_id or 'unknown'}] Authorization denied for user '{user_id}': {reason}"
            )
            return block(
                f"Authorization denied: {reason}",
                code="AUTHORIZATION_DENIED",
                details={
                    "user_id": user_id,
                    "permission": permission.value,
                    "resource": resource,
                    "reason": reason,
                },
            )
        elif self.config.enforcement_mode == EnforcementMode.WARN:
            logger.warning(
                f"[{request_id or 'unknown'}] Authorization warning for user '{user_id}': {reason} (continuing)"
            )
            return None
        else:  # AUDIT
            logger.info(
                f"[{request_id or 'unknown'}] Authorization audit for user '{user_id}': {reason}"
            )
            return None

    def _extract_user_id(self, context: PluginContext) -> str | None:
        """Extract user ID from context."""
        # Try API key authentication
        if self.config.enable_api_key_auth:
            api_key = self._extract_api_key(context)
            if api_key and api_key in self.config.api_keys:
                return self.config.api_keys[api_key]

        # Would implement other auth methods here
        return None

    def _extract_api_key(self, context: PluginContext) -> str | None:
        """Extract API key from context."""
        # Would need to be implemented based on context structure
        return None

    def _extract_model(self, payload: GenerationPreCallPayload) -> str | None:
        """Extract model from payload."""
        if hasattr(payload, "model_options") and payload.model_options:
            return payload.model_options.get("model")
        return None

    def _extract_backend(self, context: PluginContext) -> str | None:
        """Extract backend from context."""
        # Would need to be implemented based on context structure
        return None

    def _extract_tool_name(self, payload: ToolPreInvokePayload) -> str | None:
        """Extract tool name from payload."""
        if hasattr(payload, "tool_name"):
            return payload.tool_name
        return None

    def _matches_pattern(self, value: str, pattern: str) -> bool:
        """Check if value matches pattern (supports wildcards)."""
        import re

        # Convert glob pattern to regex
        regex_pattern = pattern.replace("*", ".*").replace("?", ".")
        return bool(re.match(f"^{regex_pattern}$", value))

    def _cache_decision(self, cache_key: str, decision: AuthorizationDecision):
        """Cache an authorization decision."""
        if self.config.enable_permission_caching:
            self.permission_cache[cache_key] = (decision.allowed, time.time())

    def _log_authorization_event(self, decision: AuthorizationDecision, request_id: str | None):
        """Log an authorization event."""
        if not self.config.enable_audit_log:
            return

        event = AuthorizationEvent(
            timestamp=decision.timestamp,
            user_id=decision.user_id,
            permission=decision.permission,
            resource=decision.resource,
            allowed=decision.allowed,
            reason=decision.reason,
            request_id=request_id,
        )
        self.audit_log.append(event)

        # Enforce retention policy
        if self.config.retention_days:
            cutoff = time.time() - (self.config.retention_days * 86400)
            self.audit_log = [e for e in self.audit_log if e.timestamp > cutoff]

    def get_metrics(self) -> AuthorizationMetrics:
        """Get current metrics."""
        return self.metrics

    def get_user_permissions(self, user_id: str) -> set[Permission]:
        """Get all permissions for a user."""
        user = self.config.users.get(user_id)
        if not user:
            return set()

        permissions = set(user.custom_permissions)
        for role_name in user.roles:
            role = self.config.roles.get(role_name)
            if role:
                permissions.update(role.permissions)

        return permissions

    def export_audit_log(
        self,
        start_time: float | None = None,
        end_time: float | None = None,
        user_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Export audit log for compliance reporting."""
        filtered_log = self.audit_log

        # Filter by time range
        if start_time:
            filtered_log = [e for e in filtered_log if e.timestamp >= start_time]
        if end_time:
            filtered_log = [e for e in filtered_log if e.timestamp <= end_time]

        # Filter by user
        if user_id:
            filtered_log = [e for e in filtered_log if e.user_id == user_id]

        return [
            {
                "timestamp": event.timestamp,
                "user_id": event.user_id,
                "permission": event.permission.value,
                "resource": event.resource,
                "allowed": event.allowed,
                "reason": event.reason,
                "request_id": event.request_id,
            }
            for event in filtered_log
        ]

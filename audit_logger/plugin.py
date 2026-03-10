"""Audit logger plugin implementation."""

import logging
import time
from typing import Any

from audit_logger.config import AuditLoggerConfig
from audit_logger.logger import AuditLogger
from mellea.core.base import Component
from mellea.plugins import hook

logger = logging.getLogger(__name__)


class AuditLoggerPlugin:
    """Plugin for comprehensive audit logging of LLM operations.

    This plugin logs all hook events with configurable detail levels,
    PII redaction, and structured output formats for compliance and debugging.

    Example:
        >>> from mellea import MelleaSession
        >>> from audit_logger import AuditLoggerPlugin, AuditLoggerConfig
        >>>
        >>> config = AuditLoggerConfig(
        ...     output_format="json",
        ...     log_file="audit.log",
        ...     redact_pii=True
        ... )
        >>> plugin = AuditLoggerPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(self, config: AuditLoggerConfig | None = None):
        """Initialize the audit logger plugin.

        Args:
            config: Audit logger configuration. If None, uses default config.
        """
        self.config = config or AuditLoggerConfig()
        self.audit_logger = AuditLogger(self.config)
        self._request_start_times: dict[str, float] = {}
        logger.info(
            f"Audit logger plugin initialized with format={self.config.output_format}, "
            f"log_file={self.config.log_file}"
        )

    def _get_request_id(self, kwargs: dict[str, Any]) -> str:
        """Generate a unique request ID from hook kwargs.

        Args:
            kwargs: Hook keyword arguments

        Returns:
            Request identifier
        """
        component = kwargs.get("component")
        if component:
            return f"component_{id(component)}"
        return f"request_{id(kwargs)}"

    @hook("session_pre_init")
    async def log_session_init(self, **kwargs: Any) -> dict[str, Any]:
        """Log session initialization.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        self.audit_logger.log_event(
            "session_pre_init",
            {
                "backend": kwargs.get("backend"),
                "plugins": str(kwargs.get("plugins", [])),
            },
        )
        return {}

    @hook("session_cleanup")
    async def log_session_cleanup(self, **kwargs: Any) -> dict[str, Any]:
        """Log session cleanup.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        self.audit_logger.log_event("session_cleanup", {})
        return {}

    @hook("component_pre_create")
    async def log_component_create(self, **kwargs: Any) -> dict[str, Any]:
        """Log component creation.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self.audit_logger.log_event(
            "component_pre_create",
            {
                "component_name": kwargs.get("component_name"),
                "input": kwargs.get("prompt"),
            },
            request_id=request_id,
        )
        return {}

    @hook("component_post_create")
    async def log_component_created(
        self, component: Component, **kwargs: Any
    ) -> dict[str, Any]:
        """Log component created.

        Args:
            component: The created component
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self.audit_logger.log_event(
            "component_post_create",
            {
                "component_name": component.__class__.__name__,
                "component_id": id(component),
            },
            request_id=request_id,
        )
        return {}

    @hook("component_pre_execute")
    async def log_component_execute(
        self, component: Component, **kwargs: Any
    ) -> dict[str, Any]:
        """Log component execution start.

        Args:
            component: The component being executed
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self._request_start_times[request_id] = time.time()
        self.audit_logger.log_event(
            "component_pre_execute",
            {
                "component_name": component.__class__.__name__,
                "component_id": id(component),
            },
            request_id=request_id,
        )
        return {}

    @hook("component_post_success")
    async def log_component_success(
        self, component: Component, result: Any, **kwargs: Any
    ) -> dict[str, Any]:
        """Log component execution success.

        Args:
            component: The component that succeeded
            result: The execution result
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)
        latency = time.time() - start_time if start_time else None

        self.audit_logger.log_event(
            "component_post_success",
            {
                "component_name": component.__class__.__name__,
                "component_id": id(component),
                "output": str(result) if result is not None else None,
                "latency": latency,
            },
            request_id=request_id,
        )
        self.audit_logger.cleanup_correlation_id(request_id)
        return {}

    @hook("component_post_error")
    async def log_component_error(
        self, component: Component, error: Exception, **kwargs: Any
    ) -> dict[str, Any]:
        """Log component execution error.

        Args:
            component: The component that failed
            error: The error that occurred
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)
        latency = time.time() - start_time if start_time else None

        self.audit_logger.log_event(
            "component_post_error",
            {
                "component_name": component.__class__.__name__,
                "component_id": id(component),
                "latency": latency,
            },
            request_id=request_id,
            error=error,
        )
        self.audit_logger.cleanup_correlation_id(request_id)
        return {}

    @hook("generation_pre_call")
    async def log_generation_start(self, **kwargs: Any) -> dict[str, Any]:
        """Log generation call start.

        Args:
            **kwargs: Hook arguments including model_id, prompt, sampling_params

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self._request_start_times[request_id] = time.time()
        self.audit_logger.log_event(
            "generation_pre_call",
            {
                "model_id": kwargs.get("model_id"),
                "input": kwargs.get("prompt"),
                "sampling_params": str(kwargs.get("sampling_params")),
            },
            request_id=request_id,
        )
        return {}

    @hook("generation_post_call")
    async def log_generation_result(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Log generation call result.

        Args:
            error: The error that occurred (if any)
            **kwargs: Hook arguments including response

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)
        latency = time.time() - start_time if start_time else None

        response = kwargs.get("response")
        data = {"model_id": kwargs.get("model_id"), "latency": latency}

        if response:
            data["output"] = str(response)
            # Try to extract token usage if available
            if hasattr(response, "usage"):
                data["tokens_used"] = getattr(response.usage, "total_tokens", None)

        self.audit_logger.log_event(
            "generation_post_call", data, request_id=request_id, error=error
        )
        self.audit_logger.cleanup_correlation_id(request_id)
        return {}

    @hook("tool_pre_invoke")
    async def log_tool_invoke(self, **kwargs: Any) -> dict[str, Any]:
        """Log tool invocation start.

        Args:
            **kwargs: Hook arguments including tool_name, tool_args

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self._request_start_times[request_id] = time.time()
        self.audit_logger.log_event(
            "tool_pre_invoke",
            {
                "tool_name": kwargs.get("tool_name"),
                "input": str(kwargs.get("tool_args")),
            },
            request_id=request_id,
        )
        return {}

    @hook("tool_post_invoke")
    async def log_tool_result(
        self, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Log tool invocation result.

        Args:
            error: The error that occurred (if any)
            **kwargs: Hook arguments including tool_result

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        start_time = self._request_start_times.pop(request_id, None)
        latency = time.time() - start_time if start_time else None

        self.audit_logger.log_event(
            "tool_post_invoke",
            {
                "tool_name": kwargs.get("tool_name"),
                "output": str(kwargs.get("tool_result")),
                "latency": latency,
            },
            request_id=request_id,
            error=error,
        )
        self.audit_logger.cleanup_correlation_id(request_id)
        return {}

    @hook("sampling_loop_start")
    async def log_sampling_start(self, **kwargs: Any) -> dict[str, Any]:
        """Log sampling loop start.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self.audit_logger.log_event(
            "sampling_loop_start",
            {"max_iterations": kwargs.get("max_iterations")},
            request_id=request_id,
        )
        return {}

    @hook("sampling_loop_end")
    async def log_sampling_end(self, **kwargs: Any) -> dict[str, Any]:
        """Log sampling loop end.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self.audit_logger.log_event(
            "sampling_loop_end",
            {
                "iterations": kwargs.get("iterations"),
                "converged": kwargs.get("converged"),
            },
            request_id=request_id,
        )
        return {}

    @hook("validation_post_check")
    async def log_validation(self, **kwargs: Any) -> dict[str, Any]:
        """Log validation check.

        Args:
            **kwargs: Hook arguments

        Returns:
            Empty dict
        """
        request_id = self._get_request_id(kwargs)
        self.audit_logger.log_event(
            "validation_post_check",
            {
                "valid": kwargs.get("valid"),
                "validation_errors": str(kwargs.get("errors")),
            },
            request_id=request_id,
        )
        return {}

    def get_stats(self) -> dict[str, Any]:
        """Get audit logger statistics.

        Returns:
            Dictionary of statistics
        """
        return self.audit_logger.get_stats()


@hook("generation_post_call")
async def audit_log(
    config: AuditLoggerConfig | None = None, **kwargs: Any
) -> dict[str, Any]:
    """Standalone hook function for audit logging.

    This is a simpler alternative to using the full plugin class.
    Note: This standalone version has limited functionality compared to
    the plugin class as it cannot maintain state across hooks.

    Args:
        config: Optional audit logger configuration
        **kwargs: Hook arguments

    Returns:
        Empty dict

    Example:
        >>> from mellea import MelleaSession
        >>> from audit_logger import audit_log, AuditLoggerConfig
        >>>
        >>> config = AuditLoggerConfig(output_format="json")
        >>> session = MelleaSession(
        ...     hooks=[lambda **kw: audit_log(config=config, **kw)]
        ... )
    """
    cfg = config or AuditLoggerConfig()
    audit_logger = AuditLogger(cfg)

    # Log generation event
    audit_logger.log_event(
        "generation_post_call",
        {"model_id": kwargs.get("model_id"), "output": str(kwargs.get("response"))},
        error=kwargs.get("error"),
    )

    return {}

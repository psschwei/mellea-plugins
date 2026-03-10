"""Circuit breaker plugin implementation."""

import logging
from typing import Any

from circuit_breaker.breaker import CircuitBreaker, CircuitBreakerError
from circuit_breaker.config import CircuitBreakerConfig
from mellea.core.base import Component
from mellea.plugins import hook

logger = logging.getLogger(__name__)


class CircuitBreakerPlugin:
    """Plugin for circuit breaker pattern to prevent cascading failures.

    This plugin monitors backend health and temporarily disables failing
    backends to allow them time to recover, preventing cascading failures.

    Example:
        >>> from mellea import MelleaSession
        >>> from circuit_breaker import CircuitBreakerPlugin, CircuitBreakerConfig
        >>>
        >>> config = CircuitBreakerConfig(
        ...     failure_threshold=5,
        ...     timeout=60.0
        ... )
        >>> plugin = CircuitBreakerPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(
        self, config: CircuitBreakerConfig | None = None, per_backend: bool = True
    ):
        """Initialize the circuit breaker plugin.

        Args:
            config: Circuit breaker configuration. If None, uses default config.
            per_backend: If True, maintains separate circuit breakers per backend.
                        If False, uses a single global circuit breaker.
        """
        self.config = config or CircuitBreakerConfig()
        self.per_backend = per_backend
        self.breakers: dict[str, CircuitBreaker] = {}
        self.global_breaker: CircuitBreaker | None = None

        if not per_backend:
            self.global_breaker = CircuitBreaker("global", self.config)

        logger.info(
            f"Circuit breaker plugin initialized with "
            f"failure_threshold={self.config.failure_threshold}, "
            f"timeout={self.config.timeout}s, "
            f"per_backend={per_backend}"
        )

    def _get_breaker(self, backend_name: str | None = None) -> CircuitBreaker:
        """Get or create circuit breaker for a backend.

        Args:
            backend_name: Name of the backend, or None for global breaker

        Returns:
            Circuit breaker instance
        """
        if not self.per_backend or backend_name is None:
            if self.global_breaker is None:
                self.global_breaker = CircuitBreaker("global", self.config)
            return self.global_breaker

        if backend_name not in self.breakers:
            self.breakers[backend_name] = CircuitBreaker(backend_name, self.config)
            logger.debug(f"Created circuit breaker for backend: {backend_name}")

        return self.breakers[backend_name]

    @hook("generation_pre_call")
    async def check_circuit_before_generation(
        self, backend: Any | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Check circuit breaker before generation.

        Args:
            backend: The backend being used
            **kwargs: Additional hook arguments

        Returns:
            Empty dict

        Raises:
            CircuitBreakerError: If circuit is open
        """
        backend_name = getattr(backend, "model", None) if backend else None
        breaker = self._get_breaker(backend_name)

        # This will raise CircuitBreakerError if circuit is open
        breaker.can_execute()

        return {}

    @hook("generation_post_call")
    async def record_generation_result(
        self, backend: Any | None = None, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Record generation result in circuit breaker.

        Args:
            backend: The backend that was used
            error: Error that occurred (if any)
            **kwargs: Additional hook arguments

        Returns:
            Empty dict
        """
        backend_name = getattr(backend, "model", None) if backend else None
        breaker = self._get_breaker(backend_name)

        if error is not None:
            breaker.record_failure(error)
        else:
            breaker.record_success()

        return {}

    @hook("component_post_error")
    async def record_component_error(
        self, component: Component, error: Exception, **kwargs: Any
    ) -> dict[str, Any]:
        """Record component error in circuit breaker.

        Args:
            component: The component that failed
            error: The error that occurred
            **kwargs: Additional hook arguments

        Returns:
            Empty dict
        """
        # Use component class name as identifier
        component_name = component.__class__.__name__
        breaker = self._get_breaker(component_name)
        breaker.record_failure(error)

        return {}

    def get_state(self, backend_name: str | None = None) -> dict[str, Any]:
        """Get circuit breaker state.

        Args:
            backend_name: Name of backend to check, or None for all

        Returns:
            Dictionary with circuit breaker state(s)
        """
        if backend_name is not None:
            breaker = self._get_breaker(backend_name)
            return breaker.get_state()

        # Return all breaker states
        states = {}
        if self.global_breaker is not None:
            states["global"] = self.global_breaker.get_state()

        for name, breaker in self.breakers.items():
            states[name] = breaker.get_state()

        return states

    def reset(self, backend_name: str | None = None) -> None:
        """Reset circuit breaker(s).

        Args:
            backend_name: Name of backend to reset, or None for all
        """
        if backend_name is not None:
            breaker = self._get_breaker(backend_name)
            breaker._transition_to_closed()
            logger.info(f"Reset circuit breaker for: {backend_name}")
            return

        # Reset all breakers
        if self.global_breaker is not None:
            self.global_breaker._transition_to_closed()

        for breaker in self.breakers.values():
            breaker._transition_to_closed()

        logger.info("Reset all circuit breakers")


@hook("generation_pre_call")
async def circuit_breaker(
    backend: Any | None = None,
    config: CircuitBreakerConfig | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Standalone hook function for circuit breaker.

    This is a simpler alternative to using the full plugin class.
    Note: This creates a new circuit breaker for each call, so it's
    not suitable for production use. Use CircuitBreakerPlugin instead.

    Args:
        backend: The backend being used
        config: Optional circuit breaker configuration
        **kwargs: Additional hook arguments

    Returns:
        Empty dict

    Raises:
        CircuitBreakerError: If circuit is open

    Example:
        >>> from mellea import MelleaSession
        >>> from circuit_breaker import circuit_breaker, CircuitBreakerConfig
        >>>
        >>> config = CircuitBreakerConfig(failure_threshold=5)
        >>> session = MelleaSession(
        ...     hooks=[lambda **kw: circuit_breaker(config=config, **kw)]
        ... )
    """
    cfg = config or CircuitBreakerConfig()
    backend_name = getattr(backend, "model", None) if backend else "default"

    # Note: This is stateless and creates a new breaker each time
    # For production, use CircuitBreakerPlugin instead
    breaker = CircuitBreaker(backend_name, cfg)
    breaker.can_execute()

    return {}

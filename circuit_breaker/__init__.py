"""Circuit breaker plugin for Mellea.

This plugin prevents cascading failures by temporarily disabling failing backends
when they exceed error thresholds, allowing them time to recover.
"""

from circuit_breaker.config import CircuitBreakerConfig
from circuit_breaker.plugin import CircuitBreakerPlugin, circuit_breaker

__all__ = ["CircuitBreakerConfig", "CircuitBreakerPlugin", "circuit_breaker"]

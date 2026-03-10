"""Configuration for fallback router plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class FallbackConfig:
    """Configuration for fallback routing.

    Attributes:
        model_priority: Ordered list of model IDs to try (first = primary, rest = fallbacks)
        max_fallback_attempts: Maximum number of fallback models to try
        fallback_on_timeout: Fallback on timeout errors
        fallback_on_rate_limit: Fallback on rate limit errors
        fallback_on_server_error: Fallback on 5xx server errors
        fallback_on_network_error: Fallback on network/connection errors
        fallback_on_status_codes: HTTP status codes that trigger fallback
        health_check_enabled: Enable health checking for models
        health_check_interval: Seconds between health checks
        health_check_timeout: Timeout for health check requests
        unhealthy_threshold: Consecutive failures before marking model unhealthy
        healthy_threshold: Consecutive successes before marking model healthy
        capability_matching: Ensure fallback models support required features
        preserve_sampling_params: Use same sampling parameters for fallback
        track_metrics: Track fallback metrics (success rates, latency, etc.)
        alert_on_fallback: Log warnings when falling back to backup models
    """

    model_priority: list[str] = field(default_factory=list)
    max_fallback_attempts: int = 3
    fallback_on_timeout: bool = True
    fallback_on_rate_limit: bool = True
    fallback_on_server_error: bool = True
    fallback_on_network_error: bool = True
    fallback_on_status_codes: list[int] = field(
        default_factory=lambda: [429, 500, 502, 503, 504]
    )
    health_check_enabled: bool = False
    health_check_interval: float = 60.0
    health_check_timeout: float = 5.0
    unhealthy_threshold: int = 3
    healthy_threshold: int = 2
    capability_matching: bool = True
    preserve_sampling_params: bool = True
    track_metrics: bool = True
    alert_on_fallback: bool = True

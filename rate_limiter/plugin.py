"""Rate Limiter Plugin implementation."""

import asyncio
import logging
import time
from collections import deque
from typing import Any

from mellea.plugins import MelleaPlugin, PluginResult, block
from mellea.plugins.base import PluginContext
from mellea.plugins.hooks.generation import GenerationPostCallPayload, GenerationPreCallPayload
from mellea.plugins.hooks.tool import ToolPostInvokePayload, ToolPreInvokePayload

from .config import RateLimitConfig, RateLimitEvent, RateLimitMetrics, RateLimitStatus

logger = logging.getLogger(__name__)


class RateLimitExceededError(Exception):
    """Raised when rate limit is exceeded in block mode."""

    def __init__(self, message: str, status: RateLimitStatus):
        super().__init__(message)
        self.status = status


class TokenBucket:
    """Token bucket algorithm for rate limiting."""

    def __init__(self, capacity: int, refill_rate: float):
        """Initialize token bucket.

        Args:
            capacity: Maximum tokens in bucket (burst capacity).
            refill_rate: Tokens added per second.
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = float(capacity)
        self.last_refill = time.time()

    def consume(self, tokens: int = 1) -> tuple[bool, float]:
        """Try to consume tokens from bucket.

        Args:
            tokens: Number of tokens to consume.

        Returns:
            Tuple of (success, retry_after_seconds).
        """
        self._refill()

        if self.tokens >= tokens:
            self.tokens -= tokens
            return True, 0.0
        else:
            # Calculate how long until we have enough tokens
            tokens_needed = tokens - self.tokens
            retry_after = tokens_needed / self.refill_rate
            return False, retry_after

    def _refill(self):
        """Refill tokens based on elapsed time."""
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill = now

    def remaining(self) -> int:
        """Get remaining tokens."""
        self._refill()
        return int(self.tokens)


class SlidingWindow:
    """Sliding window algorithm for rate limiting."""

    def __init__(self, limit: int, window_seconds: int):
        """Initialize sliding window.

        Args:
            limit: Maximum requests in window.
            window_seconds: Window size in seconds.
        """
        self.limit = limit
        self.window_seconds = window_seconds
        self.requests: deque[float] = deque()

    def consume(self, tokens: int = 1) -> tuple[bool, float]:
        """Try to consume from window.

        Args:
            tokens: Number of tokens to consume (for token-based limiting).

        Returns:
            Tuple of (success, retry_after_seconds).
        """
        now = time.time()
        cutoff = now - self.window_seconds

        # Remove old requests
        while self.requests and self.requests[0] < cutoff:
            self.requests.popleft()

        if len(self.requests) < self.limit:
            self.requests.append(now)
            return True, 0.0
        else:
            # Calculate retry time (when oldest request expires)
            retry_after = self.requests[0] + self.window_seconds - now
            return False, max(0.0, retry_after)

    def remaining(self) -> int:
        """Get remaining capacity."""
        now = time.time()
        cutoff = now - self.window_seconds

        # Remove old requests
        while self.requests and self.requests[0] < cutoff:
            self.requests.popleft()

        return self.limit - len(self.requests)


class FixedWindow:
    """Fixed window algorithm for rate limiting."""

    def __init__(self, limit: int, window_seconds: int):
        """Initialize fixed window.

        Args:
            limit: Maximum requests in window.
            window_seconds: Window size in seconds.
        """
        self.limit = limit
        self.window_seconds = window_seconds
        self.count = 0
        self.window_start = time.time()

    def consume(self, tokens: int = 1) -> tuple[bool, float]:
        """Try to consume from window.

        Args:
            tokens: Number of tokens to consume.

        Returns:
            Tuple of (success, retry_after_seconds).
        """
        now = time.time()

        # Check if we need to reset window
        if now - self.window_start >= self.window_seconds:
            self.count = 0
            self.window_start = now

        if self.count < self.limit:
            self.count += tokens
            return True, 0.0
        else:
            # Calculate retry time (when window resets)
            retry_after = self.window_start + self.window_seconds - now
            return False, max(0.0, retry_after)

    def remaining(self) -> int:
        """Get remaining capacity."""
        now = time.time()

        # Check if window has reset
        if now - self.window_start >= self.window_seconds:
            return self.limit

        return max(0, self.limit - self.count)


class RateLimiter(MelleaPlugin):
    """Plugin that enforces rate limits on LLM requests.

    This plugin hooks into the generation pipeline to:
    1. Track request rates per entity (global, user, model, backend)
    2. Enforce configured rate limits using various algorithms
    3. Block, queue, or warn when limits are exceeded
    4. Provide detailed metrics and status reporting
    """

    def __init__(self, config: RateLimitConfig | None = None):
        """Initialize the rate limiter.

        Args:
            config: Rate limit configuration. If None, uses default config.
        """
        from mellea.plugins import PluginConfig

        super().__init__(
            PluginConfig(
                name="rate-limiter",
                hooks=["generation_pre_call", "generation_post_call", "tool_pre_invoke", "tool_post_invoke"],
                priority=9,  # Run very early to prevent expensive operations
            )
        )
        self.config = config or RateLimitConfig()

        # Initialize rate limiters for different scopes
        self.global_request_limiter = self._create_limiter(
            self.config.requests_per_minute, 60
        )
        self.global_token_limiter = self._create_limiter(
            self.config.tokens_per_minute, 60
        )

        # Per-entity limiters
        self.user_request_limiters: dict[str, Any] = {}
        self.user_token_limiters: dict[str, Any] = {}
        self.model_limiters: dict[str, Any] = {}
        self.backend_limiters: dict[str, Any] = {}

        # Queue for queued requests
        self.request_queue: asyncio.Queue = asyncio.Queue(maxsize=self.config.queue_max_size)
        self.queue_processor_task: asyncio.Task | None = None

        # Metrics
        self.metrics = RateLimitMetrics()
        self.events: list[RateLimitEvent] = []

        # Distributed rate limiting (Redis)
        self.redis_client = None
        if self.config.enable_distributed:
            self._init_redis()

        logger.info(
            f"RateLimiter initialized: "
            f"requests_per_minute={self.config.requests_per_minute}, "
            f"algorithm={self.config.algorithm}, "
            f"mode={self.config.enforcement_mode}"
        )

    def _create_limiter(self, limit: int | None, window_seconds: int) -> Any:
        """Create a rate limiter based on configured algorithm."""
        if limit is None:
            return None

        if self.config.algorithm == "token_bucket":
            capacity = int(limit * self.config.burst_multiplier)
            refill_rate = limit / window_seconds
            return TokenBucket(capacity, refill_rate)
        elif self.config.algorithm == "sliding_window":
            return SlidingWindow(limit, window_seconds)
        elif self.config.algorithm == "fixed_window":
            return FixedWindow(limit, window_seconds)
        else:
            raise ValueError(f"Unknown algorithm: {self.config.algorithm}")

    def _init_redis(self):
        """Initialize Redis client for distributed rate limiting."""
        try:
            import redis

            self.redis_client = redis.from_url(self.config.redis_url)
            logger.info("Redis client initialized for distributed rate limiting")
        except ImportError:
            logger.error("Redis package not installed. Install with: pip install redis")
            self.config.enable_distributed = False
        except Exception as e:
            logger.error(f"Failed to initialize Redis: {e}")
            self.config.enable_distributed = False

    async def generation_pre_call(
        self, payload: GenerationPreCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before LLM generation."""
        request_id = payload.request_id or f"req_{int(time.time() * 1000)}"
        user_id = self._extract_user_id(context)
        model = self._extract_model_from_pre_call(payload)
        backend = self._extract_backend(context)

        # Estimate tokens for this request
        estimated_tokens = self._estimate_request_tokens(payload)

        # Check rate limits
        result = await self._check_rate_limits(
            request_id=request_id,
            user_id=user_id,
            model=model,
            backend=backend,
            estimated_tokens=estimated_tokens,
        )

        if result is not None:
            # Rate limit exceeded
            self.metrics.total_requests += 1
            return result

        # Request allowed
        self.metrics.total_requests += 1
        self.metrics.allowed_requests += 1

        return None

    async def generation_post_call(
        self, payload: GenerationPostCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires after LLM generation."""
        request_id = payload.request_id or "unknown"
        user_id = self._extract_user_id(context)
        model = self._extract_model_from_post_call(payload)

        # Extract actual token usage
        actual_tokens = self._extract_actual_tokens(payload)

        # Update token tracking
        if user_id and self.config.per_user_limits:
            self.metrics.tokens_by_entity[f"user:{user_id}"] = (
                self.metrics.tokens_by_entity.get(f"user:{user_id}", 0) + actual_tokens
            )

        if model and self.config.per_model_limits:
            self.metrics.tokens_by_entity[f"model:{model}"] = (
                self.metrics.tokens_by_entity.get(f"model:{model}", 0) + actual_tokens
            )

        logger.debug(f"[{request_id}] Request completed: {actual_tokens} tokens")

        return None

    async def tool_pre_invoke(
        self, payload: ToolPreInvokePayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before tool invocation."""
        request_id = f"tool_{int(time.time() * 1000)}"
        user_id = self._extract_user_id(context)

        # Check rate limits for tool calls
        result = await self._check_rate_limits(
            request_id=request_id,
            user_id=user_id,
            model=None,
            backend=None,
            estimated_tokens=0,  # Tools don't consume tokens
        )

        return result

    async def tool_post_invoke(
        self, payload: ToolPostInvokePayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires after tool invocation."""
        return None

    async def _check_rate_limits(
        self,
        request_id: str,
        user_id: str | None,
        model: str | None,
        backend: str | None,
        estimated_tokens: int,
    ) -> PluginResult | None:
        """Check all applicable rate limits."""
        # Check global request limit
        if self.global_request_limiter:
            allowed, retry_after = self.global_request_limiter.consume(1)
            if not allowed:
                return await self._handle_rate_limit_exceeded(
                    request_id=request_id,
                    entity_id="global",
                    entity_type="global",
                    retry_after=retry_after,
                    limit_type="requests",
                )

        # Check global token limit
        if self.global_token_limiter and estimated_tokens > 0:
            allowed, retry_after = self.global_token_limiter.consume(estimated_tokens)
            if not allowed:
                return await self._handle_rate_limit_exceeded(
                    request_id=request_id,
                    entity_id="global",
                    entity_type="global",
                    retry_after=retry_after,
                    limit_type="tokens",
                )

        # Check per-user limits
        if user_id and self.config.per_user_limits:
            # Request limit
            if self.config.user_requests_per_minute:
                if user_id not in self.user_request_limiters:
                    self.user_request_limiters[user_id] = self._create_limiter(
                        self.config.user_requests_per_minute, 60
                    )
                allowed, retry_after = self.user_request_limiters[user_id].consume(1)
                if not allowed:
                    return await self._handle_rate_limit_exceeded(
                        request_id=request_id,
                        entity_id=user_id,
                        entity_type="user",
                        retry_after=retry_after,
                        limit_type="requests",
                    )

            # Token limit
            if self.config.user_tokens_per_minute and estimated_tokens > 0:
                if user_id not in self.user_token_limiters:
                    self.user_token_limiters[user_id] = self._create_limiter(
                        self.config.user_tokens_per_minute, 60
                    )
                allowed, retry_after = self.user_token_limiters[user_id].consume(estimated_tokens)
                if not allowed:
                    return await self._handle_rate_limit_exceeded(
                        request_id=request_id,
                        entity_id=user_id,
                        entity_type="user",
                        retry_after=retry_after,
                        limit_type="tokens",
                    )

        # Check per-model limits
        if model and self.config.per_model_limits and self.config.model_requests_per_minute:
            if model not in self.model_limiters:
                self.model_limiters[model] = self._create_limiter(
                    self.config.model_requests_per_minute, 60
                )
            allowed, retry_after = self.model_limiters[model].consume(1)
            if not allowed:
                return await self._handle_rate_limit_exceeded(
                    request_id=request_id,
                    entity_id=model,
                    entity_type="model",
                    retry_after=retry_after,
                    limit_type="requests",
                )

        # Check per-backend limits
        if backend and self.config.per_backend_limits and self.config.backend_requests_per_minute:
            if backend not in self.backend_limiters:
                self.backend_limiters[backend] = self._create_limiter(
                    self.config.backend_requests_per_minute, 60
                )
            allowed, retry_after = self.backend_limiters[backend].consume(1)
            if not allowed:
                return await self._handle_rate_limit_exceeded(
                    request_id=request_id,
                    entity_id=backend,
                    entity_type="backend",
                    retry_after=retry_after,
                    limit_type="requests",
                )

        return None  # All limits passed

    async def _handle_rate_limit_exceeded(
        self,
        request_id: str,
        entity_id: str,
        entity_type: str,
        retry_after: float,
        limit_type: str,
    ) -> PluginResult | None:
        """Handle rate limit exceeded based on enforcement mode."""
        retry_after_int = int(retry_after) + 1

        # Record event
        event = RateLimitEvent(
            timestamp=time.time(),
            entity_id=entity_id,
            entity_type=entity_type,
            request_id=request_id,
            was_allowed=False,
            was_queued=False,
            was_blocked=False,
            requests_remaining=0,
            tokens_remaining=0,
            retry_after_seconds=retry_after_int,
        )

        if self.config.enforcement_mode == "block":
            # Block the request
            self.metrics.blocked_requests += 1
            event.was_blocked = True
            self.events.append(event)

            # Update metrics
            key = f"{entity_type}:{entity_id}"
            self.metrics.rate_limit_hits_by_entity[key] = (
                self.metrics.rate_limit_hits_by_entity.get(key, 0) + 1
            )

            logger.warning(
                f"[{request_id}] Rate limit exceeded for {entity_type}:{entity_id} "
                f"({limit_type}). Retry after {retry_after_int}s"
            )

            return block(
                f"Rate limit exceeded for {entity_type} ({limit_type}). "
                f"Retry after {retry_after_int} seconds.",
                code="RATE_LIMIT_EXCEEDED",
                details={
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "limit_type": limit_type,
                    "retry_after_seconds": retry_after_int,
                },
            )

        elif self.config.enforcement_mode == "queue":
            # Queue the request
            self.metrics.queued_requests += 1
            event.was_queued = True
            self.events.append(event)

            logger.info(
                f"[{request_id}] Rate limit exceeded, queueing request. "
                f"Queue size: {self.request_queue.qsize()}"
            )

            # In a real implementation, would queue the request and process later
            # For now, just wait and retry
            await asyncio.sleep(min(retry_after, self.config.queue_timeout_seconds))
            return None

        elif self.config.enforcement_mode == "downgrade":
            # Downgrade to cheaper/slower model
            self.metrics.downgraded_requests += 1
            logger.info(
                f"[{request_id}] Rate limit exceeded, downgrading request"
            )
            # Would implement model downgrade logic here
            return None

        elif self.config.enforcement_mode == "warn":
            # Just warn and continue
            self.metrics.warned_requests += 1
            logger.warning(
                f"[{request_id}] Rate limit exceeded for {entity_type}:{entity_id} "
                f"(warn mode, continuing)"
            )
            return None

        return None

    def _extract_user_id(self, context: PluginContext) -> str | None:
        """Extract user ID from context."""
        # Would need to be implemented based on how user IDs are stored
        return None

    def _extract_model_from_pre_call(self, payload: GenerationPreCallPayload) -> str | None:
        """Extract model from pre-call payload."""
        if hasattr(payload, "model_options") and payload.model_options:
            return payload.model_options.get("model")
        return None

    def _extract_model_from_post_call(self, payload: GenerationPostCallPayload) -> str | None:
        """Extract model from post-call payload."""
        if hasattr(payload, "model_options") and payload.model_options:
            return payload.model_options.get("model")
        return "unknown"

    def _extract_backend(self, context: PluginContext) -> str | None:
        """Extract backend from context."""
        # Would need to be implemented based on context structure
        return None

    def _estimate_request_tokens(self, payload: GenerationPreCallPayload) -> int:
        """Estimate tokens for a request."""
        # Simple estimation based on prompt length
        prompt = self._extract_prompt(payload)
        if not prompt:
            return 0
        # ~4 characters per token
        return len(prompt) // 4

    def _extract_prompt(self, payload: GenerationPreCallPayload) -> str:
        """Extract prompt from payload."""
        if hasattr(payload.action, "description"):
            return str(payload.action.description)
        elif hasattr(payload.action, "text"):
            return str(payload.action.text)
        return ""

    def _extract_actual_tokens(self, payload: GenerationPostCallPayload) -> int:
        """Extract actual token usage from response."""
        # Would extract from backend response
        return 0

    def get_rate_limit_status(self, entity_id: str = "global", entity_type: str = "global") -> RateLimitStatus:
        """Get current rate limit status for an entity."""
        requests_remaining = None
        tokens_remaining = None
        reset_time = time.time() + 60  # Default 1 minute

        if entity_type == "global":
            if self.global_request_limiter:
                requests_remaining = self.global_request_limiter.remaining()
            if self.global_token_limiter:
                tokens_remaining = self.global_token_limiter.remaining()
        elif entity_type == "user":
            if entity_id in self.user_request_limiters:
                requests_remaining = self.user_request_limiters[entity_id].remaining()
            if entity_id in self.user_token_limiters:
                tokens_remaining = self.user_token_limiters[entity_id].remaining()

        is_rate_limited = (
            (requests_remaining is not None and requests_remaining <= 0) or
            (tokens_remaining is not None and tokens_remaining <= 0)
        )

        return RateLimitStatus(
            entity_id=entity_id,
            entity_type=entity_type,
            requests_remaining=requests_remaining,
            tokens_remaining=tokens_remaining,
            reset_time=reset_time,
            retry_after_seconds=60 if is_rate_limited else None,
            is_rate_limited=is_rate_limited,
            current_queue_size=self.request_queue.qsize() if self.config.enforcement_mode == "queue" else 0,
        )

    def get_metrics(self) -> RateLimitMetrics:
        """Get current metrics."""
        if self.metrics.queued_requests > 0:
            self.metrics.avg_queue_time_seconds = (
                self.metrics.total_queue_time_seconds / self.metrics.queued_requests
            )
        return self.metrics

    def get_recent_events(self, limit: int = 100) -> list[RateLimitEvent]:
        """Get recent rate limit events."""
        return self.events[-limit:]

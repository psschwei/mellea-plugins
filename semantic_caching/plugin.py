"""Semantic caching plugin implementation."""

import logging
from typing import Any

from mellea.plugins import hook
from semantic_caching.cache import SemanticCache
from semantic_caching.config import CacheConfig

logger = logging.getLogger(__name__)


class SemanticCachingPlugin:
    """Plugin for semantic caching of LLM responses.

    This plugin caches responses based on semantic similarity of prompts,
    reducing costs and latency for similar queries.

    Example:
        >>> from mellea import MelleaSession
        >>> from semantic_caching import SemanticCachingPlugin, CacheConfig
        >>>
        >>> config = CacheConfig(
        ...     similarity_threshold=0.85,
        ...     max_cache_size=1000
        ... )
        >>> plugin = SemanticCachingPlugin(config)
        >>>
        >>> session = MelleaSession(plugins=[plugin])
    """

    def __init__(self, config: CacheConfig | None = None):
        """Initialize the semantic caching plugin.

        Args:
            config: Cache configuration. If None, uses default config.
        """
        self.config = config or CacheConfig()
        self.cache = SemanticCache(self.config)

        logger.info(
            f"Semantic caching plugin initialized with "
            f"similarity_threshold={self.config.similarity_threshold}, "
            f"max_size={self.config.max_cache_size}"
        )

        # Warm cache if configured
        if self.config.enable_cache_warming and self.config.warmup_queries:
            self._warm_cache()

    def _warm_cache(self) -> None:
        """Warm the cache with pre-configured queries."""
        logger.info("Warming cache with pre-configured queries...")
        # Note: warmup_queries should be list of strings, we'll need to generate
        # responses for them separately or they should be (prompt, response) tuples
        # For now, just log that warming is enabled
        logger.info(
            f"Cache warming enabled with {len(self.config.warmup_queries)} queries"
        )

    def _extract_prompt(self, kwargs: dict[str, Any]) -> str | None:
        """Extract prompt from hook arguments.

        Args:
            kwargs: Hook arguments

        Returns:
            Prompt string if found, None otherwise
        """
        # Try different common parameter names
        for key in ["prompt", "input", "text", "query", "messages"]:
            if key in kwargs:
                value = kwargs[key]
                if isinstance(value, str):
                    return value
                elif isinstance(value, list):
                    # Handle messages format (e.g., OpenAI)
                    if value and isinstance(value[-1], dict):
                        return value[-1].get("content", "")
        return None

    def _extract_system_prompt(self, kwargs: dict[str, Any]) -> str | None:
        """Extract system prompt from hook arguments.

        Args:
            kwargs: Hook arguments

        Returns:
            System prompt if found, None otherwise
        """
        # Try to find system prompt
        if "system_prompt" in kwargs:
            return kwargs["system_prompt"]

        # Check messages format
        if "messages" in kwargs:
            messages = kwargs["messages"]
            if isinstance(messages, list):
                for msg in messages:
                    if isinstance(msg, dict) and msg.get("role") == "system":
                        return msg.get("content", "")

        return None

    @hook("generation_pre_call")
    async def check_cache(self, **kwargs: Any) -> dict[str, Any]:
        """Check cache before generation.

        Args:
            **kwargs: Hook arguments

        Returns:
            Dict with cached response if found, empty dict otherwise
        """
        prompt = self._extract_prompt(kwargs)
        if prompt is None:
            return {}

        system_prompt = self._extract_system_prompt(kwargs)

        # Try to get from cache
        cached_response = self.cache.get(prompt, system_prompt)

        if cached_response is not None:
            logger.info(f"Returning cached response for: '{prompt[:50]}...'")
            # Return cached response to skip generation
            return {"response": cached_response, "cached": True}

        return {}

    @hook("generation_post_call")
    async def store_in_cache(
        self, response: str | None = None, error: Exception | None = None, **kwargs: Any
    ) -> dict[str, Any]:
        """Store response in cache after generation.

        Args:
            response: The generated response
            error: Error that occurred (if any)
            **kwargs: Additional hook arguments

        Returns:
            Empty dict
        """
        # Don't cache if there was an error
        if error is not None:
            return {}

        # Don't cache if no response
        if response is None:
            return {}

        prompt = self._extract_prompt(kwargs)
        if prompt is None:
            return {}

        system_prompt = self._extract_system_prompt(kwargs)

        # Store in cache
        self.cache.put(prompt, response, system_prompt)

        return {}

    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics.

        Returns:
            Dictionary with cache statistics
        """
        return self.cache.get_stats()

    def clear_cache(self) -> None:
        """Clear all cache entries."""
        self.cache.clear()
        logger.info("Cache cleared via plugin")

    def warm_cache(self, queries: list[tuple[str, str]]) -> None:
        """Manually warm cache with queries.

        Args:
            queries: List of (prompt, response) tuples
        """
        self.cache.warm_cache(queries)

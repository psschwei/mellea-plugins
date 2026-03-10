"""Configuration for semantic caching plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class CacheConfig:
    """Configuration for semantic caching.

    Attributes:
        similarity_threshold: Minimum cosine similarity (0.0-1.0) to consider a cache hit
        ttl: Time-to-live in seconds for cache entries (0 = no expiration)
        max_cache_size: Maximum number of entries in cache (0 = unlimited)
        embedding_model: Model to use for embeddings (sentence-transformers format)
        cache_backend: Backend storage type ('memory', 'redis', 'disk')
        eviction_policy: Policy for cache eviction ('lru', 'lfu', 'fifo', 'ttl')
        enable_cache_warming: Pre-populate cache with common queries
        cache_key_prefix: Prefix for cache keys (useful for multi-tenant)
        include_system_prompt: Include system prompt in similarity calculation
        min_prompt_length: Minimum prompt length to cache (skip very short prompts)
        max_prompt_length: Maximum prompt length to cache (skip very long prompts)
        redis_url: Redis connection URL (if using redis backend)
        disk_cache_dir: Directory for disk cache (if using disk backend)
        compression: Enable compression for cached responses
    """

    similarity_threshold: float = 0.85
    ttl: float = 3600.0
    max_cache_size: int = 1000
    embedding_model: str = "all-MiniLM-L6-v2"
    cache_backend: Literal["memory", "redis", "disk"] = "memory"
    eviction_policy: Literal["lru", "lfu", "fifo", "ttl"] = "lru"
    enable_cache_warming: bool = False
    cache_key_prefix: str = "mellea_cache"
    include_system_prompt: bool = True
    min_prompt_length: int = 10
    max_prompt_length: int = 10000
    redis_url: str | None = None
    disk_cache_dir: str | None = None
    compression: bool = False
    warmup_queries: list[str] = field(default_factory=list)

    def __post_init__(self):
        """Validate configuration."""
        if not 0.0 <= self.similarity_threshold <= 1.0:
            raise ValueError("similarity_threshold must be between 0.0 and 1.0")

        if self.ttl < 0:
            raise ValueError("ttl must be non-negative")

        if self.max_cache_size < 0:
            raise ValueError("max_cache_size must be non-negative")

        if self.cache_backend == "redis" and self.redis_url is None:
            raise ValueError("redis_url must be provided when using redis backend")

        if self.cache_backend == "disk" and self.disk_cache_dir is None:
            raise ValueError("disk_cache_dir must be provided when using disk backend")

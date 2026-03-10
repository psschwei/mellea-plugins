"""Core semantic caching implementation."""

import hashlib
import json
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from semantic_caching.config import CacheConfig

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """A cached response entry.

    Attributes:
        prompt: The original prompt
        response: The cached response
        embedding: The prompt embedding vector
        timestamp: When the entry was created
        access_count: Number of times accessed (for LFU)
        last_access: Last access timestamp (for LRU)
    """

    prompt: str
    response: str
    embedding: list[float]
    timestamp: float
    access_count: int = 0
    last_access: float = 0.0


class SemanticCache:
    """Semantic cache using embedding-based similarity search.

    This cache stores LLM responses and retrieves them based on semantic
    similarity of prompts rather than exact matches.
    """

    def __init__(self, config: CacheConfig):
        """Initialize semantic cache.

        Args:
            config: Cache configuration
        """
        self.config = config
        self.cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self.embedder = None
        self._hits = 0
        self._misses = 0
        self._total_queries = 0

        # Initialize embedder
        self._init_embedder()

        logger.info(
            f"Semantic cache initialized with similarity_threshold={config.similarity_threshold}, "
            f"max_size={config.max_cache_size}, backend={config.cache_backend}"
        )

    def _init_embedder(self) -> None:
        """Initialize the embedding model."""
        try:
            from sentence_transformers import SentenceTransformer

            self.embedder = SentenceTransformer(self.config.embedding_model)
            logger.info(f"Loaded embedding model: {self.config.embedding_model}")
        except ImportError:
            logger.warning(
                "sentence-transformers not installed. "
                "Install with: pip install sentence-transformers"
            )
            self.embedder = None
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            self.embedder = None

    def _generate_embedding(self, text: str) -> list[float] | None:
        """Generate embedding for text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector, or None if embedder not available
        """
        if self.embedder is None:
            return None

        try:
            embedding = self.embedder.encode(text, convert_to_numpy=True)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            return None

    def _cosine_similarity(self, vec1: list[float], vec2: list[float]) -> float:
        """Calculate cosine similarity between two vectors.

        Args:
            vec1: First vector
            vec2: Second vector

        Returns:
            Cosine similarity (0.0-1.0)
        """
        import math

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = math.sqrt(sum(a * a for a in vec1))
        magnitude2 = math.sqrt(sum(b * b for b in vec2))

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)

    def _generate_cache_key(self, prompt: str) -> str:
        """Generate cache key from prompt.

        Args:
            prompt: The prompt text

        Returns:
            Cache key (hash)
        """
        key_data = f"{self.config.cache_key_prefix}:{prompt}"
        return hashlib.sha256(key_data.encode()).hexdigest()

    def _should_cache(self, prompt: str) -> bool:
        """Check if prompt should be cached.

        Args:
            prompt: The prompt text

        Returns:
            True if prompt should be cached
        """
        prompt_len = len(prompt)

        if prompt_len < self.config.min_prompt_length:
            logger.debug(f"Prompt too short to cache: {prompt_len} chars")
            return False

        if prompt_len > self.config.max_prompt_length:
            logger.debug(f"Prompt too long to cache: {prompt_len} chars")
            return False

        return True

    def _evict_entry(self) -> None:
        """Evict an entry based on eviction policy."""
        if not self.cache:
            return

        if self.config.eviction_policy == "lru":
            # Remove least recently used
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k].last_access)
            del self.cache[oldest_key]
            logger.debug(f"Evicted LRU entry: {oldest_key[:8]}...")

        elif self.config.eviction_policy == "lfu":
            # Remove least frequently used
            least_used_key = min(
                self.cache.keys(), key=lambda k: self.cache[k].access_count
            )
            del self.cache[least_used_key]
            logger.debug(f"Evicted LFU entry: {least_used_key[:8]}...")

        elif self.config.eviction_policy == "fifo":
            # Remove oldest entry
            oldest_key = next(iter(self.cache))
            del self.cache[oldest_key]
            logger.debug(f"Evicted FIFO entry: {oldest_key[:8]}...")

        elif self.config.eviction_policy == "ttl":
            # Remove expired entries
            current_time = time.time()
            expired_keys = [
                key
                for key, entry in self.cache.items()
                if current_time - entry.timestamp > self.config.ttl
            ]
            for key in expired_keys:
                del self.cache[key]
            logger.debug(f"Evicted {len(expired_keys)} expired entries")

    def _clean_expired(self) -> None:
        """Remove expired cache entries."""
        if self.config.ttl <= 0:
            return

        current_time = time.time()
        expired_keys = [
            key
            for key, entry in self.cache.items()
            if current_time - entry.timestamp > self.config.ttl
        ]

        for key in expired_keys:
            del self.cache[key]

        if expired_keys:
            logger.debug(f"Cleaned {len(expired_keys)} expired entries")

    def get(self, prompt: str, system_prompt: str | None = None) -> str | None:
        """Get cached response for a prompt.

        Args:
            prompt: The prompt to look up
            system_prompt: Optional system prompt to include in similarity

        Returns:
            Cached response if found, None otherwise
        """
        self._total_queries += 1

        # Check if we should cache this prompt
        if not self._should_cache(prompt):
            return None

        # Clean expired entries
        self._clean_expired()

        # Generate embedding for query
        query_text = prompt
        if self.config.include_system_prompt and system_prompt:
            query_text = f"{system_prompt}\n{prompt}"

        query_embedding = self._generate_embedding(query_text)
        if query_embedding is None:
            logger.debug("Cannot generate embedding, cache disabled")
            return None

        # Find most similar cached entry
        best_similarity = 0.0
        best_entry = None

        for key, entry in self.cache.items():
            similarity = self._cosine_similarity(query_embedding, entry.embedding)

            if similarity > best_similarity:
                best_similarity = similarity
                best_entry = entry

        # Check if similarity exceeds threshold
        if (
            best_entry is not None
            and best_similarity >= self.config.similarity_threshold
        ):
            # Cache hit
            self._hits += 1
            best_entry.access_count += 1
            best_entry.last_access = time.time()

            logger.info(
                f"Cache HIT (similarity={best_similarity:.3f}): "
                f"'{prompt[:50]}...' -> '{best_entry.prompt[:50]}...'"
            )

            return best_entry.response

        # Cache miss
        self._misses += 1
        logger.debug(
            f"Cache MISS (best_similarity={best_similarity:.3f}): '{prompt[:50]}...'"
        )
        return None

    def put(self, prompt: str, response: str, system_prompt: str | None = None) -> None:
        """Store a response in the cache.

        Args:
            prompt: The prompt
            response: The response to cache
            system_prompt: Optional system prompt
        """
        # Check if we should cache this prompt
        if not self._should_cache(prompt):
            return

        # Generate embedding
        cache_text = prompt
        if self.config.include_system_prompt and system_prompt:
            cache_text = f"{system_prompt}\n{prompt}"

        embedding = self._generate_embedding(cache_text)
        if embedding is None:
            logger.debug("Cannot generate embedding, skipping cache")
            return

        # Check cache size and evict if necessary
        if (
            self.config.max_cache_size > 0
            and len(self.cache) >= self.config.max_cache_size
        ):
            self._evict_entry()

        # Store entry
        cache_key = self._generate_cache_key(prompt)
        entry = CacheEntry(
            prompt=prompt,
            response=response,
            embedding=embedding,
            timestamp=time.time(),
            access_count=0,
            last_access=time.time(),
        )

        self.cache[cache_key] = entry
        logger.debug(f"Cached response for: '{prompt[:50]}...'")

    def clear(self) -> None:
        """Clear all cache entries."""
        self.cache.clear()
        logger.info("Cache cleared")

    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics.

        Returns:
            Dictionary with cache statistics
        """
        hit_rate = self._hits / self._total_queries if self._total_queries > 0 else 0.0

        return {
            "total_queries": self._total_queries,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": hit_rate,
            "cache_size": len(self.cache),
            "max_cache_size": self.config.max_cache_size,
            "similarity_threshold": self.config.similarity_threshold,
        }

    def warm_cache(self, queries: list[tuple[str, str]]) -> None:
        """Pre-populate cache with common queries.

        Args:
            queries: List of (prompt, response) tuples
        """
        logger.info(f"Warming cache with {len(queries)} entries...")

        for prompt, response in queries:
            self.put(prompt, response)

        logger.info(f"Cache warmed with {len(queries)} entries")

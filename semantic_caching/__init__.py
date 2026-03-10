"""Semantic caching plugin for Mellea.

This plugin caches LLM responses based on semantic similarity of prompts,
reducing costs and latency for similar queries.
"""

from semantic_caching.cache import SemanticCache
from semantic_caching.config import CacheConfig
from semantic_caching.plugin import SemanticCachingPlugin

__all__ = ["CacheConfig", "SemanticCache", "SemanticCachingPlugin"]

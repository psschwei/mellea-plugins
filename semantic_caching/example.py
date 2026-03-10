"""Example usage of the semantic caching plugin."""

import logging

from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from semantic_caching import CacheConfig, SemanticCachingPlugin

# Configure logging to see cache hits/misses
logging.basicConfig(level=logging.INFO)


@generative
def generate_text(prompt: str) -> str:
    """Generate text from a prompt.

    Args:
        prompt: The input prompt

    Returns:
        Generated text

    Examples:
        >>> generate_text("Hello")
        "Hello! How can I help you?"
    """


def example_basic_caching():
    """Basic example with default caching configuration."""
    print("\n=== Basic Semantic Caching Example ===")

    config = CacheConfig(similarity_threshold=0.85, max_cache_size=100, ttl=3600.0)
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # First call - cache miss
    print("\nFirst call (cache miss):")
    result1 = session.run(generate_text, prompt="What is artificial intelligence?")
    print(f"Result: {result1[:100]}...")

    # Similar call - cache hit
    print("\nSimilar call (cache hit):")
    result2 = session.run(generate_text, prompt="What is AI?")
    print(f"Result: {result2[:100]}...")

    # Check stats
    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_high_similarity_threshold():
    """Example with high similarity threshold for exact matches."""
    print("\n=== High Similarity Threshold Example ===")

    config = CacheConfig(
        similarity_threshold=0.95,  # Very high threshold
        max_cache_size=100,
    )
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # First call
    result1 = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result 1: {result1[:100]}...")

    # Very similar - should still hit
    result2 = session.run(generate_text, prompt="Explain machine learning")
    print(f"Result 2: {result2[:100]}...")

    # Somewhat different - should miss
    result3 = session.run(generate_text, prompt="What is deep learning?")
    print(f"Result 3: {result3[:100]}...")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_low_similarity_threshold():
    """Example with low similarity threshold for broader matching."""
    print("\n=== Low Similarity Threshold Example ===")

    config = CacheConfig(
        similarity_threshold=0.70,  # Lower threshold
        max_cache_size=100,
    )
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # First call
    result1 = session.run(generate_text, prompt="What is neural network?")
    print(f"Result 1: {result1[:100]}...")

    # Related but different - might hit with low threshold
    result2 = session.run(generate_text, prompt="Explain neural networks")
    print(f"Result 2: {result2[:100]}...")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_with_ttl():
    """Example with time-to-live for cache entries."""
    print("\n=== TTL Example ===")

    config = CacheConfig(
        similarity_threshold=0.85,
        ttl=5.0,  # 5 second TTL
        max_cache_size=100,
    )
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # First call
    result1 = session.run(generate_text, prompt="What is AI?")
    print(f"Result 1: {result1[:100]}...")

    # Immediate similar call - cache hit
    result2 = session.run(generate_text, prompt="What is artificial intelligence?")
    print(f"Result 2 (immediate): {result2[:100]}...")

    # Wait for TTL to expire
    print("\nWaiting for TTL to expire...")
    import time

    time.sleep(6)

    # After TTL - cache miss
    result3 = session.run(generate_text, prompt="What is AI?")
    print(f"Result 3 (after TTL): {result3[:100]}...")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_cache_size_limit():
    """Example with cache size limit and eviction."""
    print("\n=== Cache Size Limit Example ===")

    config = CacheConfig(
        similarity_threshold=0.85,
        max_cache_size=3,  # Small cache
        eviction_policy="lru",
    )
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Fill cache
    prompts = [
        "What is AI?",
        "What is ML?",
        "What is DL?",
        "What is NLP?",  # This will evict oldest
    ]

    for prompt in prompts:
        _ = session.run(generate_text, prompt=prompt)
        print(f"Cached: {prompt}")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_lfu_eviction():
    """Example with least frequently used eviction policy."""
    print("\n=== LFU Eviction Example ===")

    config = CacheConfig(
        similarity_threshold=0.85, max_cache_size=3, eviction_policy="lfu"
    )
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Cache some entries
    session.run(generate_text, prompt="What is AI?")
    session.run(generate_text, prompt="What is ML?")
    session.run(generate_text, prompt="What is DL?")

    # Access first entry multiple times
    session.run(generate_text, prompt="What is AI?")
    session.run(generate_text, prompt="What is AI?")

    # Add new entry - should evict least frequently used
    session.run(generate_text, prompt="What is NLP?")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_without_system_prompt():
    """Example without including system prompt in similarity."""
    print("\n=== Without System Prompt Example ===")

    config = CacheConfig(similarity_threshold=0.85, include_system_prompt=False)
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    result = session.run(generate_text, prompt="What is AI?")
    print(f"Result: {result[:100]}...")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_prompt_length_filtering():
    """Example with prompt length filtering."""
    print("\n=== Prompt Length Filtering Example ===")

    config = CacheConfig(
        similarity_threshold=0.85,
        min_prompt_length=20,  # Skip very short prompts
        max_prompt_length=500,  # Skip very long prompts
    )
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Too short - won't cache
    result1 = session.run(generate_text, prompt="AI?")
    print(f"Short prompt result: {result1[:100]}...")

    # Good length - will cache
    result2 = session.run(generate_text, prompt="What is artificial intelligence?")
    print(f"Good length result: {result2[:100]}...")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_manual_cache_warming():
    """Example with manual cache warming."""
    print("\n=== Manual Cache Warming Example ===")

    config = CacheConfig(similarity_threshold=0.85)
    plugin = SemanticCachingPlugin(config)

    # Warm cache with common queries
    common_queries = [
        ("What is AI?", "AI is artificial intelligence..."),
        ("What is ML?", "ML is machine learning..."),
        ("What is DL?", "DL is deep learning..."),
    ]
    plugin.warm_cache(common_queries)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # This should hit the warmed cache
    result = session.run(generate_text, prompt="What is artificial intelligence?")
    print(f"Result (from warmed cache): {result[:100]}...")

    stats = plugin.get_stats()
    print(f"\nCache stats: {stats}")


def example_clear_cache():
    """Example with manual cache clearing."""
    print("\n=== Clear Cache Example ===")

    config = CacheConfig(similarity_threshold=0.85)
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Cache some entries
    session.run(generate_text, prompt="What is AI?")
    session.run(generate_text, prompt="What is ML?")

    print(f"Cache size before clear: {plugin.get_stats()['cache_size']}")

    # Clear cache
    plugin.clear_cache()

    print(f"Cache size after clear: {plugin.get_stats()['cache_size']}")


def example_comprehensive():
    """Comprehensive example with all features."""
    print("\n=== Comprehensive Semantic Caching Example ===")

    config = CacheConfig(
        similarity_threshold=0.85,
        ttl=3600.0,
        max_cache_size=1000,
        eviction_policy="lru",
        include_system_prompt=True,
        min_prompt_length=10,
        max_prompt_length=10000,
    )
    plugin = SemanticCachingPlugin(config)

    backend = OllamaModelBackend(model_id="llama3.2:1b")
    session = MelleaSession(backend=backend, plugins=[plugin])

    # Multiple queries
    queries = [
        "What is artificial intelligence?",
        "Explain AI to me",  # Similar - should hit
        "What is machine learning?",
        "Tell me about ML",  # Similar - should hit
        "What is deep learning?",
    ]

    for query in queries:
        result = session.run(generate_text, prompt=query)
        print(f"\nQuery: {query}")
        print(f"Result: {result[:100]}...")

    # Final stats
    stats = plugin.get_stats()
    print("\n=== Final Cache Statistics ===")
    print(f"Total queries: {stats['total_queries']}")
    print(f"Cache hits: {stats['hits']}")
    print(f"Cache misses: {stats['misses']}")
    print(f"Hit rate: {stats['hit_rate']:.2%}")
    print(f"Cache size: {stats['cache_size']}/{stats['max_cache_size']}")


if __name__ == "__main__":
    # Run all examples
    example_basic_caching()
    example_high_similarity_threshold()
    example_low_similarity_threshold()
    example_with_ttl()
    example_cache_size_limit()
    example_lfu_eviction()
    example_without_system_prompt()
    example_prompt_length_filtering()
    example_manual_cache_warming()
    example_clear_cache()
    example_comprehensive()

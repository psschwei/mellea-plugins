# Semantic Caching Plugin

Cache LLM responses based on semantic similarity of prompts, reducing costs and latency for similar queries.

## Features

- **Embedding-Based Similarity**: Uses sentence transformers for semantic matching
- **Configurable Threshold**: Control similarity required for cache hits
- **Multiple Eviction Policies**: LRU, LFU, FIFO, TTL
- **TTL Support**: Automatic expiration of old entries
- **Cache Size Limits**: Prevent unbounded memory growth
- **Prompt Length Filtering**: Skip very short or long prompts
- **System Prompt Inclusion**: Optionally include system prompt in similarity
- **Cache Warming**: Pre-populate with common queries
- **Detailed Statistics**: Track hit rate, cache size, and more

## Installation

The plugin requires `sentence-transformers` for embeddings:

```bash
pip install sentence-transformers
```

## Quick Start

```python
from mellea import MelleaSession, generative
from mellea.backends.ollama import OllamaModelBackend
from semantic_caching import SemanticCachingPlugin, CacheConfig

# Configure caching
config = CacheConfig(
    similarity_threshold=0.85,
    max_cache_size=1000,
    ttl=3600.0
)

# Create plugin
plugin = SemanticCachingPlugin(config)

# Use in session
backend = OllamaModelBackend(model="llama3.2:1b")
session = MelleaSession(backend=backend, plugins=[plugin])

@generative
def generate_text(prompt: str) -> str:
    """Generate text with semantic caching.
    
    Args:
        prompt: Input prompt
        
    Returns:
        Generated text (from cache or LLM)
    """
    ...

# First call - cache miss
result1 = session.run(generate_text, prompt="What is AI?")

# Similar call - cache hit!
result2 = session.run(generate_text, prompt="What is artificial intelligence?")

# Check statistics
stats = plugin.get_stats()
print(f"Hit rate: {stats['hit_rate']:.2%}")
```

## Configuration

### CacheConfig

```python
@dataclass
class CacheConfig:
    similarity_threshold: float = 0.85      # Cosine similarity threshold (0.0-1.0)
    ttl: float = 3600.0                     # Time-to-live in seconds (0 = no expiration)
    max_cache_size: int = 1000              # Maximum cache entries (0 = unlimited)
    embedding_model: str = "all-MiniLM-L6-v2"  # Sentence transformer model
    cache_backend: str = "memory"           # Backend: 'memory', 'redis', 'disk'
    eviction_policy: str = "lru"            # Policy: 'lru', 'lfu', 'fifo', 'ttl'
    enable_cache_warming: bool = False      # Pre-populate cache
    cache_key_prefix: str = "mellea_cache"  # Prefix for cache keys
    include_system_prompt: bool = True      # Include system prompt in similarity
    min_prompt_length: int = 10             # Minimum prompt length to cache
    max_prompt_length: int = 10000          # Maximum prompt length to cache
    redis_url: str | None = None            # Redis URL (if using redis backend)
    disk_cache_dir: str | None = None       # Disk cache directory
    compression: bool = False               # Enable response compression
    warmup_queries: list[str] = []          # Queries for cache warming
```

## Usage Examples

### Basic Caching

```python
config = CacheConfig(
    similarity_threshold=0.85,
    max_cache_size=100
)
plugin = SemanticCachingPlugin(config)

# Semantically similar queries will hit cache
```

### High Similarity (Exact Matches)

```python
config = CacheConfig(
    similarity_threshold=0.95  # Very high threshold
)
plugin = SemanticCachingPlugin(config)

# Only very similar prompts will hit cache
```

### Low Similarity (Broad Matching)

```python
config = CacheConfig(
    similarity_threshold=0.70  # Lower threshold
)
plugin = SemanticCachingPlugin(config)

# More prompts will hit cache (higher hit rate, less precision)
```

### With TTL

```python
config = CacheConfig(
    similarity_threshold=0.85,
    ttl=300.0  # 5 minutes
)
plugin = SemanticCachingPlugin(config)

# Entries expire after 5 minutes
```

### Cache Size Limit with LRU

```python
config = CacheConfig(
    similarity_threshold=0.85,
    max_cache_size=100,
    eviction_policy="lru"  # Least Recently Used
)
plugin = SemanticCachingPlugin(config)

# Evicts least recently used entries when full
```

### LFU Eviction

```python
config = CacheConfig(
    similarity_threshold=0.85,
    max_cache_size=100,
    eviction_policy="lfu"  # Least Frequently Used
)
plugin = SemanticCachingPlugin(config)

# Evicts least frequently used entries when full
```

### Prompt Length Filtering

```python
config = CacheConfig(
    similarity_threshold=0.85,
    min_prompt_length=20,   # Skip very short prompts
    max_prompt_length=500   # Skip very long prompts
)
plugin = SemanticCachingPlugin(config)

# Only caches prompts between 20-500 characters
```

### Manual Cache Warming

```python
config = CacheConfig(similarity_threshold=0.85)
plugin = SemanticCachingPlugin(config)

# Pre-populate with common queries
common_queries = [
    ("What is AI?", "AI is artificial intelligence..."),
    ("What is ML?", "ML is machine learning..."),
]
plugin.warm_cache(common_queries)

# Queries similar to warmed entries will hit immediately
```

### Without System Prompt

```python
config = CacheConfig(
    similarity_threshold=0.85,
    include_system_prompt=False
)
plugin = SemanticCachingPlugin(config)

# System prompt not included in similarity calculation
```

## Cache Statistics

```python
stats = plugin.get_stats()

print(f"Total queries: {stats['total_queries']}")
print(f"Cache hits: {stats['hits']}")
print(f"Cache misses: {stats['misses']}")
print(f"Hit rate: {stats['hit_rate']:.2%}")
print(f"Cache size: {stats['cache_size']}/{stats['max_cache_size']}")
```

## Manual Cache Management

### Clear Cache

```python
plugin.clear_cache()
```

### Warm Cache

```python
queries = [
    ("prompt1", "response1"),
    ("prompt2", "response2"),
]
plugin.warm_cache(queries)
```

## How It Works

### Similarity Calculation

1. **Embedding Generation**: Prompts are converted to embeddings using sentence transformers
2. **Cosine Similarity**: New prompts are compared to cached prompts using cosine similarity
3. **Threshold Check**: If similarity exceeds threshold, cached response is returned
4. **Cache Miss**: If no similar prompt found, LLM generates new response

### Similarity Threshold Guide

- **0.95-1.0**: Very strict, near-exact matches only
- **0.85-0.95**: Recommended, semantically similar prompts
- **0.70-0.85**: Broader matching, higher hit rate
- **<0.70**: Very broad, may return irrelevant cached responses

### Eviction Policies

- **LRU (Least Recently Used)**: Evicts entries not accessed recently
- **LFU (Least Frequently Used)**: Evicts entries accessed least often
- **FIFO (First In First Out)**: Evicts oldest entries
- **TTL (Time To Live)**: Evicts expired entries

## Use Cases

1. **FAQ Chatbots**: Cache common questions and variations
2. **Development/Testing**: Reduce costs during development
3. **Repeated Queries**: Analytics dashboards with similar queries
4. **Cost Optimization**: Reduce API calls for similar prompts
5. **Latency Reduction**: Instant responses for cached queries
6. **Load Reduction**: Reduce load on LLM backends

## Best Practices

1. **Start with 0.85 threshold**: Good balance of precision and recall
2. **Monitor hit rate**: Aim for 20-40% hit rate for good ROI
3. **Set appropriate TTL**: Balance freshness vs cache efficiency
4. **Use cache warming**: Pre-populate with known common queries
5. **Filter prompt lengths**: Skip very short/long prompts
6. **Choose right eviction policy**: LRU for recency, LFU for frequency
7. **Monitor cache size**: Prevent unbounded growth

## Performance Considerations

- **Embedding Generation**: ~10-50ms per prompt (one-time cost)
- **Similarity Search**: O(n) where n = cache size (fast for <10k entries)
- **Memory Usage**: ~1KB per cached entry (embeddings + response)
- **Hit Rate Impact**: 30% hit rate = 30% cost reduction
- **Latency Reduction**: Cache hits are ~100x faster than LLM calls

## Limitations

- Requires `sentence-transformers` library
- Embedding generation adds latency on cache miss
- Memory usage grows with cache size
- Not suitable for highly dynamic content
- Similarity threshold requires tuning
- No distributed caching (single-session only)

## Advanced: Distributed Caching

For production systems with multiple instances, consider Redis backend:

```python
config = CacheConfig(
    similarity_threshold=0.85,
    cache_backend="redis",
    redis_url="redis://localhost:6379/0"
)
plugin = SemanticCachingPlugin(config)

# Note: Redis backend not yet implemented
# This is a placeholder for future enhancement
```

## Testing

Run the example script:

```bash
uv run python semantic_caching/example.py
```

Run tests:

```bash
uv run pytest test/plugins/test_semantic_caching.py
```

## Metrics to Monitor

- **Hit Rate**: Percentage of queries served from cache
- **Cache Size**: Number of entries in cache
- **Average Similarity**: Average similarity of cache hits
- **Eviction Rate**: How often entries are evicted
- **Cost Savings**: Estimated cost reduction from cache hits

## Combining with Other Plugins

### With Retry Plugin

```python
from retry_with_backoff import RetryPlugin, RetryConfig
from semantic_caching import SemanticCachingPlugin, CacheConfig

retry_config = RetryConfig(max_attempts=3)
cache_config = CacheConfig(similarity_threshold=0.85)

session = MelleaSession(
    backend=backend,
    plugins=[
        SemanticCachingPlugin(cache_config),  # Check cache first
        RetryPlugin(retry_config)              # Retry on failures
    ]
)
```

### With Rate Limiter

```python
from rate_limiter import RateLimiterPlugin, RateLimiterConfig
from semantic_caching import SemanticCachingPlugin, CacheConfig

rate_config = RateLimiterConfig(max_requests_per_minute=60)
cache_config = CacheConfig(similarity_threshold=0.85)

session = MelleaSession(
    backend=backend,
    plugins=[
        SemanticCachingPlugin(cache_config),  # Reduce rate limit pressure
        RateLimiterPlugin(rate_config)
    ]
)
```

## Contributing

To improve the plugin:
1. Add Redis backend support
2. Add disk-based caching
3. Implement compression for responses
4. Add more sophisticated similarity metrics
5. Improve cache warming strategies

## License

Same as Mellea project license.

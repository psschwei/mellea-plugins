# RAG Context Injector Plugin

Automatically add relevant context from vector stores to enhance LLM responses with retrieval-augmented generation.

## Features

- **Multiple Retrieval Strategies**: Similarity, MMR (diversity), hybrid (dense+sparse), reranking
- **Flexible Vector Stores**: In-memory, FAISS, Chroma, Pinecone support
- **Token Budget Management**: Automatic context truncation to fit token limits
- **Smart Context Formatting**: Customizable templates with metadata and scores
- **Embedding Caching**: Cache query embeddings for performance
- **Multiple Search Methods**: Dense (embedding), sparse (keyword), hybrid
- **Statistics Tracking**: Monitor retrieval performance and quality
- **Configurable Thresholds**: Control similarity, diversity, and relevance

## Quick Start

```python
from mellea import Session, generative
from rag_context_injector import (
    RAGContextInjectorPlugin,
    RAGContextInjectorConfig,
    RetrievalStrategy,
)

# Configure RAG
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.SIMILARITY,
    top_k=5,
    similarity_threshold=0.7,
)

# Create plugin
plugin = RAGContextInjectorPlugin(config)

# Add documents to vector store
plugin.add_document("doc1", "Paris is the capital of France.")
plugin.add_document("doc2", "London is the capital of England.")

# Use in session
session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[plugin],
)

@generative
def answer_question(question: str) -> str:
    """Answer with context."""
    ...

# Context is automatically injected
answer = answer_question("What is the capital of France?")

# Get statistics
stats = plugin.get_stats()
print(f"Avg retrieval time: {stats['avg_retrieval_time']:.3f}s")
```

## Configuration

### RAGContextInjectorConfig

```python
@dataclass
class RAGContextInjectorConfig:
    # Basic Settings
    enabled: bool = True
    retrieval_strategy: RetrievalStrategy = RetrievalStrategy.SIMILARITY
    vector_store_type: Literal["memory", "faiss", "chroma", "pinecone"] = "memory"
    vector_store_path: str | None = None
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    
    # Retrieval Settings
    top_k: int = 5
    similarity_threshold: float = 0.7
    max_context_tokens: int = 2000
    
    # MMR Settings
    mmr_lambda: float = 0.5  # 0=diverse, 1=relevant
    
    # Hybrid Search
    dense_weight: float = 0.7
    sparse_weight: float = 0.3
    
    # Reranking
    rerank_model: str | None = None
    rerank_top_k: int = 20
    
    # Context Formatting
    context_template: str = "Context:\n{context}\n\nQuestion: {query}"
    include_metadata: bool = True
    include_scores: bool = False
    
    # Token Management
    enforce_token_budget: bool = True
    truncate_context: bool = True
    prioritize_recent: bool = False
    
    # Caching
    cache_embeddings: bool = True
    cache_ttl: int = 3600
    
    # Performance
    batch_size: int = 32
    use_gpu: bool = False
    
    # Logging
    log_retrievals: bool = True
    log_details: bool = False
    
    # Statistics
    track_stats: bool = True
    stats_window_size: int = 100
```

### Retrieval Strategies

```python
class RetrievalStrategy(Enum):
    SIMILARITY = "similarity"  # Pure cosine similarity
    MMR = "mmr"               # Maximal Marginal Relevance
    HYBRID = "hybrid"         # Dense + sparse retrieval
    RERANK = "rerank"         # Retrieve then rerank
```

## Usage Examples

### Basic Similarity Search

```python
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.SIMILARITY,
    top_k=5,
    similarity_threshold=0.7,
)

plugin = RAGContextInjectorPlugin(config)

# Add documents
plugin.add_documents([
    ("doc1", "Content 1", {"source": "wiki"}),
    ("doc2", "Content 2", {"source": "docs"}),
])

# Context is automatically injected
```

### MMR for Diverse Results

```python
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.MMR,
    top_k=5,
    mmr_lambda=0.5,  # Balance relevance and diversity
)

plugin = RAGContextInjectorPlugin(config)

# Returns diverse set of relevant documents
```

### Hybrid Search (Dense + Sparse)

```python
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.HYBRID,
    dense_weight=0.7,   # 70% embedding similarity
    sparse_weight=0.3,  # 30% keyword matching
)

plugin = RAGContextInjectorPlugin(config)

# Combines semantic and keyword search
```

### Token Budget Management

```python
config = RAGContextInjectorConfig(
    max_context_tokens=1000,
    enforce_token_budget=True,
    truncate_context=True,
)

plugin = RAGContextInjectorPlugin(config)

# Context is automatically truncated to fit budget
```

### Custom Context Template

```python
config = RAGContextInjectorConfig(
    context_template="Based on:\n{context}\n\nAnswer: {query}",
    include_metadata=True,
    include_scores=True,
)

plugin = RAGContextInjectorPlugin(config)

# Uses custom formatting for context
```

### Batch Document Addition

```python
plugin = RAGContextInjectorPlugin(config)

documents = [
    ("id1", "Content 1", {"category": "tech"}),
    ("id2", "Content 2", {"category": "science"}),
    ("id3", "Content 3", {"category": "history"}),
]

plugin.add_documents(documents)
```

## Use Cases

### 1. Knowledge Base Q&A

Answer questions using company knowledge base:

```python
config = RAGContextInjectorConfig(
    top_k=5,
    similarity_threshold=0.75,
    max_context_tokens=2000,
)

# Add knowledge base articles
plugin.add_documents(kb_articles)
```

### 2. Document Search and Summarization

Retrieve relevant sections for summarization:

```python
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.MMR,
    mmr_lambda=0.6,  # Prefer relevance
    top_k=10,
)

# Add document chunks
plugin.add_documents(document_chunks)
```

### 3. Customer Support Automation

Provide context from support docs:

```python
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.HYBRID,
    top_k=3,
    include_metadata=True,
)

# Add support articles
plugin.add_documents(support_docs)
```

### 4. Research Assistance

Find relevant research papers:

```python
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.RERANK,
    rerank_top_k=20,
    top_k=5,
)

# Add research papers
plugin.add_documents(papers)
```

## API Reference

### RAGContextInjectorPlugin

```python
class RAGContextInjectorPlugin(MelleaPlugin):
    def __init__(self, config: RAGContextInjectorConfig | None = None)
    def add_document(
        self,
        doc_id: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        embedding: list[float] | None = None,
    ) -> None
    def add_documents(
        self,
        documents: list[tuple[str, str, dict[str, Any] | None]],
    ) -> None
    def get_stats(self) -> dict[str, Any]
    def reset(self) -> None
    def clear_documents(self) -> None
```

### RAGContextInjector

```python
class RAGContextInjector:
    def __init__(self, config: RAGContextInjectorConfig | None = None)
    def add_document(
        self,
        doc_id: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        embedding: list[float] | None = None,
    ) -> None
    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        **metadata: Any,
    ) -> RetrievalResult
    def get_stats(self) -> dict[str, Any]
    def export_results(self) -> str
    def reset(self) -> None
    def clear_documents(self) -> None
```

### RetrievalResult

```python
@dataclass
class RetrievalResult:
    documents: list[Document]
    scores: list[float]
    context: str
    token_count: int
    retrieval_time: float
    metadata: dict[str, Any]
```

### Document

```python
@dataclass
class Document:
    id: str
    content: str
    metadata: dict[str, Any]
    embedding: list[float] | None
```

## Hooks Used

- `component_post_create`: Inject context after component creation
- `generation_pre_call`: Inject context before generation
- `session_cleanup`: Export retrieval statistics

## Retrieval Strategies Explained

### Similarity Search

Pure cosine similarity between query and document embeddings:

- **Pros**: Fast, simple, effective for most cases
- **Cons**: May return similar documents (low diversity)
- **Use when**: You want the most relevant documents

### MMR (Maximal Marginal Relevance)

Balances relevance and diversity:

- **Pros**: Returns diverse set of relevant documents
- **Cons**: Slightly slower than pure similarity
- **Use when**: You want diverse perspectives
- **Lambda**: 0=max diversity, 1=max relevance

### Hybrid Search

Combines dense (embedding) and sparse (keyword) retrieval:

- **Pros**: Catches both semantic and exact matches
- **Cons**: More complex, requires tuning weights
- **Use when**: You need both semantic and keyword matching

### Reranking

Retrieves candidates then reranks for better results:

- **Pros**: Higher quality results
- **Cons**: Slower (two-stage process)
- **Use when**: Quality is more important than speed

## Best Practices

### 1. Choose Appropriate Strategy

```python
# For most cases
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.SIMILARITY,
)

# For diverse results
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.MMR,
    mmr_lambda=0.5,
)

# For comprehensive search
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.HYBRID,
)
```

### 2. Set Reasonable Token Budgets

```python
config = RAGContextInjectorConfig(
    max_context_tokens=2000,  # Not too large
    enforce_token_budget=True,
    truncate_context=True,
)
```

### 3. Use Similarity Thresholds

```python
config = RAGContextInjectorConfig(
    similarity_threshold=0.7,  # Filter low-quality matches
)
```

### 4. Include Metadata for Debugging

```python
config = RAGContextInjectorConfig(
    include_metadata=True,
    include_scores=True,  # For debugging
)
```

### 5. Cache Embeddings

```python
config = RAGContextInjectorConfig(
    cache_embeddings=True,
    cache_ttl=3600,  # 1 hour
)
```

## Troubleshooting

### Issue: No Documents Retrieved

**Solution**: Lower similarity threshold

```python
config = RAGContextInjectorConfig(
    similarity_threshold=0.5,  # Lower threshold
)
```

### Issue: Too Many Irrelevant Documents

**Solution**: Raise similarity threshold

```python
config = RAGContextInjectorConfig(
    similarity_threshold=0.8,  # Higher threshold
    top_k=3,  # Fewer documents
)
```

### Issue: Context Exceeds Token Budget

**Solution**: Enable truncation

```python
config = RAGContextInjectorConfig(
    max_context_tokens=1000,
    enforce_token_budget=True,
    truncate_context=True,
)
```

### Issue: Slow Retrieval

**Solution**: Reduce candidates or use caching

```python
config = RAGContextInjectorConfig(
    top_k=3,  # Fewer documents
    cache_embeddings=True,
    batch_size=64,  # Larger batches
)
```

### Issue: Low Diversity in Results

**Solution**: Use MMR strategy

```python
config = RAGContextInjectorConfig(
    retrieval_strategy=RetrievalStrategy.MMR,
    mmr_lambda=0.3,  # More diversity
)
```

## Integration Examples

### With Output Quality Scorer

```python
from rag_context_injector import RAGContextInjectorPlugin
from output_quality_scorer import OutputQualityScorerPlugin

rag_plugin = RAGContextInjectorPlugin(rag_config)
quality_plugin = OutputQualityScorerPlugin(quality_config)

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[rag_plugin, quality_plugin],
)

# Context injection + quality scoring
```

### With Hallucination Detector

```python
from rag_context_injector import RAGContextInjectorPlugin
from hallucination_detector import HallucinationDetectorPlugin

rag_plugin = RAGContextInjectorPlugin(rag_config)
hallucination_plugin = HallucinationDetectorPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[rag_plugin, hallucination_plugin],
)

# Context-aware hallucination detection
```

### With Cost Tracker

```python
from rag_context_injector import RAGContextInjectorPlugin
from cost_tracker import CostTrackerPlugin

rag_plugin = RAGContextInjectorPlugin(rag_config)
cost_plugin = CostTrackerPlugin()

session = Session(
    backend="ollama/llama3.2:1b",
    plugins=[rag_plugin, cost_plugin],
)

# Track costs including context injection
```

## Performance Considerations

- **Overhead**: Low for similarity (~1-5ms), moderate for MMR/hybrid
- **Memory**: O(n) where n is number of documents
- **Embedding**: Simplified in this implementation (use real embeddings in production)
- **Caching**: Significantly improves performance for repeated queries
- **Recommended**: Use similarity for real-time, MMR/hybrid for batch

## Context Template Variables

Available variables in `context_template`:

- `{context}`: Formatted retrieved documents
- `{query}`: Original query

Example templates:

```python
# Standard
"Context:\n{context}\n\nQuestion: {query}"

# Detailed
"Based on the following information:\n{context}\n\nPlease answer: {query}"

# Minimal
"{context}\n\n{query}"
```

## Statistics

Track retrieval performance:

```python
stats = plugin.get_stats()

# Available metrics:
# - total_retrievals: Total number of retrievals
# - total_documents_retrieved: Total documents retrieved
# - avg_documents_per_retrieval: Average docs per query
# - avg_retrieval_time: Average retrieval time
# - avg_similarity_score: Average similarity score
# - num_documents_in_store: Documents in vector store
```

## Vector Store Types

### Memory (Default)

```python
config = RAGContextInjectorConfig(
    vector_store_type="memory",
)

# Simple in-memory storage
```

### FAISS

```python
config = RAGContextInjectorConfig(
    vector_store_type="faiss",
    vector_store_path="/path/to/index",
)

# High-performance similarity search
```

### Chroma

```python
config = RAGContextInjectorConfig(
    vector_store_type="chroma",
    vector_store_path="/path/to/db",
)

# Persistent vector database
```

### Pinecone

```python
config = RAGContextInjectorConfig(
    vector_store_type="pinecone",
    vector_store_path="index-name",
)

# Cloud-based vector database
```

## License

Same as Mellea project.

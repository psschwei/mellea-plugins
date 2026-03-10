"""Configuration for the RAG Context Injector plugin."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class RetrievalStrategy(Enum):
    """Retrieval strategies for context injection."""

    SIMILARITY = "similarity"  # Pure similarity search
    MMR = "mmr"  # Maximal Marginal Relevance (diversity)
    HYBRID = "hybrid"  # Combine dense and sparse retrieval
    RERANK = "rerank"  # Retrieve then rerank


@dataclass
class RAGContextInjectorConfig:
    """Configuration for RAG context injection.

    Attributes:
        enabled: Enable context injection (default: True)
        retrieval_strategy: Strategy for retrieval (default: similarity)
        vector_store_type: Type of vector store - memory, faiss, chroma, pinecone (default: memory)
        vector_store_path: Path to vector store (default: None)
        embedding_model: Model for embeddings (default: sentence-transformers/all-MiniLM-L6-v2)
        
        # Retrieval Settings
        top_k: Number of documents to retrieve (default: 5)
        similarity_threshold: Minimum similarity score (default: 0.7)
        max_context_tokens: Maximum tokens for context (default: 2000)
        
        # MMR Settings
        mmr_lambda: Lambda for MMR diversity (0=diverse, 1=relevant) (default: 0.5)
        
        # Hybrid Search
        dense_weight: Weight for dense retrieval in hybrid (default: 0.7)
        sparse_weight: Weight for sparse retrieval in hybrid (default: 0.3)
        
        # Reranking
        rerank_model: Model for reranking (default: None)
        rerank_top_k: Number to rerank (default: 20)
        
        # Context Formatting
        context_template: Template for context formatting (default: standard)
        include_metadata: Include document metadata (default: True)
        include_scores: Include similarity scores (default: False)
        
        # Token Management
        enforce_token_budget: Enforce token budget (default: True)
        truncate_context: Truncate if exceeds budget (default: True)
        prioritize_recent: Prioritize recent documents (default: False)
        
        # Caching
        cache_embeddings: Cache query embeddings (default: True)
        cache_ttl: Cache TTL in seconds (default: 3600)
        
        # Performance
        batch_size: Batch size for embedding (default: 32)
        use_gpu: Use GPU for embeddings (default: False)
        
        # Logging
        log_retrievals: Log retrieval operations (default: True)
        log_details: Include detailed retrieval info (default: False)
        
        # Statistics
        track_stats: Track retrieval statistics (default: True)
        stats_window_size: Number of retrievals to track (default: 100)
    """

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
    mmr_lambda: float = 0.5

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

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.top_k <= 0:
            raise ValueError("top_k must be positive")

        if not 0 <= self.similarity_threshold <= 1:
            raise ValueError("similarity_threshold must be between 0 and 1")

        if self.max_context_tokens <= 0:
            raise ValueError("max_context_tokens must be positive")

        if not 0 <= self.mmr_lambda <= 1:
            raise ValueError("mmr_lambda must be between 0 and 1")

        if not 0 <= self.dense_weight <= 1:
            raise ValueError("dense_weight must be between 0 and 1")

        if not 0 <= self.sparse_weight <= 1:
            raise ValueError("sparse_weight must be between 0 and 1")

        # Normalize hybrid weights
        total_weight = self.dense_weight + self.sparse_weight
        if abs(total_weight - 1.0) > 0.001:
            self.dense_weight /= total_weight
            self.sparse_weight /= total_weight

        if self.rerank_top_k <= 0:
            raise ValueError("rerank_top_k must be positive")

        if self.rerank_top_k < self.top_k:
            raise ValueError("rerank_top_k must be >= top_k")

        if self.cache_ttl < 0:
            raise ValueError("cache_ttl must be non-negative")

        if self.batch_size <= 0:
            raise ValueError("batch_size must be positive")

        if self.stats_window_size <= 0:
            raise ValueError("stats_window_size must be positive")

        valid_stores = ["memory", "faiss", "chroma", "pinecone"]
        if self.vector_store_type not in valid_stores:
            raise ValueError(
                f"vector_store_type must be one of {valid_stores}, got {self.vector_store_type}"
            )

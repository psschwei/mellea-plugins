"""Core RAG context injection logic."""

import json
import logging
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from rag_context_injector.config import RAGContextInjectorConfig, RetrievalStrategy

logger = logging.getLogger(__name__)


@dataclass
class Document:
    """A document in the vector store.

    Attributes:
        id: Document ID
        content: Document content
        metadata: Document metadata
        embedding: Document embedding vector
    """

    id: str
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] | None = None


@dataclass
class RetrievalResult:
    """Result of context retrieval.

    Attributes:
        documents: Retrieved documents
        scores: Similarity scores for each document
        context: Formatted context string
        token_count: Estimated token count
        retrieval_time: Time taken for retrieval
        metadata: Additional metadata
    """

    documents: list[Document]
    scores: list[float]
    context: str
    token_count: int
    retrieval_time: float
    metadata: dict[str, Any] = field(default_factory=dict)


class RAGContextInjector:
    """Injector for adding RAG context to prompts.

    This class implements retrieval-augmented generation by fetching relevant
    context from a vector store and injecting it into prompts.

    Example:
        >>> from rag_context_injector import RAGContextInjector, RAGContextInjectorConfig
        >>>
        >>> config = RAGContextInjectorConfig(
        ...     top_k=5,
        ...     similarity_threshold=0.7
        ... )
        >>> injector = RAGContextInjector(config)
        >>>
        >>> # Add documents
        >>> injector.add_document("doc1", "Paris is the capital of France.")
        >>>
        >>> # Retrieve context
        >>> result = injector.retrieve("What is the capital of France?")
        >>> print(result.context)
    """

    def __init__(self, config: RAGContextInjectorConfig | None = None):
        """Initialize the RAG context injector.

        Args:
            config: Injector configuration. If None, uses default config.
        """
        self.config = config or RAGContextInjectorConfig()
        self.documents: dict[str, Document] = {}
        self.embeddings_cache: dict[str, list[float]] = {}
        self.retrieval_stats: deque[dict[str, Any]] = deque(
            maxlen=self.config.stats_window_size
        )
        self._total_retrievals = 0
        self._total_documents_retrieved = 0
        logger.info("RAG context injector initialized")

    def add_document(
        self,
        doc_id: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        embedding: list[float] | None = None,
    ) -> None:
        """Add a document to the vector store.

        Args:
            doc_id: Unique document ID
            content: Document content
            metadata: Optional document metadata
            embedding: Optional pre-computed embedding
        """
        if embedding is None:
            embedding = self._compute_embedding(content)

        doc = Document(
            id=doc_id,
            content=content,
            metadata=metadata or {},
            embedding=embedding,
        )
        self.documents[doc_id] = doc
        logger.debug(f"Added document: {doc_id}")

    def add_documents(
        self,
        documents: list[tuple[str, str, dict[str, Any] | None]],
    ) -> None:
        """Add multiple documents to the vector store.

        Args:
            documents: List of (doc_id, content, metadata) tuples
        """
        for doc_id, content, metadata in documents:
            self.add_document(doc_id, content, metadata)

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        **metadata: Any,
    ) -> RetrievalResult:
        """Retrieve relevant context for a query.

        Args:
            query: The query to retrieve context for
            top_k: Number of documents to retrieve (overrides config)
            **metadata: Additional metadata

        Returns:
            RetrievalResult with retrieved documents and formatted context
        """
        if not self.config.enabled:
            return RetrievalResult(
                documents=[],
                scores=[],
                context="",
                token_count=0,
                retrieval_time=0.0,
            )

        start_time = time.time()
        self._total_retrievals += 1

        top_k = top_k or self.config.top_k

        # Get query embedding
        query_embedding = self._get_query_embedding(query)

        # Retrieve based on strategy
        if self.config.retrieval_strategy == RetrievalStrategy.SIMILARITY:
            docs, scores = self._retrieve_similarity(query_embedding, top_k)
        elif self.config.retrieval_strategy == RetrievalStrategy.MMR:
            docs, scores = self._retrieve_mmr(query_embedding, top_k)
        elif self.config.retrieval_strategy == RetrievalStrategy.HYBRID:
            docs, scores = self._retrieve_hybrid(query, query_embedding, top_k)
        else:  # RERANK
            docs, scores = self._retrieve_rerank(query, query_embedding, top_k)

        # Filter by similarity threshold
        filtered_docs = []
        filtered_scores = []
        for doc, score in zip(docs, scores):
            if score >= self.config.similarity_threshold:
                filtered_docs.append(doc)
                filtered_scores.append(score)

        # Format context
        context = self._format_context(query, filtered_docs, filtered_scores)

        # Estimate token count
        token_count = self._estimate_tokens(context)

        # Enforce token budget
        if self.config.enforce_token_budget and token_count > self.config.max_context_tokens:
            if self.config.truncate_context:
                context, token_count = self._truncate_context(
                    context, self.config.max_context_tokens
                )
            else:
                logger.warning(
                    f"Context exceeds token budget ({token_count} > {self.config.max_context_tokens})"
                )

        retrieval_time = time.time() - start_time

        # Track statistics
        self._total_documents_retrieved += len(filtered_docs)
        if self.config.track_stats:
            self.retrieval_stats.append({
                "query": query,
                "num_docs": len(filtered_docs),
                "avg_score": sum(filtered_scores) / len(filtered_scores) if filtered_scores else 0.0,
                "token_count": token_count,
                "retrieval_time": retrieval_time,
                "timestamp": time.time(),
            })

        # Log if configured
        if self.config.log_retrievals:
            self._log_retrieval(query, filtered_docs, filtered_scores, retrieval_time)

        result = RetrievalResult(
            documents=filtered_docs,
            scores=filtered_scores,
            context=context,
            token_count=token_count,
            retrieval_time=retrieval_time,
            metadata=metadata,
        )

        return result

    def _compute_embedding(self, text: str) -> list[float]:
        """Compute embedding for text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        # Simplified embedding (in production, use actual embedding model)
        # This is a placeholder that creates a simple hash-based embedding
        import hashlib
        hash_obj = hashlib.md5(text.encode())
        hash_bytes = hash_obj.digest()
        # Convert to normalized vector
        embedding = [float(b) / 255.0 for b in hash_bytes]
        return embedding

    def _get_query_embedding(self, query: str) -> list[float]:
        """Get query embedding (with caching).

        Args:
            query: Query text

        Returns:
            Query embedding
        """
        if self.config.cache_embeddings and query in self.embeddings_cache:
            return self.embeddings_cache[query]

        embedding = self._compute_embedding(query)

        if self.config.cache_embeddings:
            self.embeddings_cache[query] = embedding

        return embedding

    def _retrieve_similarity(
        self, query_embedding: list[float], top_k: int
    ) -> tuple[list[Document], list[float]]:
        """Retrieve using similarity search.

        Args:
            query_embedding: Query embedding
            top_k: Number of documents to retrieve

        Returns:
            Tuple of (documents, scores)
        """
        if not self.documents:
            return [], []

        # Calculate similarities
        similarities = []
        for doc in self.documents.values():
            if doc.embedding:
                similarity = self._cosine_similarity(query_embedding, doc.embedding)
                similarities.append((doc, similarity))

        # Sort by similarity
        similarities.sort(key=lambda x: x[1], reverse=True)

        # Return top k
        docs = [doc for doc, _ in similarities[:top_k]]
        scores = [score for _, score in similarities[:top_k]]

        return docs, scores

    def _retrieve_mmr(
        self, query_embedding: list[float], top_k: int
    ) -> tuple[list[Document], list[float]]:
        """Retrieve using Maximal Marginal Relevance.

        Args:
            query_embedding: Query embedding
            top_k: Number of documents to retrieve

        Returns:
            Tuple of (documents, scores)
        """
        if not self.documents:
            return [], []

        # Start with similarity search
        candidates, candidate_scores = self._retrieve_similarity(
            query_embedding, self.config.rerank_top_k
        )

        if not candidates:
            return [], []

        # MMR selection
        selected = []
        selected_scores = []
        remaining = list(zip(candidates, candidate_scores))

        while len(selected) < top_k and remaining:
            # Calculate MMR scores
            mmr_scores = []
            for doc, relevance in remaining:
                # Relevance to query
                rel_score = relevance

                # Max similarity to already selected
                if selected:
                    max_sim = max(
                        self._cosine_similarity(doc.embedding, s.embedding)
                        for s in selected
                    )
                else:
                    max_sim = 0.0

                # MMR score
                mmr = (
                    self.config.mmr_lambda * rel_score
                    - (1 - self.config.mmr_lambda) * max_sim
                )
                mmr_scores.append((doc, relevance, mmr))

            # Select best MMR score
            mmr_scores.sort(key=lambda x: x[2], reverse=True)
            best_doc, best_score, _ = mmr_scores[0]

            selected.append(best_doc)
            selected_scores.append(best_score)

            # Remove from remaining
            remaining = [(d, s) for d, s in remaining if d.id != best_doc.id]

        return selected, selected_scores

    def _retrieve_hybrid(
        self, query: str, query_embedding: list[float], top_k: int
    ) -> tuple[list[Document], list[float]]:
        """Retrieve using hybrid search (dense + sparse).

        Args:
            query: Query text
            query_embedding: Query embedding
            top_k: Number of documents to retrieve

        Returns:
            Tuple of (documents, scores)
        """
        # Dense retrieval
        dense_docs, dense_scores = self._retrieve_similarity(query_embedding, top_k * 2)

        # Sparse retrieval (simple keyword matching)
        sparse_docs, sparse_scores = self._retrieve_sparse(query, top_k * 2)

        # Combine scores
        combined_scores = {}
        for doc, score in zip(dense_docs, dense_scores):
            combined_scores[doc.id] = self.config.dense_weight * score

        for doc, score in zip(sparse_docs, sparse_scores):
            if doc.id in combined_scores:
                combined_scores[doc.id] += self.config.sparse_weight * score
            else:
                combined_scores[doc.id] = self.config.sparse_weight * score

        # Sort by combined score
        sorted_ids = sorted(combined_scores.items(), key=lambda x: x[1], reverse=True)

        # Return top k
        docs = [self.documents[doc_id] for doc_id, _ in sorted_ids[:top_k]]
        scores = [score for _, score in sorted_ids[:top_k]]

        return docs, scores

    def _retrieve_sparse(
        self, query: str, top_k: int
    ) -> tuple[list[Document], list[float]]:
        """Retrieve using sparse (keyword) search.

        Args:
            query: Query text
            top_k: Number of documents to retrieve

        Returns:
            Tuple of (documents, scores)
        """
        if not self.documents:
            return [], []

        query_words = set(query.lower().split())

        # Calculate keyword overlap
        scores_list = []
        for doc in self.documents.values():
            doc_words = set(doc.content.lower().split())
            overlap = len(query_words & doc_words)
            score = overlap / len(query_words) if query_words else 0.0
            scores_list.append((doc, score))

        # Sort by score
        scores_list.sort(key=lambda x: x[1], reverse=True)

        # Return top k
        docs = [doc for doc, _ in scores_list[:top_k]]
        scores = [score for _, score in scores_list[:top_k]]

        return docs, scores

    def _retrieve_rerank(
        self, query: str, query_embedding: list[float], top_k: int
    ) -> tuple[list[Document], list[float]]:
        """Retrieve with reranking.

        Args:
            query: Query text
            query_embedding: Query embedding
            top_k: Number of documents to retrieve

        Returns:
            Tuple of (documents, scores)
        """
        # First retrieve more candidates
        candidates, candidate_scores = self._retrieve_similarity(
            query_embedding, self.config.rerank_top_k
        )

        if not candidates:
            return [], []

        # Rerank (simplified - in production use actual reranker)
        # For now, just return top k from candidates
        return candidates[:top_k], candidate_scores[:top_k]

    def _cosine_similarity(self, vec1: list[float], vec2: list[float]) -> float:
        """Calculate cosine similarity between two vectors.

        Args:
            vec1: First vector
            vec2: Second vector

        Returns:
            Cosine similarity (0-1)
        """
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return 0.0

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = sum(a * a for a in vec1) ** 0.5
        norm2 = sum(b * b for b in vec2) ** 0.5

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return dot_product / (norm1 * norm2)

    def _format_context(
        self, query: str, documents: list[Document], scores: list[float]
    ) -> str:
        """Format retrieved documents into context string.

        Args:
            query: The query
            documents: Retrieved documents
            scores: Similarity scores

        Returns:
            Formatted context string
        """
        if not documents:
            return ""

        context_parts = []
        for i, (doc, score) in enumerate(zip(documents, scores), 1):
            part = f"[{i}] {doc.content}"

            if self.config.include_metadata and doc.metadata:
                metadata_str = ", ".join(f"{k}={v}" for k, v in doc.metadata.items())
                part += f" ({metadata_str})"

            if self.config.include_scores:
                part += f" [score: {score:.3f}]"

            context_parts.append(part)

        context = "\n".join(context_parts)

        # Apply template
        if "{context}" in self.config.context_template and "{query}" in self.config.context_template:
            return self.config.context_template.format(context=context, query=query)
        else:
            return context

    def _estimate_tokens(self, text: str) -> int:
        """Estimate token count for text.

        Args:
            text: Text to estimate

        Returns:
            Estimated token count
        """
        # Simplified estimation (roughly 4 chars per token)
        return len(text) // 4

    def _truncate_context(self, context: str, max_tokens: int) -> tuple[str, int]:
        """Truncate context to fit token budget.

        Args:
            context: Context to truncate
            max_tokens: Maximum tokens

        Returns:
            Tuple of (truncated_context, token_count)
        """
        # Estimate max characters
        max_chars = max_tokens * 4

        if len(context) <= max_chars:
            return context, self._estimate_tokens(context)

        # Truncate
        truncated = context[:max_chars] + "..."
        return truncated, self._estimate_tokens(truncated)

    def _log_retrieval(
        self,
        query: str,
        documents: list[Document],
        scores: list[float],
        retrieval_time: float,
    ) -> None:
        """Log a retrieval operation.

        Args:
            query: The query
            documents: Retrieved documents
            scores: Similarity scores
            retrieval_time: Time taken
        """
        if self.config.log_details:
            logger.info(
                f"Retrieved {len(documents)} documents for query: {query[:50]}...\n"
                f"Retrieval time: {retrieval_time:.3f}s\n"
                f"Avg score: {sum(scores) / len(scores):.3f if scores else 0.0}"
            )
        else:
            logger.debug(
                f"Retrieved {len(documents)} documents in {retrieval_time:.3f}s"
            )

    def get_stats(self) -> dict[str, Any]:
        """Get retrieval statistics.

        Returns:
            Dictionary of statistics
        """
        if self._total_retrievals == 0:
            return {
                "total_retrievals": 0,
                "total_documents_retrieved": 0,
                "avg_documents_per_retrieval": 0.0,
                "avg_retrieval_time": 0.0,
            }

        avg_docs = self._total_documents_retrieved / self._total_retrievals

        if self.retrieval_stats:
            avg_time = sum(s["retrieval_time"] for s in self.retrieval_stats) / len(
                self.retrieval_stats
            )
            avg_score = sum(s["avg_score"] for s in self.retrieval_stats) / len(
                self.retrieval_stats
            )
        else:
            avg_time = 0.0
            avg_score = 0.0

        return {
            "total_retrievals": self._total_retrievals,
            "total_documents_retrieved": self._total_documents_retrieved,
            "avg_documents_per_retrieval": round(avg_docs, 2),
            "avg_retrieval_time": round(avg_time, 3),
            "avg_similarity_score": round(avg_score, 3),
            "num_documents_in_store": len(self.documents),
        }

    def export_results(self) -> str:
        """Export retrieval statistics as JSON.

        Returns:
            JSON formatted statistics
        """
        stats = self.get_stats()
        return json.dumps(stats, indent=2)

    def reset(self) -> None:
        """Reset retrieval statistics."""
        self.retrieval_stats.clear()
        self._total_retrievals = 0
        self._total_documents_retrieved = 0
        logger.info("RAG injector statistics reset")

    def clear_documents(self) -> None:
        """Clear all documents from the vector store."""
        self.documents.clear()
        self.embeddings_cache.clear()
        logger.info("Cleared all documents from vector store")

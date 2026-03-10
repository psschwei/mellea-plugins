"""RAG Context Injector plugin for Mellea."""

import logging
from typing import Any

from mellea.plugins import MelleaPlugin, hook

from rag_context_injector.config import RAGContextInjectorConfig
from rag_context_injector.injector import RAGContextInjector, RetrievalResult

logger = logging.getLogger(__name__)


class RAGContextInjectorPlugin(MelleaPlugin):
    """Plugin for automatically injecting relevant context from vector stores.

    This plugin retrieves relevant documents from a vector store and injects
    them as context into prompts before generation.

    Example:
        >>> from mellea import Session
        >>> from rag_context_injector import RAGContextInjectorPlugin, RAGContextInjectorConfig
        >>>
        >>> config = RAGContextInjectorConfig(
        ...     top_k=5,
        ...     similarity_threshold=0.7
        ... )
        >>> plugin = RAGContextInjectorPlugin(config)
        >>>
        >>> # Add documents to the vector store
        >>> plugin.add_document("doc1", "Paris is the capital of France.")
        >>> plugin.add_document("doc2", "London is the capital of England.")
        >>>
        >>> session = Session(plugins=[plugin])
        >>> # Context is automatically injected based on queries
        >>>
        >>> # Get statistics
        >>> stats = plugin.get_stats()
        >>> print(f"Avg retrieval time: {stats['avg_retrieval_time']:.3f}s")
    """

    def __init__(self, config: RAGContextInjectorConfig | None = None):
        """Initialize the RAG context injector plugin.

        Args:
            config: Injector configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or RAGContextInjectorConfig()
        self.injector = RAGContextInjector(self.config)
        self._query_cache: dict[int, str] = {}
        logger.info("RAG context injector plugin initialized")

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
        self.injector.add_document(doc_id, content, metadata, embedding)

    def add_documents(
        self,
        documents: list[tuple[str, str, dict[str, Any] | None]],
    ) -> None:
        """Add multiple documents to the vector store.

        Args:
            documents: List of (doc_id, content, metadata) tuples
        """
        self.injector.add_documents(documents)

    @hook("component_post_create")
    def on_component_post_create(
        self,
        prompt: str,
        **kwargs: Any,
    ) -> str:
        """Inject context after component creation.

        Args:
            prompt: The prompt that was created
            **kwargs: Additional component parameters

        Returns:
            Modified prompt with injected context
        """
        if not self.config.enabled:
            return prompt

        # Retrieve relevant context
        result = self.injector.retrieve(prompt)

        if result.documents:
            # Inject context into prompt
            modified_prompt = result.context
            logger.debug(
                f"Injected {len(result.documents)} documents "
                f"({result.token_count} tokens) into prompt"
            )
            return modified_prompt

        return prompt

    @hook("generation_pre_call")
    def on_generation_pre_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        **kwargs: Any,
    ) -> list[dict[str, Any]]:
        """Inject context before generation.

        Args:
            model_id: Model identifier
            messages: Messages being sent
            **kwargs: Additional generation parameters

        Returns:
            Modified messages with injected context
        """
        if not self.config.enabled:
            return messages

        # Find user messages and inject context
        modified_messages = []
        for msg in messages:
            if msg.get("role") == "user":
                content = msg.get("content", "")
                if isinstance(content, str):
                    # Retrieve relevant context
                    result = self.injector.retrieve(
                        content,
                        model_id=model_id,
                    )

                    if result.documents:
                        # Inject context
                        modified_content = result.context
                        msg = {**msg, "content": modified_content}
                        logger.debug(
                            f"Injected {len(result.documents)} documents "
                            f"({result.token_count} tokens) for model {model_id}"
                        )

            modified_messages.append(msg)

        return modified_messages

    @hook("session_cleanup")
    def on_session_cleanup(self) -> None:
        """Export retrieval statistics on session cleanup."""
        if not self.config.enabled:
            return

        stats = self.injector.get_stats()
        logger.info(f"RAG retrieval statistics:\n{self.injector.export_results()}")

    def get_stats(self) -> dict[str, Any]:
        """Get retrieval statistics.

        Returns:
            Dictionary of statistics
        """
        return self.injector.get_stats()

    def reset(self) -> None:
        """Reset retrieval statistics."""
        self.injector.reset()
        self._query_cache.clear()

    def clear_documents(self) -> None:
        """Clear all documents from the vector store."""
        self.injector.clear_documents()

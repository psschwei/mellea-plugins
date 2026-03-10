# pytest: ollama, llm
"""Example usage of the RAG Context Injector plugin.

This example demonstrates:
1. Adding documents to the vector store
2. Automatic context injection
3. Different retrieval strategies
4. Token budget management
5. Statistics and monitoring
"""

from mellea import Session, generative
from rag_context_injector import (
    RAGContextInjectorConfig,
    RAGContextInjectorPlugin,
    RetrievalStrategy,
)


@generative
def answer_question(question: str) -> str:
    """Answer the given question using available context.

    Args:
        question: The question to answer

    Returns:
        A clear answer based on context

    Examples:
        >>> answer_question("What is the capital of France?")
        "Paris"
    """
    ...


def main() -> None:
    """Run the RAG context injector example."""
    print("RAG Context Injector Example")
    print("=" * 60)
    print()

    # Test 1: Basic Context Injection
    print("Test 1: Basic Context Injection")
    print("-" * 60)
    
    config = RAGContextInjectorConfig(
        retrieval_strategy=RetrievalStrategy.SIMILARITY,
        top_k=3,
        similarity_threshold=0.5,
        max_context_tokens=500,
    )
    plugin = RAGContextInjectorPlugin(config)

    # Add knowledge base documents
    documents = [
        ("doc1", "Paris is the capital and largest city of France.", {"source": "geography"}),
        ("doc2", "The Eiffel Tower is located in Paris, France.", {"source": "landmarks"}),
        ("doc3", "France is a country in Western Europe.", {"source": "geography"}),
        ("doc4", "London is the capital of England and the United Kingdom.", {"source": "geography"}),
        ("doc5", "The population of Paris is approximately 2.2 million.", {"source": "demographics"}),
    ]
    plugin.add_documents(documents)

    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask questions - context is automatically injected
    questions = [
        "What is the capital of France?",
        "Tell me about the Eiffel Tower.",
        "What is the population of Paris?",
    ]

    for i, question in enumerate(questions, 1):
        print(f"\nQuestion {i}: {question}")
        answer = answer_question(question)
        print(f"Answer: {answer}")

    print()

    # Test 2: MMR Strategy (Diversity)
    print("\nTest 2: MMR Strategy for Diverse Results")
    print("-" * 60)
    
    config = RAGContextInjectorConfig(
        retrieval_strategy=RetrievalStrategy.MMR,
        top_k=3,
        mmr_lambda=0.5,  # Balance relevance and diversity
    )
    plugin = RAGContextInjectorPlugin(config)

    # Add more diverse documents
    diverse_docs = [
        ("tech1", "Python is a high-level programming language.", {"category": "tech"}),
        ("tech2", "JavaScript is used for web development.", {"category": "tech"}),
        ("tech3", "Machine learning is a subset of AI.", {"category": "tech"}),
        ("sci1", "The Earth orbits around the Sun.", {"category": "science"}),
        ("sci2", "Water is composed of hydrogen and oxygen.", {"category": "science"}),
    ]
    plugin.add_documents(diverse_docs)

    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    print("\nQuestion: Tell me about technology and science.")
    answer = answer_question("Tell me about technology and science.")
    print(f"Answer: {answer}")
    print()

    # Test 3: Hybrid Search
    print("\nTest 3: Hybrid Search (Dense + Sparse)")
    print("-" * 60)
    
    config = RAGContextInjectorConfig(
        retrieval_strategy=RetrievalStrategy.HYBRID,
        top_k=3,
        dense_weight=0.7,
        sparse_weight=0.3,
    )
    plugin = RAGContextInjectorPlugin(config)

    # Add documents with specific keywords
    keyword_docs = [
        ("kw1", "Machine learning algorithms learn from data.", {"type": "ml"}),
        ("kw2", "Deep learning uses neural networks.", {"type": "dl"}),
        ("kw3", "Natural language processing handles text.", {"type": "nlp"}),
    ]
    plugin.add_documents(keyword_docs)

    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    print("\nQuestion: What is machine learning?")
    answer = answer_question("What is machine learning?")
    print(f"Answer: {answer}")
    print()

    # Test 4: Token Budget Management
    print("\nTest 4: Token Budget Management")
    print("-" * 60)
    
    config = RAGContextInjectorConfig(
        top_k=5,
        max_context_tokens=200,  # Small budget
        enforce_token_budget=True,
        truncate_context=True,
    )
    plugin = RAGContextInjectorPlugin(config)

    # Add long documents
    long_docs = [
        ("long1", "This is a very long document about artificial intelligence. " * 20, {}),
        ("long2", "Another lengthy document discussing machine learning concepts. " * 20, {}),
        ("long3", "A comprehensive guide to deep learning and neural networks. " * 20, {}),
    ]
    plugin.add_documents(long_docs)

    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    print("\nQuestion: What is AI?")
    answer = answer_question("What is AI?")
    print(f"Answer: {answer}")
    print()

    # Test 5: Custom Context Template
    print("\nTest 5: Custom Context Template")
    print("-" * 60)
    
    config = RAGContextInjectorConfig(
        top_k=2,
        context_template="Based on the following information:\n{context}\n\nAnswer: {query}",
        include_metadata=True,
        include_scores=True,
    )
    plugin = RAGContextInjectorPlugin(config)

    template_docs = [
        ("t1", "Quantum computing uses quantum mechanics.", {"year": "2024"}),
        ("t2", "Blockchain is a distributed ledger technology.", {"year": "2024"}),
    ]
    plugin.add_documents(template_docs)

    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    print("\nQuestion: What is quantum computing?")
    answer = answer_question("What is quantum computing?")
    print(f"Answer: {answer}")
    print()

    # Get statistics
    print("\n" + "=" * 60)
    print("Retrieval Statistics")
    print("=" * 60)
    
    stats = plugin.get_stats()
    print(f"Total Retrievals: {stats['total_retrievals']}")
    print(f"Total Documents Retrieved: {stats['total_documents_retrieved']}")
    print(f"Avg Documents per Retrieval: {stats['avg_documents_per_retrieval']}")
    print(f"Avg Retrieval Time: {stats['avg_retrieval_time']:.3f}s")
    print(f"Avg Similarity Score: {stats['avg_similarity_score']:.3f}")
    print(f"Documents in Store: {stats['num_documents_in_store']}")
    print()

    print("Example completed!")
    print()
    print("Key Features Demonstrated:")
    print("  • Automatic context injection from vector store")
    print("  • Multiple retrieval strategies (similarity, MMR, hybrid)")
    print("  • Token budget management and truncation")
    print("  • Custom context templates")
    print("  • Metadata and score inclusion")
    print()
    print("Retrieval Strategies:")
    print("  • SIMILARITY: Pure cosine similarity search")
    print("  • MMR: Maximal Marginal Relevance (balances relevance and diversity)")
    print("  • HYBRID: Combines dense (embedding) and sparse (keyword) search")
    print("  • RERANK: Retrieve candidates then rerank for better results")
    print()
    print("Use Cases:")
    print("  • Knowledge base Q&A")
    print("  • Document search and summarization")
    print("  • Customer support with context")
    print("  • Research assistance")


if __name__ == "__main__":
    main()

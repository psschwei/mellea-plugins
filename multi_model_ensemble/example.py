# pytest: ollama, llm
"""Example usage of the Multi-Model Ensemble plugin.

This example demonstrates:
1. Basic ensemble with majority voting
2. Weighted voting with model preferences
3. Confidence-based selection
4. Quality-based selection
5. Cost-aware ensemble
6. Unanimous voting requirement
"""

import asyncio
import logging

from mellea import Session, generative

from multi_model_ensemble import (
    MultiModelEnsembleConfig,
    MultiModelEnsemblePlugin,
)
from multi_model_ensemble.plugin import generate_with_ensemble

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Define example generative function
@generative
def answer_question(question: str) -> str:
    """Answer a question with factual information.

    Args:
        question: The question to answer

    Returns:
        A factual answer

    Examples:
        >>> answer_question("What is 2+2?")
        '4'
        >>> answer_question("What is the capital of France?")
        'Paris'
    """
    ...


def example_majority_voting():
    """Example 1: Basic ensemble with majority voting."""
    print("\n" + "=" * 60)
    print("Example 1: Majority Voting")
    print("=" * 60)

    # Create config with majority voting
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="majority",
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask a question
    print("\nAsking: What is 2+2?")
    result = session.run(answer_question, question="What is 2+2?")
    print(f"Answer: {result}")

    # Get statistics
    stats = plugin.get_stats()
    print(f"\nAgreement: {stats.get('avg_agreement', 0):.2f}")
    print(f"Diversity: {stats.get('avg_diversity', 0):.2f}")


def example_weighted_voting():
    """Example 2: Weighted voting with model preferences."""
    print("\n" + "=" * 60)
    print("Example 2: Weighted Voting")
    print("=" * 60)

    # Create config with weighted voting
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:3b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="weighted",
        model_weights={
            "ollama/llama3.2:3b": 2.0,  # Give more weight to larger model
            "ollama/llama3.2:1b": 1.0,
        },
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask a question
    print("\nAsking: What is the capital of France?")
    result = session.run(
        answer_question, question="What is the capital of France?"
    )
    print(f"Answer: {result}")

    # Show model performance
    stats = plugin.get_stats()
    if "model_performance" in stats:
        print("\nModel Performance:")
        for model_id, perf in stats["model_performance"].items():
            print(
                f"  {model_id}: {perf['selected']}/{perf['total']} "
                f"({perf['selection_rate']:.1%})"
            )


def example_confidence_voting():
    """Example 3: Confidence-based selection."""
    print("\n" + "=" * 60)
    print("Example 3: Confidence-Based Selection")
    print("=" * 60)

    # Create config with confidence voting
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="confidence",
        require_confidence=True,
        min_confidence=0.7,
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask a question
    print("\nAsking: What is the speed of light?")
    result = session.run(
        answer_question, question="What is the speed of light?"
    )
    print(f"Answer: {result}")


def example_quality_voting():
    """Example 4: Quality-based selection."""
    print("\n" + "=" * 60)
    print("Example 4: Quality-Based Selection")
    print("=" * 60)

    # Create config with quality voting
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="quality",
        enable_quality_scoring=True,
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask a question
    print("\nAsking: Explain quantum computing")
    result = session.run(
        answer_question, question="Explain quantum computing"
    )
    print(f"Answer: {result[:200]}...")


def example_cost_aware():
    """Example 5: Cost-aware ensemble."""
    print("\n" + "=" * 60)
    print("Example 5: Cost-Aware Ensemble")
    print("=" * 60)

    # Create config with cost awareness
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:3b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="best_of_n",
        cost_aware=True,
        prefer_cheaper_models=True,
        max_cost_per_request=0.01,
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask multiple questions
    questions = [
        "What is 2+2?",
        "What is the capital of France?",
        "What is the speed of light?",
    ]

    for question in questions:
        print(f"\nAsking: {question}")
        result = session.run(answer_question, question=question)
        print(f"Answer: {result}")

    # Show cost statistics
    stats = plugin.get_stats()
    print(f"\nTotal requests: {stats['total_requests']}")


def example_unanimous_voting():
    """Example 6: Unanimous voting requirement."""
    print("\n" + "=" * 60)
    print("Example 6: Unanimous Voting")
    print("=" * 60)

    # Create config with unanimous voting
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="unanimous",
        log_disagreements=True,
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask a simple question (more likely to get agreement)
    print("\nAsking: What is 2+2?")
    try:
        result = session.run(answer_question, question="What is 2+2?")
        print(f"Answer: {result}")
        print("✓ All models agreed!")
    except RuntimeError as e:
        print(f"✗ Models disagreed: {e}")


def example_direct_usage():
    """Example 7: Direct ensemble usage without plugin."""
    print("\n" + "=" * 60)
    print("Example 7: Direct Ensemble Usage")
    print("=" * 60)

    # Define a simple generation function
    async def my_generate(prompt: str, model: str, **kwargs):
        """Simple generation function for demonstration."""
        # In real usage, this would call your actual LLM
        if "2+2" in prompt:
            return "4"
        elif "capital of France" in prompt:
            return "Paris"
        else:
            return f"Answer from {model}"

    # Use ensemble directly
    async def run_ensemble():
        result = await generate_with_ensemble(
            prompt="What is 2+2?",
            model_ids=["model1", "model2", "model3"],
            generate_fn=my_generate,
            voting_strategy="majority",
        )
        print(f"Ensemble result: {result}")

    # Run async function
    asyncio.run(run_ensemble())


def example_with_fallback():
    """Example 8: Ensemble with fallback model."""
    print("\n" + "=" * 60)
    print("Example 8: Ensemble with Fallback")
    print("=" * 60)

    # Create config with fallback
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="majority",
        enable_fallback=True,
        fallback_model="ollama/llama3.2:3b",
        min_successful_models=2,
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask a question
    print("\nAsking: What is the meaning of life?")
    result = session.run(
        answer_question, question="What is the meaning of life?"
    )
    print(f"Answer: {result}")


def example_with_caching():
    """Example 9: Ensemble with result caching."""
    print("\n" + "=" * 60)
    print("Example 9: Ensemble with Caching")
    print("=" * 60)

    # Create config with caching
    config = MultiModelEnsembleConfig(
        model_ids=[
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
            "ollama/llama3.2:1b",
        ],
        voting_strategy="majority",
        cache_results=True,
        cache_ttl=3600.0,
        parallel_execution=True,
    )

    plugin = MultiModelEnsemblePlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask the same question twice
    question = "What is 2+2?"

    print(f"\nFirst call: {question}")
    result1 = session.run(answer_question, question=question)
    print(f"Answer: {result1}")

    print(f"\nSecond call (should hit cache): {question}")
    result2 = session.run(answer_question, question=question)
    print(f"Answer: {result2}")

    # Show cache statistics
    stats = plugin.get_stats()
    print(f"\nCache hit rate: {stats.get('cache_hit_rate', 0):.1%}")


def main():
    """Run all examples."""
    print("\n" + "=" * 60)
    print("Multi-Model Ensemble Plugin Examples")
    print("=" * 60)

    try:
        example_majority_voting()
        example_weighted_voting()
        example_confidence_voting()
        example_quality_voting()
        example_cost_aware()
        example_unanimous_voting()
        example_direct_usage()
        example_with_fallback()
        example_with_caching()

        print("\n" + "=" * 60)
        print("All examples completed successfully!")
        print("=" * 60)

    except Exception as e:
        logger.error(f"Example failed: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()

# pytest: ollama, llm
"""Example usage of the Adaptive Sampling plugin.

This example demonstrates:
1. Basic adaptive sampling
2. Complexity-based parameter adjustment
3. Learning from performance
4. Manual parameter overrides
5. Task-specific profiles
6. Hallucination reduction
7. Consistency improvement
"""

import logging

from mellea import Session, generative

from adaptive_sampling import AdaptiveSamplingConfig, AdaptiveSamplingPlugin

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Define example generative functions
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


@generative
def write_story(prompt: str) -> str:
    """Write a creative story based on a prompt.

    Args:
        prompt: Story prompt

    Returns:
        A creative story

    Examples:
        >>> write_story("A robot learns to paint")
        'Once upon a time, there was a robot...'
    """
    ...


@generative
def explain_concept(concept: str) -> str:
    """Explain a complex concept.

    Args:
        concept: Concept to explain

    Returns:
        Detailed explanation

    Examples:
        >>> explain_concept("quantum computing")
        'Quantum computing is...'
    """
    ...


def example_basic_adaptive():
    """Example 1: Basic adaptive sampling."""
    print("\n" + "=" * 60)
    print("Example 1: Basic Adaptive Sampling")
    print("=" * 60)

    # Create config with basic adaptive sampling
    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        log_adjustments=True,
        log_complexity=True,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Simple question (should use low temperature)
    print("\n1. Simple question:")
    result = session.run(answer_question, question="What is 2+2?")
    print(f"Answer: {result}")

    # Complex question (should use higher temperature)
    print("\n2. Complex question:")
    result = session.run(
        explain_concept, concept="quantum entanglement"
    )
    print(f"Explanation: {result[:200]}...")

    # Creative task (should use highest temperature)
    print("\n3. Creative task:")
    result = session.run(
        write_story, prompt="A robot discovers emotions"
    )
    print(f"Story: {result[:200]}...")

    # Show statistics
    stats = plugin.get_stats()
    print(f"\nComplexity distribution: {stats['complexity_distribution']}")


def example_complexity_detection():
    """Example 2: Complexity-based parameter adjustment."""
    print("\n" + "=" * 60)
    print("Example 2: Complexity Detection")
    print("=" * 60)

    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        complexity_method="heuristic",
        simple_temperature=0.2,
        medium_temperature=0.7,
        complex_temperature=0.9,
        creative_temperature=1.2,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    questions = [
        ("What is the capital of France?", "simple"),
        ("Explain how photosynthesis works", "medium"),
        ("Analyze the philosophical implications of AI consciousness", "complex"),
        ("Write a poem about the ocean", "creative"),
    ]

    for question, expected in questions:
        print(f"\n{expected.upper()}: {question}")
        result = session.run(answer_question, question=question)
        print(f"Answer: {result[:100]}...")

    stats = plugin.get_stats()
    print(f"\nComplexity distribution: {stats['complexity_distribution']}")


def example_learning():
    """Example 3: Learning from performance."""
    print("\n" + "=" * 60)
    print("Example 3: Learning from Performance")
    print("=" * 60)

    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        enable_learning=True,
        learning_rate=0.2,
        min_samples_for_learning=3,
        track_performance=True,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask similar questions multiple times
    print("\nAsking similar questions to build learning data...")
    for i in range(5):
        result = session.run(
            answer_question,
            question=f"What is {i+1}+{i+1}?"
        )
        print(f"Q: What is {i+1}+{i+1}? A: {result}")

        # Simulate performance feedback
        # In real usage, this would come from actual quality metrics
        plugin.sampler.record_performance(
            prompt=f"What is {i+1}+{i+1}?",
            parameters=plugin.sampler.get_parameters(f"What is {i+1}+{i+1}?"),
            quality_score=0.9,
            latency=0.5,
        )

    stats = plugin.get_stats()
    print(f"\nParameter adjustments made: {stats['parameter_adjustments']}")
    print(f"Performance records: {stats['performance_records']}")


def example_manual_override():
    """Example 4: Manual parameter overrides."""
    print("\n" + "=" * 60)
    print("Example 4: Manual Parameter Overrides")
    print("=" * 60)

    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        allow_manual_override=True,
        override_duration=60.0,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Set manual override for math questions
    print("\nSetting manual override for math questions...")
    plugin.set_manual_override(
        prompt_pattern="What is",
        temperature=0.1,
        top_p=0.7,
        top_k=10,
    )

    # This should use the override
    print("\nWith override:")
    result = session.run(answer_question, question="What is 5+5?")
    print(f"Answer: {result}")

    # This should use adaptive parameters
    print("\nWithout override:")
    result = session.run(
        answer_question,
        question="Explain the theory of relativity"
    )
    print(f"Answer: {result[:100]}...")


def example_task_profiles():
    """Example 5: Task-specific profiles."""
    print("\n" + "=" * 60)
    print("Example 5: Task-Specific Profiles")
    print("=" * 60)

    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        enable_task_profiles=True,
        task_profile_cache_size=50,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Use task_type to cache profiles
    print("\nMath tasks:")
    for i in range(3):
        result = session.run(
            answer_question,
            question=f"What is {i*2}+{i*3}?",
            task_type="math"
        )
        print(f"Answer: {result}")

    print("\nCreative tasks:")
    for i in range(3):
        result = session.run(
            write_story,
            prompt=f"Story about adventure {i}",
            task_type="creative"
        )
        print(f"Story: {result[:100]}...")

    stats = plugin.get_stats()
    print(f"\nTask profiles cached: {stats['task_profiles_cached']}")


def example_hallucination_reduction():
    """Example 6: Hallucination reduction."""
    print("\n" + "=" * 60)
    print("Example 6: Hallucination Reduction")
    print("=" * 60)

    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        reduce_hallucinations=True,
        hallucination_penalty=0.3,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Factual questions where hallucinations are problematic
    questions = [
        "What is the population of Tokyo?",
        "When was the Eiffel Tower built?",
        "What is the speed of light?",
    ]

    print("\nFactual questions (with hallucination reduction):")
    for question in questions:
        result = session.run(answer_question, question=question)
        print(f"Q: {question}")
        print(f"A: {result}\n")


def example_consistency_improvement():
    """Example 7: Consistency improvement."""
    print("\n" + "=" * 60)
    print("Example 7: Consistency Improvement")
    print("=" * 60)

    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        improve_consistency=True,
        consistency_weight=0.4,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Ask the same question multiple times
    question = "What is the capital of France?"
    print(f"\nAsking '{question}' 5 times:")

    answers = []
    for i in range(5):
        result = session.run(answer_question, question=question)
        answers.append(result)
        print(f"{i+1}. {result}")

    # Check consistency
    unique_answers = len(set(answers))
    print(f"\nUnique answers: {unique_answers}/5")
    if unique_answers == 1:
        print("✓ Perfect consistency!")
    else:
        print("⚠ Some variation in answers")


def example_standalone_hooks():
    """Example 8: Using standalone hooks."""
    print("\n" + "=" * 60)
    print("Example 8: Standalone Hooks")
    print("=" * 60)

    from adaptive_sampling.plugin import (
        adjust_temperature_by_length,
        reduce_temperature_for_math,
        increase_temperature_for_creative,
    )

    # Use standalone hooks without full plugin
    session = Session(
        backend="ollama/llama3.2:1b",
        hooks=[
            adjust_temperature_by_length,
            reduce_temperature_for_math,
            increase_temperature_for_creative,
        ],
    )

    print("\n1. Short prompt (low temperature):")
    result = session.run(answer_question, question="What is 2+2?")
    print(f"Answer: {result}")

    print("\n2. Math prompt (very low temperature):")
    result = session.run(answer_question, question="Calculate 123 + 456")
    print(f"Answer: {result}")

    print("\n3. Creative prompt (high temperature):")
    result = session.run(write_story, prompt="Write a story about space")
    print(f"Story: {result[:100]}...")


def example_statistics():
    """Example 9: Viewing statistics."""
    print("\n" + "=" * 60)
    print("Example 9: Statistics and Analytics")
    print("=" * 60)

    config = AdaptiveSamplingConfig(
        detect_complexity=True,
        enable_learning=True,
        track_performance=True,
    )

    plugin = AdaptiveSamplingPlugin(config)
    session = Session(
        backend="ollama/llama3.2:1b",
        plugins=[plugin],
    )

    # Generate various types of content
    print("\nGenerating diverse content...")

    session.run(answer_question, question="What is 2+2?")
    session.run(answer_question, question="Explain photosynthesis")
    session.run(write_story, prompt="A robot's journey")
    session.run(explain_concept, concept="machine learning")

    # Get detailed statistics
    stats = plugin.get_stats()

    print("\n" + "=" * 40)
    print("Statistics:")
    print("=" * 40)
    print(f"Total Requests: {stats['total_requests']}")
    print(f"Parameter Adjustments: {stats['parameter_adjustments']}")
    print(f"Performance Records: {stats['performance_records']}")
    print(f"Task Profiles Cached: {stats['task_profiles_cached']}")

    print("\nComplexity Distribution:")
    for complexity, count in stats['complexity_distribution'].items():
        print(f"  {complexity}: {count}")

    if stats.get('avg_quality_by_complexity'):
        print("\nAverage Quality by Complexity:")
        for complexity, quality in stats['avg_quality_by_complexity'].items():
            print(f"  {complexity}: {quality:.2f}")


def main():
    """Run all examples."""
    print("\n" + "=" * 60)
    print("Adaptive Sampling Plugin Examples")
    print("=" * 60)

    try:
        example_basic_adaptive()
        example_complexity_detection()
        example_learning()
        example_manual_override()
        example_task_profiles()
        example_hallucination_reduction()
        example_consistency_improvement()
        example_standalone_hooks()
        example_statistics()

        print("\n" + "=" * 60)
        print("All examples completed successfully!")
        print("=" * 60)

    except Exception as e:
        logger.error(f"Example failed: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()

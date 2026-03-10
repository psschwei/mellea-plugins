"""Core adaptive sampling logic."""

import hashlib
import json
import logging
import random
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from adaptive_sampling.config import AdaptiveSamplingConfig

logger = logging.getLogger(__name__)


class ComplexityLevel(Enum):
    """Task complexity levels."""

    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"
    CREATIVE = "creative"


@dataclass
class SamplingParameters:
    """Sampling parameters for generation.

    Attributes:
        temperature: Temperature parameter
        top_p: Top-p (nucleus sampling) parameter
        top_k: Top-k parameter
        complexity: Detected complexity level
        confidence: Confidence in complexity detection (0-1)
        metadata: Additional metadata
    """

    temperature: float
    top_p: float
    top_k: int
    complexity: ComplexityLevel
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PerformanceRecord:
    """Record of generation performance.

    Attributes:
        prompt: Input prompt
        parameters: Sampling parameters used
        quality_score: Quality of output (0-1)
        latency: Generation time in seconds
        hallucination_detected: Whether hallucination was detected
        consistency_score: Consistency score (0-1)
        timestamp: When generation occurred
    """

    prompt: str
    parameters: SamplingParameters
    quality_score: float
    latency: float
    hallucination_detected: bool = False
    consistency_score: float = 1.0
    timestamp: float = field(default_factory=time.time)


class AdaptiveSampler:
    """Adaptive sampler for dynamic parameter adjustment.

    This class analyzes task complexity and adjusts sampling parameters
    (temperature, top_p, top_k) to optimize for accuracy, creativity,
    or consistency based on the task.

    Example:
        >>> from adaptive_sampling import AdaptiveSampler, AdaptiveSamplingConfig
        >>>
        >>> config = AdaptiveSamplingConfig(
        ...     detect_complexity=True,
        ...     enable_learning=True
        ... )
        >>> sampler = AdaptiveSampler(config)
        >>>
        >>> # Get parameters for a prompt
        >>> params = sampler.get_parameters("What is 2+2?")
        >>> print(f"Temperature: {params.temperature}")
    """

    def __init__(self, config: AdaptiveSamplingConfig | None = None):
        """Initialize the adaptive sampler.

        Args:
            config: Sampler configuration. If None, uses default config.
        """
        self.config = config or AdaptiveSamplingConfig()
        self._performance_history: deque[PerformanceRecord] = deque(maxlen=1000)
        self._task_profiles: dict[str, SamplingParameters] = {}
        self._complexity_cache: dict[str, tuple[ComplexityLevel, float]] = {}
        self._manual_overrides: dict[str, tuple[SamplingParameters, float]] = {}
        self._stats = {
            "total_requests": 0,
            "complexity_distribution": defaultdict(int),
            "avg_quality_by_complexity": defaultdict(list),
            "parameter_adjustments": 0,
        }
        logger.info("Adaptive sampler initialized")

    def get_parameters(
        self,
        prompt: str,
        task_type: str | None = None,
        **kwargs: Any,
    ) -> SamplingParameters:
        """Get adaptive sampling parameters for a prompt.

        Args:
            prompt: Input prompt
            task_type: Optional task type hint
            **kwargs: Additional context

        Returns:
            Sampling parameters optimized for the task
        """
        self._stats["total_requests"] += 1

        # Check for manual override
        if self.config.allow_manual_override:
            override = self._get_manual_override(prompt)
            if override:
                return override

        # Check task profile cache
        if self.config.enable_task_profiles and task_type:
            cached = self._get_task_profile(task_type)
            if cached:
                return cached

        # Detect complexity
        if self.config.detect_complexity:
            complexity, confidence = self._detect_complexity(prompt, task_type)
        else:
            complexity = ComplexityLevel.MEDIUM
            confidence = 1.0

        # Get base parameters for complexity
        params = self._get_base_parameters(complexity)

        # Apply learning adjustments
        if self.config.enable_learning and len(self._performance_history) >= self.config.min_samples_for_learning:
            params = self._apply_learning(params, complexity)

        # Apply hallucination reduction
        if self.config.reduce_hallucinations:
            params = self._apply_hallucination_reduction(params)

        # Apply consistency improvement
        if self.config.improve_consistency:
            params = self._apply_consistency_improvement(params)

        # Apply RL exploration
        if self.config.enable_rl:
            params = self._apply_rl_exploration(params)

        # Update stats
        self._stats["complexity_distribution"][complexity.value] += 1

        # Log adjustment
        if self.config.log_adjustments:
            logger.debug(
                f"Adaptive parameters: temp={params.temperature:.2f}, "
                f"top_p={params.top_p:.2f}, top_k={params.top_k}, "
                f"complexity={complexity.value}"
            )

        # Cache task profile
        if self.config.enable_task_profiles and task_type:
            self._cache_task_profile(task_type, params)

        return params

    def _detect_complexity(
        self, prompt: str, task_type: str | None = None
    ) -> tuple[ComplexityLevel, float]:
        """Detect task complexity.

        Args:
            prompt: Input prompt
            task_type: Optional task type hint

        Returns:
            Tuple of (complexity level, confidence score)
        """
        # Check cache
        cache_key = self._get_cache_key(prompt, task_type)
        if cache_key in self._complexity_cache:
            return self._complexity_cache[cache_key]

        method = self.config.complexity_method

        if method == "heuristic":
            complexity, confidence = self._heuristic_complexity(prompt, task_type)
        elif method == "learned":
            complexity, confidence = self._learned_complexity(prompt, task_type)
        else:  # hybrid
            h_complexity, h_conf = self._heuristic_complexity(prompt, task_type)
            l_complexity, l_conf = self._learned_complexity(prompt, task_type)
            # Weighted average
            if h_conf > l_conf:
                complexity, confidence = h_complexity, h_conf
            else:
                complexity, confidence = l_complexity, l_conf

        # Cache result
        self._complexity_cache[cache_key] = (complexity, confidence)

        if self.config.log_complexity:
            logger.debug(
                f"Detected complexity: {complexity.value} (confidence: {confidence:.2f})"
            )

        return complexity, confidence

    def _heuristic_complexity(
        self, prompt: str, task_type: str | None = None
    ) -> tuple[ComplexityLevel, float]:
        """Detect complexity using heuristics.

        Args:
            prompt: Input prompt
            task_type: Optional task type hint

        Returns:
            Tuple of (complexity level, confidence score)
        """
        score = 0.0
        confidence = 0.8

        # Length-based complexity
        if len(prompt) < 50:
            score += 0.1
        elif len(prompt) < 200:
            score += 0.3
        else:
            score += 0.5

        # Question type
        if any(word in prompt.lower() for word in ["what", "when", "where", "who"]):
            score += 0.1  # Simple factual questions
        elif any(word in prompt.lower() for word in ["why", "how", "explain"]):
            score += 0.3  # Explanatory questions
        elif any(word in prompt.lower() for word in ["analyze", "compare", "evaluate"]):
            score += 0.5  # Analytical questions

        # Creative indicators
        if any(word in prompt.lower() for word in ["create", "write", "imagine", "story"]):
            return ComplexityLevel.CREATIVE, 0.9

        # Math/code indicators (simple)
        if any(char in prompt for char in "0123456789+-*/="):
            score -= 0.2  # Math is often simple

        # Normalize score
        score = max(0.0, min(1.0, score))

        # Map to complexity level
        if score < self.config.simple_threshold:
            return ComplexityLevel.SIMPLE, confidence
        elif score < self.config.medium_threshold:
            return ComplexityLevel.MEDIUM, confidence
        elif score < self.config.complex_threshold:
            return ComplexityLevel.COMPLEX, confidence
        else:
            return ComplexityLevel.CREATIVE, confidence

    def _learned_complexity(
        self, prompt: str, task_type: str | None = None
    ) -> tuple[ComplexityLevel, float]:
        """Detect complexity using learned patterns.

        Args:
            prompt: Input prompt
            task_type: Optional task type hint

        Returns:
            Tuple of (complexity level, confidence score)
        """
        if not self._performance_history:
            # Fall back to heuristic
            return self._heuristic_complexity(prompt, task_type)

        # Simplified learning: look at similar prompts in history
        similar_records = [
            r for r in self._performance_history
            if self._similarity(prompt, r.prompt) > 0.5
        ]

        if not similar_records:
            return self._heuristic_complexity(prompt, task_type)

        # Average complexity from similar prompts
        complexity_scores = {
            ComplexityLevel.SIMPLE: 0,
            ComplexityLevel.MEDIUM: 0,
            ComplexityLevel.COMPLEX: 0,
            ComplexityLevel.CREATIVE: 0,
        }

        for record in similar_records:
            complexity_scores[record.parameters.complexity] += 1

        # Get most common complexity
        best_complexity = max(complexity_scores, key=complexity_scores.get)  # type: ignore
        confidence = complexity_scores[best_complexity] / len(similar_records)

        return best_complexity, confidence

    def _get_base_parameters(self, complexity: ComplexityLevel) -> SamplingParameters:
        """Get base parameters for complexity level.

        Args:
            complexity: Complexity level

        Returns:
            Base sampling parameters
        """
        if complexity == ComplexityLevel.SIMPLE:
            return SamplingParameters(
                temperature=self.config.simple_temperature,
                top_p=self.config.simple_top_p,
                top_k=self.config.simple_top_k,
                complexity=complexity,
            )
        elif complexity == ComplexityLevel.MEDIUM:
            return SamplingParameters(
                temperature=self.config.medium_temperature,
                top_p=self.config.medium_top_p,
                top_k=self.config.medium_top_k,
                complexity=complexity,
            )
        elif complexity == ComplexityLevel.COMPLEX:
            return SamplingParameters(
                temperature=self.config.complex_temperature,
                top_p=self.config.complex_top_p,
                top_k=self.config.complex_top_k,
                complexity=complexity,
            )
        else:  # CREATIVE
            return SamplingParameters(
                temperature=self.config.creative_temperature,
                top_p=self.config.creative_top_p,
                top_k=self.config.creative_top_k,
                complexity=complexity,
            )

    def _apply_learning(
        self, params: SamplingParameters, complexity: ComplexityLevel
    ) -> SamplingParameters:
        """Apply learning-based adjustments.

        Args:
            params: Base parameters
            complexity: Complexity level

        Returns:
            Adjusted parameters
        """
        # Get performance for this complexity
        records = [
            r for r in self._performance_history
            if r.parameters.complexity == complexity
        ]

        if not records:
            return params

        # Calculate average quality
        avg_quality = sum(r.quality_score for r in records) / len(records)

        # Adjust temperature based on quality
        if avg_quality < 0.7:
            # Low quality - reduce temperature for more focused outputs
            adjustment = -self.config.learning_rate * (0.7 - avg_quality)
            params.temperature = max(0.1, params.temperature + adjustment)
            self._stats["parameter_adjustments"] += 1

        return params

    def _apply_hallucination_reduction(
        self, params: SamplingParameters
    ) -> SamplingParameters:
        """Apply adjustments to reduce hallucinations.

        Args:
            params: Base parameters

        Returns:
            Adjusted parameters
        """
        # Lower temperature reduces hallucinations
        params.temperature *= (1.0 - self.config.hallucination_penalty)
        params.temperature = max(0.1, params.temperature)
        return params

    def _apply_consistency_improvement(
        self, params: SamplingParameters
    ) -> SamplingParameters:
        """Apply adjustments to improve consistency.

        Args:
            params: Base parameters

        Returns:
            Adjusted parameters
        """
        # Lower temperature and top_p improve consistency
        params.temperature *= (1.0 - self.config.consistency_weight)
        params.top_p *= (1.0 - self.config.consistency_weight * 0.5)
        params.temperature = max(0.1, params.temperature)
        params.top_p = max(0.5, params.top_p)
        return params

    def _apply_rl_exploration(
        self, params: SamplingParameters
    ) -> SamplingParameters:
        """Apply RL-based exploration.

        Args:
            params: Base parameters

        Returns:
            Adjusted parameters
        """
        # Epsilon-greedy exploration
        if random.random() < self.config.rl_exploration_rate:
            # Explore: add random noise
            params.temperature += random.uniform(-0.2, 0.2)
            params.top_p += random.uniform(-0.1, 0.1)
            params.temperature = max(0.1, min(2.0, params.temperature))
            params.top_p = max(0.5, min(1.0, params.top_p))

        return params

    def record_performance(
        self,
        prompt: str,
        parameters: SamplingParameters,
        quality_score: float,
        latency: float,
        hallucination_detected: bool = False,
        consistency_score: float = 1.0,
    ) -> None:
        """Record generation performance for learning.

        Args:
            prompt: Input prompt
            parameters: Parameters used
            quality_score: Quality of output (0-1)
            latency: Generation time
            hallucination_detected: Whether hallucination was detected
            consistency_score: Consistency score (0-1)
        """
        if not self.config.track_performance:
            return

        record = PerformanceRecord(
            prompt=prompt,
            parameters=parameters,
            quality_score=quality_score,
            latency=latency,
            hallucination_detected=hallucination_detected,
            consistency_score=consistency_score,
        )

        self._performance_history.append(record)

        # Update stats
        complexity = parameters.complexity.value
        self._stats["avg_quality_by_complexity"][complexity].append(quality_score)

        if self.config.log_performance:
            logger.debug(
                f"Performance recorded: quality={quality_score:.2f}, "
                f"latency={latency:.2f}s, complexity={complexity}"
            )

    def set_manual_override(
        self,
        prompt_pattern: str,
        temperature: float,
        top_p: float,
        top_k: int,
    ) -> None:
        """Set manual parameter override for specific prompts.

        Args:
            prompt_pattern: Pattern to match prompts
            temperature: Override temperature
            top_p: Override top_p
            top_k: Override top_k
        """
        if not self.config.allow_manual_override:
            logger.warning("Manual overrides are disabled")
            return

        params = SamplingParameters(
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            complexity=ComplexityLevel.MEDIUM,  # Placeholder
        )

        expiry = time.time() + self.config.override_duration
        self._manual_overrides[prompt_pattern] = (params, expiry)

        logger.info(f"Manual override set for pattern: {prompt_pattern}")

    def _get_manual_override(self, prompt: str) -> SamplingParameters | None:
        """Get manual override if applicable.

        Args:
            prompt: Input prompt

        Returns:
            Override parameters or None
        """
        current_time = time.time()

        # Clean expired overrides
        expired = [
            pattern for pattern, (_, expiry) in self._manual_overrides.items()
            if expiry < current_time
        ]
        for pattern in expired:
            del self._manual_overrides[pattern]

        # Check for matching override
        for pattern, (params, _) in self._manual_overrides.items():
            if pattern in prompt:
                logger.debug(f"Using manual override for pattern: {pattern}")
                return params

        return None

    def _get_task_profile(self, task_type: str) -> SamplingParameters | None:
        """Get cached task profile.

        Args:
            task_type: Task type

        Returns:
            Cached parameters or None
        """
        return self._task_profiles.get(task_type)

    def _cache_task_profile(
        self, task_type: str, params: SamplingParameters
    ) -> None:
        """Cache task profile.

        Args:
            task_type: Task type
            params: Parameters to cache
        """
        # Limit cache size
        if len(self._task_profiles) >= self.config.task_profile_cache_size:
            # Remove oldest entry
            self._task_profiles.pop(next(iter(self._task_profiles)))

        self._task_profiles[task_type] = params

    def _similarity(self, text1: str, text2: str) -> float:
        """Calculate similarity between texts (simplified).

        Args:
            text1: First text
            text2: Second text

        Returns:
            Similarity score (0-1)
        """
        # Simplified Jaccard similarity
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())

        if not words1 or not words2:
            return 0.0

        intersection = len(words1 & words2)
        union = len(words1 | words2)

        return intersection / union if union > 0 else 0.0

    def _get_cache_key(self, prompt: str, task_type: str | None) -> str:
        """Generate cache key.

        Args:
            prompt: Input prompt
            task_type: Optional task type

        Returns:
            Cache key
        """
        key_data = {"prompt": prompt[:100], "task_type": task_type}
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.sha256(key_str.encode()).hexdigest()

    def get_stats(self) -> dict[str, Any]:
        """Get sampler statistics.

        Returns:
            Dictionary of statistics
        """
        stats = {
            "total_requests": self._stats["total_requests"],
            "complexity_distribution": dict(self._stats["complexity_distribution"]),
            "parameter_adjustments": self._stats["parameter_adjustments"],
            "performance_records": len(self._performance_history),
            "task_profiles_cached": len(self._task_profiles),
        }

        # Average quality by complexity
        avg_quality = {}
        for complexity, scores in self._stats["avg_quality_by_complexity"].items():
            if scores:
                avg_quality[complexity] = sum(scores) / len(scores)
        stats["avg_quality_by_complexity"] = avg_quality

        return stats

    def reset(self) -> None:
        """Reset sampler statistics."""
        self._performance_history.clear()
        self._task_profiles.clear()
        self._complexity_cache.clear()
        self._manual_overrides.clear()
        self._stats = {
            "total_requests": 0,
            "complexity_distribution": defaultdict(int),
            "avg_quality_by_complexity": defaultdict(list),
            "parameter_adjustments": 0,
        }
        logger.info("Adaptive sampler statistics reset")

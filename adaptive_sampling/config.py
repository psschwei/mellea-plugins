"""Configuration for the Adaptive Sampling plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class AdaptiveSamplingConfig:
    """Configuration for adaptive sampling.

    Attributes:
        enabled: Enable adaptive sampling (default: True)
        
        # Complexity Detection
        detect_complexity: Automatically detect task complexity (default: True)
        complexity_method: Method for complexity detection (default: heuristic)
            - heuristic: Rule-based complexity estimation
            - learned: Use historical performance data
            - hybrid: Combine both methods
        
        # Sampling Parameters by Complexity
        simple_temperature: Temperature for simple tasks (default: 0.3)
        simple_top_p: Top-p for simple tasks (default: 0.8)
        simple_top_k: Top-k for simple tasks (default: 20)
        
        medium_temperature: Temperature for medium tasks (default: 0.7)
        medium_top_p: Top-p for medium tasks (default: 0.9)
        medium_top_k: Top-k for medium tasks (default: 40)
        
        complex_temperature: Temperature for complex tasks (default: 0.9)
        complex_top_p: Top-p for complex tasks (default: 0.95)
        complex_top_k: Top-k for complex tasks (default: 50)
        
        creative_temperature: Temperature for creative tasks (default: 1.0)
        creative_top_p: Top-p for creative tasks (default: 0.95)
        creative_top_k: Top-k for creative tasks (default: 50)
        
        # Complexity Thresholds
        simple_threshold: Max complexity score for simple (default: 0.3)
        medium_threshold: Max complexity score for medium (default: 0.6)
        complex_threshold: Max complexity score for complex (default: 0.85)
        
        # Historical Learning
        enable_learning: Learn from historical performance (default: True)
        learning_rate: Rate of parameter adjustment (default: 0.1)
        min_samples_for_learning: Min samples before learning (default: 10)
        
        # Performance Tracking
        track_performance: Track performance by complexity (default: True)
        performance_metrics: Metrics to track (default: ["quality", "latency"])
        
        # A/B Testing
        enable_ab_testing: Enable A/B testing of strategies (default: False)
        ab_test_split: Split ratio for A/B testing (default: 0.5)
        
        # Reinforcement Learning
        enable_rl: Use reinforcement learning (default: False)
        rl_exploration_rate: Exploration rate for RL (default: 0.1)
        rl_discount_factor: Discount factor for future rewards (default: 0.9)
        
        # Task-Specific Profiles
        enable_task_profiles: Use task-specific parameter profiles (default: True)
        task_profile_cache_size: Max cached task profiles (default: 100)
        
        # Hallucination Reduction
        reduce_hallucinations: Adjust params to reduce hallucinations (default: True)
        hallucination_penalty: Penalty for hallucinations (default: 0.2)
        
        # Consistency
        improve_consistency: Adjust params for consistency (default: False)
        consistency_weight: Weight for consistency (default: 0.3)
        
        # Override
        allow_manual_override: Allow manual parameter override (default: True)
        override_duration: Duration of manual override in seconds (default: 300.0)
        
        # Logging
        log_adjustments: Log parameter adjustments (default: True)
        log_complexity: Log complexity detection (default: True)
        log_performance: Log performance metrics (default: True)
        
        # Export
        export_stats: Export statistics on cleanup (default: True)
        export_format: Export format - json, csv, text (default: json)
    """

    enabled: bool = True

    # Complexity Detection
    detect_complexity: bool = True
    complexity_method: Literal["heuristic", "learned", "hybrid"] = "heuristic"

    # Sampling Parameters by Complexity
    simple_temperature: float = 0.3
    simple_top_p: float = 0.8
    simple_top_k: int = 20

    medium_temperature: float = 0.7
    medium_top_p: float = 0.9
    medium_top_k: int = 40

    complex_temperature: float = 0.9
    complex_top_p: float = 0.95
    complex_top_k: int = 50

    creative_temperature: float = 1.0
    creative_top_p: float = 0.95
    creative_top_k: int = 50

    # Complexity Thresholds
    simple_threshold: float = 0.3
    medium_threshold: float = 0.6
    complex_threshold: float = 0.85

    # Historical Learning
    enable_learning: bool = True
    learning_rate: float = 0.1
    min_samples_for_learning: int = 10

    # Performance Tracking
    track_performance: bool = True
    performance_metrics: list[str] = field(
        default_factory=lambda: ["quality", "latency"]
    )

    # A/B Testing
    enable_ab_testing: bool = False
    ab_test_split: float = 0.5

    # Reinforcement Learning
    enable_rl: bool = False
    rl_exploration_rate: float = 0.1
    rl_discount_factor: float = 0.9

    # Task-Specific Profiles
    enable_task_profiles: bool = True
    task_profile_cache_size: int = 100

    # Hallucination Reduction
    reduce_hallucinations: bool = True
    hallucination_penalty: float = 0.2

    # Consistency
    improve_consistency: bool = False
    consistency_weight: float = 0.3

    # Override
    allow_manual_override: bool = True
    override_duration: float = 300.0

    # Logging
    log_adjustments: bool = True
    log_complexity: bool = True
    log_performance: bool = True

    # Export
    export_stats: bool = True
    export_format: Literal["json", "csv", "text"] = "json"

    def __post_init__(self) -> None:
        """Validate configuration."""
        # Validate temperatures
        for temp_name in [
            "simple_temperature",
            "medium_temperature",
            "complex_temperature",
            "creative_temperature",
        ]:
            temp = getattr(self, temp_name)
            if not 0 <= temp <= 2:
                raise ValueError(f"{temp_name} must be between 0 and 2")

        # Validate top_p
        for top_p_name in ["simple_top_p", "medium_top_p", "complex_top_p", "creative_top_p"]:
            top_p = getattr(self, top_p_name)
            if not 0 <= top_p <= 1:
                raise ValueError(f"{top_p_name} must be between 0 and 1")

        # Validate top_k
        for top_k_name in ["simple_top_k", "medium_top_k", "complex_top_k", "creative_top_k"]:
            top_k = getattr(self, top_k_name)
            if top_k < 1:
                raise ValueError(f"{top_k_name} must be at least 1")

        # Validate thresholds
        if not 0 <= self.simple_threshold <= 1:
            raise ValueError("simple_threshold must be between 0 and 1")
        if not 0 <= self.medium_threshold <= 1:
            raise ValueError("medium_threshold must be between 0 and 1")
        if not 0 <= self.complex_threshold <= 1:
            raise ValueError("complex_threshold must be between 0 and 1")

        if self.simple_threshold >= self.medium_threshold:
            raise ValueError("simple_threshold must be less than medium_threshold")
        if self.medium_threshold >= self.complex_threshold:
            raise ValueError("medium_threshold must be less than complex_threshold")

        # Validate learning rate
        if not 0 < self.learning_rate <= 1:
            raise ValueError("learning_rate must be between 0 and 1")

        if self.min_samples_for_learning < 1:
            raise ValueError("min_samples_for_learning must be at least 1")

        # Validate A/B test split
        if not 0 < self.ab_test_split < 1:
            raise ValueError("ab_test_split must be between 0 and 1")

        # Validate RL parameters
        if not 0 <= self.rl_exploration_rate <= 1:
            raise ValueError("rl_exploration_rate must be between 0 and 1")
        if not 0 <= self.rl_discount_factor <= 1:
            raise ValueError("rl_discount_factor must be between 0 and 1")

        if self.task_profile_cache_size < 1:
            raise ValueError("task_profile_cache_size must be at least 1")

        if not 0 <= self.hallucination_penalty <= 1:
            raise ValueError("hallucination_penalty must be between 0 and 1")

        if not 0 <= self.consistency_weight <= 1:
            raise ValueError("consistency_weight must be between 0 and 1")

        if self.override_duration < 0:
            raise ValueError("override_duration must be non-negative")

        valid_formats = ["json", "csv", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

        valid_methods = ["heuristic", "learned", "hybrid"]
        if self.complexity_method not in valid_methods:
            raise ValueError(
                f"complexity_method must be one of {valid_methods}, "
                f"got {self.complexity_method}"
            )

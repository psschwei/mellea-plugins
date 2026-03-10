"""Configuration for the A/B Testing Framework plugin."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class TrafficSplitStrategy(Enum):
    """Traffic splitting strategies for A/B tests."""

    EQUAL = "equal"  # 50/50 split
    WEIGHTED = "weighted"  # Custom weights
    CHAMPION_CHALLENGER = "champion_challenger"  # 90/10 split
    GRADUAL_ROLLOUT = "gradual_rollout"  # Gradually increase challenger traffic


@dataclass
class ABTestConfig:
    """Configuration for A/B testing.

    Attributes:
        enabled: Enable A/B testing (default: True)
        test_name: Name of the A/B test (default: "default_test")
        variant_a_model: Model ID for variant A (control/champion)
        variant_b_model: Model ID for variant B (treatment/challenger)
        traffic_split_strategy: Strategy for splitting traffic (default: EQUAL)
        variant_a_weight: Weight for variant A (0.0-1.0, default: 0.5)
        variant_b_weight: Weight for variant B (0.0-1.0, default: 0.5)
        min_sample_size: Minimum samples before statistical testing (default: 100)
        confidence_level: Confidence level for statistical tests (default: 0.95)
        track_quality_metrics: Enable quality metric tracking (default: True)
        quality_metric_types: Types of quality metrics to track (default: ["latency", "cost"])
        use_llm_judge: Use LLM to judge output quality (default: False)
        llm_judge_model: Model to use for LLM judging (default: None)
        llm_judge_criteria: Criteria for LLM judging (default: ["relevance", "coherence", "accuracy"])
        track_user_feedback: Enable user feedback tracking (default: False)
        auto_winner_selection: Automatically select winner when significant (default: False)
        winner_selection_threshold: P-value threshold for winner selection (default: 0.05)
        gradual_rollout_increment: Traffic increment for gradual rollout (default: 0.1)
        gradual_rollout_interval: Hours between rollout increments (default: 24)
        export_results: Export test results (default: True)
        export_format: Export format - json, csv, text (default: json)
        export_interval: Seconds between exports, 0 = on cleanup only (default: 0.0)
        log_variant_assignments: Log which variant was used (default: True)
        deterministic_assignment: Use deterministic assignment based on input hash (default: False)
        track_cost_comparison: Track cost differences between variants (default: True)
        track_latency_comparison: Track latency differences between variants (default: True)
        diversity_maximization: Prefer diverse outputs in ensemble mode (default: False)
    """

    enabled: bool = True
    test_name: str = "default_test"
    variant_a_model: str = ""
    variant_b_model: str = ""
    traffic_split_strategy: TrafficSplitStrategy = TrafficSplitStrategy.EQUAL
    variant_a_weight: float = 0.5
    variant_b_weight: float = 0.5
    min_sample_size: int = 100
    confidence_level: float = 0.95
    track_quality_metrics: bool = True
    quality_metric_types: list[str] = field(
        default_factory=lambda: ["latency", "cost"]
    )
    use_llm_judge: bool = False
    llm_judge_model: str | None = None
    llm_judge_criteria: list[str] = field(
        default_factory=lambda: ["relevance", "coherence", "accuracy"]
    )
    track_user_feedback: bool = False
    auto_winner_selection: bool = False
    winner_selection_threshold: float = 0.05
    gradual_rollout_increment: float = 0.1
    gradual_rollout_interval: int = 24
    export_results: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    export_interval: float = 0.0
    log_variant_assignments: bool = True
    deterministic_assignment: bool = False
    track_cost_comparison: bool = True
    track_latency_comparison: bool = True
    diversity_maximization: bool = False

    def __post_init__(self) -> None:
        """Validate configuration."""
        if not self.variant_a_model:
            raise ValueError("variant_a_model must be specified")

        if not self.variant_b_model:
            raise ValueError("variant_b_model must be specified")

        if self.variant_a_model == self.variant_b_model:
            raise ValueError("variant_a_model and variant_b_model must be different")

        if not 0 <= self.variant_a_weight <= 1:
            raise ValueError("variant_a_weight must be between 0 and 1")

        if not 0 <= self.variant_b_weight <= 1:
            raise ValueError("variant_b_weight must be between 0 and 1")

        # Normalize weights if they don't sum to 1
        total_weight = self.variant_a_weight + self.variant_b_weight
        if abs(total_weight - 1.0) > 0.001:
            self.variant_a_weight /= total_weight
            self.variant_b_weight /= total_weight

        if self.min_sample_size < 2:
            raise ValueError("min_sample_size must be at least 2")

        if not 0 < self.confidence_level < 1:
            raise ValueError("confidence_level must be between 0 and 1")

        if not 0 < self.winner_selection_threshold < 1:
            raise ValueError("winner_selection_threshold must be between 0 and 1")

        if not 0 < self.gradual_rollout_increment <= 1:
            raise ValueError("gradual_rollout_increment must be between 0 and 1")

        if self.gradual_rollout_interval <= 0:
            raise ValueError("gradual_rollout_interval must be positive")

        valid_formats = ["json", "csv", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

        if self.use_llm_judge and not self.llm_judge_model:
            raise ValueError("llm_judge_model must be specified when use_llm_judge=True")

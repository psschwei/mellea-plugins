"""Configuration for the Output Quality Scorer plugin."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


class ScoringMethod(Enum):
    """Scoring methods for quality assessment."""

    HEURISTIC = "heuristic"  # Rule-based heuristics
    LLM_JUDGE = "llm_judge"  # Use LLM to judge quality
    HYBRID = "hybrid"  # Combine heuristic and LLM judge
    USER_FEEDBACK = "user_feedback"  # Based on user feedback


@dataclass
class OutputQualityScorerConfig:
    """Configuration for output quality scoring.

    Attributes:
        enabled: Enable quality scoring (default: True)
        scoring_method: Method for scoring - heuristic, llm_judge, hybrid (default: heuristic)
        llm_judge_model: Model to use for LLM judging (default: None)
        judge_criteria: Criteria for quality assessment (default: ["relevance", "coherence", "accuracy"])
        relevance_weight: Weight for relevance score (default: 0.4)
        coherence_weight: Weight for coherence score (default: 0.3)
        accuracy_weight: Weight for accuracy score (default: 0.3)
        min_quality_threshold: Minimum quality score (0-1, default: 0.5)
        block_low_quality: Block responses below threshold (default: False)
        flag_low_quality: Flag low-quality responses (default: True)
        auto_retry_low_quality: Retry on low quality (default: False)
        max_retries: Maximum retries for low quality (default: 2)
        track_quality_trends: Track quality over time (default: True)
        trend_window_size: Number of recent scores to track (default: 100)
        user_feedback_enabled: Enable user feedback collection (default: False)
        feedback_weight: Weight for user feedback in scoring (default: 0.5)
        heuristic_checks: List of heuristic checks to perform (default: all)
        min_length: Minimum response length in characters (default: 10)
        max_length: Maximum response length in characters (default: 10000)
        check_completeness: Check if response is complete (default: True)
        check_formatting: Check response formatting (default: True)
        check_grammar: Check basic grammar (default: False)
        penalize_repetition: Penalize repetitive content (default: True)
        repetition_threshold: Threshold for repetition detection (default: 0.3)
        log_scores: Log quality scores (default: True)
        log_details: Include detailed scoring breakdown (default: False)
        export_scores: Export quality scores (default: True)
        export_format: Export format - json, csv, text (default: json)
        auto_report_interval: Seconds between auto-reports, 0 = disabled (default: 0.0)
    """

    enabled: bool = True
    scoring_method: ScoringMethod = ScoringMethod.HEURISTIC
    llm_judge_model: str | None = None
    judge_criteria: list[str] = field(
        default_factory=lambda: ["relevance", "coherence", "accuracy"]
    )
    relevance_weight: float = 0.4
    coherence_weight: float = 0.3
    accuracy_weight: float = 0.3
    min_quality_threshold: float = 0.5
    block_low_quality: bool = False
    flag_low_quality: bool = True
    auto_retry_low_quality: bool = False
    max_retries: int = 2
    track_quality_trends: bool = True
    trend_window_size: int = 100
    user_feedback_enabled: bool = False
    feedback_weight: float = 0.5
    heuristic_checks: list[str] = field(
        default_factory=lambda: [
            "length",
            "completeness",
            "formatting",
            "repetition",
        ]
    )
    min_length: int = 10
    max_length: int = 10000
    check_completeness: bool = True
    check_formatting: bool = True
    check_grammar: bool = False
    penalize_repetition: bool = True
    repetition_threshold: float = 0.3
    log_scores: bool = True
    log_details: bool = False
    export_scores: bool = True
    export_format: Literal["json", "csv", "text"] = "json"
    auto_report_interval: float = 0.0

    def __post_init__(self) -> None:
        """Validate configuration."""
        if not 0 <= self.relevance_weight <= 1:
            raise ValueError("relevance_weight must be between 0 and 1")

        if not 0 <= self.coherence_weight <= 1:
            raise ValueError("coherence_weight must be between 0 and 1")

        if not 0 <= self.accuracy_weight <= 1:
            raise ValueError("accuracy_weight must be between 0 and 1")

        # Normalize weights
        total_weight = (
            self.relevance_weight + self.coherence_weight + self.accuracy_weight
        )
        if abs(total_weight - 1.0) > 0.001:
            self.relevance_weight /= total_weight
            self.coherence_weight /= total_weight
            self.accuracy_weight /= total_weight

        if not 0 <= self.min_quality_threshold <= 1:
            raise ValueError("min_quality_threshold must be between 0 and 1")

        if not 0 <= self.feedback_weight <= 1:
            raise ValueError("feedback_weight must be between 0 and 1")

        if not 0 <= self.repetition_threshold <= 1:
            raise ValueError("repetition_threshold must be between 0 and 1")

        if self.trend_window_size <= 0:
            raise ValueError("trend_window_size must be positive")

        if self.min_length < 0:
            raise ValueError("min_length must be non-negative")

        if self.max_length <= self.min_length:
            raise ValueError("max_length must be greater than min_length")

        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")

        if (
            self.scoring_method in [ScoringMethod.LLM_JUDGE, ScoringMethod.HYBRID]
            and not self.llm_judge_model
        ):
            raise ValueError(
                "llm_judge_model must be specified when using llm_judge or hybrid scoring"
            )

        valid_formats = ["json", "csv", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

        valid_checks = ["length", "completeness", "formatting", "grammar", "repetition"]
        for check in self.heuristic_checks:
            if check not in valid_checks:
                raise ValueError(
                    f"Invalid heuristic check: {check}. Must be one of {valid_checks}"
                )

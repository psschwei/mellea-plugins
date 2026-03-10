"""Configuration for the Multi-Model Ensemble plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class MultiModelEnsembleConfig:
    """Configuration for multi-model ensemble.

    Attributes:
        enabled: Enable ensemble mode (default: True)
        
        # Model Configuration
        model_ids: List of model IDs to use in ensemble (default: [])
        model_weights: Weights for weighted voting (default: {})
        
        # Voting Strategy
        voting_strategy: Strategy for combining outputs (default: majority)
            - majority: Simple majority vote
            - weighted: Weighted vote based on model_weights
            - confidence: Select based on confidence scores
            - quality: Select based on quality scores
            - unanimous: Require all models to agree
            - best_of_n: Select best output from N models
        
        # Execution
        parallel_execution: Execute models in parallel (default: True)
        timeout_per_model: Timeout for each model in seconds (default: 30.0)
        fail_on_any_error: Fail if any model errors (default: False)
        min_successful_models: Minimum models that must succeed (default: 1)
        
        # Quality Assessment
        enable_quality_scoring: Score output quality (default: False)
        quality_scorer: Quality scoring function name (default: None)
        
        # Diversity
        maximize_diversity: Prefer diverse outputs (default: False)
        diversity_threshold: Minimum diversity score (default: 0.3)
        
        # Cost Optimization
        cost_aware: Consider model costs in selection (default: False)
        max_cost_per_request: Maximum cost per request (default: 0.0)
        prefer_cheaper_models: Prefer cheaper models when quality similar (default: False)
        
        # Confidence
        require_confidence: Require confidence scores (default: False)
        min_confidence: Minimum confidence threshold (default: 0.7)
        confidence_weighted: Weight by confidence (default: True)
        
        # Fallback
        enable_fallback: Use fallback if ensemble fails (default: True)
        fallback_model: Fallback model ID (default: None)
        
        # Caching
        cache_results: Cache ensemble results (default: False)
        cache_ttl: Cache TTL in seconds (default: 3600.0)
        
        # Metrics
        track_metrics: Track ensemble metrics (default: True)
        track_agreement: Track model agreement rates (default: True)
        track_performance: Track performance by model (default: True)
        
        # Logging
        log_decisions: Log ensemble decisions (default: True)
        log_disagreements: Log when models disagree (default: True)
        log_details: Include detailed logs (default: False)
        
        # Export
        export_stats: Export statistics on cleanup (default: True)
        export_format: Export format - json, csv, text (default: json)
    """

    enabled: bool = True

    # Model Configuration
    model_ids: list[str] = field(default_factory=list)
    model_weights: dict[str, float] = field(default_factory=dict)

    # Voting Strategy
    voting_strategy: Literal[
        "majority", "weighted", "confidence", "quality", "unanimous", "best_of_n"
    ] = "majority"

    # Execution
    parallel_execution: bool = True
    timeout_per_model: float = 30.0
    fail_on_any_error: bool = False
    min_successful_models: int = 1

    # Quality Assessment
    enable_quality_scoring: bool = False
    quality_scorer: str | None = None

    # Diversity
    maximize_diversity: bool = False
    diversity_threshold: float = 0.3

    # Cost Optimization
    cost_aware: bool = False
    max_cost_per_request: float = 0.0
    prefer_cheaper_models: bool = False

    # Confidence
    require_confidence: bool = False
    min_confidence: float = 0.7
    confidence_weighted: bool = True

    # Fallback
    enable_fallback: bool = True
    fallback_model: str | None = None

    # Caching
    cache_results: bool = False
    cache_ttl: float = 3600.0

    # Metrics
    track_metrics: bool = True
    track_agreement: bool = True
    track_performance: bool = True

    # Logging
    log_decisions: bool = True
    log_disagreements: bool = True
    log_details: bool = False

    # Export
    export_stats: bool = True
    export_format: Literal["json", "csv", "text"] = "json"

    def __post_init__(self) -> None:
        """Validate configuration."""
        if not self.model_ids:
            raise ValueError("model_ids cannot be empty")

        if len(self.model_ids) < 2:
            raise ValueError("At least 2 models required for ensemble")

        # Validate weights
        for model_id, weight in self.model_weights.items():
            if weight < 0:
                raise ValueError(f"Weight for {model_id} must be non-negative")

        # Validate voting strategy
        valid_strategies = [
            "majority",
            "weighted",
            "confidence",
            "quality",
            "unanimous",
            "best_of_n",
        ]
        if self.voting_strategy not in valid_strategies:
            raise ValueError(
                f"voting_strategy must be one of {valid_strategies}, "
                f"got {self.voting_strategy}"
            )

        # Validate weighted strategy has weights
        if self.voting_strategy == "weighted" and not self.model_weights:
            raise ValueError("weighted strategy requires model_weights")

        if self.timeout_per_model <= 0:
            raise ValueError("timeout_per_model must be positive")

        if self.min_successful_models < 1:
            raise ValueError("min_successful_models must be at least 1")

        if self.min_successful_models > len(self.model_ids):
            raise ValueError(
                "min_successful_models cannot exceed number of models"
            )

        if not 0 <= self.diversity_threshold <= 1:
            raise ValueError("diversity_threshold must be between 0 and 1")

        if self.max_cost_per_request < 0:
            raise ValueError("max_cost_per_request must be non-negative")

        if not 0 <= self.min_confidence <= 1:
            raise ValueError("min_confidence must be between 0 and 1")

        if self.cache_ttl < 0:
            raise ValueError("cache_ttl must be non-negative")

        valid_formats = ["json", "csv", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, "
                f"got {self.export_format}"
            )

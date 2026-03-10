"""Configuration for the Dynamic Model Router."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class ModelTierConfig:
    """Configuration for a single model tier."""

    name: str
    models: list[str]
    cost_per_1k_input_tokens: float
    cost_per_1k_output_tokens: float
    avg_latency_ms: int
    max_context_length: int


@dataclass
class RouterConfig:
    """Configuration for the Dynamic Model Router.

    Attributes:
        tier1_models: List of fast, cheap models for simple queries.
        tier2_models: List of balanced models for moderate complexity.
        tier3_models: List of premium models for complex reasoning.
        tier1_cost_per_1k: Cost per 1K tokens for tier 1 models (input + output avg).
        tier2_cost_per_1k: Cost per 1K tokens for tier 2 models.
        tier3_cost_per_1k: Cost per 1K tokens for tier 3 models.
        session_budget_usd: Maximum spend per session in USD.
        budget_enforcement: How to handle budget exhaustion.
            - "strict": Block requests when budget exceeded
            - "warn": Log warning but continue
            - "downgrade": Automatically use cheaper models
        default_tier: Default tier when complexity analysis is inconclusive (1-3).
        routing_strategy: Primary routing criterion.
            - "complexity": Route based on prompt complexity (default)
            - "cost": Always use cheapest model that meets requirements
            - "latency": Prioritize fastest models
            - "balanced": Balance cost, latency, and quality
        complexity_threshold_tier1: Max complexity score for tier 1 (0.0-1.0).
        complexity_threshold_tier2: Max complexity score for tier 2 (0.0-1.0).
        max_latency_ms: Maximum acceptable latency (None = no limit).
        enable_fallback: Automatically fallback to next tier on model failure.
        ab_test_enabled: Enable A/B testing mode.
        ab_test_split: Fraction of requests for variant A (0.0-1.0).
        ab_test_variant_a: Models to use for variant A.
        ab_test_variant_b: Models to use for variant B.
        ab_test_metric: Metric to compare ("cost", "latency", "quality").
        complexity_analyzer: Custom complexity analyzer class (None = use default).
        enable_caching: Use semantic caching to avoid expensive model calls.
        cache_similarity_threshold: Minimum similarity for cache hit (0.0-1.0).
        log_routing_decisions: Log every routing decision for debugging.
        collect_metrics: Collect detailed performance metrics.
    """

    # Model tiers
    tier1_models: list[str] = field(default_factory=lambda: ["llama3.2:3b"])
    tier2_models: list[str] = field(default_factory=lambda: ["llama3.1:8b"])
    tier3_models: list[str] = field(default_factory=lambda: ["llama3.1:70b"])

    # Cost configuration (USD per 1K tokens, averaged input+output)
    tier1_cost_per_1k: float = 0.0005
    tier2_cost_per_1k: float = 0.002
    tier3_cost_per_1k: float = 0.015

    # Budget management
    session_budget_usd: float = 1.0
    budget_enforcement: Literal["strict", "warn", "downgrade"] = "downgrade"

    # Routing strategy
    default_tier: int = 2
    routing_strategy: Literal["complexity", "cost", "latency", "balanced"] = "complexity"
    complexity_threshold_tier1: float = 0.3
    complexity_threshold_tier2: float = 0.7

    # Performance constraints
    max_latency_ms: int | None = None
    enable_fallback: bool = True

    # A/B testing
    ab_test_enabled: bool = False
    ab_test_split: float = 0.5
    ab_test_variant_a: list[str] = field(default_factory=list)
    ab_test_variant_b: list[str] = field(default_factory=list)
    ab_test_metric: Literal["cost", "latency", "quality"] = "quality"

    # Advanced features
    complexity_analyzer: type | None = None
    enable_caching: bool = False
    cache_similarity_threshold: float = 0.95
    log_routing_decisions: bool = True
    collect_metrics: bool = True

    def __post_init__(self):
        """Validate configuration."""
        if not (1 <= self.default_tier <= 3):
            raise ValueError("default_tier must be 1, 2, or 3")
        if not (0.0 <= self.complexity_threshold_tier1 <= 1.0):
            raise ValueError("complexity_threshold_tier1 must be between 0.0 and 1.0")
        if not (0.0 <= self.complexity_threshold_tier2 <= 1.0):
            raise ValueError("complexity_threshold_tier2 must be between 0.0 and 1.0")
        if self.complexity_threshold_tier1 >= self.complexity_threshold_tier2:
            raise ValueError("tier1 threshold must be less than tier2 threshold")
        if self.ab_test_enabled:
            if not self.ab_test_variant_a or not self.ab_test_variant_b:
                raise ValueError("A/B testing requires both variant_a and variant_b models")
            if not (0.0 <= self.ab_test_split <= 1.0):
                raise ValueError("ab_test_split must be between 0.0 and 1.0")


@dataclass
class RoutingDecision:
    """Record of a routing decision."""

    request_id: str
    prompt_preview: str  # First 100 chars
    complexity_score: float
    selected_tier: int
    selected_model: str
    estimated_cost_usd: float
    budget_remaining_usd: float
    routing_reason: str
    timestamp: float


@dataclass
class RoutingMetrics:
    """Aggregated routing metrics."""

    total_requests: int = 0
    tier1_requests: int = 0
    tier2_requests: int = 0
    tier3_requests: int = 0
    total_cost_usd: float = 0.0
    avg_complexity_score: float = 0.0
    budget_exceeded_count: int = 0
    fallback_count: int = 0
    cache_hit_count: int = 0
    cache_miss_count: int = 0

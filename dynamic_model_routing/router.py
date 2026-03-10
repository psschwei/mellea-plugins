"""Dynamic Model Router plugin implementation."""

import hashlib
import logging
import random
import time
from typing import Any

from mellea.plugins import MelleaPlugin, PluginResult, block
from mellea.plugins.base import PluginContext
from mellea.plugins.hooks.generation import GenerationPostCallPayload, GenerationPreCallPayload

from .complexity_analyzer import ComplexityAnalyzer
from .config import RouterConfig, RoutingDecision, RoutingMetrics

logger = logging.getLogger(__name__)


class BudgetExceededError(Exception):
    """Raised when session budget is exceeded in strict mode."""
    pass


class DynamicModelRouter(MelleaPlugin):
    """Plugin that dynamically routes requests to appropriate model tiers.

    This plugin hooks into the generation pipeline to:
    1. Analyze prompt complexity before generation
    2. Select the optimal model based on complexity, cost, and constraints
    3. Track spending and enforce budget limits
    4. Collect metrics on routing decisions and model performance
    """

    def __init__(self, config: RouterConfig | None = None):
        """Initialize the router.

        Args:
            config: Router configuration. If None, uses default config.
        """
        from mellea.plugins import PluginConfig

        super().__init__(
            PluginConfig(
                name="dynamic-model-router",
                kind="dynamic_model_routing.router.DynamicModelRouter",
                hooks=["generation_pre_call", "generation_post_call"],
                priority=10  # Run early to intercept model selection
            )
        )
        self.router_config = config or RouterConfig()
        self.analyzer = (
            self.router_config.complexity_analyzer()
            if self.router_config.complexity_analyzer
            else ComplexityAnalyzer()
        )

        # State tracking
        self.metrics = RoutingMetrics()
        self.routing_history: list[RoutingDecision] = []
        self.budget_spent_usd = 0.0
        self.ab_test_assignments: dict[str, str] = {}  # request_id -> variant

        # Semantic cache (if enabled)
        self.cache: dict[str, tuple[str, Any]] = {}  # hash -> (prompt, result)

        logger.info(
            "DynamicModelRouter initialized with config: "
            f"tiers=[{len(self.router_config.tier1_models)}, "
            f"{len(self.router_config.tier2_models)}, "
            f"{len(self.router_config.tier3_models)}], "
            f"budget=${self.router_config.session_budget_usd:.2f}"
        )

    async def generation_pre_call(
        self, payload: GenerationPreCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before LLM generation.

        Analyzes the prompt and selects the appropriate model tier.
        """
        request_id = payload.request_id or f"req_{int(time.time() * 1000)}"

        # Extract prompt text
        prompt = self._extract_prompt(payload)
        if not prompt:
            logger.warning("Could not extract prompt from payload")
            return None

        # Check cache if enabled
        if self.router_config.enable_caching:
            cached_result = self._check_cache(prompt)
            if cached_result is not None:
                self.metrics.cache_hit_count += 1
                logger.info(f"[{request_id}] Cache hit for prompt: {prompt[:50]}...")
                # Return cached result (would need to modify payload to inject cached response)
                # For now, just log and continue
                pass
            else:
                self.metrics.cache_miss_count += 1

        # A/B testing mode
        if self.router_config.ab_test_enabled:
            return self._handle_ab_test(payload, context, request_id, prompt)

        # Analyze complexity
        complexity_score = self.analyzer.analyze(
            prompt, self.get_mellea_context(context)
        )

        # Select model tier
        selected_tier, selected_model, routing_reason = self._select_model(
            complexity_score, prompt
        )

        # Estimate cost
        estimated_cost = self._estimate_cost(prompt, selected_tier)

        # Budget enforcement
        budget_remaining = self.router_config.session_budget_usd - self.budget_spent_usd
        if estimated_cost > budget_remaining:
            if self.router_config.budget_enforcement == "strict":
                self.metrics.budget_exceeded_count += 1
                logger.error(
                    f"[{request_id}] Budget exceeded: "
                    f"need ${estimated_cost:.4f}, have ${budget_remaining:.4f}"
                )
                return block(
                    f"Session budget exceeded (${self.router_config.session_budget_usd:.2f})",
                    code="BUDGET_EXCEEDED",
                    details={
                        "budget_usd": self.router_config.session_budget_usd,
                        "spent_usd": self.budget_spent_usd,
                        "estimated_cost_usd": estimated_cost
                    }
                )
            elif self.router_config.budget_enforcement == "downgrade":
                # Try to downgrade to cheaper tier
                logger.warning(
                    f"[{request_id}] Budget constraint: downgrading from tier {selected_tier}"
                )
                selected_tier, selected_model, routing_reason = self._downgrade_tier(
                    selected_tier, budget_remaining
                )
                estimated_cost = self._estimate_cost(prompt, selected_tier)
                routing_reason += " (budget-constrained)"
            else:  # warn
                logger.warning(
                    f"[{request_id}] Budget warning: "
                    f"${estimated_cost:.4f} exceeds remaining ${budget_remaining:.4f}"
                )

        # Record routing decision
        decision = RoutingDecision(
            request_id=request_id,
            prompt_preview=prompt[:100],
            complexity_score=complexity_score,
            selected_tier=selected_tier,
            selected_model=selected_model,
            estimated_cost_usd=estimated_cost,
            budget_remaining_usd=budget_remaining,
            routing_reason=routing_reason,
            timestamp=time.time()
        )
        self.routing_history.append(decision)

        # Update metrics
        self.metrics.total_requests += 1
        if selected_tier == 1:
            self.metrics.tier1_requests += 1
        elif selected_tier == 2:
            self.metrics.tier2_requests += 1
        else:
            self.metrics.tier3_requests += 1
        self.metrics.avg_complexity_score = (
            (self.metrics.avg_complexity_score * (self.metrics.total_requests - 1) +
             complexity_score) / self.metrics.total_requests
        )

        # Log decision
        if self.router_config.log_routing_decisions:
            logger.info(
                f"[{request_id}] Routing decision: "
                f"complexity={complexity_score:.2f}, "
                f"tier={selected_tier}, "
                f"model={selected_model}, "
                f"cost=${estimated_cost:.4f}, "
                f"reason={routing_reason}"
            )

        # Modify payload to use selected model
        modified_model_options = dict(payload.model_options or {})
        modified_model_options["model"] = selected_model

        modified_payload = payload.model_copy(
            update={"model_options": modified_model_options}
        )

        return PluginResult(continue_processing=True, modified_payload=modified_payload)

    async def generation_post_call(
        self, payload: GenerationPostCallPayload, context: PluginContext
    ) -> PluginResult:
        """Hook that fires after LLM generation.

        Tracks actual cost and updates metrics.
        """
        request_id = payload.request_id or "unknown"

        # Find the routing decision for this request
        decision = next(
            (d for d in reversed(self.routing_history) if d.request_id == request_id),
            None
        )

        if decision:
            # Update actual cost (use estimated for now, real impl would track actual tokens)
            actual_cost = decision.estimated_cost_usd
            self.budget_spent_usd += actual_cost
            self.metrics.total_cost_usd += actual_cost

            logger.debug(
                f"[{request_id}] Generation complete: "
                f"cost=${actual_cost:.4f}, "
                f"total_spent=${self.budget_spent_usd:.4f}"
            )

        return PluginResult(continue_processing=True)

    def _extract_prompt(self, payload: GenerationPreCallPayload) -> str:
        """Extract prompt text from the payload."""
        # Try to get prompt from action
        if hasattr(payload.action, "description"):
            return str(payload.action.description)
        elif hasattr(payload.action, "text"):
            return str(payload.action.text)
        elif hasattr(payload.action, "__str__"):
            return str(payload.action)
        return ""

    def _select_model(
        self, complexity_score: float, prompt: str
    ) -> tuple[int, str, str]:
        """Select the appropriate model tier and specific model.

        Returns:
            (tier, model_id, routing_reason)
        """
        # Determine tier based on routing strategy
        if self.router_config.routing_strategy == "cost":
            # Always use cheapest tier that can handle the request
            tier = 1
            reason = "cost-optimized"
        elif self.router_config.routing_strategy == "latency":
            # Use fastest tier (tier 1)
            tier = 1
            reason = "latency-optimized"
        elif self.router_config.routing_strategy == "balanced":
            # Balance cost and quality
            if complexity_score < 0.4:
                tier = 1
            elif complexity_score < 0.8:
                tier = 2
            else:
                tier = 3
            reason = "balanced"
        else:  # complexity (default)
            # Route based on complexity thresholds
            if complexity_score < self.router_config.complexity_threshold_tier1:
                tier = 1
                reason = "low-complexity"
            elif complexity_score < self.router_config.complexity_threshold_tier2:
                tier = 2
                reason = "moderate-complexity"
            else:
                tier = 3
                reason = "high-complexity"

        # Get model for tier
        model = self._get_model_for_tier(tier)

        return tier, model, reason

    def _get_model_for_tier(self, tier: int) -> str:
        """Get a model ID for the specified tier."""
        if tier == 1 and self.router_config.tier1_models:
            return random.choice(self.router_config.tier1_models)
        elif tier == 2 and self.router_config.tier2_models:
            return random.choice(self.router_config.tier2_models)
        elif tier == 3 and self.router_config.tier3_models:
            return random.choice(self.router_config.tier3_models)
        else:
            # Fallback to default tier
            return self._get_model_for_tier(self.router_config.default_tier)

    def _downgrade_tier(
        self, current_tier: int, budget_remaining: float
    ) -> tuple[int, str, str]:
        """Downgrade to a cheaper tier that fits the budget."""
        # Try tier 2 if we're at tier 3
        if current_tier == 3:
            tier2_cost = self._estimate_cost_for_tier(2)
            if tier2_cost <= budget_remaining and self.router_config.tier2_models:
                return 2, self._get_model_for_tier(2), "downgraded-to-tier2"

        # Try tier 1
        tier1_cost = self._estimate_cost_for_tier(1)
        if tier1_cost <= budget_remaining and self.router_config.tier1_models:
            return 1, self._get_model_for_tier(1), "downgraded-to-tier1"

        # If we can't afford anything, return tier 1 anyway (will fail in strict mode)
        return 1, self._get_model_for_tier(1), "forced-tier1"

    def _estimate_cost(self, prompt: str, tier: int) -> float:
        """Estimate cost for a prompt at a given tier."""
        # Rough token estimation
        input_tokens = len(prompt) / 4
        # Estimate output tokens based on complexity
        output_tokens = input_tokens * 1.0  # Assume 1:1 ratio

        total_tokens = input_tokens + output_tokens

        # Get cost per 1K tokens for tier
        if tier == 1:
            cost_per_1k = self.router_config.tier1_cost_per_1k
        elif tier == 2:
            cost_per_1k = self.router_config.tier2_cost_per_1k
        else:
            cost_per_1k = self.router_config.tier3_cost_per_1k

        return (total_tokens / 1000) * cost_per_1k

    def _estimate_cost_for_tier(self, tier: int) -> float:
        """Estimate minimum cost for a tier (for budget checks)."""
        # Assume minimum 100 tokens
        min_tokens = 100
        if tier == 1:
            cost_per_1k = self.router_config.tier1_cost_per_1k
        elif tier == 2:
            cost_per_1k = self.router_config.tier2_cost_per_1k
        else:
            cost_per_1k = self.router_config.tier3_cost_per_1k
        return (min_tokens / 1000) * cost_per_1k

    def _check_cache(self, prompt: str) -> Any | None:
        """Check semantic cache for similar prompts."""
        # Simple hash-based cache (real impl would use embeddings)
        prompt_hash = hashlib.md5(prompt.encode()).hexdigest()
        return self.cache.get(prompt_hash)

    def _handle_ab_test(
        self,
        payload: GenerationPreCallPayload,
        context: PluginContext,
        request_id: str,
        prompt: str
    ) -> PluginResult | None:
        """Handle A/B testing mode."""
        # Assign to variant
        if request_id not in self.ab_test_assignments:
            variant = "A" if random.random() < self.router_config.ab_test_split else "B"
            self.ab_test_assignments[request_id] = variant
        else:
            variant = self.ab_test_assignments[request_id]

        # Select model from variant
        if variant == "A":
            model = random.choice(self.router_config.ab_test_variant_a)
        else:
            model = random.choice(self.router_config.ab_test_variant_b)

        logger.info(f"[{request_id}] A/B test: variant={variant}, model={model}")

        # Modify payload
        modified_model_options = dict(payload.model_options or {})
        modified_model_options["model"] = model

        modified_payload = payload.model_copy(
            update={"model_options": modified_model_options}
        )

        return PluginResult(continue_processing=True, modified_payload=modified_payload)

    def get_routing_report(self) -> dict[str, Any]:
        """Get a detailed report of routing decisions and metrics."""
        return {
            "metrics": {
                "total_requests": self.metrics.total_requests,
                "tier_distribution": {
                    "tier1": self.metrics.tier1_requests,
                    "tier2": self.metrics.tier2_requests,
                    "tier3": self.metrics.tier3_requests,
                },
                "tier_percentages": {
                    "tier1": (
                        100 * self.metrics.tier1_requests / self.metrics.total_requests
                        if self.metrics.total_requests > 0 else 0
                    ),
                    "tier2": (
                        100 * self.metrics.tier2_requests / self.metrics.total_requests
                        if self.metrics.total_requests > 0 else 0
                    ),
                    "tier3": (
                        100 * self.metrics.tier3_requests / self.metrics.total_requests
                        if self.metrics.total_requests > 0 else 0
                    ),
                },
                "total_cost_usd": round(self.metrics.total_cost_usd, 4),
                "avg_cost_per_request": (
                    round(self.metrics.total_cost_usd / self.metrics.total_requests, 4)
                    if self.metrics.total_requests > 0 else 0
                ),
                "avg_complexity_score": round(self.metrics.avg_complexity_score, 3),
                "budget_exceeded_count": self.metrics.budget_exceeded_count,
                "cache_hit_rate": (
                    round(
                        100 * self.metrics.cache_hit_count /
                        (self.metrics.cache_hit_count + self.metrics.cache_miss_count),
                        1
                    )
                    if (self.metrics.cache_hit_count + self.metrics.cache_miss_count) > 0
                    else 0
                ),
            },
            "budget": {
                "total_budget_usd": self.router_config.session_budget_usd,
                "spent_usd": round(self.budget_spent_usd, 4),
                "remaining_usd": round(
                    self.router_config.session_budget_usd - self.budget_spent_usd, 4
                ),
                "utilization_pct": round(
                    100 * self.budget_spent_usd / self.router_config.session_budget_usd, 1
                ),
            },
            "recent_decisions": [
                {
                    "request_id": d.request_id,
                    "prompt_preview": d.prompt_preview,
                    "complexity": round(d.complexity_score, 2),
                    "tier": d.selected_tier,
                    "model": d.selected_model,
                    "cost_usd": round(d.estimated_cost_usd, 4),
                    "reason": d.routing_reason,
                }
                for d in self.routing_history[-10:]  # Last 10 decisions
            ],
        }

    def get_ab_test_report(self) -> dict[str, Any]:
        """Get A/B test results (placeholder - would need quality metrics)."""
        if not self.router_config.ab_test_enabled:
            return {"error": "A/B testing not enabled"}

        variant_a_count = sum(
            1 for v in self.ab_test_assignments.values() if v == "A"
        )
        variant_b_count = sum(
            1 for v in self.ab_test_assignments.values() if v == "B"
        )

        return {
            "variant_a": {
                "models": self.router_config.ab_test_variant_a,
                "request_count": variant_a_count,
                "percentage": (
                    round(100 * variant_a_count / len(self.ab_test_assignments), 1)
                    if self.ab_test_assignments else 0
                ),
            },
            "variant_b": {
                "models": self.router_config.ab_test_variant_b,
                "request_count": variant_b_count,
                "percentage": (
                    round(100 * variant_b_count / len(self.ab_test_assignments), 1)
                    if self.ab_test_assignments else 0
                ),
            },
            "note": "Quality metrics would require additional instrumentation",
        }

"""Core multi-model ensemble logic."""

import asyncio
import hashlib
import json
import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from multi_model_ensemble.config import MultiModelEnsembleConfig

logger = logging.getLogger(__name__)


class VotingStrategy(Enum):
    """Voting strategies for ensemble."""

    MAJORITY = "majority"
    WEIGHTED = "weighted"
    CONFIDENCE = "confidence"
    QUALITY = "quality"
    UNANIMOUS = "unanimous"
    BEST_OF_N = "best_of_n"


@dataclass
class ModelResponse:
    """Response from a single model.

    Attributes:
        model_id: ID of the model
        output: Generated output
        confidence: Confidence score (0-1)
        quality_score: Quality score (0-1)
        latency: Response time in seconds
        cost: Cost of generation
        error: Error message if failed
        metadata: Additional metadata
    """

    model_id: str
    output: str
    confidence: float = 0.0
    quality_score: float = 0.0
    latency: float = 0.0
    cost: float = 0.0
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def success(self) -> bool:
        """Check if response was successful."""
        return self.error is None


@dataclass
class EnsembleResult:
    """Result from ensemble voting.

    Attributes:
        selected_output: The selected output
        selected_model: ID of the model that produced the output
        all_responses: All model responses
        voting_details: Details about the voting process
        agreement_score: How much models agreed (0-1)
        diversity_score: How diverse the outputs were (0-1)
        total_cost: Total cost across all models
        total_latency: Total time taken
        metadata: Additional metadata
    """

    selected_output: str
    selected_model: str
    all_responses: list[ModelResponse]
    voting_details: dict[str, Any]
    agreement_score: float = 0.0
    diversity_score: float = 0.0
    total_cost: float = 0.0
    total_latency: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class MultiModelEnsemble:
    """Multi-model ensemble for combining outputs.

    This class manages multiple models and combines their outputs using
    various voting strategies to improve accuracy and robustness.

    Example:
        >>> from multi_model_ensemble import MultiModelEnsemble, MultiModelEnsembleConfig
        >>>
        >>> config = MultiModelEnsembleConfig(
        ...     model_ids=["model1", "model2", "model3"],
        ...     voting_strategy="majority"
        ... )
        >>> ensemble = MultiModelEnsemble(config)
        >>>
        >>> # Generate with ensemble
        >>> result = await ensemble.generate("What is 2+2?", generate_fn)
        >>> print(result.selected_output)
    """

    def __init__(self, config: MultiModelEnsembleConfig | None = None):
        """Initialize the ensemble.

        Args:
            config: Ensemble configuration. If None, uses default config.
        """
        self.config = config or MultiModelEnsembleConfig(
            model_ids=["model1", "model2"]
        )
        self._cache: dict[str, EnsembleResult] = {}
        self._stats = {
            "total_requests": 0,
            "cache_hits": 0,
            "agreement_scores": [],
            "diversity_scores": [],
            "model_performance": {
                model_id: {"selected": 0, "total": 0}
                for model_id in self.config.model_ids
            },
        }
        logger.info(
            f"Multi-model ensemble initialized with {len(self.config.model_ids)} models"
        )

    async def generate(
        self,
        prompt: str,
        generate_fn: Any,
        **kwargs: Any,
    ) -> EnsembleResult:
        """Generate output using ensemble of models.

        Args:
            prompt: Input prompt
            generate_fn: Function to call for generation
            **kwargs: Additional arguments for generation

        Returns:
            Ensemble result with selected output
        """
        self._stats["total_requests"] += 1

        # Check cache
        if self.config.cache_results:
            cache_key = self._get_cache_key(prompt, kwargs)
            if cache_key in self._cache:
                self._stats["cache_hits"] += 1
                logger.debug("Cache hit for ensemble request")
                return self._cache[cache_key]

        start_time = time.time()

        # Generate from all models
        if self.config.parallel_execution:
            responses = await self._generate_parallel(prompt, generate_fn, **kwargs)
        else:
            responses = await self._generate_sequential(prompt, generate_fn, **kwargs)

        # Check minimum successful models
        successful = [r for r in responses if r.success]
        if len(successful) < self.config.min_successful_models:
            if self.config.enable_fallback and self.config.fallback_model:
                logger.warning(
                    f"Only {len(successful)} models succeeded, using fallback"
                )
                return await self._generate_fallback(prompt, generate_fn, **kwargs)
            else:
                raise RuntimeError(
                    f"Only {len(successful)} models succeeded, "
                    f"need {self.config.min_successful_models}"
                )

        # Apply voting strategy
        result = self._apply_voting_strategy(responses)

        # Calculate metrics
        result.total_latency = time.time() - start_time
        result.total_cost = sum(r.cost for r in responses)
        result.agreement_score = self._calculate_agreement(responses)
        result.diversity_score = self._calculate_diversity(responses)

        # Update stats
        self._stats["agreement_scores"].append(result.agreement_score)
        self._stats["diversity_scores"].append(result.diversity_score)
        self._stats["model_performance"][result.selected_model]["selected"] += 1
        for response in responses:
            self._stats["model_performance"][response.model_id]["total"] += 1

        # Log decision
        if self.config.log_decisions:
            self._log_decision(result)

        # Cache result
        if self.config.cache_results:
            self._cache[cache_key] = result

        return result

    async def _generate_parallel(
        self,
        prompt: str,
        generate_fn: Any,
        **kwargs: Any,
    ) -> list[ModelResponse]:
        """Generate from all models in parallel.

        Args:
            prompt: Input prompt
            generate_fn: Generation function
            **kwargs: Additional arguments

        Returns:
            List of model responses
        """
        tasks = []
        for model_id in self.config.model_ids:
            task = self._generate_single(model_id, prompt, generate_fn, **kwargs)
            tasks.append(task)

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        # Convert exceptions to error responses
        results = []
        for i, response in enumerate(responses):
            if isinstance(response, Exception):
                model_id = self.config.model_ids[i]
                results.append(
                    ModelResponse(
                        model_id=model_id,
                        output="",
                        error=str(response),
                    )
                )
            else:
                results.append(response)

        return results

    async def _generate_sequential(
        self,
        prompt: str,
        generate_fn: Any,
        **kwargs: Any,
    ) -> list[ModelResponse]:
        """Generate from all models sequentially.

        Args:
            prompt: Input prompt
            generate_fn: Generation function
            **kwargs: Additional arguments

        Returns:
            List of model responses
        """
        responses = []
        for model_id in self.config.model_ids:
            try:
                response = await self._generate_single(
                    model_id, prompt, generate_fn, **kwargs
                )
                responses.append(response)
            except Exception as e:
                if self.config.fail_on_any_error:
                    raise
                responses.append(
                    ModelResponse(
                        model_id=model_id,
                        output="",
                        error=str(e),
                    )
                )

        return responses

    async def _generate_single(
        self,
        model_id: str,
        prompt: str,
        generate_fn: Any,
        **kwargs: Any,
    ) -> ModelResponse:
        """Generate from a single model.

        Args:
            model_id: Model ID
            prompt: Input prompt
            generate_fn: Generation function
            **kwargs: Additional arguments

        Returns:
            Model response
        """
        start_time = time.time()

        try:
            # Call generation function with timeout
            output = await asyncio.wait_for(
                generate_fn(prompt, model=model_id, **kwargs),
                timeout=self.config.timeout_per_model,
            )

            latency = time.time() - start_time

            # Calculate confidence (simplified - in production use actual model confidence)
            confidence = 0.8 if len(output) > 10 else 0.5

            # Calculate quality score if enabled
            quality_score = 0.0
            if self.config.enable_quality_scoring and self.config.quality_scorer:
                quality_score = self._score_quality(output)

            # Estimate cost (simplified - in production use actual pricing)
            cost = len(output) * 0.00001

            return ModelResponse(
                model_id=model_id,
                output=output,
                confidence=confidence,
                quality_score=quality_score,
                latency=latency,
                cost=cost,
            )

        except asyncio.TimeoutError:
            return ModelResponse(
                model_id=model_id,
                output="",
                error=f"Timeout after {self.config.timeout_per_model}s",
            )
        except Exception as e:
            return ModelResponse(
                model_id=model_id,
                output="",
                error=str(e),
            )

    async def _generate_fallback(
        self,
        prompt: str,
        generate_fn: Any,
        **kwargs: Any,
    ) -> EnsembleResult:
        """Generate using fallback model.

        Args:
            prompt: Input prompt
            generate_fn: Generation function
            **kwargs: Additional arguments

        Returns:
            Ensemble result from fallback
        """
        if not self.config.fallback_model:
            raise RuntimeError("No fallback model configured")

        response = await self._generate_single(
            self.config.fallback_model, prompt, generate_fn, **kwargs
        )

        if not response.success:
            raise RuntimeError(f"Fallback model failed: {response.error}")

        return EnsembleResult(
            selected_output=response.output,
            selected_model=response.model_id,
            all_responses=[response],
            voting_details={"strategy": "fallback"},
            metadata={"fallback": True},
        )

    def _apply_voting_strategy(
        self, responses: list[ModelResponse]
    ) -> EnsembleResult:
        """Apply voting strategy to select output.

        Args:
            responses: List of model responses

        Returns:
            Ensemble result with selected output
        """
        successful = [r for r in responses if r.success]

        if not successful:
            raise RuntimeError("No successful responses to vote on")

        strategy = VotingStrategy(self.config.voting_strategy)

        if strategy == VotingStrategy.MAJORITY:
            return self._majority_vote(successful, responses)
        elif strategy == VotingStrategy.WEIGHTED:
            return self._weighted_vote(successful, responses)
        elif strategy == VotingStrategy.CONFIDENCE:
            return self._confidence_vote(successful, responses)
        elif strategy == VotingStrategy.QUALITY:
            return self._quality_vote(successful, responses)
        elif strategy == VotingStrategy.UNANIMOUS:
            return self._unanimous_vote(successful, responses)
        elif strategy == VotingStrategy.BEST_OF_N:
            return self._best_of_n_vote(successful, responses)
        else:
            raise ValueError(f"Unknown voting strategy: {strategy}")

    def _majority_vote(
        self, successful: list[ModelResponse], all_responses: list[ModelResponse]
    ) -> EnsembleResult:
        """Simple majority voting.

        Args:
            successful: Successful responses
            all_responses: All responses

        Returns:
            Ensemble result
        """
        # Count occurrences of each output
        output_counts = Counter(r.output for r in successful)
        most_common = output_counts.most_common(1)[0]
        selected_output = most_common[0]
        vote_count = most_common[1]

        # Find the response with this output
        selected_response = next(r for r in successful if r.output == selected_output)

        return EnsembleResult(
            selected_output=selected_output,
            selected_model=selected_response.model_id,
            all_responses=all_responses,
            voting_details={
                "strategy": "majority",
                "votes": vote_count,
                "total": len(successful),
            },
        )

    def _weighted_vote(
        self, successful: list[ModelResponse], all_responses: list[ModelResponse]
    ) -> EnsembleResult:
        """Weighted voting based on model weights.

        Args:
            successful: Successful responses
            all_responses: All responses

        Returns:
            Ensemble result
        """
        # Calculate weighted votes for each output
        output_weights: dict[str, float] = {}
        for response in successful:
            weight = self.config.model_weights.get(response.model_id, 1.0)
            output_weights[response.output] = (
                output_weights.get(response.output, 0.0) + weight
            )

        # Select output with highest weight
        selected_output = max(output_weights, key=output_weights.get)  # type: ignore
        selected_response = next(r for r in successful if r.output == selected_output)

        return EnsembleResult(
            selected_output=selected_output,
            selected_model=selected_response.model_id,
            all_responses=all_responses,
            voting_details={
                "strategy": "weighted",
                "weights": output_weights,
            },
        )

    def _confidence_vote(
        self, successful: list[ModelResponse], all_responses: list[ModelResponse]
    ) -> EnsembleResult:
        """Select based on confidence scores.

        Args:
            successful: Successful responses
            all_responses: All responses

        Returns:
            Ensemble result
        """
        # Filter by minimum confidence if required
        if self.config.require_confidence:
            successful = [
                r for r in successful if r.confidence >= self.config.min_confidence
            ]

        if not successful:
            raise RuntimeError("No responses meet minimum confidence threshold")

        # Select response with highest confidence
        selected_response = max(successful, key=lambda r: r.confidence)

        return EnsembleResult(
            selected_output=selected_response.output,
            selected_model=selected_response.model_id,
            all_responses=all_responses,
            voting_details={
                "strategy": "confidence",
                "confidence": selected_response.confidence,
            },
        )

    def _quality_vote(
        self, successful: list[ModelResponse], all_responses: list[ModelResponse]
    ) -> EnsembleResult:
        """Select based on quality scores.

        Args:
            successful: Successful responses
            all_responses: All responses

        Returns:
            Ensemble result
        """
        # Select response with highest quality score
        selected_response = max(successful, key=lambda r: r.quality_score)

        return EnsembleResult(
            selected_output=selected_response.output,
            selected_model=selected_response.model_id,
            all_responses=all_responses,
            voting_details={
                "strategy": "quality",
                "quality_score": selected_response.quality_score,
            },
        )

    def _unanimous_vote(
        self, successful: list[ModelResponse], all_responses: list[ModelResponse]
    ) -> EnsembleResult:
        """Require all models to agree.

        Args:
            successful: Successful responses
            all_responses: All responses

        Returns:
            Ensemble result
        """
        # Check if all outputs are the same
        outputs = [r.output for r in successful]
        if len(set(outputs)) > 1:
            if self.config.log_disagreements:
                logger.warning(
                    f"Models disagree: {len(set(outputs))} different outputs"
                )
            raise RuntimeError("Models do not unanimously agree")

        selected_output = outputs[0]
        selected_response = successful[0]

        return EnsembleResult(
            selected_output=selected_output,
            selected_model=selected_response.model_id,
            all_responses=all_responses,
            voting_details={
                "strategy": "unanimous",
                "agreement": "complete",
            },
        )

    def _best_of_n_vote(
        self, successful: list[ModelResponse], all_responses: list[ModelResponse]
    ) -> EnsembleResult:
        """Select best output considering multiple factors.

        Args:
            successful: Successful responses
            all_responses: All responses

        Returns:
            Ensemble result
        """
        # Score each response
        scores = []
        for response in successful:
            score = 0.0

            # Add confidence score
            if self.config.confidence_weighted:
                score += response.confidence * 0.4

            # Add quality score
            if self.config.enable_quality_scoring:
                score += response.quality_score * 0.4

            # Subtract cost if cost-aware
            if self.config.cost_aware:
                score -= response.cost * 0.1

            # Add model weight
            weight = self.config.model_weights.get(response.model_id, 1.0)
            score *= weight

            scores.append((response, score))

        # Select response with highest score
        selected_response, best_score = max(scores, key=lambda x: x[1])

        return EnsembleResult(
            selected_output=selected_response.output,
            selected_model=selected_response.model_id,
            all_responses=all_responses,
            voting_details={
                "strategy": "best_of_n",
                "score": best_score,
            },
        )

    def _calculate_agreement(self, responses: list[ModelResponse]) -> float:
        """Calculate agreement score between models.

        Args:
            responses: List of model responses

        Returns:
            Agreement score (0-1)
        """
        successful = [r for r in responses if r.success]
        if len(successful) < 2:
            return 1.0

        # Count unique outputs
        unique_outputs = len(set(r.output for r in successful))

        # Agreement is inverse of diversity
        return 1.0 - (unique_outputs - 1) / len(successful)

    def _calculate_diversity(self, responses: list[ModelResponse]) -> float:
        """Calculate diversity score between outputs.

        Args:
            responses: List of model responses

        Returns:
            Diversity score (0-1)
        """
        successful = [r for r in responses if r.success]
        if len(successful) < 2:
            return 0.0

        # Simple diversity: ratio of unique outputs
        unique_outputs = len(set(r.output for r in successful))
        return unique_outputs / len(successful)

    def _score_quality(self, output: str) -> float:
        """Score output quality (simplified).

        Args:
            output: Generated output

        Returns:
            Quality score (0-1)
        """
        # Simplified quality scoring
        # In production, use actual quality scorer
        score = 0.5

        # Longer outputs score higher (up to a point)
        if len(output) > 50:
            score += 0.2
        if len(output) > 200:
            score += 0.2

        # Penalize very short outputs
        if len(output) < 10:
            score -= 0.3

        return max(0.0, min(1.0, score))

    def _get_cache_key(self, prompt: str, kwargs: dict[str, Any]) -> str:
        """Generate cache key for request.

        Args:
            prompt: Input prompt
            kwargs: Additional arguments

        Returns:
            Cache key
        """
        key_data = {
            "prompt": prompt,
            "models": sorted(self.config.model_ids),
            "strategy": self.config.voting_strategy,
            **kwargs,
        }
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.sha256(key_str.encode()).hexdigest()

    def _log_decision(self, result: EnsembleResult) -> None:
        """Log ensemble decision.

        Args:
            result: Ensemble result
        """
        if self.config.log_details:
            logger.info(
                f"Ensemble decision:\n"
                f"  Selected: {result.selected_model}\n"
                f"  Agreement: {result.agreement_score:.2f}\n"
                f"  Diversity: {result.diversity_score:.2f}\n"
                f"  Cost: ${result.total_cost:.4f}\n"
                f"  Latency: {result.total_latency:.2f}s"
            )
        else:
            logger.debug(
                f"Ensemble selected {result.selected_model} "
                f"(agreement: {result.agreement_score:.2f})"
            )

        # Log disagreements
        if self.config.log_disagreements and result.agreement_score < 0.8:
            outputs = [r.output[:50] for r in result.all_responses if r.success]
            logger.warning(f"Low agreement ({result.agreement_score:.2f}): {outputs}")

    def get_stats(self) -> dict[str, Any]:
        """Get ensemble statistics.

        Returns:
            Dictionary of statistics
        """
        stats = {
            "total_requests": self._stats["total_requests"],
            "cache_hits": self._stats["cache_hits"],
            "cache_hit_rate": (
                self._stats["cache_hits"] / self._stats["total_requests"]
                if self._stats["total_requests"] > 0
                else 0.0
            ),
        }

        # Agreement stats
        if self._stats["agreement_scores"]:
            stats["avg_agreement"] = sum(self._stats["agreement_scores"]) / len(
                self._stats["agreement_scores"]
            )
            stats["min_agreement"] = min(self._stats["agreement_scores"])
            stats["max_agreement"] = max(self._stats["agreement_scores"])

        # Diversity stats
        if self._stats["diversity_scores"]:
            stats["avg_diversity"] = sum(self._stats["diversity_scores"]) / len(
                self._stats["diversity_scores"]
            )

        # Model performance
        stats["model_performance"] = {}
        for model_id, perf in self._stats["model_performance"].items():
            if perf["total"] > 0:
                stats["model_performance"][model_id] = {
                    "selected": perf["selected"],
                    "total": perf["total"],
                    "selection_rate": perf["selected"] / perf["total"],
                }

        return stats

    def reset(self) -> None:
        """Reset ensemble statistics."""
        self._cache.clear()
        self._stats = {
            "total_requests": 0,
            "cache_hits": 0,
            "agreement_scores": [],
            "diversity_scores": [],
            "model_performance": {
                model_id: {"selected": 0, "total": 0}
                for model_id in self.config.model_ids
            },
        }
        logger.info("Ensemble statistics reset")

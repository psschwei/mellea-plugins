"""Core A/B testing framework logic."""

import csv
import hashlib
import json
import logging
import random
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from ab_testing_framework.config import ABTestConfig, TrafficSplitStrategy

logger = logging.getLogger(__name__)


@dataclass
class TestResult:
    """Result from a single A/B test trial.

    Attributes:
        variant: Which variant was used (A or B)
        model_id: Model identifier
        latency: Request latency in seconds
        cost: Estimated cost
        quality_score: Optional quality score (0-1)
        user_feedback: Optional user feedback score
        timestamp: When the test was run
        input_hash: Hash of input for deterministic assignment
        metadata: Additional metadata
    """

    variant: Literal["A", "B"]
    model_id: str
    latency: float
    cost: float = 0.0
    quality_score: float | None = None
    user_feedback: float | None = None
    timestamp: float = field(default_factory=time.time)
    input_hash: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ABTest:
    """A/B test definition.

    Attributes:
        name: Test name
        variant_a_model: Model for variant A
        variant_b_model: Model for variant B
        start_time: When test started
        results_a: Results for variant A
        results_b: Results for variant B
        current_a_weight: Current traffic weight for A
        current_b_weight: Current traffic weight for B
        winner: Winner if determined
        winner_confidence: Confidence in winner
    """

    name: str
    variant_a_model: str
    variant_b_model: str
    start_time: float = field(default_factory=time.time)
    results_a: list[TestResult] = field(default_factory=list)
    results_b: list[TestResult] = field(default_factory=list)
    current_a_weight: float = 0.5
    current_b_weight: float = 0.5
    winner: Literal["A", "B"] | None = None
    winner_confidence: float | None = None


class ABTestFramework:
    """Framework for running A/B tests on LLM models.

    This class manages A/B tests, handles traffic splitting, tracks metrics,
    performs statistical analysis, and determines winners.

    Example:
        >>> from ab_testing_framework import ABTestFramework, ABTestConfig
        >>>
        >>> config = ABTestConfig(
        ...     test_name="gpt4_vs_claude",
        ...     variant_a_model="gpt-4",
        ...     variant_b_model="claude-3",
        ...     traffic_split_strategy=TrafficSplitStrategy.EQUAL
        ... )
        >>> framework = ABTestFramework(config)
        >>>
        >>> # Assign variant
        >>> variant, model = framework.assign_variant("user_input")
        >>>
        >>> # Record result
        >>> framework.record_result(
        ...     variant=variant,
        ...     model_id=model,
        ...     latency=1.5,
        ...     cost=0.01
        ... )
        >>>
        >>> # Get results
        >>> results = framework.get_results()
        >>> print(results)
    """

    def __init__(self, config: ABTestConfig | None = None):
        """Initialize the A/B testing framework.

        Args:
            config: A/B test configuration. If None, uses default config.
        """
        self.config = config or ABTestConfig(
            variant_a_model="model_a", variant_b_model="model_b"
        )
        self.test = ABTest(
            name=self.config.test_name,
            variant_a_model=self.config.variant_a_model,
            variant_b_model=self.config.variant_b_model,
            current_a_weight=self.config.variant_a_weight,
            current_b_weight=self.config.variant_b_weight,
        )
        self._last_export_time = time.time()
        self._last_rollout_time = time.time()
        logger.info(f"A/B test '{self.config.test_name}' initialized")

    def assign_variant(
        self, input_text: str | None = None
    ) -> tuple[Literal["A", "B"], str]:
        """Assign a variant for this request.

        Args:
            input_text: Optional input text for deterministic assignment

        Returns:
            Tuple of (variant, model_id)
        """
        if not self.config.enabled:
            return "A", self.config.variant_a_model

        # Check for gradual rollout
        if self.config.traffic_split_strategy == TrafficSplitStrategy.GRADUAL_ROLLOUT:
            self._update_gradual_rollout()

        # Deterministic assignment based on input hash
        if self.config.deterministic_assignment and input_text:
            input_hash = hashlib.md5(input_text.encode()).hexdigest()
            hash_value = int(input_hash[:8], 16) / 0xFFFFFFFF
            if hash_value < self.test.current_a_weight:
                variant = "A"
                model = self.config.variant_a_model
            else:
                variant = "B"
                model = self.config.variant_b_model
        else:
            # Random assignment based on weights
            if random.random() < self.test.current_a_weight:
                variant = "A"
                model = self.config.variant_a_model
            else:
                variant = "B"
                model = self.config.variant_b_model

        if self.config.log_variant_assignments:
            logger.debug(f"Assigned variant {variant} (model: {model})")

        return variant, model

    def record_result(
        self,
        variant: Literal["A", "B"],
        model_id: str,
        latency: float,
        cost: float = 0.0,
        quality_score: float | None = None,
        user_feedback: float | None = None,
        input_text: str | None = None,
        **metadata: Any,
    ) -> None:
        """Record a test result.

        Args:
            variant: Which variant was used
            model_id: Model identifier
            latency: Request latency in seconds
            cost: Estimated cost
            quality_score: Optional quality score (0-1)
            user_feedback: Optional user feedback score
            input_text: Optional input text for hash
            **metadata: Additional metadata
        """
        if not self.config.enabled:
            return

        # Create result
        input_hash = None
        if input_text and self.config.deterministic_assignment:
            input_hash = hashlib.md5(input_text.encode()).hexdigest()

        result = TestResult(
            variant=variant,
            model_id=model_id,
            latency=latency,
            cost=cost,
            quality_score=quality_score,
            user_feedback=user_feedback,
            input_hash=input_hash,
            metadata=metadata,
        )

        # Store result
        if variant == "A":
            self.test.results_a.append(result)
        else:
            self.test.results_b.append(result)

        # Check for auto winner selection
        if self.config.auto_winner_selection:
            self._check_winner()

        # Auto-export if configured
        if self.config.export_interval > 0:
            if time.time() - self._last_export_time >= self.config.export_interval:
                self._auto_export()

    def _update_gradual_rollout(self) -> None:
        """Update traffic weights for gradual rollout."""
        hours_elapsed = (time.time() - self._last_rollout_time) / 3600

        if hours_elapsed >= self.config.gradual_rollout_interval:
            # Increase B weight, decrease A weight
            new_b_weight = min(
                1.0, self.test.current_b_weight + self.config.gradual_rollout_increment
            )
            new_a_weight = 1.0 - new_b_weight

            if new_b_weight != self.test.current_b_weight:
                logger.info(
                    f"Gradual rollout: updating weights to A={new_a_weight:.2f}, "
                    f"B={new_b_weight:.2f}"
                )
                self.test.current_a_weight = new_a_weight
                self.test.current_b_weight = new_b_weight
                self._last_rollout_time = time.time()

    def _check_winner(self) -> None:
        """Check if we can determine a winner."""
        n_a = len(self.test.results_a)
        n_b = len(self.test.results_b)

        if n_a < self.config.min_sample_size or n_b < self.config.min_sample_size:
            return

        # Perform statistical test on primary metric (latency)
        p_value = self._calculate_p_value()

        if p_value < self.config.winner_selection_threshold:
            # Determine winner based on latency
            avg_latency_a = sum(r.latency for r in self.test.results_a) / n_a
            avg_latency_b = sum(r.latency for r in self.test.results_b) / n_b

            if avg_latency_a < avg_latency_b:
                self.test.winner = "A"
            else:
                self.test.winner = "B"

            self.test.winner_confidence = 1.0 - p_value

            logger.info(
                f"Winner determined: Variant {self.test.winner} "
                f"(confidence: {self.test.winner_confidence:.3f})"
            )

    def _calculate_p_value(self) -> float:
        """Calculate p-value using t-test (simplified).

        Returns:
            P-value for the test
        """
        # Simplified t-test implementation
        # In production, use scipy.stats.ttest_ind

        latencies_a = [r.latency for r in self.test.results_a]
        latencies_b = [r.latency for r in self.test.results_b]

        n_a = len(latencies_a)
        n_b = len(latencies_b)

        if n_a < 2 or n_b < 2:
            return 1.0

        mean_a = sum(latencies_a) / n_a
        mean_b = sum(latencies_b) / n_b

        var_a = sum((x - mean_a) ** 2 for x in latencies_a) / (n_a - 1)
        var_b = sum((x - mean_b) ** 2 for x in latencies_b) / (n_b - 1)

        # Pooled standard error
        se = ((var_a / n_a) + (var_b / n_b)) ** 0.5

        if se == 0:
            return 1.0

        # T-statistic
        t_stat = abs(mean_a - mean_b) / se

        # Simplified p-value approximation
        # For proper implementation, use scipy.stats.t.sf
        if t_stat > 2.0:
            return 0.05
        elif t_stat > 1.5:
            return 0.15
        else:
            return 0.5

    def get_results(self) -> dict[str, Any]:
        """Get test results summary.

        Returns:
            Dictionary with test results
        """
        n_a = len(self.test.results_a)
        n_b = len(self.test.results_b)

        results = {
            "test_name": self.test.name,
            "variant_a_model": self.test.variant_a_model,
            "variant_b_model": self.test.variant_b_model,
            "start_time": datetime.fromtimestamp(self.test.start_time).isoformat(),
            "duration_hours": (time.time() - self.test.start_time) / 3600,
            "sample_sizes": {"A": n_a, "B": n_b},
            "current_weights": {
                "A": self.test.current_a_weight,
                "B": self.test.current_b_weight,
            },
        }

        # Latency comparison
        if n_a > 0 and n_b > 0:
            avg_latency_a = sum(r.latency for r in self.test.results_a) / n_a
            avg_latency_b = sum(r.latency for r in self.test.results_b) / n_b

            results["latency"] = {
                "A": {"mean": round(avg_latency_a, 3), "samples": n_a},
                "B": {"mean": round(avg_latency_b, 3), "samples": n_b},
                "difference": round(avg_latency_b - avg_latency_a, 3),
                "percent_change": round(
                    ((avg_latency_b - avg_latency_a) / avg_latency_a) * 100, 1
                )
                if avg_latency_a > 0
                else 0,
            }

        # Cost comparison
        if self.config.track_cost_comparison and n_a > 0 and n_b > 0:
            avg_cost_a = sum(r.cost for r in self.test.results_a) / n_a
            avg_cost_b = sum(r.cost for r in self.test.results_b) / n_b

            results["cost"] = {
                "A": {"mean": round(avg_cost_a, 6), "samples": n_a},
                "B": {"mean": round(avg_cost_b, 6), "samples": n_b},
                "difference": round(avg_cost_b - avg_cost_a, 6),
                "percent_change": round(
                    ((avg_cost_b - avg_cost_a) / avg_cost_a) * 100, 1
                )
                if avg_cost_a > 0
                else 0,
            }

        # Quality scores
        if self.config.track_quality_metrics:
            quality_a = [r.quality_score for r in self.test.results_a if r.quality_score]
            quality_b = [r.quality_score for r in self.test.results_b if r.quality_score]

            if quality_a and quality_b:
                results["quality"] = {
                    "A": {
                        "mean": round(sum(quality_a) / len(quality_a), 3),
                        "samples": len(quality_a),
                    },
                    "B": {
                        "mean": round(sum(quality_b) / len(quality_b), 3),
                        "samples": len(quality_b),
                    },
                }

        # User feedback
        if self.config.track_user_feedback:
            feedback_a = [
                r.user_feedback for r in self.test.results_a if r.user_feedback
            ]
            feedback_b = [
                r.user_feedback for r in self.test.results_b if r.user_feedback
            ]

            if feedback_a and feedback_b:
                results["user_feedback"] = {
                    "A": {
                        "mean": round(sum(feedback_a) / len(feedback_a), 3),
                        "samples": len(feedback_a),
                    },
                    "B": {
                        "mean": round(sum(feedback_b) / len(feedback_b), 3),
                        "samples": len(feedback_b),
                    },
                }

        # Winner
        if self.test.winner:
            results["winner"] = {
                "variant": self.test.winner,
                "confidence": round(self.test.winner_confidence or 0, 3),
            }

        # Statistical significance
        p_value = self._calculate_p_value()
        results["statistical_significance"] = {
            "p_value": round(p_value, 4),
            "significant": p_value < self.config.winner_selection_threshold,
            "confidence_level": self.config.confidence_level,
        }

        return results

    def export_results(self, format: str | None = None) -> str:
        """Export test results.

        Args:
            format: Export format (json, csv, text). If None, uses config.

        Returns:
            Formatted results string
        """
        format = format or self.config.export_format

        if format == "json":
            return self._export_json()
        elif format == "csv":
            return self._export_csv()
        else:  # text
            return self._export_text()

    def _export_json(self) -> str:
        """Export results as JSON.

        Returns:
            JSON formatted results
        """
        return json.dumps(self.get_results(), indent=2)

    def _export_csv(self) -> str:
        """Export results as CSV.

        Returns:
            CSV formatted results
        """
        lines = []
        lines.append("variant,model_id,latency,cost,quality_score,timestamp")

        for result in self.test.results_a:
            lines.append(
                f"A,{result.model_id},{result.latency},{result.cost},"
                f"{result.quality_score or ''},{result.timestamp}"
            )

        for result in self.test.results_b:
            lines.append(
                f"B,{result.model_id},{result.latency},{result.cost},"
                f"{result.quality_score or ''},{result.timestamp}"
            )

        return "\n".join(lines)

    def _export_text(self) -> str:
        """Export results as text.

        Returns:
            Text formatted results
        """
        results = self.get_results()
        lines = [f"A/B Test Results: {results['test_name']}", "=" * 60, ""]

        lines.append(f"Variant A: {results['variant_a_model']}")
        lines.append(f"Variant B: {results['variant_b_model']}")
        lines.append(f"Duration: {results['duration_hours']:.1f} hours")
        lines.append(
            f"Sample Sizes: A={results['sample_sizes']['A']}, "
            f"B={results['sample_sizes']['B']}"
        )
        lines.append("")

        # Latency
        if "latency" in results:
            lat = results["latency"]
            lines.append("Latency Comparison:")
            lines.append(f"  Variant A: {lat['A']['mean']:.3f}s")
            lines.append(f"  Variant B: {lat['B']['mean']:.3f}s")
            lines.append(
                f"  Difference: {lat['difference']:.3f}s ({lat['percent_change']:+.1f}%)"
            )
            lines.append("")

        # Cost
        if "cost" in results:
            cost = results["cost"]
            lines.append("Cost Comparison:")
            lines.append(f"  Variant A: ${cost['A']['mean']:.6f}")
            lines.append(f"  Variant B: ${cost['B']['mean']:.6f}")
            lines.append(
                f"  Difference: ${cost['difference']:.6f} ({cost['percent_change']:+.1f}%)"
            )
            lines.append("")

        # Statistical significance
        if "statistical_significance" in results:
            sig = results["statistical_significance"]
            lines.append("Statistical Significance:")
            lines.append(f"  P-value: {sig['p_value']:.4f}")
            lines.append(
                f"  Significant: {'Yes' if sig['significant'] else 'No'} "
                f"(α={sig['confidence_level']})"
            )
            lines.append("")

        # Winner
        if "winner" in results:
            winner = results["winner"]
            lines.append(
                f"Winner: Variant {winner['variant']} "
                f"(confidence: {winner['confidence']:.1%})"
            )

        return "\n".join(lines)

    def _auto_export(self) -> None:
        """Automatically export results."""
        results = self.export_results()
        logger.info(f"Auto-exported A/B test results:\n{results}")
        self._last_export_time = time.time()

    def reset(self) -> None:
        """Reset test data."""
        self.test = ABTest(
            name=self.config.test_name,
            variant_a_model=self.config.variant_a_model,
            variant_b_model=self.config.variant_b_model,
            current_a_weight=self.config.variant_a_weight,
            current_b_weight=self.config.variant_b_weight,
        )
        self._last_export_time = time.time()
        self._last_rollout_time = time.time()
        logger.info(f"A/B test '{self.config.test_name}' reset")

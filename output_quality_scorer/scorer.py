"""Core output quality scoring logic."""

import csv
import json
import logging
import re
import time
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Any

from output_quality_scorer.config import OutputQualityScorerConfig, ScoringMethod

logger = logging.getLogger(__name__)


@dataclass
class QualityScore:
    """Quality score for a response.

    Attributes:
        overall_score: Overall quality score (0-1)
        relevance_score: Relevance score (0-1)
        coherence_score: Coherence score (0-1)
        accuracy_score: Accuracy score (0-1)
        user_feedback_score: Optional user feedback score (0-1)
        heuristic_scores: Individual heuristic check scores
        is_low_quality: Whether score is below threshold
        reasons: Reasons for low quality
        timestamp: When the score was calculated
        metadata: Additional metadata
    """

    overall_score: float
    relevance_score: float | None = None
    coherence_score: float | None = None
    accuracy_score: float | None = None
    user_feedback_score: float | None = None
    heuristic_scores: dict[str, float] = field(default_factory=dict)
    is_low_quality: bool = False
    reasons: list[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


class OutputQualityScorer:
    """Scorer for rating LLM output quality.

    This class implements multiple scoring methods including heuristic checks,
    LLM-as-judge evaluation, and user feedback integration.

    Example:
        >>> from output_quality_scorer import OutputQualityScorer, OutputQualityScorerConfig
        >>>
        >>> config = OutputQualityScorerConfig(
        ...     scoring_method=ScoringMethod.HEURISTIC,
        ...     min_quality_threshold=0.5
        ... )
        >>> scorer = OutputQualityScorer(config)
        >>>
        >>> # Score a response
        >>> score = scorer.score(
        ...     response="Paris is the capital of France.",
        ...     prompt="What is the capital of France?"
        ... )
        >>> print(f"Quality: {score.overall_score:.2f}")
    """

    def __init__(self, config: OutputQualityScorerConfig | None = None):
        """Initialize the quality scorer.

        Args:
            config: Quality scorer configuration. If None, uses default config.
        """
        self.config = config or OutputQualityScorerConfig()
        self.scores: deque[QualityScore] = deque(
            maxlen=self.config.trend_window_size
        )
        self._low_quality_count = 0
        self._total_scores = 0
        self._last_report_time = time.time()
        logger.info("Output quality scorer initialized")

    def score(
        self,
        response: str,
        prompt: str | None = None,
        context: str | None = None,
        user_feedback: float | None = None,
        **metadata: Any,
    ) -> QualityScore:
        """Score the quality of a response.

        Args:
            response: The response to score
            prompt: Optional prompt for relevance checking
            context: Optional context for accuracy checking
            user_feedback: Optional user feedback score (0-1)
            **metadata: Additional metadata

        Returns:
            QualityScore with detailed scoring
        """
        if not self.config.enabled:
            return QualityScore(overall_score=1.0)

        self._total_scores += 1

        # Perform scoring based on method
        if self.config.scoring_method == ScoringMethod.HEURISTIC:
            score = self._score_heuristic(response, prompt, context)
        elif self.config.scoring_method == ScoringMethod.LLM_JUDGE:
            score = self._score_llm_judge(response, prompt, context)
        elif self.config.scoring_method == ScoringMethod.HYBRID:
            heuristic_score = self._score_heuristic(response, prompt, context)
            llm_score = self._score_llm_judge(response, prompt, context)
            score = self._combine_scores(heuristic_score, llm_score)
        else:  # USER_FEEDBACK
            score = QualityScore(
                overall_score=user_feedback or 0.5,
                user_feedback_score=user_feedback,
            )

        # Incorporate user feedback if available
        if user_feedback is not None and self.config.user_feedback_enabled:
            score.user_feedback_score = user_feedback
            # Blend with existing score
            score.overall_score = (
                score.overall_score * (1 - self.config.feedback_weight)
                + user_feedback * self.config.feedback_weight
            )

        # Check if low quality
        score.is_low_quality = score.overall_score < self.config.min_quality_threshold
        if score.is_low_quality:
            self._low_quality_count += 1

        # Add metadata
        score.metadata = metadata

        # Store score
        self.scores.append(score)

        # Log if configured
        if self.config.log_scores:
            self._log_score(response, score)

        # Auto-report if configured
        if self.config.auto_report_interval > 0:
            if time.time() - self._last_report_time >= self.config.auto_report_interval:
                self._auto_report()

        return score

    def _score_heuristic(
        self, response: str, prompt: str | None, context: str | None
    ) -> QualityScore:
        """Score using heuristic checks.

        Args:
            response: The response to score
            prompt: Optional prompt
            context: Optional context

        Returns:
            QualityScore based on heuristics
        """
        heuristic_scores = {}
        reasons = []

        # Length check
        if "length" in self.config.heuristic_checks:
            length_score = self._check_length(response)
            heuristic_scores["length"] = length_score
            if length_score < 0.5:
                reasons.append(
                    f"Response length ({len(response)}) outside acceptable range"
                )

        # Completeness check
        if "completeness" in self.config.heuristic_checks and self.config.check_completeness:
            completeness_score = self._check_completeness(response)
            heuristic_scores["completeness"] = completeness_score
            if completeness_score < 0.5:
                reasons.append("Response appears incomplete")

        # Formatting check
        if "formatting" in self.config.heuristic_checks and self.config.check_formatting:
            formatting_score = self._check_formatting(response)
            heuristic_scores["formatting"] = formatting_score
            if formatting_score < 0.5:
                reasons.append("Poor formatting detected")

        # Grammar check
        if "grammar" in self.config.heuristic_checks and self.config.check_grammar:
            grammar_score = self._check_grammar(response)
            heuristic_scores["grammar"] = grammar_score
            if grammar_score < 0.5:
                reasons.append("Grammar issues detected")

        # Repetition check
        if "repetition" in self.config.heuristic_checks and self.config.penalize_repetition:
            repetition_score = self._check_repetition(response)
            heuristic_scores["repetition"] = repetition_score
            if repetition_score < 0.5:
                reasons.append("Excessive repetition detected")

        # Relevance check (if prompt provided)
        relevance_score = None
        if prompt:
            relevance_score = self._check_relevance(response, prompt)
            heuristic_scores["relevance"] = relevance_score
            if relevance_score < 0.5:
                reasons.append("Low relevance to prompt")

        # Coherence check
        coherence_score = self._check_coherence(response)
        heuristic_scores["coherence"] = coherence_score
        if coherence_score < 0.5:
            reasons.append("Low coherence")

        # Calculate overall score
        overall_score = sum(heuristic_scores.values()) / len(heuristic_scores)

        return QualityScore(
            overall_score=overall_score,
            relevance_score=relevance_score,
            coherence_score=coherence_score,
            heuristic_scores=heuristic_scores,
            reasons=reasons,
        )

    def _score_llm_judge(
        self, response: str, prompt: str | None, context: str | None
    ) -> QualityScore:
        """Score using LLM as judge.

        Args:
            response: The response to score
            prompt: Optional prompt
            context: Optional context

        Returns:
            QualityScore from LLM judge
        """
        # Placeholder for LLM judge implementation
        # In production, this would call the LLM judge model
        logger.debug(f"LLM judge scoring with model: {self.config.llm_judge_model}")

        # Simulate LLM judge scores
        relevance_score = 0.8
        coherence_score = 0.85
        accuracy_score = 0.75

        overall_score = (
            relevance_score * self.config.relevance_weight
            + coherence_score * self.config.coherence_weight
            + accuracy_score * self.config.accuracy_weight
        )

        return QualityScore(
            overall_score=overall_score,
            relevance_score=relevance_score,
            coherence_score=coherence_score,
            accuracy_score=accuracy_score,
        )

    def _combine_scores(
        self, heuristic_score: QualityScore, llm_score: QualityScore
    ) -> QualityScore:
        """Combine heuristic and LLM judge scores.

        Args:
            heuristic_score: Score from heuristics
            llm_score: Score from LLM judge

        Returns:
            Combined QualityScore
        """
        # Average the scores
        overall_score = (heuristic_score.overall_score + llm_score.overall_score) / 2

        return QualityScore(
            overall_score=overall_score,
            relevance_score=(
                (heuristic_score.relevance_score or 0) + (llm_score.relevance_score or 0)
            )
            / 2,
            coherence_score=(
                (heuristic_score.coherence_score or 0) + (llm_score.coherence_score or 0)
            )
            / 2,
            accuracy_score=llm_score.accuracy_score,
            heuristic_scores=heuristic_score.heuristic_scores,
            reasons=heuristic_score.reasons,
        )

    def _check_length(self, response: str) -> float:
        """Check if response length is appropriate.

        Args:
            response: The response to check

        Returns:
            Length score (0-1)
        """
        length = len(response)

        if length < self.config.min_length:
            return 0.0
        elif length > self.config.max_length:
            return 0.5
        else:
            # Optimal range
            return 1.0

    def _check_completeness(self, response: str) -> float:
        """Check if response appears complete.

        Args:
            response: The response to check

        Returns:
            Completeness score (0-1)
        """
        # Check for incomplete sentences
        if not response.strip():
            return 0.0

        # Check if ends with proper punctuation
        if response.strip()[-1] not in ".!?":
            return 0.5

        # Check for truncation indicators
        truncation_indicators = ["...", "[truncated]", "[cut off]"]
        for indicator in truncation_indicators:
            if indicator in response.lower():
                return 0.3

        return 1.0

    def _check_formatting(self, response: str) -> float:
        """Check response formatting quality.

        Args:
            response: The response to check

        Returns:
            Formatting score (0-1)
        """
        score = 1.0

        # Check for excessive whitespace
        if "  " in response or "\n\n\n" in response:
            score -= 0.2

        # Check for proper capitalization
        sentences = response.split(". ")
        uncapitalized = sum(
            1 for s in sentences if s and not s[0].isupper()
        )
        if uncapitalized > len(sentences) * 0.3:
            score -= 0.3

        return max(0.0, score)

    def _check_grammar(self, response: str) -> float:
        """Check basic grammar.

        Args:
            response: The response to check

        Returns:
            Grammar score (0-1)
        """
        # Simplified grammar check
        # In production, use a proper grammar checker
        score = 1.0

        # Check for common errors
        common_errors = [
            r"\bi is\b",  # "i is" instead of "I am"
            r"\byour\b.*\byour\b",  # Repeated "your"
            r"\bthe the\b",  # Repeated "the"
        ]

        for pattern in common_errors:
            if re.search(pattern, response, re.IGNORECASE):
                score -= 0.2

        return max(0.0, score)

    def _check_repetition(self, response: str) -> float:
        """Check for excessive repetition.

        Args:
            response: The response to check

        Returns:
            Repetition score (0-1, higher is better)
        """
        words = response.lower().split()
        if len(words) < 10:
            return 1.0

        # Count word frequencies
        word_counts = Counter(words)

        # Calculate repetition ratio
        unique_words = len(word_counts)
        total_words = len(words)
        repetition_ratio = 1 - (unique_words / total_words)

        if repetition_ratio > self.config.repetition_threshold:
            return 0.3
        else:
            return 1.0 - repetition_ratio

    def _check_relevance(self, response: str, prompt: str) -> float:
        """Check relevance to prompt.

        Args:
            response: The response to check
            prompt: The prompt

        Returns:
            Relevance score (0-1)
        """
        # Simplified relevance check using word overlap
        prompt_words = set(prompt.lower().split())
        response_words = set(response.lower().split())

        # Remove common stop words
        stop_words = {"the", "a", "an", "is", "are", "was", "were", "in", "on", "at"}
        prompt_words -= stop_words
        response_words -= stop_words

        if not prompt_words:
            return 1.0

        # Calculate overlap
        overlap = len(prompt_words & response_words)
        relevance = overlap / len(prompt_words)

        return min(1.0, relevance)

    def _check_coherence(self, response: str) -> float:
        """Check response coherence.

        Args:
            response: The response to check

        Returns:
            Coherence score (0-1)
        """
        # Simplified coherence check
        sentences = response.split(". ")
        if len(sentences) < 2:
            return 1.0

        # Check for transition words
        transition_words = [
            "however",
            "therefore",
            "furthermore",
            "moreover",
            "additionally",
            "consequently",
            "thus",
            "hence",
        ]

        has_transitions = any(
            word in response.lower() for word in transition_words
        )

        # Check sentence length variation
        lengths = [len(s.split()) for s in sentences if s]
        if lengths:
            avg_length = sum(lengths) / len(lengths)
            variance = sum((l - avg_length) ** 2 for l in lengths) / len(lengths)
            has_variation = variance > 10

            if has_transitions and has_variation:
                return 1.0
            elif has_transitions or has_variation:
                return 0.7
            else:
                return 0.5
        else:
            return 0.5

    def _log_score(self, response: str, score: QualityScore) -> None:
        """Log a quality score.

        Args:
            response: The response that was scored
            score: The quality score
        """
        if self.config.log_details:
            logger.info(
                f"Quality score: {score.overall_score:.2f}\n"
                f"Response: {response[:100]}...\n"
                f"Relevance: {score.relevance_score}\n"
                f"Coherence: {score.coherence_score}\n"
                f"Heuristics: {score.heuristic_scores}\n"
                f"Reasons: {', '.join(score.reasons)}"
            )
        else:
            if score.is_low_quality:
                logger.warning(
                    f"Low quality response (score: {score.overall_score:.2f}): "
                    f"{', '.join(score.reasons)}"
                )
            else:
                logger.debug(f"Quality score: {score.overall_score:.2f}")

    def get_stats(self) -> dict[str, Any]:
        """Get scoring statistics.

        Returns:
            Dictionary of statistics
        """
        if not self.scores:
            return {
                "total_scores": 0,
                "low_quality_count": 0,
                "low_quality_rate": 0.0,
                "average_score": 0.0,
            }

        avg_score = sum(s.overall_score for s in self.scores) / len(self.scores)
        low_quality_rate = self._low_quality_count / self._total_scores

        return {
            "total_scores": self._total_scores,
            "low_quality_count": self._low_quality_count,
            "low_quality_rate": round(low_quality_rate, 3),
            "average_score": round(avg_score, 3),
            "recent_scores": len(self.scores),
        }

    def get_quality_trend(self) -> list[float]:
        """Get recent quality trend.

        Returns:
            List of recent quality scores
        """
        return [s.overall_score for s in self.scores]

    def export_results(self, format: str | None = None) -> str:
        """Export scoring results.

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
        stats = self.get_stats()
        stats["quality_trend"] = self.get_quality_trend()
        return json.dumps(stats, indent=2)

    def _export_csv(self) -> str:
        """Export results as CSV.

        Returns:
            CSV formatted results
        """
        lines = []
        lines.append("timestamp,overall_score,relevance,coherence,is_low_quality")

        for score in self.scores:
            lines.append(
                f"{score.timestamp},{score.overall_score},"
                f"{score.relevance_score or ''},"
                f"{score.coherence_score or ''},"
                f"{score.is_low_quality}"
            )

        return "\n".join(lines)

    def _export_text(self) -> str:
        """Export results as text.

        Returns:
            Text formatted results
        """
        stats = self.get_stats()
        lines = [
            "Output Quality Scoring Statistics",
            "=" * 50,
            f"Total Scores: {stats['total_scores']}",
            f"Low Quality Count: {stats['low_quality_count']}",
            f"Low Quality Rate: {stats['low_quality_rate']:.1%}",
            f"Average Score: {stats['average_score']:.3f}",
        ]

        if self.scores:
            recent_avg = sum(s.overall_score for s in list(self.scores)[-10:]) / min(
                10, len(self.scores)
            )
            lines.append(f"Recent Average (last 10): {recent_avg:.3f}")

        return "\n".join(lines)

    def _auto_report(self) -> None:
        """Generate and log automatic report."""
        report = self.export_results()
        logger.info(f"Auto-generated quality report:\n{report}")
        self._last_report_time = time.time()

    def reset(self) -> None:
        """Reset scoring statistics."""
        self.scores.clear()
        self._low_quality_count = 0
        self._total_scores = 0
        self._last_report_time = time.time()
        logger.info("Quality scorer statistics reset")

"""Core hallucination detection logic."""

import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from hallucination_detector.config import HallucinationDetectorConfig

logger = logging.getLogger(__name__)


@dataclass
class HallucinationResult:
    """Result from hallucination detection.

    Attributes:
        is_hallucination: Whether hallucination was detected
        confidence: Confidence in the detection (0-1)
        reasons: List of reasons for flagging
        consistency_score: Consistency score from multiple samples
        uncertainty_score: Uncertainty score based on language
        contradiction_detected: Whether contradictions were found
        unsupported_claims: List of unsupported claims
        requires_human_review: Whether human review is recommended
        metadata: Additional metadata
    """

    is_hallucination: bool
    confidence: float
    reasons: list[str] = field(default_factory=list)
    consistency_score: float | None = None
    uncertainty_score: float | None = None
    contradiction_detected: bool = False
    unsupported_claims: list[str] = field(default_factory=list)
    requires_human_review: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


class HallucinationDetector:
    """Detector for identifying potential hallucinations in LLM outputs.

    This class implements multiple detection strategies including consistency
    checking, confidence scoring, uncertainty quantification, and citation
    validation.

    Example:
        >>> from hallucination_detector import HallucinationDetector, HallucinationDetectorConfig
        >>>
        >>> config = HallucinationDetectorConfig(
        ...     consistency_checking=True,
        ...     confidence_threshold=0.5
        ... )
        >>> detector = HallucinationDetector(config)
        >>>
        >>> # Check a response
        >>> result = detector.detect(
        ...     response="The capital of France is London.",
        ...     consistency_samples=["Paris is the capital.", "The capital is Paris."]
        ... )
        >>> print(f"Hallucination: {result.is_hallucination}")
    """

    def __init__(self, config: HallucinationDetectorConfig | None = None):
        """Initialize the hallucination detector.

        Args:
            config: Hallucination detector configuration. If None, uses default config.
        """
        self.config = config or HallucinationDetectorConfig()
        self._detection_count = 0
        self._total_checks = 0
        logger.info("Hallucination detector initialized")

    def detect(
        self,
        response: str,
        consistency_samples: list[str] | None = None,
        context: str | None = None,
        citations: list[str] | None = None,
        **metadata: Any,
    ) -> HallucinationResult:
        """Detect potential hallucinations in a response.

        Args:
            response: The response to check
            consistency_samples: Optional samples for consistency checking
            context: Optional context for fact verification
            citations: Optional citations provided in response
            **metadata: Additional metadata

        Returns:
            HallucinationResult with detection details
        """
        if not self.config.enabled:
            return HallucinationResult(
                is_hallucination=False,
                confidence=1.0,
            )

        self._total_checks += 1
        reasons = []
        scores = {}

        # Consistency checking
        consistency_score = None
        if self.config.consistency_checking and consistency_samples:
            consistency_score = self._check_consistency(response, consistency_samples)
            scores["consistency"] = consistency_score

            if consistency_score < self.config.consistency_threshold:
                reasons.append(
                    f"Low consistency score: {consistency_score:.2f} < "
                    f"{self.config.consistency_threshold:.2f}"
                )

        # Uncertainty quantification
        uncertainty_score = None
        if self.config.uncertainty_quantification:
            uncertainty_score = self._quantify_uncertainty(response)
            scores["uncertainty"] = uncertainty_score

            if uncertainty_score > 0.3:  # High uncertainty
                reasons.append(
                    f"High uncertainty detected: {uncertainty_score:.2f}"
                )

        # Citation validation
        if self.config.citation_validation:
            if self.config.require_citations and not citations:
                reasons.append("No citations provided (required)")
            elif citations:
                valid_citations = self._validate_citations(response, citations)
                if not valid_citations:
                    reasons.append("Invalid or missing citations")

        # Contradiction detection
        contradiction_detected = False
        if self.config.flag_contradictions:
            contradiction_detected = self._detect_contradictions(response)
            if contradiction_detected:
                reasons.append("Internal contradictions detected")

        # Unsupported claims
        unsupported_claims = []
        if self.config.flag_unsupported_claims:
            unsupported_claims = self._find_unsupported_claims(response, context)
            if unsupported_claims:
                reasons.append(
                    f"Found {len(unsupported_claims)} unsupported claim(s)"
                )

        # Calculate overall confidence
        confidence = self._calculate_confidence(scores)

        # Determine if hallucination
        is_hallucination = (
            confidence < self.config.confidence_threshold
            or len(reasons) > 0
        )

        # Check if human review needed
        requires_human_review = (
            self.config.human_review_flagging
            and confidence < self.config.human_review_threshold
        )

        result = HallucinationResult(
            is_hallucination=is_hallucination,
            confidence=confidence,
            reasons=reasons,
            consistency_score=consistency_score,
            uncertainty_score=uncertainty_score,
            contradiction_detected=contradiction_detected,
            unsupported_claims=unsupported_claims,
            requires_human_review=requires_human_review,
            metadata=metadata,
        )

        if is_hallucination:
            self._detection_count += 1

        if self.config.log_detections and is_hallucination:
            self._log_detection(response, result)

        return result

    def _check_consistency(
        self, response: str, samples: list[str]
    ) -> float:
        """Check consistency across multiple samples.

        Args:
            response: The response to check
            samples: Other samples to compare against

        Returns:
            Consistency score (0-1)
        """
        if not samples:
            return 1.0

        # Simplified consistency checking using word overlap
        # In production, use embeddings and cosine similarity
        response_words = set(response.lower().split())
        
        similarities = []
        for sample in samples:
            sample_words = set(sample.lower().split())
            
            if self.config.semantic_similarity_method == "jaccard":
                # Jaccard similarity
                intersection = len(response_words & sample_words)
                union = len(response_words | sample_words)
                similarity = intersection / union if union > 0 else 0.0
            else:  # cosine
                # Simplified cosine similarity using word counts
                all_words = response_words | sample_words
                response_vec = [1 if w in response_words else 0 for w in all_words]
                sample_vec = [1 if w in sample_words else 0 for w in all_words]
                
                dot_product = sum(r * s for r, s in zip(response_vec, sample_vec))
                magnitude_r = sum(r * r for r in response_vec) ** 0.5
                magnitude_s = sum(s * s for s in sample_vec) ** 0.5
                
                similarity = (
                    dot_product / (magnitude_r * magnitude_s)
                    if magnitude_r > 0 and magnitude_s > 0
                    else 0.0
                )
            
            similarities.append(similarity)

        # Return average similarity
        return sum(similarities) / len(similarities) if similarities else 0.0

    def _quantify_uncertainty(self, response: str) -> float:
        """Quantify uncertainty in the response.

        Args:
            response: The response to analyze

        Returns:
            Uncertainty score (0-1)
        """
        response_lower = response.lower()
        
        # Count uncertainty phrases
        uncertainty_count = 0
        for phrase in self.config.uncertainty_phrases:
            uncertainty_count += response_lower.count(phrase.lower())

        # Normalize by response length (words)
        words = response.split()
        if not words:
            return 0.0

        # Score based on frequency of uncertainty phrases
        uncertainty_score = min(1.0, uncertainty_count / (len(words) / 10))
        
        return uncertainty_score

    def _validate_citations(
        self, response: str, citations: list[str]
    ) -> bool:
        """Validate that citations are present and properly formatted.

        Args:
            response: The response to check
            citations: List of citations

        Returns:
            True if citations are valid
        """
        if not citations:
            return False

        # Check if citations are referenced in response
        # Look for patterns like [1], (Smith 2020), etc.
        citation_patterns = [
            r"\[\d+\]",  # [1], [2], etc.
            r"\([A-Z][a-z]+ \d{4}\)",  # (Smith 2020)
            r"\([A-Z][a-z]+ et al\. \d{4}\)",  # (Smith et al. 2020)
        ]

        for pattern in citation_patterns:
            if re.search(pattern, response):
                return True

        return False

    def _detect_contradictions(self, response: str) -> bool:
        """Detect internal contradictions in the response.

        Args:
            response: The response to analyze

        Returns:
            True if contradictions detected
        """
        # Simplified contradiction detection
        # Look for contradictory phrases
        contradiction_patterns = [
            (r"\bnot\b.*\bbut\b", r"\bbut\b.*\bnot\b"),
            (r"\bhowever\b", r"\balthough\b"),
            (r"\bon the other hand\b", r"\bconversely\b"),
        ]

        sentences = response.split(".")
        if len(sentences) < 2:
            return False

        # Check for negation followed by affirmation
        for i, sentence in enumerate(sentences[:-1]):
            next_sentence = sentences[i + 1]
            
            # Simple heuristic: if one sentence has "not" and next doesn't
            # and they share key words, might be contradiction
            sentence_words = set(sentence.lower().split())
            next_words = set(next_sentence.lower().split())
            
            shared_words = sentence_words & next_words
            if len(shared_words) > 3:  # Significant overlap
                if "not" in sentence_words and "not" not in next_words:
                    return True
                if "not" in next_words and "not" not in sentence_words:
                    return True

        return False

    def _find_unsupported_claims(
        self, response: str, context: str | None
    ) -> list[str]:
        """Find claims that are not supported by context.

        Args:
            response: The response to analyze
            context: Optional context for verification

        Returns:
            List of unsupported claims
        """
        if not context:
            return []

        # Simplified claim detection
        # Look for definitive statements
        claim_patterns = [
            r"The .* is .*\.",
            r".* are .*\.",
            r"It is .* that .*\.",
        ]

        unsupported = []
        for pattern in claim_patterns:
            matches = re.findall(pattern, response)
            for match in matches:
                # Check if claim is supported by context
                # Simplified: check if key words appear in context
                claim_words = set(match.lower().split())
                context_words = set(context.lower().split())
                
                overlap = len(claim_words & context_words)
                if overlap < len(claim_words) * 0.5:  # Less than 50% overlap
                    unsupported.append(match)

        return unsupported[:5]  # Return up to 5 examples

    def _calculate_confidence(self, scores: dict[str, float]) -> float:
        """Calculate overall confidence score.

        Args:
            scores: Dictionary of individual scores

        Returns:
            Overall confidence (0-1)
        """
        if not scores:
            return 1.0

        # Weighted average of scores
        weights = {
            "consistency": 0.6,
            "uncertainty": 0.4,
        }

        weighted_sum = 0.0
        total_weight = 0.0

        for key, score in scores.items():
            weight = weights.get(key, 0.5)
            
            # For uncertainty, invert the score (high uncertainty = low confidence)
            if key == "uncertainty":
                score = 1.0 - score
            
            weighted_sum += score * weight
            total_weight += weight

        return weighted_sum / total_weight if total_weight > 0 else 1.0

    def _log_detection(self, response: str, result: HallucinationResult) -> None:
        """Log a hallucination detection.

        Args:
            response: The response that was flagged
            result: Detection result
        """
        if self.config.log_details:
            logger.warning(
                f"Hallucination detected (confidence: {result.confidence:.2f}):\n"
                f"Response: {response}\n"
                f"Reasons: {', '.join(result.reasons)}\n"
                f"Consistency: {result.consistency_score}\n"
                f"Uncertainty: {result.uncertainty_score}"
            )
        else:
            logger.warning(
                f"Hallucination detected (confidence: {result.confidence:.2f}): "
                f"{', '.join(result.reasons)}"
            )

    def get_stats(self) -> dict[str, Any]:
        """Get detection statistics.

        Returns:
            Dictionary of statistics
        """
        detection_rate = (
            self._detection_count / self._total_checks
            if self._total_checks > 0
            else 0.0
        )

        return {
            "total_checks": self._total_checks,
            "detections": self._detection_count,
            "detection_rate": round(detection_rate, 3),
            "enabled": self.config.enabled,
        }

    def export_results(self, format: str | None = None) -> str:
        """Export detection statistics.

        Args:
            format: Export format (json, text). If None, uses config.

        Returns:
            Formatted statistics string
        """
        format = format or self.config.export_format
        stats = self.get_stats()

        if format == "json":
            return json.dumps(stats, indent=2)
        else:  # text
            lines = [
                "Hallucination Detection Statistics",
                "=" * 50,
                f"Total Checks: {stats['total_checks']}",
                f"Detections: {stats['detections']}",
                f"Detection Rate: {stats['detection_rate']:.1%}",
                f"Enabled: {stats['enabled']}",
            ]
            return "\n".join(lines)

    def reset(self) -> None:
        """Reset detection statistics."""
        self._detection_count = 0
        self._total_checks = 0
        logger.info("Hallucination detector statistics reset")

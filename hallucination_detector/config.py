"""Configuration for the Hallucination Detector plugin."""

from dataclasses import dataclass, field
from typing import Literal


@dataclass
class HallucinationDetectorConfig:
    """Configuration for hallucination detection.

    Attributes:
        enabled: Enable hallucination detection (default: True)
        consistency_checking: Enable consistency checking via multiple generations (default: True)
        num_consistency_samples: Number of samples for consistency checking (default: 3)
        consistency_threshold: Similarity threshold for consistency (0-1, default: 0.7)
        fact_verification: Enable fact verification against knowledge base (default: False)
        knowledge_base_path: Path to knowledge base for fact checking (default: None)
        confidence_scoring: Enable confidence scoring (default: True)
        confidence_threshold: Threshold below which to flag as potential hallucination (default: 0.5)
        citation_validation: Enable citation validation (default: False)
        require_citations: Require citations in responses (default: False)
        uncertainty_quantification: Enable uncertainty quantification (default: True)
        uncertainty_phrases: Phrases indicating uncertainty (default: ["I think", "maybe", "possibly"])
        human_review_flagging: Enable human-in-the-loop flagging (default: False)
        human_review_threshold: Confidence threshold for human review (default: 0.3)
        use_llm_judge: Use LLM to judge factuality (default: False)
        llm_judge_model: Model to use for LLM judging (default: None)
        semantic_similarity_method: Method for semantic similarity - cosine, jaccard (default: cosine)
        flag_contradictions: Flag contradictory statements (default: True)
        flag_unsupported_claims: Flag claims without evidence (default: True)
        log_detections: Log detected hallucinations (default: True)
        log_details: Include full details in logs (default: False)
        block_on_detection: Block responses flagged as hallucinations (default: False)
        auto_retry_on_detection: Automatically retry on hallucination detection (default: False)
        max_retries: Maximum retries on hallucination detection (default: 2)
        export_detections: Export detection results (default: True)
        export_format: Export format - json, text (default: json)
    """

    enabled: bool = True
    consistency_checking: bool = True
    num_consistency_samples: int = 3
    consistency_threshold: float = 0.7
    fact_verification: bool = False
    knowledge_base_path: str | None = None
    confidence_scoring: bool = True
    confidence_threshold: float = 0.5
    citation_validation: bool = False
    require_citations: bool = False
    uncertainty_quantification: bool = True
    uncertainty_phrases: list[str] = field(
        default_factory=lambda: [
            "I think",
            "maybe",
            "possibly",
            "might",
            "could be",
            "perhaps",
            "I'm not sure",
            "I believe",
        ]
    )
    human_review_flagging: bool = False
    human_review_threshold: float = 0.3
    use_llm_judge: bool = False
    llm_judge_model: str | None = None
    semantic_similarity_method: Literal["cosine", "jaccard"] = "cosine"
    flag_contradictions: bool = True
    flag_unsupported_claims: bool = True
    log_detections: bool = True
    log_details: bool = False
    block_on_detection: bool = False
    auto_retry_on_detection: bool = False
    max_retries: int = 2
    export_detections: bool = True
    export_format: Literal["json", "text"] = "json"

    def __post_init__(self) -> None:
        """Validate configuration."""
        if self.num_consistency_samples < 2:
            raise ValueError("num_consistency_samples must be at least 2")

        if not 0 <= self.consistency_threshold <= 1:
            raise ValueError("consistency_threshold must be between 0 and 1")

        if not 0 <= self.confidence_threshold <= 1:
            raise ValueError("confidence_threshold must be between 0 and 1")

        if not 0 <= self.human_review_threshold <= 1:
            raise ValueError("human_review_threshold must be between 0 and 1")

        if self.fact_verification and not self.knowledge_base_path:
            raise ValueError(
                "knowledge_base_path must be specified when fact_verification=True"
            )

        if self.use_llm_judge and not self.llm_judge_model:
            raise ValueError(
                "llm_judge_model must be specified when use_llm_judge=True"
            )

        valid_methods = ["cosine", "jaccard"]
        if self.semantic_similarity_method not in valid_methods:
            raise ValueError(
                f"semantic_similarity_method must be one of {valid_methods}, "
                f"got {self.semantic_similarity_method}"
            )

        valid_formats = ["json", "text"]
        if self.export_format not in valid_formats:
            raise ValueError(
                f"export_format must be one of {valid_formats}, got {self.export_format}"
            )

        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")

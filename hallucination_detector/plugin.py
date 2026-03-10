"""Hallucination Detector plugin for Mellea."""

import logging
from typing import Any

from mellea.core.base import GenerationResult
from mellea.plugins import MelleaPlugin, hook

from hallucination_detector.config import HallucinationDetectorConfig
from hallucination_detector.detector import HallucinationDetector, HallucinationResult

logger = logging.getLogger(__name__)


class HallucinationDetectorPlugin(MelleaPlugin):
    """Plugin for detecting potential hallucinations in LLM outputs.

    This plugin checks responses for hallucinations using multiple strategies
    including consistency checking, uncertainty quantification, and citation
    validation. It can flag, log, block, or retry responses based on detection.

    Example:
        >>> from mellea import Session
        >>> from hallucination_detector import HallucinationDetectorPlugin, HallucinationDetectorConfig
        >>>
        >>> config = HallucinationDetectorConfig(
        ...     consistency_checking=True,
        ...     confidence_threshold=0.5,
        ...     block_on_detection=False,
        ...     log_detections=True
        ... )
        >>> plugin = HallucinationDetectorPlugin(config)
        >>>
        >>> session = Session(plugins=[plugin])
        >>> # Responses are automatically checked for hallucinations
        >>>
        >>> # Get statistics
        >>> stats = plugin.get_stats()
        >>> print(f"Detection rate: {stats['detection_rate']:.1%}")
    """

    def __init__(self, config: HallucinationDetectorConfig | None = None):
        """Initialize the hallucination detector plugin.

        Args:
            config: Hallucination detector configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or HallucinationDetectorConfig()
        self.detector = HallucinationDetector(self.config)
        self._retry_counts: dict[int, int] = {}
        logger.info("Hallucination detector plugin initialized")

    @hook("generation_post_call")
    def on_generation_post_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        result: GenerationResult,
        **kwargs: Any,
    ) -> GenerationResult | None:
        """Check response for hallucinations after generation.

        Args:
            model_id: Model identifier
            messages: Messages that were sent
            result: Generation result
            **kwargs: Additional generation parameters

        Returns:
            Modified result or None to block the response
        """
        if not self.config.enabled:
            return result

        # Extract response text
        response = result.text if hasattr(result, "text") else str(result)

        # Extract context from messages
        context = None
        for msg in messages:
            if msg.get("role") == "system":
                context = msg.get("content", "")
                break

        # Perform detection
        detection_result = self.detector.detect(
            response=response,
            context=context,
            model_id=model_id,
        )

        # Handle detection
        if detection_result.is_hallucination:
            self._handle_detection(
                detection_result=detection_result,
                response=response,
                model_id=model_id,
                messages=messages,
            )

            # Block response if configured
            if self.config.block_on_detection:
                logger.error(
                    f"Blocking response due to hallucination detection "
                    f"(confidence: {detection_result.confidence:.2f})"
                )
                return None

            # Retry if configured
            if self.config.auto_retry_on_detection:
                call_id = id(messages)
                retry_count = self._retry_counts.get(call_id, 0)

                if retry_count < self.config.max_retries:
                    self._retry_counts[call_id] = retry_count + 1
                    logger.info(
                        f"Retrying generation due to hallucination "
                        f"(attempt {retry_count + 1}/{self.config.max_retries})"
                    )
                    # Return None to trigger retry
                    # Note: Actual retry logic would need to be implemented
                    # in the session/backend layer
                    return None
                else:
                    logger.warning(
                        f"Max retries ({self.config.max_retries}) reached, "
                        f"returning potentially hallucinated response"
                    )
                    self._retry_counts.pop(call_id, None)

        return result

    def _handle_detection(
        self,
        detection_result: HallucinationResult,
        response: str,
        model_id: str,
        messages: list[dict[str, Any]],
    ) -> None:
        """Handle a hallucination detection.

        Args:
            detection_result: Detection result
            response: The response that was flagged
            model_id: Model identifier
            messages: Messages that were sent
        """
        # Log detection (already done in detector if configured)
        
        # Flag for human review if needed
        if detection_result.requires_human_review:
            logger.warning(
                f"Response requires human review "
                f"(confidence: {detection_result.confidence:.2f})"
            )
            # In production, this could trigger a workflow or notification

        # Store detection for export
        if self.config.export_detections:
            # Detection is already tracked in detector
            pass

    @hook("session_cleanup")
    def on_session_cleanup(self) -> None:
        """Export detection statistics on session cleanup."""
        if not self.config.enabled:
            return

        if self.config.export_detections:
            stats = self.detector.export_results()
            logger.info(f"Hallucination detection statistics:\n{stats}")

        # Clean up retry tracking
        self._retry_counts.clear()

    def get_stats(self) -> dict[str, Any]:
        """Get detection statistics.

        Returns:
            Dictionary of statistics
        """
        return self.detector.get_stats()

    def export_results(self, format: str | None = None) -> str:
        """Export detection statistics.

        Args:
            format: Export format (json, text). If None, uses config.

        Returns:
            Formatted statistics string
        """
        return self.detector.export_results(format)

    def reset(self) -> None:
        """Reset detection statistics."""
        self.detector.reset()
        self._retry_counts.clear()

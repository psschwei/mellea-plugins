"""Prompt Injection Detector plugin for Mellea."""

import logging
from typing import Any

from mellea.plugins import MelleaPlugin, hook

from prompt_injection_detector.config import PromptInjectionDetectorConfig
from prompt_injection_detector.detector import InjectionDetection, PromptInjectionDetector

logger = logging.getLogger(__name__)


class PromptInjectionDetectorPlugin(MelleaPlugin):
    """Plugin for detecting and blocking prompt injection attempts.

    This plugin checks user inputs for prompt injection patterns before
    processing them. It can block, sanitize, or log injection attempts.

    Example:
        >>> from mellea import Session
        >>> from prompt_injection_detector import PromptInjectionDetectorPlugin, PromptInjectionDetectorConfig
        >>>
        >>> config = PromptInjectionDetectorConfig(
        ...     detection_mode=DetectionMode.PATTERN,
        ...     block_on_detection=True
        ... )
        >>> plugin = PromptInjectionDetectorPlugin(config)
        >>>
        >>> session = Session(plugins=[plugin])
        >>> # Injection attempts are automatically detected and blocked
        >>>
        >>> # Get statistics
        >>> stats = plugin.get_stats()
        >>> print(f"Detection rate: {stats['detection_rate']:.1%}")
    """

    def __init__(self, config: PromptInjectionDetectorConfig | None = None):
        """Initialize the prompt injection detector plugin.

        Args:
            config: Detector configuration. If None, uses default config.
        """
        super().__init__()
        self.config = config or PromptInjectionDetectorConfig()
        self.detector = PromptInjectionDetector(self.config)
        logger.info("Prompt injection detector plugin initialized")

    @hook("component_pre_create")
    def on_component_pre_create(
        self,
        prompt: str,
        **kwargs: Any,
    ) -> str | None:
        """Check for injection in component creation.

        Args:
            prompt: The prompt being used
            **kwargs: Additional component parameters

        Returns:
            Modified prompt, sanitized prompt, or None to block
        """
        if not self.config.enabled:
            return prompt

        # Detect injection
        result = self.detector.detect(prompt, component="pre_create")

        if result.is_injection:
            return self._handle_injection(result, prompt)

        return prompt

    @hook("generation_pre_call")
    def on_generation_pre_call(
        self,
        model_id: str,
        messages: list[dict[str, Any]],
        **kwargs: Any,
    ) -> list[dict[str, Any]] | None:
        """Check for injection in generation calls.

        Args:
            model_id: Model identifier
            messages: Messages being sent
            **kwargs: Additional generation parameters

        Returns:
            Modified messages, sanitized messages, or None to block
        """
        if not self.config.enabled:
            return messages

        # Check each message for injection
        modified_messages = []
        for msg in messages:
            content = msg.get("content", "")
            if isinstance(content, str):
                # Detect injection
                result = self.detector.detect(
                    content,
                    model_id=model_id,
                    role=msg.get("role"),
                )

                if result.is_injection:
                    handled = self._handle_injection(result, content)
                    if handled is None:
                        # Block entire request
                        return None
                    else:
                        # Use sanitized content
                        msg = {**msg, "content": handled}

            modified_messages.append(msg)

        return modified_messages

    def _handle_injection(
        self,
        result: InjectionDetection,
        text: str,
    ) -> str | None:
        """Handle a detected injection attempt.

        Args:
            result: Detection result
            text: The text containing injection

        Returns:
            Sanitized text or None to block
        """
        # Log the attempt
        if self.config.log_attempts:
            logger.warning(
                f"Prompt injection detected: {result.attack_type} "
                f"(confidence: {result.confidence:.2f})"
            )
            if self.config.log_details:
                logger.warning(
                    f"Reasons: {', '.join(result.reasons)}\n"
                    f"Text: {text[:200]}..."
                )

        # Send alert if configured
        if self.config.alert_on_detection and self.config.alert_webhook:
            self._send_alert(result, text)

        # Handle based on configuration
        if self.config.block_on_detection:
            logger.error("Blocking request due to injection detection")
            return None
        elif self.config.sanitize_on_detection:
            sanitized = self.detector.sanitize(text)
            logger.info(f"Sanitized injection attempt: {text[:50]}... -> {sanitized[:50]}...")
            return sanitized
        else:
            # Just log and allow
            return text

    def _send_alert(self, result: InjectionDetection, text: str) -> None:
        """Send alert about injection attempt.

        Args:
            result: Detection result
            text: The text containing injection
        """
        # Placeholder for alert sending
        # In production, implement webhook call
        logger.info(
            f"Would send alert to {self.config.alert_webhook}: "
            f"{result.attack_type} detected"
        )

    @hook("session_cleanup")
    def on_session_cleanup(self) -> None:
        """Export detection statistics on session cleanup."""
        if not self.config.enabled:
            return

        if self.config.export_attempts:
            results = self.detector.export_results()
            logger.info(f"Injection detection statistics:\n{results}")

    def get_stats(self) -> dict[str, Any]:
        """Get detection statistics.

        Returns:
            Dictionary of statistics
        """
        return self.detector.get_stats()

    def get_recent_attempts(self, limit: int = 10) -> list[InjectionDetection]:
        """Get recent injection attempts.

        Args:
            limit: Maximum number of attempts to return

        Returns:
            List of recent attempts
        """
        return self.detector.get_recent_attempts(limit)

    def export_results(self, format: str | None = None) -> str:
        """Export detection results.

        Args:
            format: Export format (json, csv, text). If None, uses config.

        Returns:
            Formatted results string
        """
        return self.detector.export_results(format)

    def reset(self) -> None:
        """Reset detection statistics."""
        self.detector.reset()

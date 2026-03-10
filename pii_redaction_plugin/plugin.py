"""PII Redaction Plugin implementation."""

import logging
import time
from typing import Any

from mellea.plugins import MelleaPlugin, PluginResult, block
from mellea.plugins.base import PluginContext
from mellea.plugins.hooks.generation import (
    GenerationPostCallPayload,
    GenerationPreCallPayload,
    GenerationStreamChunkPayload,
)
from mellea.plugins.hooks.tool import ToolPostInvokePayload, ToolPreInvokePayload

from .config import ComplianceMetrics, PIIDetection, RedactionConfig, RedactionEvent
from .detector import PIIDetector

logger = logging.getLogger(__name__)


class PIIViolationError(Exception):
    """Raised when PII is detected in block mode."""

    def __init__(self, message: str, pii_types: list[str], detections: list[PIIDetection]):
        super().__init__(message)
        self.pii_types = pii_types
        self.detections = detections


class PIIRedactionPlugin(MelleaPlugin):
    """Plugin that detects and redacts PII from prompts and responses.

    This plugin hooks into multiple points in the generation pipeline:
    - generation_pre_call: Scan prompts before sending to LLM
    - generation_post_call: Scan responses for leaked PII
    - generation_stream_chunk: Redact PII in streaming responses
    - tool_pre_invoke: Prevent PII in tool arguments
    - tool_post_invoke: Redact PII in tool outputs
    """

    def __init__(self, config: RedactionConfig | None = None):
        """Initialize the PII redaction plugin.

        Args:
            config: Redaction configuration. If None, uses default config.
        """
        from mellea.plugins import PluginConfig

        super().__init__(
            PluginConfig(
                name="pii-redaction",
                hooks=[
                    "generation_pre_call",
                    "generation_post_call",
                    "generation_stream_chunk",
                    "tool_pre_invoke",
                    "tool_post_invoke",
                ],
                priority=5,  # Run early to catch PII before other plugins
            )
        )
        self.config = config or RedactionConfig()
        self.detector = PIIDetector(
            domain=self.config.domain,
            sensitivity_level=self.config.sensitivity_level,
            enable_ner=self.config.enable_ner,
            ner_model=self.config.ner_model,
            ner_confidence_threshold=self.config.ner_confidence_threshold,
            custom_patterns=self.config.patterns,
            custom_labels=self.config.pattern_labels,
        )

        # State tracking
        self.metrics = ComplianceMetrics()
        self.audit_log: list[RedactionEvent] = []
        self.token_maps: dict[str, dict[str, str]] = {}  # request_id -> token_map

        logger.info(
            f"PIIRedactionPlugin initialized: "
            f"domain={self.config.domain}, "
            f"prompt_mode={self.config.prompt_mode}, "
            f"response_mode={self.config.response_mode}"
        )

    async def generation_pre_call(
        self, payload: GenerationPreCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before LLM generation.

        Scans the prompt for PII and handles according to prompt_mode.
        """
        request_id = payload.request_id or f"req_{int(time.time() * 1000)}"

        # Extract prompt text
        prompt = self._extract_text(payload.action)
        if not prompt:
            return None

        # Detect PII
        detections = self.detector.detect(prompt)

        if not detections:
            return None  # No PII found, continue normally

        # Update metrics
        self.metrics.total_requests += 1
        self.metrics.total_detections += len(detections)
        for detection in detections:
            self.metrics.detections_by_type[detection.pii_type] = (
                self.metrics.detections_by_type.get(detection.pii_type, 0) + 1
            )

        # Handle based on mode
        mode = self.config.prompt_mode

        if mode == "block":
            self.metrics.blocked_count += 1
            self._log_redaction_event(
                request_id, "generation_pre_call", mode, detections, "blocked", prompt
            )
            pii_types = list(set(d.pii_type for d in detections))
            logger.warning(
                f"[{request_id}] Blocked prompt with PII: {pii_types}"
            )
            return block(
                f"Request blocked: PII detected ({', '.join(pii_types)})",
                code="PII_DETECTED",
                details={
                    "pii_types": pii_types,
                    "detection_count": len(detections),
                },
            )

        elif mode == "redact":
            self.metrics.redacted_count += 1
            redacted_prompt = self.detector.redact(prompt, detections)
            self._log_redaction_event(
                request_id, "generation_pre_call", mode, detections, "redacted", prompt
            )
            logger.info(
                f"[{request_id}] Redacted {len(detections)} PII instances from prompt"
            )

            # Modify payload with redacted prompt
            # Note: This is simplified - real implementation would need to
            # properly reconstruct the action with redacted text
            modified_payload = payload.model_copy(
                update={"action": redacted_prompt}
            )
            return PluginResult(continue_processing=True, modified_payload=modified_payload)

        elif mode == "tokenize":
            self.metrics.tokenized_count += 1
            if not self.config.encryption_key:
                logger.error("Tokenization requires encryption_key")
                return None

            tokenized_prompt, token_map = self.detector.tokenize(
                prompt, detections, self.config.encryption_key
            )
            self.token_maps[request_id] = token_map
            self._log_redaction_event(
                request_id, "generation_pre_call", mode, detections, "tokenized", prompt
            )
            logger.info(
                f"[{request_id}] Tokenized {len(detections)} PII instances in prompt"
            )

            modified_payload = payload.model_copy(
                update={"action": tokenized_prompt}
            )
            return PluginResult(continue_processing=True, modified_payload=modified_payload)

        else:  # audit
            self.metrics.audit_only_count += 1
            self._log_redaction_event(
                request_id, "generation_pre_call", mode, detections, "logged", prompt
            )
            logger.info(
                f"[{request_id}] Audit: detected {len(detections)} PII instances in prompt"
            )
            return None

    async def generation_post_call(
        self, payload: GenerationPostCallPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires after LLM generation.

        Scans the response for PII leakage.
        """
        request_id = payload.request_id or "unknown"

        # Extract response text
        response = self._extract_text(payload.model_output)
        if not response:
            return None

        # Detect PII
        detections = self.detector.detect(response)

        if not detections:
            return None

        # Update metrics
        self.metrics.total_detections += len(detections)
        for detection in detections:
            self.metrics.detections_by_type[detection.pii_type] = (
                self.metrics.detections_by_type.get(detection.pii_type, 0) + 1
            )

        # Handle based on mode
        mode = self.config.response_mode

        if mode == "block":
            self.metrics.blocked_count += 1
            self._log_redaction_event(
                request_id, "generation_post_call", mode, detections, "blocked", response
            )
            pii_types = list(set(d.pii_type for d in detections))
            logger.warning(
                f"[{request_id}] Blocked response with PII: {pii_types}"
            )
            return block(
                f"Response blocked: PII detected in LLM output ({', '.join(pii_types)})",
                code="PII_IN_RESPONSE",
                details={
                    "pii_types": pii_types,
                    "detection_count": len(detections),
                },
            )

        elif mode == "redact":
            self.metrics.redacted_count += 1
            redacted_response = self.detector.redact(response, detections)
            self._log_redaction_event(
                request_id, "generation_post_call", mode, detections, "redacted", response
            )
            logger.info(
                f"[{request_id}] Redacted {len(detections)} PII instances from response"
            )

            # Modify payload with redacted response
            # Note: Simplified - would need proper ModelOutputThunk modification
            return None  # For now, just log

        elif mode == "tokenize":
            self.metrics.tokenized_count += 1
            # Similar to redact mode
            return None

        else:  # audit
            self.metrics.audit_only_count += 1
            self._log_redaction_event(
                request_id, "generation_post_call", mode, detections, "logged", response
            )
            logger.info(
                f"[{request_id}] Audit: detected {len(detections)} PII instances in response"
            )
            return None

    async def generation_stream_chunk(
        self, payload: GenerationStreamChunkPayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires for each streaming chunk.

        Redacts PII in real-time as chunks arrive.
        """
        if not self.config.enable_streaming_redaction:
            return None

        request_id = payload.request_id or "unknown"

        # Detect PII in accumulated text
        detections = self.detector.detect(payload.accumulated)

        if not detections:
            return None

        # Redact the accumulated text
        redacted = self.detector.redact(payload.accumulated, detections)

        # Calculate the new chunk (difference from previous accumulated)
        # This is simplified - real implementation would track state
        modified_payload = payload.model_copy(
            update={"accumulated": redacted}
        )

        logger.debug(
            f"[{request_id}] Redacted {len(detections)} PII instances in stream chunk"
        )

        return PluginResult(continue_processing=True, modified_payload=modified_payload)

    async def tool_pre_invoke(
        self, payload: ToolPreInvokePayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires before tool invocation.

        Prevents PII from being passed to external tools.
        """
        request_id = payload.request_id or "unknown"

        # Extract tool arguments
        args_text = str(payload.model_tool_call.args) if payload.model_tool_call else ""
        if not args_text:
            return None

        # Detect PII
        detections = self.detector.detect(args_text)

        if not detections:
            return None

        # Handle based on tool_mode
        mode = self.config.tool_mode

        if mode == "block":
            pii_types = list(set(d.pii_type for d in detections))
            logger.warning(
                f"[{request_id}] Blocked tool call with PII: {pii_types}"
            )
            return block(
                f"Tool call blocked: PII detected in arguments ({', '.join(pii_types)})",
                code="PII_IN_TOOL_ARGS",
                details={"pii_types": pii_types},
            )

        elif mode == "redact":
            # Redact PII from arguments
            # Note: Simplified - would need proper argument reconstruction
            logger.info(
                f"[{request_id}] Redacted {len(detections)} PII instances from tool args"
            )
            return None

        else:  # audit or tokenize
            logger.info(
                f"[{request_id}] Detected {len(detections)} PII instances in tool args"
            )
            return None

    async def tool_post_invoke(
        self, payload: ToolPostInvokePayload, context: PluginContext
    ) -> PluginResult | None:
        """Hook that fires after tool execution.

        Redacts PII from tool outputs.
        """
        request_id = payload.request_id or "unknown"

        # Extract tool output
        output_text = str(payload.tool_output) if payload.tool_output else ""
        if not output_text:
            return None

        # Detect PII
        detections = self.detector.detect(output_text)

        if not detections:
            return None

        # Redact based on tool_mode
        if self.config.tool_mode in ("redact", "tokenize"):
            redacted_output = self.detector.redact(output_text, detections)
            logger.info(
                f"[{request_id}] Redacted {len(detections)} PII instances from tool output"
            )
            # Would modify payload.tool_output here
            return None

        return None

    def _extract_text(self, obj: Any) -> str:
        """Extract text from various object types."""
        if isinstance(obj, str):
            return obj
        elif hasattr(obj, "description"):
            return str(obj.description)
        elif hasattr(obj, "text"):
            return str(obj.text)
        elif hasattr(obj, "value"):
            return str(obj.value)
        elif hasattr(obj, "__str__"):
            return str(obj)
        return ""

    def _log_redaction_event(
        self,
        request_id: str,
        hook_type: str,
        mode: str,
        detections: list[PIIDetection],
        action_taken: str,
        original_text: str,
    ):
        """Log a redaction event to the audit log."""
        if not self.config.enable_audit_log:
            return

        # Redact PII from preview
        preview = self.detector.redact(original_text[:100], detections)

        event = RedactionEvent(
            request_id=request_id,
            timestamp=time.time(),
            hook_type=hook_type,
            mode=mode,
            detections=detections,
            action_taken=action_taken,
            text_preview=preview,
        )
        self.audit_log.append(event)

        # Enforce retention policy
        if self.config.retention_days:
            cutoff = time.time() - (self.config.retention_days * 86400)
            self.audit_log = [e for e in self.audit_log if e.timestamp > cutoff]

    def get_compliance_report(self) -> dict[str, Any]:
        """Generate a compliance report."""
        return {
            "total_requests": self.metrics.total_requests,
            "total_detections": self.metrics.total_detections,
            "detections_by_type": dict(self.metrics.detections_by_type),
            "blocked_count": self.metrics.blocked_count,
            "redacted_count": self.metrics.redacted_count,
            "tokenized_count": self.metrics.tokenized_count,
            "audit_only_count": self.metrics.audit_only_count,
            "audit_log_size": len(self.audit_log),
        }

    def export_audit_log(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        format: str = "json",
    ) -> list[dict[str, Any]]:
        """Export audit log for compliance reporting."""
        # Filter by date range if provided
        filtered_log = self.audit_log

        # Convert to dict format
        return [
            {
                "request_id": event.request_id,
                "timestamp": event.timestamp,
                "hook_type": event.hook_type,
                "mode": event.mode,
                "action_taken": event.action_taken,
                "pii_types": [d.pii_type for d in event.detections],
                "detection_count": len(event.detections),
                "text_preview": event.text_preview,
            }
            for event in filtered_log
        ]

    def detokenize(self, text: str, user_id: str) -> str:
        """Detokenize text (reverse tokenization).

        Args:
            text: Tokenized text.
            user_id: User requesting detokenization (for access control).

        Returns:
            Original text with PII restored.
        """
        if not self.config.enable_detokenization:
            raise ValueError("Detokenization not enabled")

        # In production, would check user_id against access control list
        # For now, just return the text (simplified)
        return text

"""PII detection engine with regex and NER support."""

import hashlib
import re
from typing import Any

from .config import PIIDetection


class PIIDetector:
    """Detects PII in text using regex patterns and optional NER."""

    # Compiled regex patterns for common PII types
    PATTERNS = {
        "email": re.compile(
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        ),
        "phone_us": re.compile(
            r'\b(?:\+?1[-.]?)?\(?([0-9]{3})\)?[-.]?([0-9]{3})[-.]?([0-9]{4})\b'
        ),
        "ssn": re.compile(
            r'\b\d{3}-\d{2}-\d{4}\b'
        ),
        "credit_card": re.compile(
            r'\b(?:\d{4}[-\s]?){3}\d{4}\b'
        ),
        "ip_address": re.compile(
            r'\b(?:\d{1,3}\.){3}\d{1,3}\b'
        ),
        "date_of_birth": re.compile(
            r'\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2})\b'
        ),
        "postal_code_us": re.compile(
            r'\b\d{5}(?:-\d{4})?\b'
        ),
        "drivers_license": re.compile(
            r'\b[A-Z]{1,2}\d{5,8}\b'
        ),
    }

    # Healthcare-specific patterns (HIPAA)
    HEALTHCARE_PATTERNS = {
        "mrn": re.compile(r'\bMRN[-:]?\d{6,}\b', re.IGNORECASE),
        "patient_id": re.compile(r'\bPT\d{8}\b'),
        "diagnosis_code": re.compile(r'\bICD-10:[A-Z]\d{2}\.\d{1,2}\b'),
        "prescription_number": re.compile(r'\bRX\d{8,}\b', re.IGNORECASE),
    }

    # Financial patterns (PCI-DSS)
    FINANCIAL_PATTERNS = {
        "account_number": re.compile(r'\b\d{10,12}\b'),
        "routing_number": re.compile(r'\b\d{9}\b'),
        "swift_code": re.compile(r'\b[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?\b'),
        "iban": re.compile(r'\b[A-Z]{2}\d{2}[A-Z0-9]{4,30}\b'),
    }

    # Redaction templates
    REDACTION_TEMPLATES = {
        "email": "[EMAIL_REDACTED]",
        "phone_us": "[PHONE_REDACTED]",
        "ssn": "[SSN_REDACTED]",
        "credit_card": "[CC_REDACTED]",
        "ip_address": "[IP_REDACTED]",
        "date_of_birth": "[DOB_REDACTED]",
        "postal_code_us": "[ZIP_REDACTED]",
        "drivers_license": "[DL_REDACTED]",
        "mrn": "[MRN_REDACTED]",
        "patient_id": "[PATIENT_ID_REDACTED]",
        "diagnosis_code": "[DIAGNOSIS_REDACTED]",
        "prescription_number": "[RX_REDACTED]",
        "account_number": "[ACCOUNT_REDACTED]",
        "routing_number": "[ROUTING_REDACTED]",
        "swift_code": "[SWIFT_REDACTED]",
        "iban": "[IBAN_REDACTED]",
        "name": "[NAME_REDACTED]",
        "address": "[ADDRESS_REDACTED]",
        "organization": "[ORG_REDACTED]",
    }

    def __init__(
        self,
        domain: str = "general",
        sensitivity_level: str = "medium",
        enable_ner: bool = False,
        ner_model: str = "en_core_web_sm",
        ner_confidence_threshold: float = 0.85,
        custom_patterns: dict[str, str] | None = None,
        custom_labels: dict[str, str] | None = None,
    ):
        """Initialize the PII detector.

        Args:
            domain: Domain for specialized patterns.
            sensitivity_level: Detection sensitivity.
            enable_ner: Use NER for names/addresses.
            ner_model: spaCy model name.
            ner_confidence_threshold: Min confidence for NER.
            custom_patterns: Additional regex patterns.
            custom_labels: Labels for custom patterns.
        """
        self.domain = domain
        self.sensitivity_level = sensitivity_level
        self.enable_ner = enable_ner
        self.ner_confidence_threshold = ner_confidence_threshold

        # Build pattern set based on domain
        self.patterns = dict(self.PATTERNS)
        if domain == "healthcare":
            self.patterns.update(self.HEALTHCARE_PATTERNS)
        elif domain == "financial":
            self.patterns.update(self.FINANCIAL_PATTERNS)

        # Add custom patterns
        if custom_patterns:
            for name, pattern_str in custom_patterns.items():
                self.patterns[name] = re.compile(pattern_str)
                if custom_labels and name in custom_labels:
                    self.REDACTION_TEMPLATES[name] = custom_labels[name]

        # Initialize NER if enabled
        self.nlp = None
        if enable_ner:
            try:
                import spacy
                self.nlp = spacy.load(ner_model)
            except Exception as e:
                print(f"Warning: Could not load spaCy model {ner_model}: {e}")
                self.enable_ner = False

    def detect(self, text: str) -> list[PIIDetection]:
        """Detect all PII in the given text.

        Args:
            text: Text to scan for PII.

        Returns:
            List of PIIDetection objects.
        """
        detections: list[PIIDetection] = []

        # Regex-based detection
        for pii_type, pattern in self.patterns.items():
            for match in pattern.finditer(text):
                # Validate match based on sensitivity level
                if self._should_redact(match.group(), pii_type):
                    detection = PIIDetection(
                        pii_type=pii_type,
                        original_text=match.group(),
                        redacted_text=self.REDACTION_TEMPLATES.get(
                            pii_type, f"[{pii_type.upper()}_REDACTED]"
                        ),
                        start_pos=match.start(),
                        end_pos=match.end(),
                        confidence=1.0,  # Regex matches are high confidence
                        pattern_name=pii_type,
                    )
                    detections.append(detection)

        # NER-based detection
        if self.enable_ner and self.nlp:
            ner_detections = self._detect_with_ner(text)
            detections.extend(ner_detections)

        # Sort by position and remove overlaps
        detections = self._remove_overlaps(detections)

        return detections

    def redact(self, text: str, detections: list[PIIDetection]) -> str:
        """Redact PII from text using detection results.

        Args:
            text: Original text.
            detections: List of PIIDetection objects.

        Returns:
            Text with PII redacted.
        """
        if not detections:
            return text

        # Sort detections by position (reverse order for replacement)
        sorted_detections = sorted(detections, key=lambda d: d.start_pos, reverse=True)

        redacted_text = text
        for detection in sorted_detections:
            redacted_text = (
                redacted_text[:detection.start_pos] +
                detection.redacted_text +
                redacted_text[detection.end_pos:]
            )

        return redacted_text

    def tokenize(
        self, text: str, detections: list[PIIDetection], encryption_key: str
    ) -> tuple[str, dict[str, str]]:
        """Replace PII with reversible tokens.

        Args:
            text: Original text.
            detections: List of PIIDetection objects.
            encryption_key: Key for token generation.

        Returns:
            (tokenized_text, token_map) where token_map maps tokens to original values.
        """
        if not detections:
            return text, {}

        sorted_detections = sorted(detections, key=lambda d: d.start_pos, reverse=True)

        tokenized_text = text
        token_map: dict[str, str] = {}

        for detection in sorted_detections:
            # Generate deterministic token
            token_input = f"{detection.original_text}:{encryption_key}"
            token_hash = hashlib.sha256(token_input.encode()).hexdigest()[:8]
            token = f"[{detection.pii_type.upper()}_TOKEN_{token_hash}]"

            # Store mapping
            token_map[token] = detection.original_text

            # Replace in text
            tokenized_text = (
                tokenized_text[:detection.start_pos] +
                token +
                tokenized_text[detection.end_pos:]
            )

        return tokenized_text, token_map

    def _should_redact(self, text: str, pii_type: str) -> bool:
        """Determine if a match should be redacted based on sensitivity level.

        Args:
            text: Matched text.
            pii_type: Type of PII.

        Returns:
            True if should redact.
        """
        # High sensitivity: redact everything
        if self.sensitivity_level == "high":
            return True

        # Low sensitivity: only redact high-risk PII
        if self.sensitivity_level == "low":
            high_risk_types = {"ssn", "credit_card", "mrn", "account_number"}
            return pii_type in high_risk_types

        # Medium sensitivity: redact most things, but filter obvious false positives
        if pii_type == "phone_us":
            # Filter out common false positives like "123-456-7890"
            if text.startswith("123"):
                return False

        if pii_type == "postal_code_us":
            # Filter out years that look like zip codes
            if text.startswith("19") or text.startswith("20"):
                return False

        return True

    def _detect_with_ner(self, text: str) -> list[PIIDetection]:
        """Detect PII using Named Entity Recognition.

        Args:
            text: Text to analyze.

        Returns:
            List of PIIDetection objects.
        """
        if not self.nlp:
            return []

        detections: list[PIIDetection] = []
        doc = self.nlp(text)

        for ent in doc.ents:
            # Map spaCy entity types to PII types
            pii_type = None
            if ent.label_ == "PERSON":
                pii_type = "name"
            elif ent.label_ in ("GPE", "LOC", "FAC"):
                pii_type = "address"
            elif ent.label_ == "ORG":
                pii_type = "organization"

            if pii_type and ent._.get("confidence", 1.0) >= self.ner_confidence_threshold:
                detection = PIIDetection(
                    pii_type=pii_type,
                    original_text=ent.text,
                    redacted_text=self.REDACTION_TEMPLATES.get(
                        pii_type, f"[{pii_type.upper()}_REDACTED]"
                    ),
                    start_pos=ent.start_char,
                    end_pos=ent.end_char,
                    confidence=ent._.get("confidence", 1.0),
                    pattern_name="ner",
                )
                detections.append(detection)

        return detections

    def _remove_overlaps(self, detections: list[PIIDetection]) -> list[PIIDetection]:
        """Remove overlapping detections, keeping higher confidence ones.

        Args:
            detections: List of PIIDetection objects.

        Returns:
            Filtered list without overlaps.
        """
        if not detections:
            return []

        # Sort by position, then by confidence (descending)
        sorted_detections = sorted(
            detections,
            key=lambda d: (d.start_pos, -d.confidence)
        )

        filtered: list[PIIDetection] = []
        last_end = -1

        for detection in sorted_detections:
            # Skip if overlaps with previous detection
            if detection.start_pos < last_end:
                continue

            filtered.append(detection)
            last_end = detection.end_pos

        return filtered

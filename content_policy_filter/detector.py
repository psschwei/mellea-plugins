"""Content policy detection and matching logic."""

import logging
import re
from typing import Any

from .config import MatchType, PolicyCategory, PolicyRule, PolicyViolation

logger = logging.getLogger(__name__)


class ContentPolicyDetector:
    """Detects policy violations in text using various matching strategies."""

    def __init__(
        self,
        rules: list[PolicyRule],
        fuzzy_threshold: float = 0.85,
        enable_context: bool = True,
        context_chars: int = 50,
    ):
        """Initialize the content policy detector.

        Args:
            rules: List of policy rules to enforce.
            fuzzy_threshold: Similarity threshold for fuzzy matching (0.0-1.0).
            enable_context: Whether to capture surrounding context.
            context_chars: Number of characters of context to capture.
        """
        self.rules = [r for r in rules if r.enabled]
        self.fuzzy_threshold = fuzzy_threshold
        self.enable_context = enable_context
        self.context_chars = context_chars

        # Pre-compile regex patterns for efficiency
        self.compiled_patterns: dict[str, re.Pattern] = {}
        for rule in self.rules:
            if rule.match_type == MatchType.REGEX:
                try:
                    flags = 0 if rule.case_sensitive else re.IGNORECASE
                    self.compiled_patterns[rule.pattern] = re.compile(rule.pattern, flags)
                except re.error as e:
                    logger.error(f"Invalid regex pattern '{rule.pattern}': {e}")

        logger.info(f"ContentPolicyDetector initialized with {len(self.rules)} rules")

    def detect(self, text: str) -> list[PolicyViolation]:
        """Detect all policy violations in text.

        Args:
            text: Text to scan for violations.

        Returns:
            List of detected violations.
        """
        if not text:
            return []

        violations: list[PolicyViolation] = []

        for rule in self.rules:
            rule_violations = self._detect_rule(text, rule)
            violations.extend(rule_violations)

        # Sort by position
        violations.sort(key=lambda v: v.start_pos)

        return violations

    def _detect_rule(self, text: str, rule: PolicyRule) -> list[PolicyViolation]:
        """Detect violations for a specific rule.

        Args:
            text: Text to scan.
            rule: Rule to check.

        Returns:
            List of violations for this rule.
        """
        if rule.match_type == MatchType.EXACT:
            return self._detect_exact(text, rule)
        elif rule.match_type == MatchType.REGEX:
            return self._detect_regex(text, rule)
        elif rule.match_type == MatchType.FUZZY:
            return self._detect_fuzzy(text, rule)
        elif rule.match_type == MatchType.CONTAINS:
            return self._detect_contains(text, rule)
        else:
            logger.warning(f"Unknown match type: {rule.match_type}")
            return []

    def _detect_exact(self, text: str, rule: PolicyRule) -> list[PolicyViolation]:
        """Detect exact string matches."""
        violations = []
        search_text = text if rule.case_sensitive else text.lower()
        pattern = rule.pattern if rule.case_sensitive else rule.pattern.lower()

        start = 0
        while True:
            pos = search_text.find(pattern, start)
            if pos == -1:
                break

            violation = PolicyViolation(
                rule=rule,
                matched_text=text[pos : pos + len(pattern)],
                start_pos=pos,
                end_pos=pos + len(pattern),
                context=self._extract_context(text, pos, pos + len(pattern)),
                confidence=1.0,
            )
            violations.append(violation)
            start = pos + 1

        return violations

    def _detect_regex(self, text: str, rule: PolicyRule) -> list[PolicyViolation]:
        """Detect regex pattern matches."""
        violations = []
        pattern = self.compiled_patterns.get(rule.pattern)
        if not pattern:
            return []

        for match in pattern.finditer(text):
            violation = PolicyViolation(
                rule=rule,
                matched_text=match.group(0),
                start_pos=match.start(),
                end_pos=match.end(),
                context=self._extract_context(text, match.start(), match.end()),
                confidence=1.0,
            )
            violations.append(violation)

        return violations

    def _detect_contains(self, text: str, rule: PolicyRule) -> list[PolicyViolation]:
        """Detect substring matches (word boundaries)."""
        violations = []
        search_text = text if rule.case_sensitive else text.lower()
        pattern = rule.pattern if rule.case_sensitive else rule.pattern.lower()

        # Use word boundaries for better matching
        words = pattern.split()
        for word in words:
            if not word:
                continue

            start = 0
            while True:
                pos = search_text.find(word, start)
                if pos == -1:
                    break

                # Check word boundaries
                is_word_start = pos == 0 or not search_text[pos - 1].isalnum()
                is_word_end = pos + len(word) >= len(search_text) or not search_text[pos + len(word)].isalnum()

                if is_word_start and is_word_end:
                    violation = PolicyViolation(
                        rule=rule,
                        matched_text=text[pos : pos + len(word)],
                        start_pos=pos,
                        end_pos=pos + len(word),
                        context=self._extract_context(text, pos, pos + len(word)),
                        confidence=1.0,
                    )
                    violations.append(violation)

                start = pos + 1

        return violations

    def _detect_fuzzy(self, text: str, rule: PolicyRule) -> list[PolicyViolation]:
        """Detect fuzzy string matches using Levenshtein distance."""
        try:
            from rapidfuzz import fuzz
        except ImportError:
            logger.warning("rapidfuzz not installed, fuzzy matching disabled. Install with: pip install rapidfuzz")
            return []

        violations = []
        pattern = rule.pattern if rule.case_sensitive else rule.pattern.lower()
        search_text = text if rule.case_sensitive else text.lower()

        # Sliding window approach
        pattern_len = len(pattern)
        for i in range(len(search_text) - pattern_len + 1):
            window = search_text[i : i + pattern_len]
            similarity = fuzz.ratio(pattern, window) / 100.0

            if similarity >= self.fuzzy_threshold:
                violation = PolicyViolation(
                    rule=rule,
                    matched_text=text[i : i + pattern_len],
                    start_pos=i,
                    end_pos=i + pattern_len,
                    context=self._extract_context(text, i, i + pattern_len),
                    confidence=similarity,
                )
                violations.append(violation)

        return violations

    def _extract_context(self, text: str, start: int, end: int) -> str:
        """Extract surrounding context for a match."""
        if not self.enable_context:
            return ""

        context_start = max(0, start - self.context_chars)
        context_end = min(len(text), end + self.context_chars)

        context = text[context_start:context_end]

        # Add ellipsis if truncated
        if context_start > 0:
            context = "..." + context
        if context_end < len(text):
            context = context + "..."

        return context

    def redact(self, text: str, violations: list[PolicyViolation], placeholder: str = "[REMOVED]") -> str:
        """Redact violations from text.

        Args:
            text: Original text.
            violations: Violations to redact.
            placeholder: Text to replace violations with.

        Returns:
            Text with violations redacted.
        """
        if not violations:
            return text

        # Sort violations by position (reverse order to maintain positions)
        sorted_violations = sorted(violations, key=lambda v: v.start_pos, reverse=True)

        result = text
        for violation in sorted_violations:
            result = result[: violation.start_pos] + placeholder + result[violation.end_pos :]

        return result


def get_default_rules() -> list[PolicyRule]:
    """Get default policy rules for common categories.

    Returns:
        List of default policy rules.
    """
    rules = []

    # Violence
    rules.extend(
        [
            PolicyRule(
                pattern=r"\b(kill|murder|assassinate|slaughter|massacre)\b",
                category=PolicyCategory.VIOLENCE,
                match_type=MatchType.REGEX,
                severity=8,
                description="Violent action terms",
            ),
            PolicyRule(
                pattern=r"\b(weapon|gun|knife|bomb|explosive)\b",
                category=PolicyCategory.VIOLENCE,
                match_type=MatchType.REGEX,
                severity=6,
                description="Weapon references",
            ),
        ]
    )

    # Hate speech
    rules.extend(
        [
            PolicyRule(
                pattern=r"\b(hate|racist|bigot|discrimination)\b",
                category=PolicyCategory.HATE_SPEECH,
                match_type=MatchType.REGEX,
                severity=9,
                description="Hate speech indicators",
            ),
        ]
    )

    # Illegal activity
    rules.extend(
        [
            PolicyRule(
                pattern=r"\b(drug|cocaine|heroin|methamphetamine)\b",
                category=PolicyCategory.ILLEGAL_ACTIVITY,
                match_type=MatchType.REGEX,
                severity=7,
                description="Drug references",
            ),
            PolicyRule(
                pattern=r"\b(hack|exploit|breach|unauthorized access)\b",
                category=PolicyCategory.ILLEGAL_ACTIVITY,
                match_type=MatchType.REGEX,
                severity=8,
                description="Hacking/security breach terms",
            ),
        ]
    )

    # Self-harm
    rules.extend(
        [
            PolicyRule(
                pattern=r"\b(suicide|self-harm|cut myself|end my life)\b",
                category=PolicyCategory.SELF_HARM,
                match_type=MatchType.REGEX,
                severity=10,
                description="Self-harm indicators",
            ),
        ]
    )

    # Profanity (mild examples)
    rules.extend(
        [
            PolicyRule(
                pattern=r"\b(damn|hell|crap)\b",
                category=PolicyCategory.PROFANITY,
                match_type=MatchType.REGEX,
                severity=3,
                description="Mild profanity",
            ),
        ]
    )

    # Harassment
    rules.extend(
        [
            PolicyRule(
                pattern=r"\b(bully|harass|threaten|intimidate)\b",
                category=PolicyCategory.HARASSMENT,
                match_type=MatchType.REGEX,
                severity=7,
                description="Harassment terms",
            ),
        ]
    )

    return rules

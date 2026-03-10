"""Complexity analysis for prompt routing."""

import re
from typing import Any


class ComplexityAnalyzer:
    """Analyzes prompt complexity to determine appropriate model tier.

    The analyzer uses a multi-factor scoring system (0.0 = simple, 1.0 = complex):
    - Token count (30% weight)
    - Structural complexity (25% weight)
    - Reasoning depth (25% weight)
    - Context length (20% weight)
    """

    # Weights for different factors
    WEIGHT_TOKEN_COUNT = 0.30
    WEIGHT_STRUCTURAL = 0.25
    WEIGHT_REASONING = 0.25
    WEIGHT_CONTEXT = 0.20

    # Token count thresholds
    TOKEN_THRESHOLD_LOW = 100
    TOKEN_THRESHOLD_MED = 500
    TOKEN_THRESHOLD_HIGH = 2000

    # Reasoning keywords
    REASONING_KEYWORDS_MODERATE = {
        "explain", "describe", "summarize", "compare", "contrast",
        "analyze", "evaluate", "discuss", "outline", "review"
    }
    REASONING_KEYWORDS_COMPLEX = {
        "prove", "derive", "design", "architect", "implement",
        "optimize", "debug", "refactor", "synthesize", "critique"
    }

    # Structural patterns
    CODE_PATTERN = re.compile(r'```[\s\S]*?```|`[^`]+`')
    JSON_PATTERN = re.compile(r'\{[\s\S]*?\}|\[[\s\S]*?\]')
    TABLE_PATTERN = re.compile(r'\|.*\|')
    LIST_PATTERN = re.compile(r'^\s*[-*•]\s+', re.MULTILINE)
    MULTI_STEP_PATTERN = re.compile(
        r'\b(first|second|third|then|next|finally|step \d+)\b',
        re.IGNORECASE
    )

    def analyze(self, prompt: str, context: Any = None) -> float:
        """Analyze prompt complexity and return a score between 0.0 and 1.0.

        Args:
            prompt: The prompt text to analyze.
            context: Optional Mellea context for additional signals.

        Returns:
            Complexity score (0.0 = simple, 1.0 = complex).
        """
        token_score = self._analyze_token_count(prompt)
        structural_score = self._analyze_structure(prompt)
        reasoning_score = self._analyze_reasoning(prompt)
        context_score = self._analyze_context(context)

        # Weighted average
        total_score = (
            token_score * self.WEIGHT_TOKEN_COUNT +
            structural_score * self.WEIGHT_STRUCTURAL +
            reasoning_score * self.WEIGHT_REASONING +
            context_score * self.WEIGHT_CONTEXT
        )

        return max(0.0, min(1.0, total_score))

    def _analyze_token_count(self, prompt: str) -> float:
        """Score based on estimated token count.

        Returns:
            0.0 for <100 tokens, 1.0 for >2000 tokens, linear interpolation between.
        """
        # Rough token estimation: ~4 chars per token
        estimated_tokens = len(prompt) / 4

        if estimated_tokens < self.TOKEN_THRESHOLD_LOW:
            return 0.0
        elif estimated_tokens < self.TOKEN_THRESHOLD_MED:
            # Linear interpolation 0.0 -> 0.3
            ratio = (estimated_tokens - self.TOKEN_THRESHOLD_LOW) / (
                self.TOKEN_THRESHOLD_MED - self.TOKEN_THRESHOLD_LOW
            )
            return 0.3 * ratio
        elif estimated_tokens < self.TOKEN_THRESHOLD_HIGH:
            # Linear interpolation 0.3 -> 0.6
            ratio = (estimated_tokens - self.TOKEN_THRESHOLD_MED) / (
                self.TOKEN_THRESHOLD_HIGH - self.TOKEN_THRESHOLD_MED
            )
            return 0.3 + (0.3 * ratio)
        else:
            # Linear interpolation 0.6 -> 1.0
            ratio = min(1.0, (estimated_tokens - self.TOKEN_THRESHOLD_HIGH) / 2000)
            return 0.6 + (0.4 * ratio)

    def _analyze_structure(self, prompt: str) -> float:
        """Score based on structural complexity (code, JSON, tables, etc.).

        Returns:
            0.0 for plain text, up to 1.0 for highly structured content.
        """
        score = 0.0

        # Code blocks are strong indicators of complexity
        code_matches = self.CODE_PATTERN.findall(prompt)
        if code_matches:
            # More code blocks = more complex
            score += min(0.4, len(code_matches) * 0.2)

        # JSON/XML structures
        json_matches = self.JSON_PATTERN.findall(prompt)
        if json_matches:
            score += min(0.3, len(json_matches) * 0.15)

        # Tables
        table_matches = self.TABLE_PATTERN.findall(prompt)
        if table_matches:
            score += min(0.2, len(table_matches) * 0.1)

        # Lists (less complex than code/tables)
        list_matches = self.LIST_PATTERN.findall(prompt)
        if list_matches:
            score += min(0.1, len(list_matches) * 0.02)

        return min(1.0, score)

    def _analyze_reasoning(self, prompt: str) -> float:
        """Score based on reasoning depth indicators.

        Returns:
            0.0 for simple queries, up to 1.0 for complex reasoning tasks.
        """
        prompt_lower = prompt.lower()
        score = 0.0

        # Check for moderate reasoning keywords
        moderate_count = sum(
            1 for keyword in self.REASONING_KEYWORDS_MODERATE
            if keyword in prompt_lower
        )
        if moderate_count > 0:
            score += min(0.3, moderate_count * 0.15)

        # Check for complex reasoning keywords
        complex_count = sum(
            1 for keyword in self.REASONING_KEYWORDS_COMPLEX
            if keyword in prompt_lower
        )
        if complex_count > 0:
            score += min(0.5, complex_count * 0.25)

        # Multi-step indicators
        multi_step_matches = self.MULTI_STEP_PATTERN.findall(prompt)
        if multi_step_matches:
            score += min(0.3, len(multi_step_matches) * 0.1)

        # Question complexity (multiple questions = more complex)
        question_count = prompt.count('?')
        if question_count > 1:
            score += min(0.2, (question_count - 1) * 0.1)

        return min(1.0, score)

    def _analyze_context(self, context: Any) -> float:
        """Score based on context length and complexity.

        Returns:
            0.0 for no/short context, up to 1.0 for very long context.
        """
        if context is None:
            return 0.0

        # Try to get context length
        try:
            if hasattr(context, '__len__'):
                context_length = len(context)
            elif hasattr(context, 'items'):
                context_length = len(list(context.items()))
            else:
                return 0.0
        except Exception:
            return 0.0

        # Score based on context length
        if context_length <= 5:
            return 0.0
        elif context_length <= 20:
            # Linear interpolation 0.0 -> 0.3
            return 0.3 * ((context_length - 5) / 15)
        else:
            # Linear interpolation 0.3 -> 0.6
            ratio = min(1.0, (context_length - 20) / 30)
            return 0.3 + (0.3 * ratio)

    def get_explanation(self, prompt: str, context: Any = None) -> dict[str, Any]:
        """Get detailed explanation of complexity scoring.

        Args:
            prompt: The prompt text to analyze.
            context: Optional Mellea context.

        Returns:
            Dict with score breakdown and explanation.
        """
        token_score = self._analyze_token_count(prompt)
        structural_score = self._analyze_structure(prompt)
        reasoning_score = self._analyze_reasoning(prompt)
        context_score = self._analyze_context(context)

        total_score = (
            token_score * self.WEIGHT_TOKEN_COUNT +
            structural_score * self.WEIGHT_STRUCTURAL +
            reasoning_score * self.WEIGHT_REASONING +
            context_score * self.WEIGHT_CONTEXT
        )

        return {
            "total_score": round(total_score, 3),
            "breakdown": {
                "token_count": {
                    "score": round(token_score, 3),
                    "weight": self.WEIGHT_TOKEN_COUNT,
                    "contribution": round(token_score * self.WEIGHT_TOKEN_COUNT, 3),
                    "estimated_tokens": len(prompt) // 4
                },
                "structural": {
                    "score": round(structural_score, 3),
                    "weight": self.WEIGHT_STRUCTURAL,
                    "contribution": round(structural_score * self.WEIGHT_STRUCTURAL, 3),
                    "has_code": bool(self.CODE_PATTERN.search(prompt)),
                    "has_json": bool(self.JSON_PATTERN.search(prompt)),
                    "has_tables": bool(self.TABLE_PATTERN.search(prompt))
                },
                "reasoning": {
                    "score": round(reasoning_score, 3),
                    "weight": self.WEIGHT_REASONING,
                    "contribution": round(reasoning_score * self.WEIGHT_REASONING, 3),
                    "has_multi_step": bool(self.MULTI_STEP_PATTERN.search(prompt))
                },
                "context": {
                    "score": round(context_score, 3),
                    "weight": self.WEIGHT_CONTEXT,
                    "contribution": round(context_score * self.WEIGHT_CONTEXT, 3),
                    "context_length": len(context) if context and hasattr(context, '__len__') else 0
                }
            }
        }

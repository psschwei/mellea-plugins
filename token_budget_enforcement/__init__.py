"""Token Budget Enforcement Plugin for Mellea.

This plugin enforces token usage limits at multiple levels to prevent runaway costs.

Example:
    >>> from token_budget_enforcement import TokenBudgetEnforcer, BudgetConfig
    >>> from mellea import start_session
    >>>
    >>> config = BudgetConfig(
    ...     session_token_limit=10000,
    ...     enforcement_mode="strict"
    ... )
    >>> enforcer = TokenBudgetEnforcer(config)
    >>>
    >>> with start_session(backend="ollama", plugins=[enforcer]) as m:
    ...     result = m.instruct("What is machine learning?")
"""

from .config import BudgetConfig, BudgetMetrics, BudgetStatus, TokenUsage
from .plugin import BudgetExceededError, TokenBudgetEnforcer

__all__ = [
    "TokenBudgetEnforcer",
    "BudgetConfig",
    "BudgetExceededError",
    "BudgetStatus",
    "BudgetMetrics",
    "TokenUsage",
]

__version__ = "0.1.0"

"""Multi-Model Ensemble plugin for combining outputs from multiple models."""

from multi_model_ensemble.config import MultiModelEnsembleConfig
from multi_model_ensemble.ensemble import (
    EnsembleResult,
    MultiModelEnsemble,
    VotingStrategy,
)
from multi_model_ensemble.plugin import MultiModelEnsemblePlugin

__all__ = [
    "MultiModelEnsembleConfig",
    "MultiModelEnsemble",
    "EnsembleResult",
    "VotingStrategy",
    "MultiModelEnsemblePlugin",
]

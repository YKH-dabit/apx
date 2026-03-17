"""AlphaContext - Context-driven feature pipeline for backtesting."""

from apx.core import FeatureKey, FeatureMeta
from apx.context import Context
from apx.context_view import ContextView
from apx.profile import (
    FeatureSpec,
    StageProfile,
    ContainerProfile,
    ResolvedProfile,
    PatchRecord,
)
from apx.wire import Wire
from apx.contract import ContractSpec, DEFAULT_CONTRACT_SPEC
from apx.defaults import make_signal_profile, STANDARD_EXECUTION, STANDARD_SIZING, STANDARD_TRANSFORM

from apx.data import DataRegistry, DataSourcePipeline

__all__ = [
    "FeatureKey",
    "FeatureMeta",
    "Context",
    "ContextView",
    "FeatureSpec",
    "StageProfile",
    "ContainerProfile",
    "ResolvedProfile",
    "PatchRecord",
    "Wire",
    "ContractSpec",
    "DEFAULT_CONTRACT_SPEC",
    "make_signal_profile",
    "STANDARD_EXECUTION",
    "STANDARD_SIZING",
    "STANDARD_TRANSFORM",
    "DataRegistry",
    "DataSourcePipeline",
]

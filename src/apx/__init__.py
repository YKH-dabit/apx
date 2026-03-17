"""AlphaContext - Context-driven feature pipeline for backtesting."""

from apx.context import Context
from apx.context_view import ContextView
from apx.contract import DEFAULT_CONTRACT_SPEC, ContractSpec
from apx.core import FeatureKey, FeatureMeta
from apx.data import DataRegistry, DataSourcePipeline
from apx.defaults import (
    STANDARD_EXECUTION,
    STANDARD_SIZING,
    STANDARD_TRANSFORM,
    make_signal_profile,
)
from apx.profile import (
    ContainerProfile,
    FeatureSpec,
    PatchRecord,
    ResolvedProfile,
    StageProfile,
)
from apx.wire import Wire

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

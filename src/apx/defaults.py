"""Default stage profiles for common use cases."""

from __future__ import annotations

from apx.profile import ContainerProfile, FeatureSpec, StageProfile

STANDARD_TRANSFORM = StageProfile(
    name="standard",
    stage="transform",
    features=[
        FeatureSpec("returns", {"period": 1}, "compute_returns", [("raw", "close")], 1),
    ],
)

STANDARD_SIZING = StageProfile(
    name="standard",
    stage="sizing",
    features=[
        FeatureSpec("target_position", {"kelly": 1.0}, "compute_target_position", [], 0),
    ],
)

STANDARD_EXECUTION = StageProfile(
    name="standard",
    stage="execution",
    features=[
        FeatureSpec("actual_position", {}, "compute_actual_position", [], 0),
        FeatureSpec("pnl", {}, "compute_pnl", [], 1),
        FeatureSpec("equity", {"initial": 1.0}, "compute_equity", [], 0),
        FeatureSpec("drawdown", {}, "compute_drawdown", [], 0),
    ],
)


def make_signal_profile(
    name: str,
    signal_features: list[FeatureSpec],
    *,
    kelly: float = 1.0,
    initial_equity: float = 1.0,
) -> ContainerProfile:
    """
    Build a standard profile from signal features only.

    Args:
        name: Profile name
        signal_features: List of FeatureSpec for the signal stage
        kelly: Kelly fraction for position sizing (default: 1.0)
        initial_equity: Initial equity (default: 1.0)

    Returns:
        Full ContainerProfile ready for Wire.run(bars)
    """
    sizing_features = [
        FeatureSpec("target_position", {"kelly": kelly}, "compute_target_position", [], 0),
    ]
    execution_features = [
        FeatureSpec("actual_position", {}, "compute_actual_position", [], 0),
        FeatureSpec("pnl", {}, "compute_pnl", [], 1),
        FeatureSpec("equity", {"initial": initial_equity}, "compute_equity", [], 0),
        FeatureSpec("drawdown", {}, "compute_drawdown", [], 0),
    ]
    return ContainerProfile(
        name=name,
        stages={
            "transform": STANDARD_TRANSFORM,
            "signal": StageProfile(
                name="custom",
                stage="signal",
                features=list(signal_features),
            ),
            "ensemble": StageProfile(
                name="standard",
                stage="ensemble",
                features=[
                    FeatureSpec("composite_signal", {"weights": "equal"}, "compute_composite_signal", [], 0),
                ],
            ),
            "sizing": StageProfile(
                name="standard",
                stage="sizing",
                features=sizing_features,
            ),
            "execution": StageProfile(
                name="standard",
                stage="execution",
                features=execution_features,
            ),
        },
    )

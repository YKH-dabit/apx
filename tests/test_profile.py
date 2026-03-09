"""Tests for profile: FeatureSpec, StageProfile, ContainerProfile, ResolvedProfile."""


from apx import ContainerProfile, FeatureSpec, StageProfile, Wire


def test_feature_spec() -> None:
    """FeatureSpec structure."""
    spec = FeatureSpec("sigma", {"lookback": 60}, "compute_sigma", [("raw", "close")], 60)
    assert spec.name == "sigma"
    assert spec.compute_fn == "compute_sigma"
    assert spec.params == {"lookback": 60}
    assert spec.deps == [("raw", "close")]
    assert spec.warmup == 60


def test_stage_profile() -> None:
    """StageProfile structure."""
    spec = FeatureSpec("sigma", {"lookback": 60}, "compute_sigma", [("raw", "close")], 60)
    sp = StageProfile("standard", "transform", [spec])
    assert sp.stage == "transform"
    assert len(sp.features) == 1
    assert sp.features[0].name == "sigma"


def test_container_profile() -> None:
    """ContainerProfile structure."""
    spec = FeatureSpec("sigma", {"lookback": 60}, "compute_sigma", [("raw", "close")], 60)
    sp = StageProfile("standard", "transform", [spec])
    cp = ContainerProfile("demo", {"transform": sp})
    assert cp.name == "demo"
    assert "transform" in cp.stages


def test_resolved_profile(default_profile) -> None:
    """Wire.resolve() returns ResolvedProfile."""
    wire = Wire(default_profile)
    resolved = wire.resolve()
    assert resolved.name == "demo_experiment"
    assert "transform" in resolved.stages
    assert hasattr(resolved, "patches")
    assert hasattr(resolved, "created_at")

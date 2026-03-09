"""Tests for Wire: validate, patch, run."""


from apx import StageProfile, Wire


def test_wire_validate(default_profile) -> None:
    """validate() passes when errs empty."""
    wire = Wire(default_profile)
    errs = wire.validate()
    assert errs == []


def test_wire_patch(default_profile) -> None:
    """patch updates params, resolve reflects change."""
    wire = Wire(default_profile)
    wire.patch("sizing", "target_position", kelly=0.30)
    resolved = wire.resolve()
    found = False
    for sp in resolved.stages.get("sizing", StageProfile("", "", [])).features:
        if sp.name == "target_position" and sp.params.get("kelly") == 0.30:
            found = True
            break
    assert found


def test_wire_run(synthetic_bars, default_profile) -> None:
    """run: ctx has raw + all stage features."""
    wire = Wire(default_profile)
    ctx = wire.run(synthetic_bars)
    raw_keys = ctx.keys(stage="raw")
    assert len(raw_keys) >= 5
    total = len(ctx.keys())
    assert total >= 10
    assert ctx._profile is not None

"""Tests for core: FeatureKey, FeatureMeta."""


from apx import FeatureKey, FeatureMeta


def test_feature_key_encode() -> None:
    """FeatureKey encode: raw::close, with params."""
    k1 = FeatureKey("raw", "close")
    assert k1.encode() == "raw::close"

    k2 = FeatureKey("transform", "sigma", {"lookback": 60, "method": "ewma"})
    assert k2.encode() == "transform::sigma::lookback=60,method=ewma"


def test_feature_key_from_column_name() -> None:
    """FeatureKey from_column_name roundtrip."""
    k1 = FeatureKey("raw", "close")
    assert FeatureKey.from_column_name("raw::close") == k1

    k2 = FeatureKey("transform", "sigma", {"lookback": 60, "method": "ewma"})
    assert FeatureKey.from_column_name("transform::sigma::lookback=60,method=ewma") == k2


def test_feature_key_eq_hash() -> None:
    """FeatureKey equality and hash, dict key."""
    k1 = FeatureKey("raw", "close")
    k3 = FeatureKey.from_column_name("raw::close")
    assert k1 == k3 and hash(k1) == hash(k3)

    d = {k1: "x"}
    assert d[k1] == "x"


def test_feature_meta_to_dict_from_dict() -> None:
    """FeatureMeta to_dict/from_dict roundtrip."""
    k = FeatureKey("raw", "close")
    fm = FeatureMeta(key=k, deps=[], warmup=0, description="test")
    d = fm.to_dict()
    fm2 = FeatureMeta.from_dict(d, "raw::close")
    assert fm2.key == fm.key and fm2.warmup == fm.warmup

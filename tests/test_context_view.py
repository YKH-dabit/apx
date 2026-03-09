"""Tests for ContextView: [], query, df, meta, dependency_graph."""

import polars as pl

from apx import ContextView, FeatureKey


def test_view_getitem(ctx) -> None:
    """view['raw','close'], view[('raw','close')], view[FeatureKey(...)]."""
    view = ContextView(ctx)
    close1 = view["raw", "close"]
    close2 = view[("raw", "close")]
    close3 = view[FeatureKey("raw", "close")]
    assert len(close1) > 0
    assert close1.to_list() == close2.to_list() == close3.to_list()


def test_view_query(ctx) -> None:
    """view.query(stage='raw')."""
    view = ContextView(ctx)
    raw_df = view.query(stage="raw")
    assert "raw::close" in raw_df.columns or len(raw_df.columns) > 0


def test_view_df_meta_profile(ctx) -> None:
    """view.df, view.meta, view.profile."""
    view = ContextView(ctx)
    df = view.df
    assert isinstance(df, pl.DataFrame)
    meta = view.meta
    assert isinstance(meta, dict)
    assert view.profile is not None


def test_view_dependency_graph(ctx) -> None:
    """view.dependency_graph()."""
    view = ContextView(ctx)
    graph = view.dependency_graph()
    assert isinstance(graph, dict)
    for col, deps in graph.items():
        assert isinstance(deps, list)

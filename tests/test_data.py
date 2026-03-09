"""Tests for DataSource pipeline and DataRegistry."""


import polars as pl
import pytest

from apx.core import FeatureKey
from apx.data import (
    AssetClass,
    CSVSource,
    DataRegistry,
    DataSourcePipeline,
    HiveParquetSink,
    SchemaValidate,
    TimezoneNormalize,
)
from apx.wire import Wire


@pytest.fixture
def tmp_data_dir(tmp_path):
    """Create temp dir with CSV and run pipeline."""
    csv_path = tmp_path / "raw" / "test.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(
        {
            "datetime": ["2024-01-02 14:30:00", "2024-01-02 14:31:00", "2024-01-02 14:32:00"],
            "Open": [100.0, 100.1, 100.2],
            "High": [100.2, 100.3, 100.4],
            "Low": [99.9, 100.0, 100.1],
            "Last": [100.1, 100.2, 100.3],
            "Volume": [1000.0, 1100.0, 1200.0],
        }
    ).write_csv(csv_path)
    pipeline = DataSourcePipeline(
        CSVSource(
            str(csv_path),
            "ES",
            "futures",
            "datetime",
            "%Y-%m-%d %H:%M:%S",
            "US/Eastern",
            column_map={
                "datetime": "timestamp",
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Last": "close",
                "Volume": "volume",
            },
            instrument={"exchange": "CME"},
        ),
        [TimezoneNormalize("US/Eastern"), SchemaValidate()],
        HiveParquetSink(str(tmp_path / "processed"), overwrite=True),
    )
    pipeline.run()
    return tmp_path


def test_asset_class_enum() -> None:
    """AssetClass has expected values."""
    assert AssetClass.FUTURES.value == "futures"
    assert AssetClass.EQUITY.value == "equity"
    assert AssetClass.CRYPTO.value == "crypto"


def test_registry_load(tmp_data_dir) -> None:
    """DataRegistry loads data from pipeline output."""
    reg = DataRegistry(tmp_data_dir / "processed")
    assert reg.list_asset_classes() == ["futures"]
    assert reg.list_symbols() == [("futures", "ES")]
    df = reg.load("futures", "ES", start="2024-01-01", end="2024-12-31")
    assert len(df) == 3
    assert df.columns == ["timestamp", "open", "high", "low", "close", "volume"]


def test_registry_validate(tmp_data_dir) -> None:
    """DataRegistry.validate returns empty list when consistent."""
    reg = DataRegistry(tmp_data_dir / "processed")
    issues = reg.validate("futures", "ES")
    assert issues == []


def test_wire_run_with_data_source(tmp_data_dir, default_profile) -> None:
    """Wire.run with data_source sets ctx._data_source."""
    reg = DataRegistry(tmp_data_dir / "processed")
    df = reg.load("futures", "ES", start="2024-01-01", end="2024-12-31")
    data_source = reg.build_data_source("futures", "ES", df)
    wire = Wire(default_profile)
    ctx = wire.run(df, data_source=data_source)
    assert hasattr(ctx, "_data_source")
    assert ctx._data_source["asset_class"] == "futures"
    assert ctx._data_source["symbol"] == "ES"
    assert ctx._data_source["row_count"] == 3


def test_wire_run_extra_columns(default_profile) -> None:
    """Wire.run puts all columns (including extra) into raw stage."""
    bars = pl.DataFrame({
        "timestamp": [0, 1, 2],
        "open": [100.0, 100.1, 100.2],
        "high": [100.2, 100.3, 100.4],
        "low": [99.9, 100.0, 100.1],
        "close": [100.1, 100.2, 100.3],
        "volume": [1000.0, 1100.0, 1200.0],
        "vwap": [100.05, 100.15, 100.25],
    })
    wire = Wire(default_profile)
    ctx = wire.run(bars)
    assert ctx.has(FeatureKey("raw", "vwap"))
    vwap = ctx.get(FeatureKey("raw", "vwap"))
    assert len(vwap) == 3
    assert list(vwap) == [100.05, 100.15, 100.25]


def test_registry_load_columns_base(tmp_data_dir) -> None:
    """DataRegistry.load(columns="base") returns only OHLCV."""
    reg = DataRegistry(tmp_data_dir / "processed")
    df = reg.load("futures", "ES", start="2024-01-01", end="2024-12-31", columns="base")
    assert list(df.columns) == ["timestamp", "open", "high", "low", "close", "volume"]


def test_registry_column_info_missing_raises(tmp_data_dir) -> None:
    """DataRegistry.column_info raises KeyError for non-existent extra column."""
    reg = DataRegistry(tmp_data_dir / "processed")
    with pytest.raises(KeyError, match="does not have column 'funding_rate'"):
        reg.column_info("futures", "ES", "funding_rate")


def test_registry_load_nonexistent_extra_raises(tmp_data_dir) -> None:
    """DataRegistry.load(columns=[...]) raises KeyError when requesting non-existent extra."""
    reg = DataRegistry(tmp_data_dir / "processed")
    with pytest.raises(KeyError, match="does not have column 'funding_rate'"):
        reg.load("futures", "ES", start="2024-01-01", end="2024-12-31", columns=["timestamp", "close", "funding_rate"])


def test_pipeline_dry_run(tmp_data_dir) -> None:
    """Pipeline dry_run returns DryRunReport with quality."""
    csv_path = tmp_data_dir / "raw" / "test.csv"
    pipeline = DataSourcePipeline(
        CSVSource(
            str(csv_path),
            "ES",
            "futures",
            "datetime",
            "%Y-%m-%d %H:%M:%S",
            "US/Eastern",
            column_map={
                "datetime": "timestamp",
                "Open": "open",
                "High": "high",
                "Low": "low",
                "Last": "close",
                "Volume": "volume",
            },
        ),
        [TimezoneNormalize("US/Eastern"), SchemaValidate()],
        HiveParquetSink(str(tmp_data_dir / "processed"), overwrite=True),
    )
    dry = pipeline.dry_run()
    assert dry.row_count == 3
    assert "timestamp" in dry.schema
    assert dry.quality is not None

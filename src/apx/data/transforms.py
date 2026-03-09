"""Transform: clean, validate, standardize OHLCV data."""

from __future__ import annotations

from abc import ABC, abstractmethod

import polars as pl

from apx.data.schema import BASE_COLUMNS, validate_schema


class Transform(ABC):
    """Abstract transform: apply(df) -> df."""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        ...

    @abstractmethod
    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        ...

    @property
    def extra_columns(self) -> dict[str, dict]:
        """Optional. Return {col_name: {dtype, source, description, ...}} for computed extra columns."""
        return {}


class TimezoneNormalize(Transform):
    """Convert timestamp from tz_source to UTC."""

    def __init__(self, tz_source: str, tz_target: str = "UTC"):
        self.tz_source = tz_source
        self.tz_target = tz_target

    @property
    def name(self) -> str:
        return "TimezoneNormalize"

    @property
    def description(self) -> str:
        return f"Convert {self.tz_source} -> {self.tz_target}"

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        if "timestamp" not in df.columns:
            return df
        ts = df["timestamp"]
        if not hasattr(ts.dtype, "time_zone"):
            return df
        tz = getattr(ts.dtype, "time_zone", None)
        if tz == self.tz_target:
            return df
        if tz is None:
            return df.with_columns(
                pl.col("timestamp").dt.replace_time_zone(self.tz_source).dt.convert_time_zone(self.tz_target)
            )
        return df.with_columns(pl.col("timestamp").dt.convert_time_zone(self.tz_target))


class ResampleOHLCV(Transform):
    """Resample tick/second data to 1-min bars. Skip if already 1-min."""

    def __init__(
        self,
        source_freq: str | None = None,
        target_freq: str = "1min",
        agg_rules: dict | None = None,
    ):
        self.source_freq = source_freq
        self.target_freq = target_freq
        self.agg_rules = agg_rules or {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }

    @property
    def name(self) -> str:
        return "ResampleOHLCV"

    @property
    def description(self) -> str:
        return f"Resample to {self.target_freq}"

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        if "timestamp" not in df.columns:
            return df
        freq_map = {"1min": "1m", "5min": "5m", "15min": "15m", "60min": "1h"}
        every = freq_map.get(self.target_freq, "1m")
        df_sorted = df.sort("timestamp")
        agg_exprs = []
        for col, rule in self.agg_rules.items():
            if col not in df.columns:
                continue
            if rule == "first":
                agg_exprs.append(pl.col(col).first().alias(col))
            elif rule == "last":
                agg_exprs.append(pl.col(col).last().alias(col))
            elif rule == "max":
                agg_exprs.append(pl.col(col).max().alias(col))
            elif rule == "min":
                agg_exprs.append(pl.col(col).min().alias(col))
            elif rule == "sum":
                agg_exprs.append(pl.col(col).sum().alias(col))
            else:
                agg_exprs.append(pl.col(col).first().alias(col))
        resampled = (
            df_sorted.group_by_dynamic("timestamp", every=every, closed="left")
            .agg(agg_exprs)
            .sort("timestamp")
        )
        return resampled


class SessionFilter(Transform):
    """Keep only bars within session hours. Removes pre/post market."""

    def __init__(
        self,
        start_time: str = "09:30",
        end_time: str = "16:00",
        tz: str = "US/Eastern",
        exclude_dates: list[str] | None = None,
    ):
        self.start_time = start_time
        self.end_time = end_time
        self.tz = tz
        self.exclude_dates = set(exclude_dates or [])

    @property
    def name(self) -> str:
        return "SessionFilter"

    @property
    def description(self) -> str:
        return f"Filter {self.start_time}-{self.end_time} {self.tz}"

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        if "timestamp" not in df.columns:
            return df
        ts_local = pl.col("timestamp").dt.convert_time_zone(self.tz)
        time_str = ts_local.dt.strftime("%H:%M")
        date_str = ts_local.dt.strftime("%Y-%m-%d")
        mask = (time_str >= self.start_time) & (time_str <= self.end_time)
        if self.exclude_dates:
            mask = mask & ~date_str.is_in(list(self.exclude_dates))
        return df.filter(mask)


class GapFill(Transform):
    """Fill missing 1-min bars. method: forward, interpolate, mark_only."""

    def __init__(
        self,
        method: str = "forward",
        max_gap: int = 5,
        fill_volume: float = 0,
    ):
        self.method = method
        self.max_gap = max_gap
        self.fill_volume = fill_volume
        self.last_gaps_detected = 0
        self.last_gaps_filled = 0

    @property
    def name(self) -> str:
        return "GapFill"

    @property
    def description(self) -> str:
        return f"Gap fill {self.method}, max_gap={self.max_gap}"

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        from datetime import timedelta

        if "timestamp" not in df.columns or df.is_empty():
            self.last_gaps_detected = 0
            self.last_gaps_filled = 0
            return df
        df_sorted = df.sort("timestamp")
        diff_min = df_sorted.select(
            pl.col("timestamp").diff().dt.total_minutes().alias("dm")
        )["dm"]
        gap_mask = diff_min > 1
        self.last_gaps_detected = int(gap_mask.sum() or 0)
        if self.method == "mark_only":
            self.last_gaps_filled = 0
            return df_sorted
        rows = df_sorted.to_dicts()
        filled_rows: list[dict] = []
        filled = 0
        for i, row in enumerate(rows):
            filled_rows.append(dict(row))
            if i == 0:
                continue
            prev = rows[i - 1]
            prev_ts = prev["timestamp"]
            curr_ts = row["timestamp"]
            delta_min = (curr_ts - prev_ts).total_seconds() / 60
            if delta_min > 1:
                to_fill = min(int(delta_min) - 1, self.max_gap)
                for j in range(1, to_fill + 1):
                    fill_ts = prev_ts + timedelta(minutes=j)
                    fill_row = dict(prev)
                    fill_row["timestamp"] = fill_ts
                    if self.method == "forward":
                        c = prev["close"]
                        fill_row["open"] = fill_row["high"] = fill_row["low"] = fill_row["close"] = c
                        fill_row["volume"] = self.fill_volume
                    filled_rows.append(fill_row)
                    filled += 1
        self.last_gaps_filled = filled
        if filled > 0:
            return pl.DataFrame(filled_rows).sort("timestamp")
        return df_sorted


class OutlierFilter(Transform):
    """Detect/cap/remove outliers. method: zscore, iqr, price_jump."""

    def __init__(
        self,
        method: str = "zscore",
        threshold: float = 5.0,
        action: str = "cap",
    ):
        self.method = method
        self.threshold = threshold
        self.action = action
        self.last_outliers_detected = 0
        self.last_outliers_handled = 0

    @property
    def name(self) -> str:
        return "OutlierFilter"

    @property
    def description(self) -> str:
        return f"{self.method} threshold={self.threshold} action={self.action}"

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        if "close" not in df.columns or df.is_empty():
            self.last_outliers_detected = 0
            self.last_outliers_handled = 0
            return df
        if self.method == "zscore":
            mean = df["close"].mean()
            std = df["close"].std()
            if std is None or std == 0:
                self.last_outliers_detected = 0
                self.last_outliers_handled = 0
                return df
            z = (df["close"] - mean) / std
            mask = (z.abs() > self.threshold)
        elif self.method == "iqr":
            q1 = df["close"].quantile(0.25)
            q3 = df["close"].quantile(0.75)
            iqr = q3 - q1
            if iqr is None or iqr == 0:
                self.last_outliers_detected = 0
                self.last_outliers_handled = 0
                return df
            lo = q1 - self.threshold * iqr
            hi = q3 + self.threshold * iqr
            mask = (df["close"] < lo) | (df["close"] > hi)
        else:
            returns = df["close"] / df["close"].shift(1) - 1
            returns = returns.fill_null(0)
            mean_ret = returns.mean()
            std_ret = returns.std()
            if std_ret is None or std_ret == 0:
                self.last_outliers_detected = 0
                self.last_outliers_handled = 0
                return df
            z = (returns - mean_ret) / std_ret
            mask = (z.abs() > self.threshold)
        n = mask.sum()
        self.last_outliers_detected = int(n) if n is not None else 0
        if self.action == "remove":
            df = df.filter(~mask)
            self.last_outliers_handled = self.last_outliers_detected
        elif self.action == "cap" and self.last_outliers_detected > 0:
            if self.method == "zscore":
                upper = mean + self.threshold * std
                lower = mean - self.threshold * std
                df = df.with_columns(
                    pl.col("close").clip(lower, upper).alias("close")
                )
            elif self.method == "iqr":
                df = df.with_columns(
                    pl.col("close").clip(lo, hi).alias("close")
                )
            elif self.method == "price_jump":
                prev_close = df["close"].shift(1).fill_null(df["close"])
                df = df.with_columns(
                    pl.col("close").clip(
                        prev_close * (1 - self.threshold * std_ret),
                        prev_close * (1 + self.threshold * std_ret),
                    ).alias("close")
                )
            self.last_outliers_handled = self.last_outliers_detected
        else:
            self.last_outliers_handled = 0
        return df


class SchemaValidate(Transform):
    """Validate final schema. Raises on failure."""

    def __init__(
        self,
        required_columns: tuple[str, ...] = BASE_COLUMNS,
        check_monotonic: bool = True,
        check_ohlc_consistency: bool = True,
        check_no_nulls: bool = True,
    ):
        self.required_columns = required_columns
        self.check_monotonic = check_monotonic
        self.check_ohlc_consistency = check_ohlc_consistency
        self.check_no_nulls = check_no_nulls

    @property
    def name(self) -> str:
        return "SchemaValidate"

    @property
    def description(self) -> str:
        return "Validate OHLCV schema"

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        validate_schema(
            df,
            required_columns=self.required_columns,
            check_monotonic=self.check_monotonic,
            check_ohlc_consistency=self.check_ohlc_consistency,
            check_no_nulls=self.check_no_nulls,
        )
        return df

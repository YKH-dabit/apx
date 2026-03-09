"""FinMind datasource: Taiwan futures tick fetch and OHLCV pipeline."""

from apx.datasource.finmind.api import fetch_raw
from apx.datasource.finmind.continuous_contract import (
    extend_futures,
    get_continuous_contract_series,
    get_contract_for_date,
)
from apx.datasource.finmind.fetch import (
    build_pick_contracte_date_map,
    fetch_tick_range,
    fetch_tick_single_day,
)
from apx.datasource.finmind.pipeline import (
    run_fetch_tick,
    run_tick_to_ohlcv,
    run_tick_to_ohlcv_chunked,
)
from apx.datasource.finmind.process import ProcessTwFuturesTick
from apx.datasource.finmind.source import FinMindTickSource
from apx.datasource.finmind.tick_to_ohlcv import TickToOHLCV
from apx.datasource.finmind.trading_dates import run_trading_dates, trading_dates

__all__ = [
    "fetch_raw",
    "extend_futures",
    "get_continuous_contract_series",
    "get_contract_for_date",
    "build_pick_contracte_date_map",
    "fetch_tick_single_day",
    "fetch_tick_range",
    "run_fetch_tick",
    "run_tick_to_ohlcv",
    "run_tick_to_ohlcv_chunked",
    "ProcessTwFuturesTick",
    "TickToOHLCV",
    "FinMindTickSource",
    "trading_dates",
    "run_trading_dates",
]

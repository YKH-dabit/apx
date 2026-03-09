"""FinMind API client for fetching Taiwan market data."""

from __future__ import annotations

import aiohttp
import polars as pl

FM_BASE_URL = "https://api.finmindtrade.com/api/v4"
FM_DATA_URL = f"{FM_BASE_URL}/data"


async def fetch_raw(
    *,
    token: str,
    dataset: str,
    data_id: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    **query_params: str,
) -> pl.DataFrame:
    """
    Fetch raw data from FinMind API (/api/v4/data).

    Returns:
        Raw DataFrame from API response.
    """
    params: dict[str, str] = {"dataset": dataset}
    if data_id is not None:
        params["data_id"] = data_id
    if start_date is not None:
        params["start_date"] = start_date
    if end_date is not None:
        params["end_date"] = end_date
    params.update(query_params)

    headers = {"Authorization": f"Bearer {token}"}

    async with aiohttp.ClientSession() as session:
        async with session.get(FM_DATA_URL, headers=headers, params=params) as resp:
            data = await resp.json()

    return pl.DataFrame(data["data"])

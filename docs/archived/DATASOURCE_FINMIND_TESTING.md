> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# FinMind Datasource 測試說明

## 1. 總覽

### 測試目的

驗證 apx.datasource.finmind 各模組行為：

- continuous_contract: extend_futures, get_continuous_contract_series, get_contract_for_date
- process: ProcessTwFuturesTick
- tick_to_ohlcv: TickToOHLCV
- source: FinMindTickSource
- fetch: fetch_tick_single_day, fetch_tick_range（含 continuous contract 流程）
- pipeline: run_tick_to_ohlcv 端對端

### 驗證方式

- **pytest**：`uv run pytest tests/test_finmind*.py -v`
- **api**：需 token，可 mock 或 skip

---

## 2. 模組測試情境

| 模組 | 檔案 | 測試重點 |
|------|------|----------|
| continuous_contract | `continuous_contract.py` | extend_futures 加 expiry、days_to_expire；get_continuous_contract_series 選連續月；get_contract_for_date 取前日 |
| process | `process.py` | ProcessTwFuturesTick: date->match_time, volume/2, 過濾 contract_date |
| tick_to_ohlcv | `tick_to_ohlcv.py` | TickToOHLCV: tick 聚合為 OHLCV，timestamp, vwap, tick_count |
| source | `source.py` | FinMindTickSource.read 依 date range 讀 raw parquet |
| fetch | `fetch.py` | fetch_tick_single_day 快取；fetch_tick_range 含 continuous contract 迴圈 |
| pipeline | `pipeline.py` | run_tick_to_ohlcv 端對端：raw tick -> processed parquet |

---

## 3. 具體測試情境

### continuous_contract

- **extend_futures**：輸入含 contract_date、date；輸出含 expiry_date、days_to_expire；過濾 `/` 格式
- **get_continuous_contract_series**：min_days_to_expire 篩選；每 date 取 days_to_expire 最小且 >= 門檻
- **get_contract_for_date**：dt 在 map 內回傳；否則取前一日

### process

- **ProcessTwFuturesTick.apply**：date 轉 match_time；volume/2；過濾 contract_date 含 `/` 或 `W`

### tick_to_ohlcv

- **TickToOHLCV.apply**：synthetic tick (match_time, price, volume) -> timestamp, open, high, low, close, volume, vwap, tick_count

### source

- **FinMindTickSource.read**：fixture parquet 於 raw/{symbol}/；start_date、end_date 篩選

### pipeline

- **run_tick_to_ohlcv**：synthetic raw tick -> pipeline -> DataRegistry.load 驗證 schema

---

## 4. pytest 結構

```
tests/
├── test_finmind_continuous_contract.py
├── test_finmind_process.py
├── test_finmind_tick_to_ohlcv.py
├── test_finmind_source.py
└── test_finmind_pipeline.py
```

**執行**

```bash
uv run pytest tests/test_finmind*.py -v
```
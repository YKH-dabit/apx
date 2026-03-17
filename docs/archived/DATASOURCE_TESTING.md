> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# DataSource Pipeline 測試說明

## 1. 總覽

### 測試目的

驗證 DataSource Pipeline 與 DataRegistry 各模組行為，確保：

- AssetClass、schema、sink 正確處理 Hive-partitioned parquet
- Source（CSV、Parquet、MultiFile）正確讀取與 column mapping
- Transform（TimezoneNormalize、SessionFilter、GapFill 等）正確清洗與驗證
- Pipeline run / dry_run 產出 RunReport、DryRunReport
- Catalog 正確讀寫 _catalog.json
- DataRegistry load / load_lazy / load_multi / validate 正確
- Wire.run 與 data_source 接合正確寫入 ctx._data_source

### 驗證方式

- **pytest 自動化**：`uv run pytest tests/test_data.py -v`
- **互動式 Python**：在 REPL 中依下列情境逐項驗證

### 前置條件

- 專案依賴已安裝：`uv sync`
- `uv run pytest tests/` 全部通過

---

## 2. 模組測試情境

| 模組 | 檔案 | 測試重點 |
|------|------|----------|
| asset_class | `src/apx/data/asset_class.py` | AssetClass enum、session、partition 粒度、symbol 驗證 |
| schema | `src/apx/data/schema.py` | validate_schema 通過/失敗、monotonic、OHLC 一致性 |
| sources | `src/apx/data/sources.py` | CSVSource/ParquetSource read、column_map、metadata |
| transforms | `src/apx/data/transforms.py` | TimezoneNormalize、SessionFilter、GapFill、OutlierFilter、SchemaValidate |
| sink | `src/apx/data/sink.py` | HiveParquetSink write、partition 路徑、catalog 更新 |
| pipeline | `src/apx/data/pipeline.py` | run、dry_run、RunReport、DryRunReport、from_config |
| catalog | `src/apx/data/catalog.py` | load、save、update_partition |
| registry | `src/apx/data/registry.py` | load、load_lazy、load_multi、resample、validate、symbol 簡寫 |
| wire 接合 | `src/apx/wire.py` | run(data_source=...) 寫入 ctx._data_source |

---

## 3. 各模組具體測試情境

### asset_class

**AssetClass enum**

- `AssetClass.FUTURES.value == "futures"`
- `AssetClass.EQUITY.value == "equity"`
- `AssetClass.CRYPTO.value == "crypto"`

**get_session / get_time_partition**

- futures/equity：session 有 start/end/tz，partition 為 "year"
- crypto：session 為 null，partition 為 "year/month"

**validate_symbol**

- futures：`validate_symbol("ES", "futures")` 通過
- equity：`validate_symbol("2330.TW", "equity")` 通過
- crypto：`validate_symbol("BTC-USDT", "crypto")` 通過
- 含 `/`、`=`、空格：raise ValueError

---

### schema

**validate_schema 通過**

- DataFrame 含 timestamp, open, high, low, close, volume
- timestamp 嚴格遞增、無重複
- low <= open, close <= high
- 無 null、volume >= 0

**validate_schema 失敗**

- 缺欄位：raise SchemaValidationError
- 重複 timestamp：raise
- OHLC 不一致：raise
- 負 volume：raise

---

### sources

**CSVSource**

- `read()` 回傳 DataFrame，column_map 正確映射
- timestamp 轉為 UTC
- `metadata()` 含 instrument、source_type

**ParquetSource**

- path 支援 glob，多檔 concat
- timestamp_col 對應、時區轉換

**MultiFileSource**

- 目錄 + pattern 讀取多檔
- reader="parquet" 或 "csv"

---

### transforms

**TimezoneNormalize**

- tz_source → UTC 轉換
- 已是 UTC 時 no-op

**ResampleOHLCV**

- tick/秒級 → 1min bar
- 已是 1min 時可 skip（或 idempotent）

**SessionFilter**

- 只保留 start_time–end_time 內 bar
- exclude_dates 排除假日

**GapFill**

- method=forward：補缺失 bar，close 沿用前一 bar
- method=mark_only：不填值，只記錄
- max_gap 限制連續填補數
- last_gaps_detected、last_gaps_filled 可讀

**OutlierFilter**

- method=zscore/iqr/price_jump
- action=remove/cap/mark
- last_outliers_detected、last_outliers_handled 可讀

**SchemaValidate**

- 驗證失敗 raise SchemaValidationError

---

### sink

**HiveParquetSink write**

- futures/equity：partition 為 year
- crypto：partition 為 year/month
- 路徑：`asset_class={ac}/symbol={sym}/year={yr}/[month={mm}/]data.parquet`

**update_catalog**

- 寫入後更新 _catalog.json
- partitions、total_rows、time_range、instrument 正確

---

### pipeline

**run**

- 執行 Source → Transform[] → Sink
- 回傳 RunReport：symbol、input_rows、output_rows、partitions_written、gaps_filled、outliers_handled、duration_seconds

**dry_run**

- 只跑 Source + Transform，不寫入
- 回傳 DryRunReport：schema、row_count、time_range、sample、quality
- quality 含 null_counts、gap_count、ohlc_violations、duplicate_timestamps

**from_config**

- 從 TOML 載入 pipeline
- 支援 [source]、[[transforms]]、[sink]

---

### catalog

**load**

- 讀取 _catalog.json，無檔時回傳空結構

**save**

- 寫入 _catalog.json

**update_partition**

- 合併 WriteSummary 至 catalog
- 新 asset_class、symbol、partition 正確新增

---

### registry

**list_asset_classes / list_symbols**

- 列出 catalog 中的 asset class 與 (asset_class, symbol)

**available_range**

- 回傳 (start, end) 時間範圍

**info / instrument_meta**

- 完整 metadata、instrument 靜態屬性

**load**

- asset_class、symbol、start、end、resolution、columns
- resolution=5min/15min/60min 時自動 resample
- 支援 symbol 簡寫（asset_class 可省略若 symbol 唯一）

**load_lazy**

- 回傳 LazyFrame，不立即執行

**load_multi**

- specs=[(ac, sym), ...]，回傳 dict[(ac, sym)] -> DataFrame

**validate**

- catalog 與實際檔案一致性
- 回傳 list[str] 問題描述，空 list 表示通過

**build_data_source**

- 建 data_source dict 供 Wire.run(data_source=...)

---

### wire 接合

**run(data_source=...)**

- `ctx = wire.run(df, data_source=ds)` 後 `ctx._data_source == ds`
- ds 含 asset_class、symbol、start、end、resolution、row_count、registry_path、instrument

---

## 4. 端對端驗證

1. 建立 CSV 原始資料
2. 組裝 DataSourcePipeline（CSVSource + TimezoneNormalize + SchemaValidate + HiveParquetSink）
3. `report = pipeline.run()`，確認 output_rows、partitions_written
4. `reg = DataRegistry(base_path)`，`df = reg.load("futures", "ES", start=..., end=...)`
5. `data_source = reg.build_data_source("futures", "ES", df)`
6. `ctx = wire.run(df, data_source=data_source)`
7. 驗證 `ctx._data_source` 正確、`len(ctx.keys())` 符合預期

---

## 5. pytest 結構

**目錄結構**

```
tests/
├── test_data.py          # DataSource / DataRegistry 測試
├── test_data_pipeline.toml  # from_config 範例
└── ...
```

**執行**

```bash
uv run pytest tests/test_data.py -v
uv run pytest tests/ -v   # 含既有與 data 測試
```

**fixtures**

- `tmp_data_dir`：建立 CSV、執行 pipeline、回傳 tmp_path（含 processed/）
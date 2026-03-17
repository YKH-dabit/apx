> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# DataSource Pipeline & DataRegistry Specification

## 1. 定位與邊界

本文件定義 backtest pipeline 上游的資料準備層。這是一條獨立的 pipeline，與 Context / Profile / Wire 體系無關。

```
DataSource Pipeline (ETL: 原始資料 → 標準化 parquet)
        ↓
Hive-Partitioned Parquet Files (持久化，single source of truth)
        ↓
DataRegistry (查詢介面：有什麼資料、讀出來)
        ↓
Wire.run(df) (進入 backtest pipeline)
```

**不做的事**：

- 不計算技術指標（那是 backtest pipeline 的 transform stage）
- 不管 backtest 參數（那是 Profile / Wire）
- 不產生 Context（Context 由 Wire.run 建立）

**做的事**：

- 從異質原始資料（CSV、vendor parquet、API）讀取
- 清洗、驗證、標準化 schema
- Resample 到標準 resolution
- 寫入 hive-partitioned parquet
- 維護 catalog metadata
- 提供查詢介面供 backtest pipeline 取用

---

## 2. Asset Class 定義

### 2.1 AssetClass Enum（嚴格定義，新增類型需修改 code）

| AssetClass | 說明 | 交易時間 | 1-min bars/年 | Symbol 命名規範 |
|-----------|------|---------|--------------|----------------|
| futures | 指數期貨、商品期貨 | 有 session，週末休市 | ~98K | 大寫代碼: ES, NQ, YM, CL |
| equity | 股票、ETF | 有 session，週末休市 | ~98K | ticker 或 ticker.exchange: AAPL, 2330.TW, 005930.KS |
| crypto | 加密貨幣現貨/永續 | 24/7 全年無休 | ~525K | BASE-QUOTE 大寫: BTC-USDT, ETH-BTC, SOL-USDT |

**新增 asset class 的條件**：必須在 code 中定義以下項目後才能使用：

- session 規則（是否 24/7、預設交易時段、時區）
- time partition 粒度（year 或 year/month）
- optional schema 欄位
- symbol 命名驗證 regex

**Symbol 命名規則**：

- 不可包含 `/`、`=`、空格（與 hive partition path 衝突）
- futures: 全大寫字母，2-4 字元
- equity: 字母數字 + `.` 作為 exchange suffix（`2330.TW`）
- crypto: `BASE-QUOTE`，用 `-` 分隔，全大寫

同一 symbol 只存一個資料源。資料源 exchange 記在 catalog metadata 中，不編碼進 symbol name。

### 2.2 每個 AssetClass 的 Session 預設值

| AssetClass | session | tz | 說明 |
|-----------|---------|-----|------|
| futures | 09:30 - 16:00 | US/Eastern | 可在個別 symbol 覆寫（如 CL 的 extended hours） |
| equity | 09:30 - 16:00 | US/Eastern | 非美股在 symbol 層級覆寫（如 2330.TW: 09:00-13:30 Asia/Taipei） |
| crypto | null（24/7） | UTC | 無 session 概念，不做 SessionFilter |

### 2.3 每個 AssetClass 的 Time Partition 粒度

| AssetClass | Partition | 單檔大小 | 理由 |
|-----------|-----------|---------|------|
| futures | year | ~98K rows, 幾 MB | 資料量適中，year 粒度夠 |
| equity | year | ~98K rows, 幾 MB | 同 futures |
| crypto | year/month | ~44K rows/月, 1-2 MB | 24/7 資料量是 futures 的 5 倍，需要拆更細 |

Sink 根據 asset_class 自動決定 partition 粒度，不需要手動指定。

---

## 3. 標準 Schema

### 3.1 Base Schema（所有 asset_class 共用，必有）

| Column | Type | 說明 |
|--------|------|------|
| timestamp | datetime[μs, UTC] | Bar 的起始時間，UTC，microsecond precision |
| open | float64 | 開盤價 |
| high | float64 | 最高價 |
| low | float64 | 最低價 |
| close | float64 | 收盤價 |
| volume | float64 | 成交量（float64 因為 crypto volume 可能有小數，如 0.5 BTC） |

**規範**：

- timestamp 必須嚴格遞增，不允許重複
- 有 session 的 asset_class：只包含正規交易時間的 bar（session filter 在 pipeline 中處理）
- crypto：包含所有 bar（24/7，不做 session filter）
- 缺值處理後不應有 null（gap fill 在 pipeline 中處理）
- open/high/low/close 滿足 low <= open, close <= high
- volume >= 0

### 3.2 AssetClass 特有 Optional 欄位

| AssetClass | Column | Type | 說明 |
|-----------|--------|------|------|
| futures | oi | int64 | Open interest |
| equity | adjusted_close | float64 | 除權息調整後收盤價 |
| equity | dividend | float64 | 股息（發生日才有值，其他為 0） |
| crypto | quote_volume | float64 | 報價幣成交量（如 USDT 計價的成交額） |
| crypto | trade_count | int64 | Bar 內成交筆數 |

### 3.3 通用 Optional 欄位（任何 asset_class 可有）

| Column | Type | 說明 |
|--------|------|------|
| vwap | float64 | 成交量加權平均價 |
| bid_ask_spread | float64 | Bar 期間平均 bid-ask spread |

Optional 欄位有就保留，沒有不生成。下游 backtest pipeline 只依賴 base schema。

### 3.4 Instrument Metadata（存在 catalog 中，不在 parquet 裡）

每個 symbol 的靜態屬性，backtest pipeline 計算 P&L 時需要。

| AssetClass | Metadata | 說明 |
|-----------|----------|------|
| futures | point_value, tick_size, currency, exchange | 如 ES: 50.0, 0.25, USD, CME |
| equity | currency, exchange, lot_size | 如 AAPL: USD, NASDAQ, 1 |
| crypto | base_currency, quote_currency, exchange, fee_rate | 如 BTC-USDT: BTC, USDT, binance, 0.001 |

---

## 4. 儲存結構

### 4.1 Hive Partition Layout

```
data/
├── processed/
│   ├── asset_class=futures/
│   │   ├── symbol=ES/
│   │   │   ├── year=2023/
│   │   │   │   └── data.parquet
│   │   │   └── year=2024/
│   │   │       └── data.parquet
│   │   └── symbol=NQ/
│   │       └── year=2024/
│   │           └── data.parquet
│   │
│   ├── asset_class=equity/
│   │   ├── symbol=AAPL/
│   │   │   └── year=2024/
│   │   │       └── data.parquet
│   │   └── symbol=2330.TW/
│   │       └── year=2024/
│   │           └── data.parquet
│   │
│   ├── asset_class=crypto/
│   │   ├── symbol=BTC-USDT/
│   │   │   ├── year=2024/
│   │   │   │   ├── month=01/
│   │   │   │   │   └── data.parquet
│   │   │   │   ├── month=02/
│   │   │   │   │   └── data.parquet
│   │   │   │   └── ...
│   │   │   └── year=2025/
│   │   │       └── ...
│   │   └── symbol=ETH-BTC/
│   │       └── ...
│   │
│   └── _catalog.json
│
└── raw/                    ← 原始檔案，pipeline 輸入，不動
    ├── ES_ticks_2024.csv
    ├── binance_btcusdt_1m_202401.parquet
    └── ...
```

### 4.2 Partition 策略

三層 partition key：`asset_class / symbol / time_partition`。

| Layer | Key | 說明 |
|-------|-----|------|
| 1 | asset_class | 最外層，嚴格 enum 值 |
| 2 | symbol | 個別商品 |
| 3 | time_partition | 由 asset_class 決定粒度（見 Section 2.3） |

Sink 根據 Source 宣告的 `asset_class` 自動建立正確的目錄結構和 time partition 粒度。

### 4.3 只存最細粒度

只存 1-min bar。15-min 和 60-min 由 DataRegistry 在讀取時 resample 產生。

理由：

- Single source of truth，避免多份 resolution 之間不一致
- 節省儲存（15min 和 60min 可以從 1min 無損推導）
- resample 計算成本低（polars group_by_dynamic 非常快）

---

## 5. DataSource Pipeline

### 5.1 三個組件：Source → Transform → Sink

```
Source (讀取原始資料)
  → Transform[] (清洗、驗證、標準化)
    → Sink (寫入 hive parquet + 更新 catalog)
```

### 5.2 Source

Source 負責從一個資料來源讀取原始資料，輸出 polars DataFrame。

```
Source (ABC)
├── symbol: str
├── asset_class: str          ← 必須是 AssetClass enum 值
├── read() -> pl.DataFrame
└── metadata() -> dict
```

**內建 Source 實作**：

| Source | 輸入 | 說明 |
|--------|------|------|
| CSVSource | CSV 檔案路徑 | 指定 timestamp_col, delimiter, encoding |
| ParquetSource | Parquet 檔案或 glob pattern | 支援單檔或多檔 |
| MultiFileSource | 目錄路徑 + 檔名 pattern | 讀取一個目錄下多個檔案，concat |

```python
CSVSource(
    path="raw/ES_ticks_2024.csv",
    symbol="ES",
    asset_class="futures",
    timestamp_col="datetime",
    timestamp_format="%Y-%m-%d %H:%M:%S",
    tz_source="US/Eastern",
    column_map={
        "DateTime": "timestamp",
        "Open": "open",
        "High": "high",
        "Low": "low",
        "Last": "close",
        "Volume": "volume",
    },
)
```

```python
ParquetSource(
    path="raw/binance_btcusdt_1m_*.parquet",
    symbol="BTC-USDT",
    asset_class="crypto",
    timestamp_col="open_time",
    tz_source="UTC",
)
```

**擴展新 Source**：繼承 Source ABC，實作 `read()` 和 `metadata()`。未來可加 APISource（從 vendor API 拉資料）、DatabaseSource（從 SQL database 讀）等。

### 5.3 Transform

Transform 是一個 function，接收 DataFrame 回傳 DataFrame。多個 Transform 按順序串聯。

```
Transform (ABC)
├── name: str
├── apply(df: pl.DataFrame) -> pl.DataFrame
└── description: str
```

**Transform 執行順序有講究**——先處理時間和格式問題，再處理資料品質問題，最後驗證。

```
1. TimezoneNormalize    時區統一為 UTC
2. ResampleOHLCV        tick/秒級 → 1-min bar（如果需要）
3. SessionFilter        只保留正規交易時段
4. GapFill              補缺失的 bar
5. OutlierFilter        移除或 cap 極端值
6. SchemaValidate       最終驗證 schema 合規
```

**內建 Transform 實作**：

**TimezoneNormalize**

```
TimezoneNormalize
├── tz_source: str      # 原始資料的時區, e.g. "US/Eastern"
└── tz_target: str      # 輸出時區, 固定 "UTC"
```

把 timestamp 從 tz_source 轉成 UTC。如果原始資料已經是 UTC，這步是 no-op。

**ResampleOHLCV**

```
ResampleOHLCV
├── source_freq: str | None    # 原始頻率, None = 自動偵測
├── target_freq: str           # 目標頻率, "1min"
└── agg_rules: dict            # 預設: open=first, high=max, low=min, close=last, volume=sum
```

只在原始資料比 1-min 更細時才需要（例如 tick → 1min）。如果原始資料已經是 1-min，skip。

**SessionFilter**

```
SessionFilter
├── start_time: str          # "09:30"
├── end_time: str            # "16:00"
├── tz: str                  # session 時區, "US/Eastern"（用於轉換判斷）
└── exclude_dates: list[str] # 假日清單, 可選
```

移除盤前盤後的 bar。注意 start/end 是以 session 時區判斷，但 timestamp 已經是 UTC。

**GapFill**

```
GapFill
├── method: str              # "forward" | "interpolate" | "mark_only"
├── max_gap: int             # 最大允許連續缺失 bar 數, 超過不填
└── fill_volume: int         # 缺失 bar 的 volume 填什麼, 預設 0
```

偵測缺失的 1-min bar（應有但不存在的 timestamp），根據 method 填補。`mark_only` 不填值，只在輸出的 metadata 中記錄缺失位置。

**OutlierFilter**

```
OutlierFilter
├── method: str              # "zscore" | "iqr" | "price_jump"
├── threshold: float         # z-score 閾值或 IQR 倍數
└── action: str              # "remove" | "cap" | "mark"
```

`price_jump` 模式：偵測 bar-to-bar return 超過 N 個標準差的異常跳動。`cap` 會把價格 clip 到合理範圍，`remove` 刪除整個 bar（後續由 GapFill 處理），`mark` 只在 metadata 記錄。

**SchemaValidate**

```
SchemaValidate
├── required_columns: list[str]   # ["timestamp", "open", "high", "low", "close", "volume"]
├── check_monotonic: bool         # timestamp 嚴格遞增
├── check_ohlc_consistency: bool  # low <= open,close <= high
└── check_no_nulls: bool         # 最終不應有 null
```

如果驗證失敗，raise 明確的 error message 指出哪些 row 有問題。

### 5.4 Sink

Sink 負責把處理好的 DataFrame 寫到正確的位置，並更新 catalog。

```
Sink (ABC)
├── write(df: pl.DataFrame, symbol: str, asset_class: str, metadata: dict) -> WriteSummary
└── update_catalog(summary: WriteSummary) -> None
```

**HiveParquetSink**

```
HiveParquetSink
├── base_path: str           # "data/processed/"
├── compression: str         # "zstd"（預設）
├── row_group_size: int      # 100_000
└── overwrite: bool          # True = 覆蓋同 partition, False = error
```

Sink 根據 `asset_class` 自動決定 partition 粒度：futures/equity → `year`，crypto → `year/month`。不需要手動指定 `partition_by`。

write 流程：

```
1. 驗證 asset_class 是合法的 enum 值
2. 根據 asset_class 決定 time_partition 粒度
3. 從 df 中提取 partition key 值
4. 對每個 partition:
   a. 建立目錄 base_path/asset_class={ac}/symbol={sym}/year={yr}/[month={mm}/]
   b. 寫 data.parquet
5. 產生 WriteSummary
6. 更新 _catalog.json
```

### 5.5 DataSourcePipeline

組裝 Source + Transform[] + Sink 並執行。

```
DataSourcePipeline
├── source: Source
├── transforms: list[Transform]
├── sink: Sink
├── run() -> RunReport
└── dry_run() -> DryRunReport    ← 只跑 Source + Transform，不寫入，用於檢查
```

```python
# Futures
pipeline_es = DataSourcePipeline(
    source=CSVSource(
        path="raw/ES_ticks_2024.csv",
        symbol="ES",
        asset_class="futures",
        timestamp_col="DateTime",
        tz_source="US/Eastern",
        column_map={"DateTime": "timestamp", "Open": "open", ...},
    ),
    transforms=[
        TimezoneNormalize(tz_source="US/Eastern"),
        ResampleOHLCV(target_freq="1min"),
        SessionFilter(start_time="09:30", end_time="16:00", tz="US/Eastern"),
        GapFill(method="forward", max_gap=5),
        OutlierFilter(method="zscore", threshold=5.0, action="cap"),
        SchemaValidate(),
    ],
    sink=HiveParquetSink(base_path="data/processed/"),
)

# Crypto — 無 SessionFilter、無 GapFill（24/7 不應有 gap）
pipeline_btc = DataSourcePipeline(
    source=ParquetSource(
        path="raw/binance_btcusdt_1m_*.parquet",
        symbol="BTC-USDT",
        asset_class="crypto",
        timestamp_col="open_time",
        tz_source="UTC",
    ),
    transforms=[
        TimezoneNormalize(tz_source="UTC"),
        OutlierFilter(method="price_jump", threshold=5.0, action="cap"),
        SchemaValidate(),
    ],
    sink=HiveParquetSink(base_path="data/processed/"),
)

# Equity — 不同 session 時間
pipeline_tsmc = DataSourcePipeline(
    source=CSVSource(
        path="raw/2330_TW.csv",
        symbol="2330.TW",
        asset_class="equity",
        timestamp_col="datetime",
        tz_source="Asia/Taipei",
        column_map={...},
    ),
    transforms=[
        TimezoneNormalize(tz_source="Asia/Taipei"),
        SessionFilter(start_time="09:00", end_time="13:30", tz="Asia/Taipei"),
        GapFill(method="forward", max_gap=5),
        SchemaValidate(),
    ],
    sink=HiveParquetSink(base_path="data/processed/"),
)
```

report = pipeline.run()
print(report)
# RunReport:
#   symbol: ES
#   input_rows: 2,340,000
#   output_rows: 98,280
#   partitions_written: [symbol=ES/year=2024]
#   gaps_filled: 142
#   outliers_capped: 7
#   duration: 3.2s
```

**dry_run** 用途：你拿到一份新的原始資料，先 dry_run 看看 transform 後長什麼樣、有多少問題，確認沒問題再正式 run。

```python
dry = pipeline.dry_run()
print(dry.schema)        # 輸出 DataFrame 的 column types
print(dry.sample(5))     # 前 5 rows
print(dry.quality)       # gaps, outliers, null counts
```

### 5.6 RunReport / DryRunReport

```
RunReport
├── symbol: str
├── input_rows: int
├── output_rows: int
├── partitions_written: list[str]    # ["symbol=ES/year=2024"]
├── gaps_detected: int
├── gaps_filled: int
├── outliers_detected: int
├── outliers_handled: int
├── schema_valid: bool
├── warnings: list[str]
├── duration_seconds: float
└── timestamp: str                   # 執行時間

DryRunReport
├── schema: dict                     # column name → dtype
├── row_count: int
├── time_range: tuple[str, str]
├── sample: pl.DataFrame             # 前 N rows
├── quality: QualityReport
└── warnings: list[str]

QualityReport
├── null_counts: dict[str, int]
├── gap_count: int
├── gap_positions: list[int]         # bar index of gaps
├── outlier_count: int
├── outlier_positions: list[int]
├── ohlc_violations: int             # low > open/close 等
└── duplicate_timestamps: int
```

---

## 6. Catalog

### 6.1 _catalog.json 結構

每次 Sink 寫入後更新。存放在 `base_path/_catalog.json`。最外層按 `asset_classes` 分組。

```json
{
  "version": 2,
  "base_path": "data/processed/",
  "updated_at": "2025-03-09T15:30:00Z",
  "asset_classes": {
    "futures": {
      "time_partition": "year",
      "session": {"start": "09:30", "end": "16:00", "tz": "US/Eastern"},
      "symbols": {
        "ES": {
          "partitions": {
            "year=2024": {
              "path": "asset_class=futures/symbol=ES/year=2024/data.parquet",
              "rows": 98280,
              "start": "2024-01-02T14:30:00Z",
              "end": "2024-12-31T21:00:00Z",
              "size_bytes": 3250000
            }
          },
          "total_rows": 98280,
          "time_range": ["2024-01-02T14:30:00Z", "2024-12-31T21:00:00Z"],
          "resolution": "1min",
          "instrument": {
            "exchange": "CME",
            "point_value": 50.0,
            "tick_size": 0.25,
            "currency": "USD"
          },
          "last_updated": "2025-03-09T15:30:00Z",
          "pipeline_config": {
            "source_type": "CSVSource",
            "transforms": ["TimezoneNormalize", "ResampleOHLCV", "SessionFilter", "GapFill", "OutlierFilter", "SchemaValidate"],
            "compression": "zstd"
          }
        },
        "NQ": { "...": "..." }
      }
    },
    "equity": {
      "time_partition": "year",
      "session": {"start": "09:30", "end": "16:00", "tz": "US/Eastern"},
      "symbols": {
        "AAPL": { "...": "..." },
        "2330.TW": {
          "partitions": { "...": "..." },
          "instrument": {
            "exchange": "TWSE",
            "currency": "TWD",
            "lot_size": 1000
          },
          "session_override": {"start": "09:00", "end": "13:30", "tz": "Asia/Taipei"},
          "...": "..."
        }
      }
    },
    "crypto": {
      "time_partition": "year/month",
      "session": null,
      "symbols": {
        "BTC-USDT": {
          "partitions": {
            "year=2024/month=01": {
              "path": "asset_class=crypto/symbol=BTC-USDT/year=2024/month=01/data.parquet",
              "rows": 44640,
              "start": "2024-01-01T00:00:00Z",
              "end": "2024-01-31T23:59:00Z",
              "size_bytes": 1800000
            },
            "year=2024/month=02": { "...": "..." }
          },
          "total_rows": 525600,
          "time_range": ["2024-01-01T00:00:00Z", "2024-12-31T23:59:00Z"],
          "resolution": "1min",
          "instrument": {
            "exchange": "binance",
            "base_currency": "BTC",
            "quote_currency": "USDT",
            "fee_rate": 0.001
          },
          "last_updated": "2025-03-09T15:30:00Z",
          "pipeline_config": { "...": "..." }
        }
      }
    }
  }
}
```

### 6.2 Catalog 更新規則

- `pipeline.run()` 成功後，Sink 更新 _catalog.json 中對應 asset_class / symbol / partition 的 entry
- 如果 overwrite=True，替換 partition entry
- 如果是新 asset_class、新 symbol 或新 partition，新增 entry
- asset_class 層級的 `session` 和 `time_partition` 在首個 symbol 寫入時建立，後續 symbol 必須一致
- 個別 symbol 的 `session_override` 可以覆蓋 asset_class 預設 session
- `instrument` metadata 由 Source 提供，Sink 寫入 catalog（不存在 parquet 中）
- `pipeline_config` 記錄產出這份資料的 pipeline 配置，供回溯用

---

## 7. DataRegistry

### 7.1 定位

DataRegistry 是 backtest pipeline 讀取資料的唯一入口。它讀 _catalog.json 來回答「有什麼」，讀 parquet 來回答「給我資料」。

```
DataRegistry
├── _base_path: str
├── _catalog: dict              ← 從 _catalog.json 載入
```

### 7.2 操作一覽

| 操作 | 簽名 | 說明 |
|------|------|------|
| list_asset_classes | `list_asset_classes() -> list[str]` | 有哪些 asset class |
| list_symbols | `list_symbols(asset_class: str \| None) -> list[tuple[str, str]]` | 列出 (asset_class, symbol) pairs。指定 asset_class 則只列該類 |
| available_range | `available_range(asset_class: str, symbol: str) -> tuple[str, str]` | 該商品的時間範圍 |
| info | `info(asset_class: str, symbol: str) -> dict` | 完整 metadata（rows, schema, partitions, instrument） |
| instrument_meta | `instrument_meta(asset_class: str, symbol: str) -> dict` | instrument 靜態屬性（point_value, currency 等） |
| load | `load(asset_class, symbol, start, end, resolution, columns) -> pl.DataFrame` | 讀取資料 |
| load_lazy | `load_lazy(asset_class, symbol, start, end, resolution, columns) -> pl.LazyFrame` | lazy scan |
| load_multi | `load_multi(specs, start, end, resolution) -> dict[tuple, pl.DataFrame]` | 多商品批次讀取 |
| validate | `validate(asset_class: str, symbol: str) -> list[str]` | catalog 與實際檔案一致性檢查 |
| refresh | `refresh()` | 重新讀取 _catalog.json |

### 7.3 load 的詳細行為

```python
df = registry.load(
    asset_class="futures",
    symbol="ES",
    start="2024-01-01",
    end="2024-06-30",
    resolution="1min",
    columns=None,
)

df = registry.load(
    asset_class="crypto",
    symbol="BTC-USDT",
    start="2024-01-01",
    end="2024-03-31",
    resolution="15min",          # 自動從 1min resample
)
```

內部流程：

```
1. 從 catalog 找到 asset_class + symbol 的 partitions
2. 判斷哪些 partition 覆蓋 [start, end]
   - futures/equity: 比對 year
   - crypto: 比對 year + month
3. 用 polars scan_parquet + filter pushdown 只讀需要的 row 和 column
4. 如果 resolution != "1min"，做 resample:
   - group_by_dynamic(every=resolution)
   - agg: open=first, high=max, low=min, close=last, volume=sum
5. 回傳 DataFrame
```

**Resample 規則**：

| Resolution | Group By | 備註 |
|-----------|----------|------|
| 1min | 不 resample | 直接回傳 |
| 5min | 每 5 分鐘 | 09:30, 09:35, 09:40, ... |
| 15min | 每 15 分鐘 | 09:30, 09:45, 10:00, ... |
| 60min | 每 60 分鐘 | 09:30, 10:30, 11:30, ... |

Resample 後 volume = sum，open = first，high = max，low = min，close = last。Timestamp 取 bar 的起始時間。

### 7.4 load_lazy

跟 load 相同，但回傳 `pl.LazyFrame`，不立即執行。

```python
lazy = registry.load_lazy("futures", "ES", "2024-01-01", "2024-12-31")
result = lazy.filter(pl.col("volume") > 10000).select(["timestamp", "close"]).collect()
```

### 7.5 load_multi

```python
dfs = registry.load_multi(
    specs=[("futures", "ES"), ("futures", "NQ"), ("crypto", "BTC-USDT")],
    start="2024-01-01",
    end="2024-06-30",
    resolution="1min",
)
# dfs = {("futures", "ES"): pl.DataFrame, ("futures", "NQ"): pl.DataFrame, ("crypto", "BTC-USDT"): pl.DataFrame}
```

每個 symbol 獨立讀取，不做 cross-symbol join。

### 7.6 Symbol 簡寫（向下相容）

如果 symbol name 在所有 asset_class 中唯一，允許省略 asset_class：

```python
df = registry.load(symbol="ES", start="2024-01-01", end="2024-06-30")
# 自動推斷 asset_class="futures"（因為只有 futures 下有 ES）
```

如果同名 symbol 存在於多個 asset_class（不太可能但防禦性設計），raise error 要求明確指定 asset_class。

### 7.7 validate

```python
issues = registry.validate("futures", "ES")
# []
# ["partition year=2024: catalog says 98280 rows, actual 98100"]
# ["partition year=2023: file missing"]
```

---

## 8. 與 Backtest Pipeline 的接合

### 8.1 基本使用

```python
from apx.data import DataRegistry
from apx.wire import Wire

registry = DataRegistry("data/processed/")
df = registry.load("futures", "ES", start="2024-01-01", end="2024-12-31")

wire = Wire(default_profile)
ctx = wire.run(df)
```

Wire.run() 接收 pl.DataFrame，把 OHLCV 欄位寫進 Context 的 raw stage。不需要額外 adapter。

### 8.2 Context 記錄資料來源

Wire.run() 在建 Context 時，把資料來源資訊寫進 metadata：

```python
ctx._data_source = {
    "asset_class": asset_class,
    "symbol": symbol,
    "start": str(df["timestamp"].min()),
    "end": str(df["timestamp"].max()),
    "resolution": resolution,
    "row_count": len(df),
    "registry_path": registry._base_path,
    "instrument": registry.instrument_meta(asset_class, symbol),
}
```

instrument metadata（point_value, currency 等）自動從 catalog 帶入，backtest engine 計算 P&L 時直接用。

### 8.3 多 symbol 場景（未來 portfolio）

```python
specs = [("futures", "ES"), ("futures", "NQ"), ("crypto", "BTC-USDT")]
dfs = registry.load_multi(specs, start="2024-01-01", end="2024-06-30")

contexts = {}
for (ac, sym), df in dfs.items():
    wire = Wire(profile_for(ac, sym))
    contexts[(ac, sym)] = wire.run(df)

portfolio_ctx = build_portfolio(contexts)
```

---

## 9. 實作順序

| Phase | 範圍 | 交付物 | 依賴 |
|-------|------|--------|------|
| D0 | 標準 schema 定義 + HiveParquetSink | `data/schema.py`, `data/sink.py` | 無 |
| D1 | Source ABC + CSVSource + ParquetSource | `data/sources.py` | D0 |
| D2 | Transform ABC + 內建 transforms | `data/transforms.py` | D0 |
| D3 | DataSourcePipeline + RunReport + DryRunReport | `data/pipeline.py` | D1, D2 |
| D4 | Catalog (_catalog.json 讀寫) | `data/catalog.py` | D0 |
| D5 | DataRegistry (load / load_lazy / load_multi) | `data/registry.py` | D4 |
| D6 | 與 Wire.run 接合 + data_source metadata 寫入 | 修改 `wire.py` | D5 |
| D7 | validate / dry_run / quality report | 補完 D3, D5 | D3, D5 |

---

## 10. 目錄結構（新增部分）

```
src/apx/
├── data/
│   ├── asset_class.py      # AssetClass enum + session/partition/schema 定義
│   ├── schema.py           # Base OHLCV schema + validation functions
│   ├── sources.py          # Source ABC, CSVSource, ParquetSource, MultiFileSource
│   ├── transforms.py       # Transform ABC, 內建 transforms
│   ├── sink.py             # Sink ABC, HiveParquetSink (asset_class-aware partition)
│   ├── pipeline.py         # DataSourcePipeline, RunReport, DryRunReport
│   ├── catalog.py          # Catalog 讀寫 (version 2, asset_class 結構)
│   └── registry.py         # DataRegistry (asset_class-aware load/query)
```

---

## 11. 設定檔範例

為了讓 pipeline 可重複執行，支援用 TOML/YAML/JSON 設定：

```toml
# datasource_ES.toml

[source]
type = "CSVSource"
path = "raw/ES_ticks_2024.csv"
symbol = "ES"
asset_class = "futures"
timestamp_col = "DateTime"
tz_source = "US/Eastern"

[source.column_map]
DateTime = "timestamp"
Open = "open"
High = "high"
Low = "low"
Last = "close"
Volume = "volume"

[source.instrument]
exchange = "CME"
point_value = 50.0
tick_size = 0.25
currency = "USD"
```

```toml
# datasource_BTC.toml

[source]
type = "ParquetSource"
path = "raw/binance_btcusdt_1m_*.parquet"
symbol = "BTC-USDT"
asset_class = "crypto"
timestamp_col = "open_time"
tz_source = "UTC"

[source.instrument]
exchange = "binance"
base_currency = "BTC"
quote_currency = "USDT"
fee_rate = 0.001
```

[[transforms]]
type = "TimezoneNormalize"
tz_source = "US/Eastern"

[[transforms]]
type = "ResampleOHLCV"
target_freq = "1min"

[[transforms]]
type = "SessionFilter"
start_time = "09:30"
end_time = "16:00"
tz = "US/Eastern"

[[transforms]]
type = "GapFill"
method = "forward"
max_gap = 5

[[transforms]]
type = "OutlierFilter"
method = "zscore"
threshold = 5.0
action = "cap"

[[transforms]]
type = "SchemaValidate"

[sink]
type = "HiveParquetSink"
base_path = "data/processed/"
compression = "zstd"
overwrite = true
```

執行：

```python
from apx.data.pipeline import DataSourcePipeline

pipeline = DataSourcePipeline.from_config("datasource_ES.toml")
report = pipeline.run()
```

或 CLI（未來）：

```bash
apx data ingest datasource_ES.toml
apx data validate ES
apx data info ES
```
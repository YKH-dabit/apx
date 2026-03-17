> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# Extra Columns Specification

補充 DATASOURCE_SPEC：processed parquet 支援 base schema 之外的額外欄位。

---

## 1. 設計原則

- Base schema（timestamp, open, high, low, close, volume）是強制的，所有 asset_class 共用
- 額外欄位是自由的，每個 symbol 可以有不同的 extra columns
- 額外欄位必須在 catalog 中登記，讓 DataRegistry 和 Wire.validate() 知道它的存在
- 下游 backtest pipeline 不依賴任何 extra column——它們是 optional 的增強資料

---

## 2. 額外欄位的三種來源

| Source 類型 | 說明 | 範例 |
|-----------|------|------|
| raw | 原始資料源自帶，ingest 時原樣保留 | Binance 的 quote_volume, trade_count, taker_buy_volume |
| computed | DataSource Pipeline 的 Transform 階段計算產生 | VWAP（從 HLC 計算）、tick-level 統計的 spread estimate |
| external | 從外部資料 join 進來，對齊到主 symbol 的 timestamp | funding_rate、VIX close、economic indicator |

`source` 類型記錄在 catalog 中，用於 provenance 追蹤。不影響 parquet 儲存方式——所有 column 不分 source 類型，平等地存在同一份 parquet 檔案裡。

---

## 3. Catalog Schema 變更

每個 symbol 的 catalog entry 新增 `schema` 段落：

```json
{
  "BTC-USDT": {
    "partitions": { "...": "..." },
    "instrument": { "...": "..." },
    "schema": {
      "base": ["timestamp", "open", "high", "low", "close", "volume"],
      "extra": {
        "quote_volume": {
          "dtype": "float64",
          "source": "raw",
          "description": "Quote currency volume (USDT denominated)",
          "nullable": false
        },
        "trade_count": {
          "dtype": "int64",
          "source": "raw",
          "description": "Number of trades in bar",
          "nullable": false
        },
        "funding_rate": {
          "dtype": "float64",
          "source": "external",
          "description": "Perpetual funding rate, forward-filled from 8h intervals",
          "nullable": true,
          "fill_strategy": "forward",
          "original_resolution": "8h",
          "external_source": "raw/binance_funding_rate.parquet"
        },
        "vwap": {
          "dtype": "float64",
          "source": "computed",
          "description": "Volume-weighted average price from HLC",
          "nullable": false,
          "compute_transform": "ComputeVWAP"
        }
      }
    }
  }
}
```

### 3.1 Extra Column Metadata 欄位

| 欄位 | 必要 | 說明 |
|------|------|------|
| dtype | 是 | polars dtype string: float64, int64, bool, str, datetime |
| source | 是 | "raw" \| "computed" \| "external" |
| description | 是 | 人類可讀的描述 |
| nullable | 否 | 是否允許 null（預設 false） |
| fill_strategy | 否 | external source 的 null 填補方式（forward, interpolate, none） |
| original_resolution | 否 | external source 的原始解析度（如 "8h", "1d"），表示 forward-fill 前的粒度 |
| external_source | 否 | external 類型的原始檔案路徑，回溯用 |
| compute_transform | 否 | computed 類型的 Transform class name，回溯用 |

### 3.2 沒有 Extra Column 的 Symbol

如果 symbol 沒有額外欄位，`schema.extra` 為空 dict 或省略。base 欄位不需要列在 extra 中。

```json
{
  "ES": {
    "schema": {
      "base": ["timestamp", "open", "high", "low", "close", "volume"],
      "extra": {}
    }
  }
}
```

---

## 4. DataSource Pipeline 的處理方式

### 4.1 Source 保留原始額外欄位

Source.read() 回傳的 DataFrame 可能包含 base schema 以外的 column。不做刪除，全部保留。

```python
# CSVSource 讀到的可能有：timestamp, open, high, low, close, volume, quote_volume, trade_count
# 全部保留，不只取 base schema
```

Source 可以 optionally 宣告它自帶哪些 extra column：

```python
ParquetSource(
    path="raw/binance_btcusdt_1m_*.parquet",
    symbol="BTC-USDT",
    asset_class="crypto",
    extra_columns={
        "quote_volume": {"dtype": "float64", "source": "raw", "description": "..."},
        "trade_count": {"dtype": "int64", "source": "raw", "description": "..."},
    },
)
```

如果 Source 沒宣告 `extra_columns`，Sink 會自動偵測 base schema 以外的 column 並登記。但 description 會是空的，需要事後補。

### 4.2 SchemaValidate 的行為

SchemaValidate 只驗證 base schema 的 6 個 column 存在且型別正確。額外 column 不驗證存在性（它們是 optional），但如果存在，做基本的型別檢查。

```
SchemaValidate 檢查項目：
  base columns:
    ✓ 全部 6 個存在
    ✓ 型別正確
    ✓ timestamp 嚴格遞增
    ✓ OHLC consistency (low <= open,close <= high)
    ✓ volume >= 0
  extra columns (如果存在):
    ✓ 型別與 Source 宣告一致（如果有宣告）
    ✓ nullable=false 的 column 不含 null
    ✗ 不檢查存在性（extra column 可有可無）
```

### 4.3 Computed Extra Column：新增 Transform

計算型的額外欄位透過在 Pipeline 的 transforms list 中加入 Transform step 來產生。

```python
class ComputeVWAP:
    @property
    def name(self):
        return "ComputeVWAP"

    @property
    def extra_columns(self):
        return {
            "vwap": {"dtype": "float64", "source": "computed", "description": "VWAP from HLC"},
        }

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        return df.with_columns(
            ((pl.col("high") + pl.col("low") + pl.col("close")) / 3.0).alias("vwap")
        )
```

Transform 可以 optionally 宣告自己產出的 extra_columns metadata。Sink 收集所有 Transform 宣告的 extra_columns 寫入 catalog。

### 4.4 External Extra Column：JoinExternalData Transform

```python
class JoinExternalData:
    def __init__(
        self,
        external_path: str,
        column_name: str,
        join_on: str = "timestamp",
        fill_strategy: str = "forward",
        description: str = "",
        original_resolution: str | None = None,
    ):
        self.external_path = external_path
        self.column_name = column_name
        self.join_on = join_on
        self.fill_strategy = fill_strategy
        self.description = description
        self.original_resolution = original_resolution

    @property
    def name(self):
        return f"JoinExternal:{self.column_name}"

    @property
    def extra_columns(self):
        meta = {
            "dtype": "float64",
            "source": "external",
            "description": self.description,
            "nullable": True,
            "fill_strategy": self.fill_strategy,
            "external_source": self.external_path,
        }
        if self.original_resolution:
            meta["original_resolution"] = self.original_resolution
        return {self.column_name: meta}

    def apply(self, df: pl.DataFrame) -> pl.DataFrame:
        ext = pl.read_parquet(self.external_path)
        # join_asof: 對齊到最近的 timestamp，forward fill
        return df.join_asof(
            ext.select([self.join_on, self.column_name]),
            on=self.join_on,
            strategy="backward",  # 用最近的已知值
        )
```

使用：

```python
pipeline = DataSourcePipeline(
    source=ParquetSource(symbol="BTC-USDT", asset_class="crypto", ...),
    transforms=[
        TimezoneNormalize(...),
        JoinExternalData(
            external_path="raw/binance_funding_rate.parquet",
            column_name="funding_rate",
            description="Perpetual funding rate",
            original_resolution="8h",
            fill_strategy="forward",
        ),
        ComputeVWAP(),
        OutlierFilter(...),
        SchemaValidate(),
    ],
    sink=HiveParquetSink(base_path="data/processed/"),
)
```

### 4.5 Sink 的 Extra Column 處理

HiveParquetSink.write() 的流程新增一步：收集 extra column metadata。

```
1. 驗證 asset_class
2. 決定 time_partition 粒度
3. 偵測 extra columns:
   a. df.columns 扣掉 base schema → extra column names
   b. 從 Source.extra_columns 和各 Transform.extra_columns 收集 metadata
   c. 對於沒有 metadata 的 extra column，自動推斷 dtype，其他欄位留空
4. 寫 parquet（所有 column 一起寫）
5. 更新 catalog，包含 schema.extra 段落
```

---

## 5. DataRegistry 的新增操作

| 操作 | 簽名 | 說明 |
|------|------|------|
| columns | `columns(asset_class, symbol) -> dict` | 回傳 {"base": [...], "extra": [...]} |
| column_info | `column_info(asset_class, symbol, column_name) -> dict` | 回傳該 column 的完整 metadata |
| symbols_with_column | `symbols_with_column(column_name) -> list[tuple[str, str]]` | 哪些 symbol 有這個 extra column |

### 5.1 columns

```python
registry.columns("crypto", "BTC-USDT")
# {
#   "base": ["timestamp", "open", "high", "low", "close", "volume"],
#   "extra": ["quote_volume", "trade_count", "funding_rate", "vwap"]
# }

registry.columns("futures", "ES")
# {
#   "base": ["timestamp", "open", "high", "low", "close", "volume"],
#   "extra": []
# }
```

### 5.2 column_info

```python
registry.column_info("crypto", "BTC-USDT", "funding_rate")
# {
#   "dtype": "float64",
#   "source": "external",
#   "description": "Perpetual funding rate, forward-filled from 8h intervals",
#   "nullable": true,
#   "fill_strategy": "forward",
#   "original_resolution": "8h",
#   "external_source": "raw/binance_funding_rate.parquet"
# }
```

### 5.3 symbols_with_column

```python
registry.symbols_with_column("funding_rate")
# [("crypto", "BTC-USDT"), ("crypto", "ETH-USDT")]
```

用途：你寫了一個依賴 funding_rate 的 signal，想知道哪些 symbol 可以跑。

### 5.4 load 的 columns 參數行為

```python
# 讀全部（base + extra）
df = registry.load("crypto", "BTC-USDT", start="2024-01-01", end="2024-06-30")
# → 包含 timestamp, OHLCV, quote_volume, trade_count, funding_rate, vwap

# 只讀 base
df = registry.load("crypto", "BTC-USDT", ..., columns="base")
# → 只有 timestamp, OHLCV

# 指定特定 column
df = registry.load("crypto", "BTC-USDT", ..., columns=["timestamp", "close", "funding_rate"])
# → 只有 3 個 column

# 讀不存在的 extra column → raise KeyError，附帶可用 column 清單
df = registry.load("futures", "ES", ..., columns=["timestamp", "close", "funding_rate"])
# KeyError: "ES (futures) does not have column 'funding_rate'. Available extra: []"
```

---

## 6. Backtest Pipeline 的接合

### 6.1 Wire.run 處理 Extra Columns

Wire.run() 接收的 DataFrame 可能包含 extra column。處理規則：

```
for col in df.columns:
    if col == "timestamp":
        continue
    ctx.put(FeatureKey("raw", col), df[col], deps=[], warmup=0)
```

所有 column（base + extra）統一寫進 Context 的 raw stage。不區分對待。

### 6.2 Compute Function 依賴 Extra Column

```python
def compute_funding_signal(ctx: Context, threshold: float = 0.001) -> None:
    fr = ctx.get(FeatureKey("raw", "funding_rate"))
    direction = pl.when(fr > threshold).then(-1.0)
                  .when(fr < -threshold).then(1.0)
                  .otherwise(0.0)

    ctx.put(
        FeatureKey("signal", "funding_extreme", {"threshold": threshold}),
        direction,
        deps=[("raw", "funding_rate")],
        warmup=0,
    )
```

### 6.3 Wire.validate 的 Extra Column 檢查

Wire.validate() 做靜態依賴檢查時，會發現 `("raw", "funding_rate")` 這個 dep。但 raw stage 的 feature 是由 Wire.run() 從 DataFrame 動態灌入的，validate 在 run 之前不知道 DataFrame 裡有什麼。

兩種處理方式：

**方式一（推薦）：validate 接受 DataFrame 或 DataRegistry 作為 hint**

```python
wire.validate(available_columns=registry.columns("crypto", "BTC-USDT"))
# 用 registry 的 column 資訊判斷 raw stage 會有哪些 feature
```

**方式二：validate 忽略 raw stage 的 dep，只檢查 Stage 1+ 之間的依賴**

對 raw stage 的依賴標記為「runtime 檢查」，不在 validate 時報錯。由 ctx.get() 在 runtime raise KeyError。

方式一更安全——在 run 之前就告訴你「這個 profile 需要 funding_rate，但 ES 沒有」。成本是 validate 需要多一個 hint 參數。

### 6.4 Profile 的 Extra Column 感知

如果某個 StageProfile 包含的 FeatureSpec 依賴 extra column，它隱含地限制了可以跑這個 profile 的 symbol 範圍。可以加一個 utility function：

```python
def compatible_symbols(wire: Wire, registry: DataRegistry) -> list[tuple[str, str]]:
    """找出 registry 中哪些 symbol 能跑這個 wire 的 profile。"""
    required_raw = wire.required_raw_columns()  # 從所有 dep 中提取 raw stage 的 name
    result = []
    for ac, sym in registry.list_symbols():
        available = set(registry.columns(ac, sym)["base"] + registry.columns(ac, sym)["extra"])
        if required_raw.issubset(available):
            result.append((ac, sym))
    return result
```

---

## 7. Resample 對 Extra Column 的處理

DataRegistry.load() 做 resample 時（例如 1min → 15min），base schema 的 agg 規則是固定的。extra column 需要知道怎麼 aggregate。

### 7.1 預設 Agg 規則

| dtype | 預設 agg | 理由 |
|-------|---------|------|
| float64 | last | 多數 extra column 是 point-in-time 值（如 funding_rate），取最後一個 |
| int64 | sum | 多數 int64 是 count 類（如 trade_count），加總合理 |
| bool | last | 狀態型 |
| str | last | 標籤型 |

### 7.2 自訂 Agg 規則

Extra column metadata 可以加一個 optional 的 `resample_agg` 欄位覆蓋預設：

```json
{
  "quote_volume": {
    "dtype": "float64",
    "source": "raw",
    "description": "...",
    "resample_agg": "sum"
  }
}
```

DataRegistry 在 resample 時讀取這個設定。沒有設定就用 dtype 的預設規則。

---

## 8. 不同 Symbol 之間 Extra Column 不對齊的處理

ES 沒有 funding_rate，BTC-USDT 有。這是預期行為。

### 8.1 load_multi 的行為

```python
dfs = registry.load_multi(
    specs=[("futures", "ES"), ("crypto", "BTC-USDT")],
    start="2024-01-01", end="2024-06-30",
)
# dfs[("futures", "ES")] → 只有 base columns
# dfs[("crypto", "BTC-USDT")] → base + extra columns
# 兩個 DataFrame 的 column 數量不同，這是正常的
```

每個 symbol 獨立讀取，不做 schema 對齊。

### 8.2 Portfolio backtest 場景

如果 portfolio 層面需要用到某個 extra column（比如 funding_rate 影響組合層面的 hedge 決策），只有包含該 column 的 symbol 的 Context 裡會有這個 feature。其他 symbol 的 Context 裡沒有，portfolio 層的邏輯需要自己處理 missing。

---

## 9. 實作影響

對現有 spec 的改動範圍：

| 模組 | 改動 | 說明 |
|------|------|------|
| Source | 小 | 新增 optional extra_columns 宣告 |
| Transform | 小 | 新增 optional extra_columns property |
| SchemaValidate | 小 | 只驗 base，extra 做 pass-through + dtype 檢查 |
| Sink | 中 | 收集 extra column metadata，寫入 catalog |
| Catalog | 中 | symbol entry 新增 schema.extra 段落 |
| DataRegistry | 中 | 新增 columns(), column_info(), symbols_with_column()；resample 處理 extra column |
| Wire.validate | 小 | 新增 available_columns hint 參數 |
| Wire.run | 無 | 已經是「所有 column 都寫進 raw stage」，不需要改 |
| Context | 無 | 不需要改 |
| Profile | 無 | 不需要改 |
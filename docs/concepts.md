# 核心概念

APX 以四個核心概念建構整個 Pipeline 系統：**FeatureKey**、**Context**、**Profile**、**Wire**。

---

## Pipeline 資料流

```
DataFrame (OHLCV)
    │
    ▼
Wire.run()
    │
    ├─ raw       → 原始價格欄位（open/high/low/close/volume）
    ├─ transform → 技術指標（sigma、atr、returns 等）
    ├─ signal    → 交易信號（breakout、rsi 等）
    ├─ ensemble  → 信號聚合（composite_signal）
    ├─ sizing    → 倉位計算（target_position）
    ├─ risk      → 風控調整（risk_dampen、stop_triggered）
    └─ execution → 最終執行欄位（actual_position、pnl、equity）
         │
         ▼
      Context（含所有特徵欄位的 DataFrame）
```

每個階段的輸出都是 DataFrame 的欄位，後續階段可以依賴前面階段的欄位。

---

## FeatureKey

**定義**：特徵的唯一識別符，由三個部分組成：

```
{stage}::{name}::{param1=val1,param2=val2}
```

**用途**：作為 DataFrame 的欄位名稱，確保同一個指標在不同參數下能被區分。

```python
from apx.core import FeatureKey

# 建立一個特徵 key
key = FeatureKey("transform", "sigma", {"lookback": 20, "method": "ewma"})

# 編碼為欄位名稱
print(key.encode())
# 輸出: transform::sigma::lookback=20,method=ewma

# 從欄位名稱解析
key2 = FeatureKey.from_column_name("transform::sigma::lookback=20,method=ewma")
print(key == key2)  # True
```

**重要特性：params 順序無關**。以下兩個 key 視為相同：

```python
k1 = FeatureKey("transform", "sigma", {"lookback": 20, "method": "ewma"})
k2 = FeatureKey("transform", "sigma", {"method": "ewma", "lookback": 20})
print(k1 == k2)  # True（params 在比較與編碼時會排序）
```

---

## Context

**定義**：儲存 Pipeline 所有特徵的資料容器，底層使用 polars DataFrame。

**基本操作**：

```python
from apx.context import Context
from apx.core import FeatureKey
import polars as pl

ctx = Context(label="my_ctx")

# 寫入特徵
ctx.put(
    key=FeatureKey("transform", "sigma", {"lookback": 20}),
    series=pl.Series("val", [0.01, 0.02, 0.015]),
    deps=[("raw", "close")],   # 依賴哪些特徵
    warmup=20,                  # 前 20 筆為 warmup，數值可能不可靠
    description="20 天波動率",
)

# 讀取特徵
series = ctx.get(FeatureKey("transform", "sigma", {"lookback": 20}))

# 取得所有特徵 key
keys = ctx.keys()
keys_by_stage = ctx.keys(stage="transform")

# 查看有效起始列（warmup 結束後）
start = ctx.effective_start()  # 所有特徵中最大的 warmup
```

**Fork（寫時複製）**：

`fork()` 建立一個子 Context，讀取時沿 `base → overlay` 鏈查找，`put()` 永遠寫入 overlay 層，不影響父 Context：

```python
child = ctx.fork(label="variant_a")
# child 讀取時先看自己，沒有才往 base (ctx) 找
# child 寫入時不會影響 ctx
```

詳見 [進階功能 → Fork](features.md#fork)。

---

## Profile

**定義**：描述 Pipeline 配置的純資料結構，無邏輯，只有設定。三層結構：

```
ContainerProfile         ← 整個 Pipeline 的頂層容器
  └─ stages: dict
       └─ StageProfile   ← 單一階段的設定（如 transform、signal）
            └─ features: list
                 └─ FeatureSpec  ← 單一特徵的設定
```

```python
from apx import ContainerProfile, FeatureSpec, StageProfile

profile = ContainerProfile(
    name="my_strategy",
    stages={
        "transform": StageProfile(
            name="indicators",
            stage="transform",
            features=[
                FeatureSpec(
                    name="sigma",           # 特徵名稱
                    params={"lookback": 20},  # 參數
                    compute_fn="compute_sigma",  # 對應的計算函數（在 registry 中）
                    deps=[("raw", "close")],     # 依賴
                    warmup=20,               # warmup 期數
                ),
            ],
        ),
    },
)
```

`ContainerProfile` 是靜態設定，傳給 `Wire` 後才能執行。

---

## Wire

**定義**：接收 Profile，負責驗證設定並執行 Pipeline。

**流程**：

```
Wire(profile)
    │
    ├─ validate()   → 檢查依賴關係、循環依賴、compute_fn 存在性
    │                  返回錯誤列表（空列表 = 通過）
    │
    └─ run(bars)    → 執行所有階段，返回 Context
```

```python
from apx import Wire

wire = Wire(profile)

# 可選：先驗證
errors = wire.validate()
if errors:
    print("設定有問題：", errors)

# 執行（bars 為 polars DataFrame，含 OHLCV 欄位）
ctx = wire.run(bars)
```

**Wire 的驗證項目**：

- 所有 `deps` 指向的特徵是否存在
- 依賴的階段順序是否正確（不能依賴後面的階段）
- 同一階段內是否有循環依賴
- `compute_fn` 是否已在 registry 中註冊

進階功能（patch、continue_from）詳見 [功能介紹](features.md)。

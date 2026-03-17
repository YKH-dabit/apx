> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# Implementation Plan: Context-Driven Feature Pipeline

## 1. 目標

建立一套以 Context 為核心的 backtest pipeline，所有中間產物（原始價格、技術指標、策略訊號、部位大小、風控結果）統一為 feature column，透過 structured key 存取，依賴關係在 stage 之間自動追蹤。

---

## 2. 核心資料結構

### 2.1 FeatureKey

pipeline 中每一條 feature 的 identity。

```
FeatureKey
├── stage: str       # "raw" | "transform" | "signal" | "ensemble" | "sizing" | "risk" | "execution"
├── name: str        # 語義名稱, e.g. "sigma", "breakout", "target_position"
└── params: dict     # {"lookback": 60, "method": "ewma"}, 參數不同 = 不同 feature
```

**Encoding 規則**：序列化為 column name string 時格式為 `{stage}::{name}::{key1=val1,key2=val2}`。params 按 key 字母排序，確保同一組參數永遠產出同一個 string。無 params 時省略第三段：`raw::close`。

**Equality**：兩個 FeatureKey 相等 iff stage、name、params（sorted）完全一致。hashable，可作為 dict key。

### 2.2 FeatureMeta

附隨在每個 feature 上的 metadata。

```
FeatureMeta
├── key: FeatureKey
├── deps: list[tuple[str, str]]     # list of (stage, name)，不含 params
├── warmup: int                     # 前 N bar 為 warmup，數值不可信
├── computed_at: str | None         # ISO timestamp
└── description: str
```

**deps 規則**：deps 只記錄 `(stage, name)`，不記錄 params。匹配邏輯是：在 Context 中找到任一 FeatureKey 使得 `key.stage == dep_stage and key.name == dep_name` 即滿足。

**warmup 傳播**：feature 寫入時由計算端提供自身的 warmup 值。Context 提供 `effective_start()` 方法，回傳所有 feature 的 max(warmup)。

### 2.3 Context

資料的持有者。本質是 polars DataFrame + metadata dict。

```
Context
├── _df: pl.DataFrame                         # 所有 feature column
├── _metadata: dict[str, FeatureMeta]         # column_name → FeatureMeta
├── _base: Context | None                     # copy-on-write parent
├── _overlay_columns: set[str]                # 本層新增/修改的 column names
├── _profile: ResolvedProfile | None          # 產出此 Context 的完整配置 (方案A metadata)
└── _label: str                               # 人類可讀的 Context 標籤
```

**操作一覽**：

| 操作 | 簽名 | 說明 |
|------|------|------|
| put | `put(key: FeatureKey, series: pl.Series, deps=[], warmup=0, description="")` | 寫入 feature。encode key 為 column name，加入 _df，登記 _metadata |
| get | `get(key: FeatureKey) -> pl.Series` | 讀取 feature。先查 overlay，再查 base chain |
| has | `has(key: FeatureKey) -> bool` | 是否存在 |
| keys | `keys(stage=None, name=None) -> list[FeatureKey]` | 篩選已有 feature。不帶參數列出全部 |
| fork | `fork(label="") -> Context` | 建立子 Context。base 指向自己，overlay 為空 |
| effective_start | `effective_start() -> int` | 所有 feature warmup 的最大值 |
| snapshot | `snapshot() -> pl.DataFrame` | merge base + overlay 成完整 DataFrame |
| save | `save(path: str)` | 寫 `{path}/data.parquet` + `{path}/meta.json` |
| load | `load(path: str) -> Context` (classmethod) | 讀回 |

**copy-on-write 機制**：

- `fork()` 時不複製 _df，新 Context 的 _base 指向 parent。
- `get()` 查找順序：self._overlay_columns 裡找 → 往 _base 遞迴找。
- `put()` 永遠寫入自己的 overlay。如果 column name 已存在於 base，overlay 會遮蔽它。
- `snapshot()` 把整條 base chain 攤平成一份完整 DataFrame（用於 serialize 或傳給外部工具）。

### 2.4 ContextView

外部分析用的唯讀取用介面。

```
ContextView
├── _ctx: Context
```

| 操作 | 簽名 | 說明 |
|------|------|------|
| `[]` | `__getitem__(stage, name, **params) -> pl.Series` | 語法糖取 feature |
| query | `query(stage=None, name=None) -> pl.DataFrame` | 篩選多個 feature，回傳 sub-DataFrame |
| compare | `compare(other: ContextView, key: FeatureKey) -> pl.DataFrame` | 兩 Context 同一 feature 的對比（左右 join） |
| df | `@property -> pl.DataFrame` | 裸 DataFrame（呼叫 snapshot） |
| meta | `@property -> dict` | 裸 metadata |
| profile | `@property -> ResolvedProfile | None` | 產出此 Context 的配置 |
| dependency_graph | `dependency_graph() -> dict` | 所有 feature 的依賴關係，回傳鄰接表 |

---

## 3. Stage 定義

Pipeline 由固定順序的 7 個 stage 組成。每個 stage 是一組 feature 計算函數。

| 順序 | Stage | 計算模式 | 說明 |
|------|-------|---------|------|
| 0 | raw | 直接灌入 | timestamp, open, high, low, close, volume |
| 1 | transform | 向量化 | sigma, atr, skew, adx, vov, returns |
| 2 | signal | 向量化 | breakout, ma_crossover, rsi 等策略訊號 |
| 3 | ensemble | 向量化 | composite_signal, rule overlay 結果 |
| 4 | sizing | sequential → ffill | target_position, vol_estimate, kelly_effective |
| 5 | risk | sequential → ffill | risk_dampen, stop_triggered, final_position |
| 6 | execution | sequential → ffill | actual_position, pnl, equity, drawdown |

**Sequential stage 輸出規則**：逐 bar 計算，但最終輸出是一條完整的、跟 bar 數量對齊的 Series（中間未更新的 bar 用 forward-fill 填充）。Context 不區分向量化和 sequential 計算的 feature，統一當作完整向量處理。

**Stage 順序強制規則**：Stage N 的 feature 只能依賴 Stage <= N 的 feature。deps 宣告中不允許出現更晚 stage 的 feature（由 validate 檢查）。

---

## 4. Feature 計算函數規範

每個 feature 的計算邏輯封裝為一個 function（不是 class），遵循統一簽名：

```python
def compute_sigma(ctx: Context, lookback: int = 60, method: str = "ewma") -> None:
    """計算 rolling volatility，寫入 ctx。"""
    close = ctx.get(FeatureKey("raw", "close"))
    
    # ... 計算邏輯 ...
    
    ctx.put(
        key=FeatureKey("transform", "sigma", {"lookback": lookback, "method": method}),
        series=result,
        deps=[("raw", "close")],
        warmup=lookback,
        description=f"Rolling {method} volatility, lookback={lookback}",
    )
```

**規範**：
- 輸入：Context + 該 feature 自己的參數。
- 輸出：None。結果透過 `ctx.put()` 寫回。
- 依賴：透過 `ctx.get()` 讀取上游 feature。
- 自描述：deps、warmup、description 在 put 時提供。

---

## 5. Profile 與 Wire

### 5.1 FeatureSpec

一個 feature 的配置（要算什麼、用什麼參數）。

```
FeatureSpec
├── name: str                           # feature name, e.g. "sigma"
├── params: dict                        # {"lookback": 60, "method": "ewma"}
├── compute_fn: str                     # 計算函數的 registry key, e.g. "compute_sigma"
├── deps: list[tuple[str, str]]         # 宣告依賴, e.g. [("raw", "close")]
└── warmup: int                         # 預期 warmup bars
```

### 5.2 StageProfile

單一 stage 的配置。

```
StageProfile
├── name: str                           # e.g. "standard", "minimal", "aggressive"
├── stage: str                          # e.g. "transform", "signal", "sizing"
└── features: list[FeatureSpec]         # 這個 stage 要算哪些 feature
```

### 5.3 ContainerProfile

最外層唯一容器。包住所有 stage profile，限制只有一層（不嵌套）。

```
ContainerProfile
├── name: str                           # e.g. "default_experiment"
└── stages: dict[str, StageProfile]     # stage_name → StageProfile
```

**限制**：ContainerProfile 不能包含另一個 ContainerProfile。它只是一組 StageProfile 的命名集合。

### 5.4 Wire

組裝 + 修改 + 執行。

```
Wire
├── _stages: dict[str, StageProfile]    # 當前生效的各 stage 配置
├── _patches: list[PatchRecord]         # 操作歷史，用於 audit
└── _fn_registry: dict[str, Callable]   # compute function registry
```

**操作一覽**：

| 操作 | 簽名 | 說明 |
|------|------|------|
| 建構 | `Wire(profile: ContainerProfile \| None)` | 從 ContainerProfile 灌入，或空建構 |
| set_stage | `set_stage(stage: str, profile: StageProfile)` | 替換整個 stage |
| patch | `patch(stage: str, feature_name: str, **param_overrides)` | 修改某 feature 的部分 params |
| add_feature | `add_feature(stage: str, spec: FeatureSpec)` | 在某 stage 新增 feature |
| remove_feature | `remove_feature(stage: str, feature_name: str)` | 移除某 feature |
| validate | `validate() -> list[str]` | 靜態檢查，回傳 error list（空 = 通過） |
| run | `run(bars: pl.DataFrame, validate: bool = False) -> Context` | 執行 pipeline，回傳 Context |
| resolve | `resolve() -> ResolvedProfile` | 輸出當前完整配置（含 patch 後的狀態） |

**CRUD 完整操作**：

```python
wire = Wire(default_profile)                                    # Create from profile
wire.set_stage("sizing", sizing_aggressive)                     # Replace stage
wire.patch("sizing", "target_position", kelly=0.30)             # Update feature param
wire.add_feature("signal", FeatureSpec("rsi", {"period": 14})) # Add feature
wire.remove_feature("signal", "breakout")                       # Delete feature

ctx = wire.run(bars)                     # 執行，預設不做 validate
ctx = wire.run(bars, validate=True)      # 執行前做靜態檢查
```

**patch 語義**：找到 stage 中 `name == feature_name` 的 FeatureSpec，把 param_overrides merge 進它的 params dict。未提及的 key 不動。patch 後 FeatureKey 會改變（因為 params 變了），產出的 column name 也不同。

**run 流程**：

```
1. (optional) validate()
2. 建立空 Context，label = wire 的 profile name
3. Stage 0 (raw): 把 bars DataFrame 的 OHLCV 寫入 Context
4. Stage 1-6: 按順序，對每個 StageProfile 裡的每個 FeatureSpec:
   a. 從 _fn_registry 找到 compute_fn
   b. 呼叫 compute_fn(ctx, **spec.params)
   c. compute_fn 內部做 ctx.get() 讀依賴、ctx.put() 寫結果
5. 把 wire.resolve() 存入 ctx._profile
6. 回傳 ctx
```

### 5.5 validate 靜態檢查內容

`wire.validate()` 回傳 `list[str]`，每個 string 是一條 error message。空 list = 全部通過。

| 檢查項目 | 說明 |
|---------|------|
| dependency 完整性 | 每個 FeatureSpec 的 deps 中的 (stage, name) 都能在某個 StageProfile 裡找到對應的 FeatureSpec |
| stage 順序合法 | deps 只指向同 stage 或更早 stage 的 feature |
| 無 circular dependency | 同 stage 內的 deps 不成環 |
| stage 完整性 | 如果某 stage 被後續 stage 依賴，該 stage 必須有 StageProfile（不能為空） |
| compute_fn 存在 | 每個 FeatureSpec 的 compute_fn 都在 _fn_registry 中有登記 |
| params 基本型別 | params 的 value 是 int / float / str / bool（可 JSON 序列化） |

**預設不執行**：`wire.run()` 預設 `validate=False`，用於快速探索。設 `validate=True` 才做檢查。

---

## 6. ResolvedProfile

Wire 在 `resolve()` 或 `run()` 時產出的完整配置快照。儲存在 Context._profile 上。

```
ResolvedProfile
├── name: str
├── stages: dict[str, StageProfile]     # patch 後的最終狀態
├── patches: list[PatchRecord]          # 操作歷史
└── created_at: str                     # ISO timestamp
```

```
PatchRecord
├── action: str          # "set_stage" | "patch" | "add_feature" | "remove_feature"
├── stage: str
├── feature_name: str | None
├── params: dict | None
├── timestamp: str
```

用途：事後從 Context 回溯「這個結果是怎麼跑出來的」。兩個 Context 比較時可以 diff 兩邊的 ResolvedProfile。

---

## 7. 儲存格式（方案 A）

```
runs/exp001/
├── data.parquet        # Context.snapshot() 的完整 DataFrame
└── meta.json           # 結構如下
```

```json
{
  "label": "exp001_vol_scaled",
  "profile": {
    "name": "default_experiment",
    "stages": { ... },
    "patches": [ ... ]
  },
  "features": {
    "raw::close": {
      "stage": "raw",
      "name": "close",
      "params": {},
      "deps": [],
      "warmup": 0,
      "computed_at": "2025-03-09T12:00:00Z",
      "description": "Raw close price"
    },
    "transform::sigma::lookback=60,method=ewma": {
      "stage": "transform",
      "name": "sigma",
      "params": {"lookback": 60, "method": "ewma"},
      "deps": [["raw", "close"]],
      "warmup": 60,
      "computed_at": "2025-03-09T12:00:01Z",
      "description": "Rolling ewma volatility, lookback=60"
    }
  }
}
```

---

## 8. 實作順序

| Phase | 範圍 | 交付物 | 依賴 |
|-------|------|--------|------|
| P0 | FeatureKey + FeatureMeta | `core.py` | 無 |
| P1 | Context（put/get/has/keys/fork/snapshot/save/load） | `context.py` | P0 |
| P2 | ContextView | `context_view.py` | P1 |
| P3 | FeatureSpec + StageProfile + ContainerProfile | `profile.py` | P0 |
| P4 | Wire（set_stage/patch/add/remove/validate/run） | `wire.py` | P1, P3 |
| P5 | Compute function registry + 內建 compute functions | `compute/` 目錄 | P1 |
| P6 | 接回 engine：sequential stage 的逐 bar 計算 | `engine.py` 改寫 | P4, P5 |
| P7 | Evaluation / robustness 改用 ContextView 取資料 | `evaluation/`, `robustness/` | P2 |
| P8 | Reporting：從 ContextView 產出報表 | `reporting/` | P7 |

每個 Phase 獨立可測試。P0-P4 是核心骨架，P5 開始才碰實際計算邏輯。
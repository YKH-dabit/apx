> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# APX 回測框架擴展計畫

## Context

APX (AlphaContext) 使用固定 7-stage feature pipeline (`raw → transform → signal → ensemble → sizing → risk → execution`) 進行 CTA 回測。需要擴展支援 4 種 workflow 模式，整合 `.spec/` 已設計的 3 個功能作為基礎建設。

**核心目標**：找出/驗證 position sizing 策略與濾網策略（環境：單商品 m 策略），支援風險偏好與策略設計。輸出 markdown 報告供其他 agent 使用。

**Stage 決策**：保持固定 7 stages 不變。Portfolio 風控作為 pipeline 之上的 orchestration layer——從各商品提取 `sizing::target_position`，外部計算跨商品風險調整，注入 `risk::final_position` 後繼續 execution stage。

---

## 輸出：交付計畫 markdown 文件，由其他 agent 執行各 Phase 實作。

---

## Phase 0: 基礎建設

**目標**：實作 `.spec/` 中的 3 個核心功能（ContractSpec、Profile Factory、Context Branching），作為所有 Workflow 的基礎元件。

### P0-A: ContractSpec

**交付**: `src/apx/contract.py` (新建)

**規格來源**: `.spec/CONTRACT_SPEC_DESIGN.md`

- `ContractSpec` frozen dataclass
  - 欄位: `point_value: float = 1.0`, `tick_size: float = 0.01`, `currency: str = "USD"`, `margin_rate: float = 1.0`, `exchange: str = ""`, `extra: dict[str, Any] = field(default_factory=dict)`
  - 方法: `from_dict(d: dict) -> ContractSpec`, `to_dict() -> dict`
- 預定義常數:
  - `DEFAULT_CONTRACT_SPEC = ContractSpec()` (point_value=1.0)
  - `TAIFEX_TX = ContractSpec(point_value=200.0, tick_size=1.0, currency="TWD", exchange="TAIFEX")`
  - `TAIFEX_MTX = ContractSpec(point_value=50.0, tick_size=1.0, currency="TWD", exchange="TAIFEX")`
  - `CME_ES = ContractSpec(point_value=50.0, tick_size=0.25, currency="USD", exchange="CME")`
  - `CME_NQ = ContractSpec(point_value=20.0, tick_size=0.25, currency="USD", exchange="CME")`

### P0-B: Wire/Context ContractSpec 整合

**交付**: 修改 `src/apx/wire.py` + `src/apx/context.py`

**Wire 修改** (`src/apx/wire.py`):
- `Wire.__init__`: 加入 `self._contract_spec: ContractSpec = DEFAULT_CONTRACT_SPEC`
- 新增 `contract_spec` property + setter（接受 `ContractSpec` 或 `dict`，dict 自動轉換）
- `Wire.run()` 內: `ctx._contract_spec = self._contract_spec`

**Context 修改** (`src/apx/context.py`):
- `Context.__init__`: 加入 `self._contract_spec: ContractSpec = DEFAULT_CONTRACT_SPEC`
- 新增 `contract_spec` property (read-only)
- 新增 `point_value` property: return `self._contract_spec.point_value`
- `save()`: 在 meta_dict 中加入 `"contract_spec": self._contract_spec.to_dict()`
- `load()`: 從 meta_dict 讀取 contract_spec，用 `ContractSpec.from_dict()` 還原

### P0-C: Profile Factory

**交付**: `src/apx/defaults.py` (新建)

**規格來源**: `.spec/PROFILE_FACTORY_SPEC.md`

```python
STANDARD_TRANSFORM = StageProfile(
    name="standard", stage="transform",
    features=[FeatureSpec("returns", {"period": 1}, "compute_returns", [("raw", "close")], 1)]
)

STANDARD_SIZING = StageProfile(
    name="standard", stage="sizing",
    features=[FeatureSpec("target_position", {"kelly": 1.0}, "compute_target_position", [], 0)]
)

STANDARD_EXECUTION = StageProfile(
    name="standard", stage="execution",
    features=[
        FeatureSpec("actual_position", {}, "compute_actual_position", [], 0),
        FeatureSpec("pnl", {}, "compute_pnl", [], 1),
        FeatureSpec("equity", {"initial": 1.0}, "compute_equity", [], 0),
        FeatureSpec("drawdown", {}, "compute_drawdown", [], 0),
    ]
)

def make_signal_profile(
    name: str,
    signal_features: list[FeatureSpec],
    *,
    kelly: float = 1.0,
    initial_equity: float = 1.0,
) -> ContainerProfile:
    # 組合 STANDARD_TRANSFORM + custom signal + sizing(kelly) + execution(initial_equity)
```

### P0-D: Context Branching

**交付**: 修改 `src/apx/wire.py` + `src/apx/context.py`

**規格來源**: `.spec/CONTEXT_BRANCHING_SPEC.md`

**Wire 修改** (`src/apx/wire.py`):

1. `Wire.run()` 新增 `until_stage: str | None = None` 參數
   - 迭代 STAGE_ORDER 時，執行完 `until_stage` 後 break
   - 設定 `ctx._executed_until = until_stage`

2. 新增 `Wire.continue_from(ctx, from_stage=None, until_stage=None, fork_label=None) -> Context`
   - 若 `from_stage is None`: 從 `ctx._executed_until` 的下一個 stage 開始
   - `child = ctx.fork(label=fork_label or auto)`
   - 繼承 contract_spec（Wire 的優先，fallback 到 ctx 的）
   - 對 `STAGE_ORDER[start_idx:end_idx+1]` 迭代執行 compute functions
   - 設定 `child._executed_until = until_stage`

3. 新增靜態方法:
   - `stages_after(stage: str) -> list[str]`
   - `stages_between(start: str, end: str) -> list[str]`

**Context 修改** (`src/apx/context.py`):
- `Context.__init__`: 加入 `self._executed_until: str | None = None`
- 新增 `executed_until` property
- 新增 `can_continue_from` property: 回傳 `Wire.stages_after(self._executed_until)` 若有值

### P0-E: 新 Execution Compute Functions

**交付**: 修改 `src/apx/compute/execution.py`（新增 4 個 function，register 到 registry）

1. `compute_pnl_pct`: `pnl = pos.shift(1) * ret` → put `FeatureKey("execution", "pnl_pct")`
2. `compute_pnl_notional`: `pnl = pos.shift(1) * close.shift(1) * ctx.point_value * ret` → put `FeatureKey("execution", "pnl_notional")`
3. `compute_notional`: `close * ctx.point_value` → put `FeatureKey("transform", "notional")` (注意 stage 是 transform)
4. `compute_position_value`: `pos * close * ctx.point_value` → put `FeatureKey("execution", "position_value")`

**依賴**: P0-B 必須先完成（ctx.point_value）

### P0 驗證
- ContractSpec 可序列化/反序列化
- `Wire(profile).run(bars)` 既有行為不受影響（向後相容）
- `wire.run(bars, until_stage="signal")` 只產出 raw+transform+signal features
- `wire.continue_from(ctx_signal)` 正確 fork 並從 sizing 繼續
- `make_signal_profile()` 產出的 profile 可完整執行

---

## Phase 1: 時間區間與 IS/OOS

**目標**：支援回測時間區間選取，包含 in-sample / out-of-sample 測試的資料切分工具。

### P1-A: Wire 日期範圍

**交付**: 修改 `src/apx/wire.py`

- 新增 `Wire.set_date_range(start: str | None = None, end: str | None = None) -> None`
  - 儲存 `self._date_range = (start, end)`
- `Wire.run()` 修改:
  - 若 `self._date_range` 非 (None, None) 且 bars 有 `timestamp` 欄位
  - 在注入 raw 之前過濾: `bars = bars.filter(pl.col("timestamp").is_between(start, end))`
  - 將 date_range 資訊存入 `ctx._date_range = self._date_range`

### P1-B: TimeRangeSplit 工具

**交付**: `src/apx/evaluation/time_split.py` (新建)

```python
@dataclass
class TimeRangeSplit:
    train_start: str   # ISO format
    train_end: str
    test_start: str
    test_end: str

def in_sample_out_of_sample(
    bars: pl.DataFrame,
    split_date: str,
) -> TimeRangeSplit:
    """按指定日期切分為 IS/OOS"""

def walk_forward_splits(
    bars: pl.DataFrame,
    train_pct: float = 0.7,
    n_splits: int = 1,
    expanding: bool = False,
) -> list[TimeRangeSplit]:
    """Walk-forward 切分，支援 rolling 和 expanding window"""
```

**使用方式**：使用者取得 split 後，自行切分 bars 或設定 `wire.set_date_range()` 餵給 `Wire.run()`。不綁定在 Wire 內部。

### P1 驗證
- `wire.set_date_range("2024-01-01", "2024-06-30")` 後 run 只處理該區間資料
- `in_sample_out_of_sample()` 正確回傳 train/test 日期
- `walk_forward_splits(n_splits=3)` 回傳 3 組不重疊的 split

---

## Phase 2: Workflow Orchestrators

**目標**：實作 4 種 workflow 編排器，支援單/多商品、portfolio 風控、參數搜尋。

### P2-A: OutcomeSink（共用結果收集器）

**交付**: `src/apx/workflow/__init__.py` + `src/apx/workflow/sink.py`

```python
@dataclass
class OutcomeRecord:
    label: str                      # 策略/參數組合名稱
    params: dict[str, Any]          # 參數快照
    metrics: PerformanceMetrics     # 績效指標
    context: Context | None = None  # 可選，供深入檢查
    metadata: dict[str, Any] = field(default_factory=dict)  # 附加資訊（商品、日期等）

class OutcomeSink:
    def __init__(self): self._records: list[OutcomeRecord] = []

    def collect(self, ctx: Context, label: str, params: dict | None = None, metadata: dict | None = None, keep_context: bool = False) -> None:
        """從 ctx 提取 metrics 並記錄。keep_context=False 時不保留 ctx 以省記憶體"""

    def to_dataframe(self) -> pl.DataFrame:
        """展平為 DataFrame: label, param_*, metric_*, metadata_*"""

    def best(self, metric: str = "sharpe_ratio", n: int = 1, ascending: bool = False) -> list[OutcomeRecord]:
        """取最佳 n 個"""

    def to_markdown(self) -> str:
        """生成 markdown 表格，包含所有 records 的 metrics 比較"""
```

**依賴**: `PerformanceMetrics` + `evaluate_performance()` from `src/apx/evaluation/metrics.py`

### P2-B: Workflow 1 — SingleInstrumentRunner

**交付**: `src/apx/workflow/single_instrument.py`

**目標**: 單商品 m 策略，共享 transform 計算，分支執行各策略。

```python
@dataclass
class StrategyEntry:
    name: str
    profile: ContainerProfile
    patches: dict[str, dict[str, Any]] | None = None  # {stage: {feature: {param: val}}}

class SingleInstrumentRunner:
    def __init__(self, bars: pl.DataFrame, contract_spec: ContractSpec | None = None):
        self._bars = bars
        self._contract_spec = contract_spec or DEFAULT_CONTRACT_SPEC
        self._strategies: list[StrategyEntry] = []

    def add_strategy(self, name: str, profile: ContainerProfile, patches: dict | None = None) -> None:
        self._strategies.append(StrategyEntry(name, profile, patches))

    def run_all(self, until_stage: str | None = None) -> OutcomeSink:
        """
        運作方式：
        1. 用第一個策略的 profile 建 Wire，設定 contract_spec
        2. run(bars, until_stage="transform") 取得共享 transform ctx
        3. 對每個策略:
           a. 建立 Wire，載入該策略的 profile，apply patches
           b. wire.continue_from(ctx_transform, from_stage="signal", until_stage=until_stage)
           c. sink.collect(ctx_result, label=name, params=...)
        4. 回傳 sink
        """
```

**關鍵邏輯**: 若所有策略共享相同 transform features，只需計算 1 次。若 transform 不同，則各自從 raw 開始跑。

### P2-C: Workflow 2 — MultiInstrumentRunner

**交付**: `src/apx/workflow/multi_instrument.py`

**目標**: 多商品回測，運行 Workflow 1 到不同商品，聚合結果。

```python
@dataclass
class InstrumentConfig:
    asset_class: str            # "futures", "equity", ...
    symbol: str                 # "TX", "ES", ...
    profiles: list[ContainerProfile]
    contract_spec: ContractSpec | None = None
    start: str | None = None    # 日期範圍
    end: str | None = None

class MultiInstrumentRunner:
    def __init__(self, registry: DataRegistry):
        self._registry = registry
        self._instruments: list[InstrumentConfig] = []

    def add_instrument(self, config: InstrumentConfig) -> None:
        self._instruments.append(config)

    def run_all(self) -> OutcomeSink:
        """
        對每個 instrument:
        1. registry.load(symbol, asset_class, start, end) 取得 bars
        2. 建立 SingleInstrumentRunner(bars, contract_spec)
        3. 加入所有 profiles 為策略
        4. run_all() 取得 sub_sink
        5. 合併 sub_sink records 到主 sink，metadata 加上 instrument 資訊
        """

    def cross_correlation(self, feature: str = "pnl") -> pl.DataFrame:
        """
        從各 instrument 的最佳策略 Context 中提取指定 feature series，
        計算 pairwise Pearson correlation matrix。
        回傳 DataFrame，row/col 為 instrument symbol。
        """
```

### P2-D: Workflow 3 — PortfolioRiskRunner

**交付**: `src/apx/workflow/portfolio.py`

**目標**: Portfolio 風控回測。先實作 **Risk Budget 模式**，留介面供未來擴展其他 risk model。

```python
@dataclass
class PortfolioInstrument:
    symbol: str
    profile: ContainerProfile
    contract_spec: ContractSpec
    risk_weight: float = 1.0  # risk budget 佔比（歸一化前的權重）

@dataclass
class PortfolioConfig:
    instruments: list[PortfolioInstrument]
    total_risk_budget: float = 1.0    # 總風險預算（倍數）
    rebalance_frequency: str = "daily"

class RiskModel(Protocol):
    """Risk model 介面，供未來擴展"""
    def compute_weights(
        self,
        target_positions: dict[str, pl.Series],
        prices: dict[str, pl.Series],
        config: PortfolioConfig,
    ) -> dict[str, pl.Series]:
        """回傳調整後的 position series per instrument"""
        ...

class RiskBudgetModel:
    """Risk Budget 實作：按 risk_weight 比例分配"""
    def compute_weights(self, target_positions, prices, config):
        total_weight = sum(inst.risk_weight for inst in config.instruments)
        result = {}
        for inst in config.instruments:
            ratio = inst.risk_weight / total_weight * config.total_risk_budget
            result[inst.symbol] = target_positions[inst.symbol] * ratio
        return result

@dataclass
class PortfolioResult:
    instrument_contexts: dict[str, Context]  # 各商品最終 Context
    portfolio_pnl: pl.Series                 # 聚合 PnL (notional)
    portfolio_equity: pl.Series              # 聚合 equity
    metrics: PerformanceMetrics              # portfolio 層級 metrics
    sink: OutcomeSink                        # 各商品個別 metrics

class PortfolioRiskRunner:
    def __init__(
        self,
        config: PortfolioConfig,
        registry: DataRegistry,
        risk_model: RiskModel | None = None,  # None = 使用 RiskBudgetModel
    ):
        self._config = config
        self._registry = registry
        self._risk_model = risk_model or RiskBudgetModel()

    def run(self) -> PortfolioResult:
        """
        步驟：
        1. 每個商品跑 Wire 到 until_stage="sizing"，取得 target_position
        2. 呼叫 risk_model.compute_weights() 取得調整後 positions
        3. 對每個商品:
           a. fork ctx，put 調整後 position 為 FeatureKey("risk", "final_position")
           b. continue_from(from_stage="execution")，用含 pnl_notional 的 execution profile
        4. 聚合所有商品的 notional PnL → portfolio_pnl
        5. 計算 portfolio equity 和 metrics
        """
```

**Risk Model 擴展**: 未來可實作 `RiskParityModel`, `MeanVarianceModel` 等，只需實作 `compute_weights()` 方法。

### P2-E: Workflow 4 — ParameterSearchRunner

**交付**: `src/apx/workflow/search.py`

**目標**: 參數搜尋，支援 grid search，可組合其他 workflow。

```python
@dataclass
class SearchSpace:
    params: dict[str, list[Any]]
    # e.g. {"lookback": [10, 20, 30], "kelly": [0.1, 0.25, 0.5]}

    def combinations(self) -> list[dict[str, Any]]:
        """回傳所有參數組合 (cartesian product)"""

class ParameterSearchRunner:
    def __init__(
        self,
        bars: pl.DataFrame,
        base_profile: ContainerProfile,
        search_space: SearchSpace,
        target_stage: str,           # 參數所屬 stage (e.g. "signal")
        target_feature: str,         # 參數所屬 feature (e.g. "breakout")
        contract_spec: ContractSpec | None = None,
    ):
        ...

    def run_grid(self) -> OutcomeSink:
        """
        步驟：
        1. 計算 target_stage 的前一個 stage 名稱
        2. wire_base.run(bars, until_stage=前一個stage) 取得共享 ctx
        3. 對每個參數組合:
           a. Wire(base_profile).patch(target_stage, target_feature, **params)
           b. wire.continue_from(ctx_shared, from_stage=target_stage)
           c. sink.collect(ctx, label=str(params), params=params)
        4. 回傳 sink
        """

    def compose_with(
        self,
        workflow_factory: Callable[[ContainerProfile], OutcomeSink],
    ) -> OutcomeSink:
        """
        對每個參數組合建立一個 patched profile，
        傳給 workflow_factory 執行完整 workflow，收集結果。
        適用於套用 Workflow 1/2/3 的場景。
        """
```

### P2 驗證
- Workflow 1: 2 策略跑同一商品 → sink 有 2 筆 record，metrics 不同
- Workflow 2: 2 商品各 1 策略 → cross_correlation 回傳 2x2 矩陣
- Workflow 3: 2 商品 portfolio → portfolio_pnl 長度正確，notional PnL 有 point_value 效果
- Workflow 4: 3x3 grid → sink 有 9 筆 record，best() 正確排序

---

## Phase 3: 輸出與 Metrics 擴展

**目標**：擴展績效指標，產出結構化 markdown 報告供其他 agent 消費。

### P3-A: 擴展 PerformanceMetrics

**交付**: 修改 `src/apx/evaluation/metrics.py`

新增欄位到 `PerformanceMetrics`:
- `calmar_ratio: float` — annualized return / max drawdown
- `sortino_ratio: float` — return / downside std (只計算負報酬的標準差)
- `profit_factor: float` — sum(positive pnl) / abs(sum(negative pnl))
- `n_trades: int` — position 變化次數（sign change 或從 0 進場）
- `avg_holding_period: float` — 平均持倉 bar 數

同步修改 `evaluate_performance()` 計算這些新指標。

### P3-B: Markdown Reporter

**交付**: `src/apx/reporting/markdown.py` (新建)

```python
class MarkdownReport:
    def __init__(self, title: str): ...

    def add_section(self, heading: str, content: str) -> None: ...
    def add_table(self, heading: str, df: pl.DataFrame) -> None: ...
    def add_metrics(self, heading: str, metrics: PerformanceMetrics) -> None: ...
    def add_outcome_sink(self, heading: str, sink: OutcomeSink) -> None: ...

    def render(self) -> str: ...
    def save(self, path: str) -> None: ...
```

**輸出格式範例**:
```markdown
# Backtest Report: {title}

## Configuration
- Instrument: TX (TAIFEX, point_value=200)
- Date Range: 2024-01-01 ~ 2024-12-31
- Strategies: 3

## Results
| Strategy | Sharpe | Calmar | MaxDD | Return | WinRate | Trades |
|----------|--------|--------|-------|--------|---------|--------|
| breakout_k25 | 1.23 | 0.85 | -0.12 | 0.18 | 0.52 | 145 |
| ...      | ...    | ...    | ...   | ...    | ...     | ...    |

## Best Strategy
- Name: breakout_k25
- Parameters: lookback=20, kelly=0.25

## Risk Notes
- Max correlation between strategies: 0.78
- Portfolio max drawdown: -0.09
```

每個 Workflow Runner 加入 `to_markdown(title: str) -> MarkdownReport` convenience method。

### P3 驗證
- 新 metrics 數值與手動計算一致
- markdown 輸出為有效 markdown，表格格式正確
- 其他 agent 可解析報告中的策略比較結果

---

## 檔案總覽

### 新建 (10 files)
| 檔案 | Phase | 內容 |
|------|-------|------|
| `src/apx/contract.py` | P0-A | ContractSpec dataclass + 預定義常數 |
| `src/apx/defaults.py` | P0-C | STANDARD_* 常數 + make_signal_profile 工廠 |
| `src/apx/evaluation/time_split.py` | P1-B | IS/OOS + walk-forward split 工具 |
| `src/apx/workflow/__init__.py` | P2-A | workflow package init |
| `src/apx/workflow/sink.py` | P2-A | OutcomeSink 結果收集器 |
| `src/apx/workflow/single_instrument.py` | P2-B | 單商品多策略 runner |
| `src/apx/workflow/multi_instrument.py` | P2-C | 多商品 runner |
| `src/apx/workflow/portfolio.py` | P2-D | Portfolio 風控 runner (Risk Budget) |
| `src/apx/workflow/search.py` | P2-E | 參數搜尋 runner |
| `src/apx/reporting/markdown.py` | P3-B | Markdown 報告產生器 |

### 修改 (4 files)
| 檔案 | Phase | 修改內容 |
|------|-------|---------|
| `src/apx/context.py` | P0-B,D | `_contract_spec`, `_executed_until`, properties, save/load |
| `src/apx/wire.py` | P0-B,D, P1-A | `contract_spec`, `until_stage`, `continue_from()`, `date_range` |
| `src/apx/compute/execution.py` | P0-E | 4 個新 compute functions |
| `src/apx/evaluation/metrics.py` | P3-A | 擴展 PerformanceMetrics + evaluate_performance |

### 實作順序與依賴

```
Phase 0 (基礎建設):
  P0-A (contract.py)
    → P0-B (wire/context contract_spec 整合)  [依賴 P0-A]
      → P0-E (新 compute functions)           [依賴 P0-B: ctx.point_value]
  P0-C (defaults.py)                          [獨立，可與 P0-A 平行]
  P0-D (context branching)                    [獨立，可與 P0-A/C 平行]

Phase 1 (時間區間):
  P1-A (wire date range)                      [依賴 P0-D: wire.run 修改需合併]
  P1-B (time_split.py)                        [獨立]

Phase 2 (Workflows):
  P2-A (OutcomeSink)                          [依賴 Phase 0 完成]
    → P2-B (SingleInstrumentRunner)           [依賴 P2-A]
      → P2-C (MultiInstrumentRunner)          [依賴 P2-B]
      → P2-D (PortfolioRiskRunner)            [依賴 P2-A + P0-E]
    → P2-E (ParameterSearchRunner)            [依賴 P2-A]

Phase 3 (輸出):
  P3-A (擴展 metrics)                         [獨立]
  P3-B (markdown reporter)                    [依賴 P3-A + P2-A]
```
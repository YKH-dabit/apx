> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# Context 分支執行設計

## 概述

擴展 Wire 支援分階段執行與 Context 分支，讓使用者可以：
- 執行到指定 stage 後暫停
- 從現有 Context 繼續執行不同策略
- 共享前置計算結果，節省重複運算

---

## 設計目標

1. **分階段執行**：`run(until_stage=...)` 可在指定 stage 後停止
2. **分支繼續**：`continue_from(ctx, ...)` 從現有 Context 分支執行
3. **效率優先**：利用 Context 的 copy-on-write 機制，共享前置計算
4. **靈活組合**：不同分支可使用不同的 Wire 配置

---

## 資料流程

```
                                bars
                                  │
                                  ▼
                    wire_base.run(bars, until_stage="signal")
                                  │
                                  ▼
                    ctx_signal (raw + transform + signal)
                                  │
              ┌───────────────────┼───────────────────┐
              │                   │                   │
              ▼                   ▼                   ▼
        ctx_signal.fork()   ctx_signal.fork()   ctx_signal.fork()
              │                   │                   │
              ▼                   ▼                   ▼
    wire_a.continue_from()  wire_b.continue_from()  wire_c.continue_from()
              │                   │                   │
              ▼                   ▼                   ▼
          ctx_a               ctx_b               ctx_c
      (sizing A)          (sizing B)          (sizing C)
```

---

## Wire 擴展

### 修改 run() 方法

位置：`src/apx/wire.py`

```python
def run(
    self,
    bars: pl.DataFrame,
    validate_before: bool = False,
    until_stage: str | None = None,
) -> Context:
    """
    Execute pipeline.
    
    Args:
        bars: Input OHLCV DataFrame
        validate_before: Run validation before execution
        until_stage: Stop after this stage (inclusive). None = run all stages.
    
    Returns:
        Context with computed features
    """
    if validate_before:
        errs = self.validate()
        if errs:
            raise ValueError("Validation failed:\n" + "\n".join(errs))

    ctx = Context(label=self._profile_name)

    for col in bars.columns:
        ctx.put(
            FeatureKey("raw", col),
            bars[col],
            deps=[],
            warmup=0,
            description=f"Raw {col}",
        )

    registry = _get_fn_registry()

    for stage in STAGE_ORDER[1:]:
        if stage not in self._stages:
            if until_stage and stage == until_stage:
                break
            continue
        
        sp = self._stages[stage]
        for spec in sp.features:
            if not spec.compute_fn:
                continue
            fn = registry.get(spec.compute_fn)
            if fn is None:
                continue
            fn(ctx, **spec.params)
        
        # 執行完指定 stage 後停止
        if until_stage and stage == until_stage:
            break

    ctx._profile = self.resolve()
    ctx._executed_until = until_stage  # 記錄執行到哪個 stage
    return ctx
```

### 新增 continue_from() 方法

```python
def continue_from(
    self,
    ctx: Context,
    from_stage: str | None = None,
    until_stage: str | None = None,
    fork_label: str | None = None,
) -> Context:
    """
    Continue execution from existing Context.
    
    Creates a forked Context and executes remaining stages using this Wire's configuration.
    
    Args:
        ctx: Base Context to continue from
        from_stage: Start from this stage (inclusive). None = auto-detect from ctx._executed_until
        until_stage: Stop after this stage (inclusive). None = run to end.
        fork_label: Label for the forked Context. None = auto-generate.
    
    Returns:
        New Context with additional computed features
    
    Example:
        >>> ctx_signal = wire_base.run(bars, until_stage="signal")
        >>> ctx_final = wire_sizing.continue_from(ctx_signal, from_stage="sizing")
    """
    # 自動偵測起始 stage
    if from_stage is None:
        executed_until = getattr(ctx, "_executed_until", None)
        if executed_until:
            from_stage = STAGE_ORDER[STAGE_INDEX[executed_until] + 1]
        else:
            from_stage = "transform"
    
    # 建立分支 Context
    label = fork_label or f"{ctx._label}_{from_stage}"
    child = ctx.fork(label=label)
    
    # 繼承 contract_spec（如果有）
    if hasattr(ctx, "_contract_spec"):
        child._contract_spec = ctx._contract_spec
    if hasattr(self, "_contract_spec"):
        child._contract_spec = self._contract_spec
    
    registry = _get_fn_registry()
    
    start_idx = STAGE_INDEX.get(from_stage, 1)
    end_idx = STAGE_INDEX.get(until_stage, len(STAGE_ORDER) - 1) if until_stage else len(STAGE_ORDER) - 1
    
    for stage in STAGE_ORDER[start_idx:end_idx + 1]:
        if stage not in self._stages:
            continue
        sp = self._stages[stage]
        for spec in sp.features:
            if not spec.compute_fn:
                continue
            fn = registry.get(spec.compute_fn)
            if fn is None:
                continue
            fn(child, **spec.params)
    
    child._profile = self.resolve()
    child._executed_until = until_stage
    return child
```

### 新增 stages_after() 輔助方法

```python
@staticmethod
def stages_after(stage: str) -> list[str]:
    """Return list of stages after the given stage."""
    idx = STAGE_INDEX.get(stage, -1)
    if idx < 0:
        return []
    return list(STAGE_ORDER[idx + 1:])

@staticmethod
def stages_between(start: str, end: str) -> list[str]:
    """Return list of stages between start and end (inclusive)."""
    start_idx = STAGE_INDEX.get(start, 0)
    end_idx = STAGE_INDEX.get(end, len(STAGE_ORDER) - 1)
    return list(STAGE_ORDER[start_idx:end_idx + 1])
```

---

## Context 擴展

### 新增 _executed_until 屬性

位置：`src/apx/context.py`

```python
class Context:
    def __init__(self, label: str = "", base: Context | None = None, ...):
        ...
        self._executed_until: str | None = None
    
    @property
    def executed_until(self) -> str | None:
        """Return the last executed stage, or None if unknown."""
        return self._executed_until
    
    @property
    def can_continue_from(self) -> list[str]:
        """Return list of stages that can be continued from."""
        if self._executed_until is None:
            return []
        return Wire.stages_after(self._executed_until)
```

### fork() 方法保持不變

現有的 `fork()` 已經是 copy-on-write，無需修改：

```python
def fork(self, label: str = "") -> Context:
    """Create child Context. base points to self, overlay empty."""
    child = Context(label=label, base=self)
    return child
```

---

## 使用範例

### 1. 基本分支：測試不同 sizing 參數

```python
from apx import Wire, FeatureSpec
from apx.defaults import make_signal_profile

# 建立基礎 profile（只到 signal）
base_profile = make_signal_profile(
    name="base",
    signal_features=[
        FeatureSpec("breakout", {"lookback": 20}, "compute_breakout", [("raw", "close")], 20),
    ],
)

# 執行到 signal
wire_base = Wire(base_profile)
ctx_signal = wire_base.run(bars, until_stage="signal")

# 分支 A：kelly = 0.25
wire_a = Wire(base_profile)
wire_a.patch("sizing", "target_position", kelly=0.25)
ctx_a = wire_a.continue_from(ctx_signal)

# 分支 B：kelly = 0.5
wire_b = Wire(base_profile)
wire_b.patch("sizing", "target_position", kelly=0.5)
ctx_b = wire_b.continue_from(ctx_signal)

# 分支 C：kelly = 1.0
wire_c = Wire(base_profile)
wire_c.patch("sizing", "target_position", kelly=1.0)
ctx_c = wire_c.continue_from(ctx_signal)

# 比較結果
for ctx, name in [(ctx_a, "kelly=0.25"), (ctx_b, "kelly=0.5"), (ctx_c, "kelly=1.0")]:
    equity = ctx.get_by_stage_name("execution", "equity")
    print(f"{name}: final equity = {equity[-1]:.4f}")
```

### 2. 多層分支：signal + sizing 組合

```python
# 執行到 transform（共享基礎計算）
ctx_transform = wire_base.run(bars, until_stage="transform")

# 分支：不同 signal 策略
signal_profiles = {
    "breakout": [FeatureSpec("breakout", {"lookback": 20}, "compute_breakout", ...)],
    "rsi": [FeatureSpec("rsi", {"period": 14}, "compute_rsi", ...)],
    "ma_cross": [FeatureSpec("ma_crossover", {"fast": 10, "slow": 30}, "compute_ma_crossover", ...)],
}

results = {}
for signal_name, signal_features in signal_profiles.items():
    # 建立 signal wire
    wire_signal = Wire()
    wire_signal.set_stage("signal", StageProfile(
        name=signal_name, stage="signal", features=signal_features
    ))
    
    # 執行 signal stage
    ctx_signal = wire_signal.continue_from(ctx_transform, from_stage="signal", until_stage="signal")
    
    # 再分支：不同 kelly
    for kelly in [0.25, 0.5, 1.0]:
        wire_final = Wire(full_profile)
        wire_final.patch("sizing", "target_position", kelly=kelly)
        ctx_final = wire_final.continue_from(ctx_signal, from_stage="sizing")
        
        key = f"{signal_name}_kelly{kelly}"
        results[key] = ctx_final.get_by_stage_name("execution", "equity")[-1]

# 排序結果
for key, equity in sorted(results.items(), key=lambda x: -x[1]):
    print(f"{key}: {equity:.4f}")
```

### 3. 搭配 ContractSpec

```python
from apx.contract import TAIFEX_MTX

# 基礎執行
wire_base = Wire(base_profile)
wire_base.contract_spec = TAIFEX_MTX
ctx_signal = wire_base.run(bars, until_stage="signal")

# 分支繼承 contract_spec
wire_final = Wire(full_profile)
ctx_final = wire_final.continue_from(ctx_signal)

# ctx_final.point_value == 50（繼承自 ctx_signal）
```

### 4. 參數掃描（Grid Search）

```python
from itertools import product

# 參數網格
lookbacks = [10, 20, 30]
kellys = [0.1, 0.25, 0.5]

# 執行到 transform（只做一次）
ctx_transform = wire_base.run(bars, until_stage="transform")

results = []
for lookback, kelly in product(lookbacks, kellys):
    # Signal stage
    wire_signal = Wire()
    wire_signal.add_feature("signal", FeatureSpec(
        "breakout", {"lookback": lookback}, "compute_breakout", [("raw", "close")], lookback
    ))
    ctx_signal = wire_signal.continue_from(ctx_transform, from_stage="signal", until_stage="signal")
    
    # Sizing + Execution
    wire_final = Wire(sizing_execution_profile)
    wire_final.patch("sizing", "target_position", kelly=kelly)
    ctx_final = wire_final.continue_from(ctx_signal, from_stage="sizing")
    
    equity = ctx_final.get_by_stage_name("execution", "equity")
    dd = ctx_final.get_by_stage_name("execution", "drawdown")
    
    results.append({
        "lookback": lookback,
        "kelly": kelly,
        "final_equity": equity[-1],
        "max_drawdown": dd.max(),
    })

# 轉成 DataFrame 分析
import polars as pl
df_results = pl.DataFrame(results).sort("final_equity", descending=True)
print(df_results)
```

---

## API 總覽

### Wire 新增/修改方法

| 方法 | 說明 |
|------|------|
| `run(bars, until_stage=None)` | 執行到指定 stage（新增參數） |
| `continue_from(ctx, from_stage=None, until_stage=None)` | 從現有 Context 分支繼續 |
| `stages_after(stage)` | 取得指定 stage 之後的所有 stages |
| `stages_between(start, end)` | 取得兩個 stage 之間的所有 stages |

### Context 新增屬性

| 屬性 | 說明 |
|------|------|
| `executed_until` | 最後執行的 stage |
| `can_continue_from` | 可繼續執行的 stages 列表 |

### run() 參數

| 參數 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `bars` | `pl.DataFrame` | (必填) | 輸入 OHLCV 資料 |
| `validate_before` | `bool` | `False` | 執行前驗證 |
| `until_stage` | `str \| None` | `None` | 執行到此 stage 後停止 |

### continue_from() 參數

| 參數 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `ctx` | `Context` | (必填) | 基礎 Context |
| `from_stage` | `str \| None` | `None` | 從此 stage 開始（auto-detect） |
| `until_stage` | `str \| None` | `None` | 執行到此 stage 後停止 |
| `fork_label` | `str \| None` | `None` | 分支 Context 標籤 |

---

## 效能考量

### Copy-on-Write 優勢

| 情境 | 記憶體使用 | 計算時間 |
|------|-----------|---------|
| 3 個分支，共享 signal | 1 份 signal + 3 份 execution | signal 只算 1 次 |
| 10 個參數組合 | 1 份 transform + 10 份後續 | transform 只算 1 次 |
| 深度分支（signal → sizing → risk） | 每層共享前置 | 累積節省 |

### 建議模式

```python
# 好：先執行共享部分，再分支
ctx_shared = wire.run(bars, until_stage="signal")
for params in param_grid:
    ctx_branch = wire_variant.continue_from(ctx_shared)

# 不好：每次都從頭執行
for params in param_grid:
    ctx = wire_variant.run(bars)  # signal 重複計算
```

---

## 實作順序

| Phase | 範圍 | 交付物 |
|-------|------|--------|
| B0 | Wire.run() 增加 until_stage | 修改 `src/apx/wire.py` |
| B1 | Context._executed_until 屬性 | 修改 `src/apx/context.py` |
| B2 | Wire.continue_from() 方法 | 修改 `src/apx/wire.py` |
| B3 | Wire.stages_after/between() 輔助方法 | 同上 |
| B4 | Context.can_continue_from 屬性 | 修改 `src/apx/context.py` |
| B5 | 整合 ContractSpec 繼承 | 同上 |

---

## 與其他設計的整合

### 與 PROFILE_FACTORY_SPEC 整合

```python
from apx.defaults import make_signal_profile, STANDARD_SIZING, STANDARD_EXECUTION

# 使用工廠函式建立基礎 profile
base_profile = make_signal_profile("base", signal_features=[...])

# 分支時可使用預設常數
wire_branch = Wire()
wire_branch.set_stage("sizing", STANDARD_SIZING)
wire_branch.set_stage("execution", STANDARD_EXECUTION)
ctx_branch = wire_branch.continue_from(ctx_signal, from_stage="sizing")
```

### 與 CONTRACT_SPEC_DESIGN 整合

```python
from apx.contract import TAIFEX_MTX

wire = Wire(profile)
wire.contract_spec = TAIFEX_MTX

ctx_signal = wire.run(bars, until_stage="signal")

# 分支繼承 contract_spec
wire_branch = Wire(branch_profile)
# wire_branch 不需要再設定 contract_spec，continue_from 會自動繼承
ctx_branch = wire_branch.continue_from(ctx_signal)
```
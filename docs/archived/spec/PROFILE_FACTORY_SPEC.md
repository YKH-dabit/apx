> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# Profile Factory 設計規格

## 概述

提供簡化的 Profile 建立機制，讓使用者只需定義 **signal features**，即可獲得完整可執行的回測 pipeline。

---

## 設計目標

1. **降低入門門檻**：使用者無需了解所有 stage 的細節
2. **保持彈性**：進階使用者可自訂任何 stage
3. **可組合性**：預設元件可獨立使用或組合

---

## 實作方案

### 1. 預設 Stage 常數（方案 C）

位置：`src/apx/defaults.py`

```python
"""Default stage profiles for common use cases."""

from apx.profile import FeatureSpec, StageProfile

STANDARD_TRANSFORM = StageProfile(
    name="standard",
    stage="transform",
    features=[
        FeatureSpec("returns", {"period": 1}, "compute_returns", [("raw", "close")], 1),
    ],
)

STANDARD_SIZING = StageProfile(
    name="standard",
    stage="sizing",
    features=[
        FeatureSpec("target_position", {"kelly": 1.0}, "compute_target_position", [], 0),
    ],
)

STANDARD_EXECUTION = StageProfile(
    name="standard",
    stage="execution",
    features=[
        FeatureSpec("actual_position", {}, "compute_actual_position", [], 0),
        FeatureSpec("pnl", {}, "compute_pnl", [], 1),
        FeatureSpec("equity", {"initial": 1.0}, "compute_equity", [], 0),
        FeatureSpec("drawdown", {}, "compute_drawdown", [], 0),
    ],
)
```

### 2. 工廠函式（方案 A）

位置：`src/apx/defaults.py`（同檔案）

```python
from apx.profile import ContainerProfile

def make_signal_profile(
    name: str,
    signal_features: list[FeatureSpec],
    *,
    kelly: float = 1.0,
    initial_equity: float = 1.0,
) -> ContainerProfile:
    """
    建立標準 Profile，只需提供 signal features。
    
    Args:
        name: Profile 名稱
        signal_features: Signal stage 的 FeatureSpec 列表
        kelly: Position sizing 的 kelly fraction (default: 1.0 = 不縮放)
        initial_equity: 初始權益 (default: 1.0)
    
    Returns:
        完整可執行的 ContainerProfile
    
    Example:
        >>> profile = make_signal_profile(
        ...     "rsi_strategy",
        ...     [FeatureSpec("rsi", {"period": 14}, "compute_rsi", [("raw", "close")], 14)],
        ...     kelly=0.5,
        ... )
        >>> wire = Wire(profile)
        >>> ctx = wire.run(bars)
    """
    sizing_features = [
        FeatureSpec("target_position", {"kelly": kelly}, "compute_target_position", [], 0),
    ]
    execution_features = [
        FeatureSpec("actual_position", {}, "compute_actual_position", [], 0),
        FeatureSpec("pnl", {}, "compute_pnl", [], 1),
        FeatureSpec("equity", {"initial": initial_equity}, "compute_equity", [], 0),
        FeatureSpec("drawdown", {}, "compute_drawdown", [], 0),
    ]
    
    return ContainerProfile(
        name=name,
        stages={
            "transform": STANDARD_TRANSFORM,
            "signal": StageProfile(
                name="custom",
                stage="signal",
                features=list(signal_features),  # 複製避免共享
            ),
            "sizing": StageProfile(
                name="standard",
                stage="sizing",
                features=sizing_features,
            ),
            "execution": StageProfile(
                name="standard",
                stage="execution",
                features=execution_features,
            ),
        },
    )
```

---

## 使用範例

### 基本用法：只提供 Signal

```python
from apx import Wire, FeatureSpec
from apx.defaults import make_signal_profile

# 定義 signal features
profile = make_signal_profile(
    name="breakout_strategy",
    signal_features=[
        FeatureSpec("breakout", {"lookback": 20}, "compute_breakout", [("raw", "close")], 20),
    ],
)

# 執行回測
wire = Wire(profile)
ctx = wire.run(bars)

# 取得結果
equity = ctx.get_by_stage_name("execution", "equity")
drawdown = ctx.get_by_stage_name("execution", "drawdown")
```

### 多個 Signal Features

```python
profile = make_signal_profile(
    name="multi_signal_strategy",
    signal_features=[
        FeatureSpec("breakout", {"lookback": 20}, "compute_breakout", [("raw", "close")], 20),
        FeatureSpec("rsi", {"period": 14}, "compute_rsi", [("raw", "close")], 14),
        FeatureSpec("ma_crossover", {"fast": 10, "slow": 30}, "compute_ma_crossover", [("raw", "close")], 30),
    ],
    kelly=0.3,
)
```

> 注意：多個 signal 時，需要自行加入 `ensemble` stage 來組合，或修改 `compute_target_position` 的 fallback 邏輯。

### 進階用法：使用預設常數組合

```python
from apx import Wire
from apx.defaults import STANDARD_TRANSFORM, STANDARD_SIZING, STANDARD_EXECUTION
from apx.profile import StageProfile, FeatureSpec

# 手動組合
wire = Wire()
wire.set_stage("transform", STANDARD_TRANSFORM)
wire.set_stage("signal", StageProfile(
    name="custom",
    stage="signal",
    features=[
        FeatureSpec("my_signal", {"param": 42}, "compute_my_signal", [("raw", "close")], 10),
    ],
))
wire.set_stage("sizing", STANDARD_SIZING)
wire.set_stage("execution", STANDARD_EXECUTION)

# 可選：調整參數
wire.patch("sizing", "target_position", kelly=0.25)

ctx = wire.run(bars)
```

### 自訂 Transform（加入額外指標）

```python
from apx.defaults import make_signal_profile, STANDARD_TRANSFORM
from apx.profile import StageProfile, FeatureSpec

profile = make_signal_profile(
    name="with_atr",
    signal_features=[...],
)

# 替換 transform stage，加入 ATR
wire = Wire(profile)
wire.set_stage("transform", StageProfile(
    name="with_atr",
    stage="transform",
    features=[
        *STANDARD_TRANSFORM.features,  # 保留 returns
        FeatureSpec("atr", {"period": 14}, "compute_atr", [("raw", "high"), ("raw", "low"), ("raw", "close")], 14),
    ],
))
```

---

## API 總覽

### `apx.defaults` 模組

| 名稱 | 類型 | 說明 |
|------|------|------|
| `STANDARD_TRANSFORM` | `StageProfile` | 標準 transform stage（含 returns） |
| `STANDARD_SIZING` | `StageProfile` | 標準 sizing stage（含 target_position） |
| `STANDARD_EXECUTION` | `StageProfile` | 標準 execution stage（含 pnl, equity, drawdown） |
| `make_signal_profile()` | `function` | 工廠函式，從 signal features 建立完整 profile |

### `make_signal_profile()` 參數

| 參數 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `name` | `str` | (必填) | Profile 名稱 |
| `signal_features` | `list[FeatureSpec]` | (必填) | Signal features 列表 |
| `kelly` | `float` | `1.0` | Position sizing 的 kelly fraction |
| `initial_equity` | `float` | `1.0` | 初始權益 |

---

## 依賴關係

```
signal features (使用者提供)
       ↓
  sizing/target_position (fallback 到第一個 signal)
       ↓
  execution/actual_position (fallback 到 sizing)
       ↓
  execution/pnl ← transform/returns
       ↓
  execution/equity
       ↓
  execution/drawdown
```

---

## 未來擴展

1. **加入 ensemble 支援**：`make_signal_profile(..., use_ensemble=True)` 自動加入 `composite_signal`
2. **加入 risk 支援**：`make_signal_profile(..., max_position=1.0, stop_pct=0.05)`
3. **Profile 模板**：預定義常見策略模板（momentum, mean-reversion, breakout）
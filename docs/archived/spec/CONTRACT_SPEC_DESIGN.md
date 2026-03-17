> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# Contract Spec 與名目本金計算設計

## 概述

擴展回測系統支援合約規格（Contract Spec），讓 PnL 計算可以選擇使用：
- **百分比報酬**（預設，適用於一般分析）
- **名目本金報酬**（適用於實際交易金額計算）

---

## 設計目標

1. **向後相容**：預設行為不變（`point_value=1.0`，百分比報酬）
2. **可選啟用**：透過 `Wire.contract_spec` 設定合約規格
3. **雙軌輸出**：同時提供百分比和名目本金兩種 PnL 結果

---

## 資料結構

### ContractSpec

位置：`src/apx/contract.py`

```python
from dataclasses import dataclass, field
from typing import Any

@dataclass(frozen=True)
class ContractSpec:
    """
    合約規格，用於計算名目本金。
    
    Attributes:
        point_value: 每點價值（合約乘數），預設 1.0
        tick_size: 最小跳動單位，預設 0.01
        currency: 計價貨幣，預設 "USD"
        margin_rate: 保證金比率，預設 1.0（無槓桿）
        exchange: 交易所，預設空字串
        extra: 其他自訂屬性
    """
    point_value: float = 1.0
    tick_size: float = 0.01
    currency: str = "USD"
    margin_rate: float = 1.0
    exchange: str = ""
    extra: dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, d: dict) -> "ContractSpec":
        """從 dict 建立 ContractSpec。"""
        return cls(
            point_value=d.get("point_value", 1.0),
            tick_size=d.get("tick_size", 0.01),
            currency=d.get("currency", "USD"),
            margin_rate=d.get("margin_rate", 1.0),
            exchange=d.get("exchange", ""),
            extra={k: v for k, v in d.items() 
                   if k not in ("point_value", "tick_size", "currency", "margin_rate", "exchange")},
        )
    
    def to_dict(self) -> dict:
        """轉換為 dict。"""
        return {
            "point_value": self.point_value,
            "tick_size": self.tick_size,
            "currency": self.currency,
            "margin_rate": self.margin_rate,
            "exchange": self.exchange,
            **self.extra,
        }


# 預設合約規格（無乘數）
DEFAULT_CONTRACT_SPEC = ContractSpec()

# 常用合約規格
TAIFEX_TX = ContractSpec(point_value=200.0, tick_size=1.0, currency="TWD", exchange="TAIFEX")
TAIFEX_MTX = ContractSpec(point_value=50.0, tick_size=1.0, currency="TWD", exchange="TAIFEX")
CME_ES = ContractSpec(point_value=50.0, tick_size=0.25, currency="USD", exchange="CME")
CME_NQ = ContractSpec(point_value=20.0, tick_size=0.25, currency="USD", exchange="CME")
```

---

## Wire 擴展

### 新增 contract_spec 屬性

位置：`src/apx/wire.py`

```python
from apx.contract import ContractSpec, DEFAULT_CONTRACT_SPEC

class Wire:
    def __init__(self, profile: ContainerProfile | None = None):
        self._stages: dict[str, StageProfile] = {}
        self._patches: list[PatchRecord] = []
        self._contract_spec: ContractSpec = DEFAULT_CONTRACT_SPEC  # 新增
        if profile is not None:
            self._stages = dict(profile.stages)
        self._profile_name = profile.name if profile else ""
    
    @property
    def contract_spec(self) -> ContractSpec:
        """取得合約規格。"""
        return self._contract_spec
    
    @contract_spec.setter
    def contract_spec(self, spec: ContractSpec | dict) -> None:
        """設定合約規格。接受 ContractSpec 或 dict。"""
        if isinstance(spec, dict):
            self._contract_spec = ContractSpec.from_dict(spec)
        else:
            self._contract_spec = spec
    
    def run(self, bars: pl.DataFrame, validate_before: bool = False) -> Context:
        """Execute pipeline. Returns Context."""
        ...
        ctx = Context(label=self._profile_name)
        ctx._contract_spec = self._contract_spec  # 傳遞到 Context
        ...
```

---

## Context 擴展

### 新增 contract_spec 屬性

位置：`src/apx/context.py`

```python
from apx.contract import ContractSpec, DEFAULT_CONTRACT_SPEC

class Context:
    def __init__(self, label: str = "", base: Context | None = None, ...):
        ...
        self._contract_spec: ContractSpec = DEFAULT_CONTRACT_SPEC
    
    @property
    def contract_spec(self) -> ContractSpec:
        """取得合約規格。"""
        return self._contract_spec
    
    @property
    def point_value(self) -> float:
        """取得合約乘數（快捷方式）。"""
        return self._contract_spec.point_value
```

---

## Execution Features 擴展

### 修改 compute_pnl

支援名目本金計算，同時輸出百分比 PnL。

```python
@register("compute_pnl")
def compute_pnl(ctx: Context, use_notional: bool = False) -> None:
    """
    PnL from position and returns.
    
    Args:
        use_notional: 若為 True，PnL = position * price * point_value * return
                      若為 False（預設），PnL = position * return（百分比）
    """
    pos = ctx.get_by_stage_name("execution", "actual_position")
    ret = ctx.get_by_stage_name("transform", "returns")
    
    if use_notional:
        close = ctx.get(FeatureKey("raw", "close"))
        point_value = ctx.point_value
        # 名目本金 PnL：position * 前一根收盤價 * point_value * return
        pnl = pos.shift(1) * close.shift(1) * point_value * ret
    else:
        # 百分比 PnL：position * return
        pnl = pos.shift(1) * ret
    
    ctx.put(
        FeatureKey("execution", "pnl", {"use_notional": use_notional}),
        pnl.fill_null(0.0),
        deps=[("execution", "actual_position"), ("transform", "returns")],
        warmup=1,
        description=f"PnL use_notional={use_notional}",
    )
```

### 新增 compute_pnl_pct（百分比 PnL，明確命名）

```python
@register("compute_pnl_pct")
def compute_pnl_pct(ctx: Context) -> None:
    """
    Percentage PnL from position and returns.
    等同於 compute_pnl(use_notional=False)，但獨立命名便於同時使用。
    """
    pos = ctx.get_by_stage_name("execution", "actual_position")
    ret = ctx.get_by_stage_name("transform", "returns")
    pnl_pct = pos.shift(1) * ret
    
    ctx.put(
        FeatureKey("execution", "pnl_pct"),
        pnl_pct.fill_null(0.0),
        deps=[("execution", "actual_position"), ("transform", "returns")],
        warmup=1,
        description="Percentage PnL",
    )
```

### 新增 compute_pnl_notional（名目本金 PnL，明確命名）

```python
@register("compute_pnl_notional")
def compute_pnl_notional(ctx: Context) -> None:
    """
    Notional PnL = position * price * point_value * return.
    需要 Context 設定 contract_spec。
    """
    pos = ctx.get_by_stage_name("execution", "actual_position")
    ret = ctx.get_by_stage_name("transform", "returns")
    close = ctx.get(FeatureKey("raw", "close"))
    point_value = ctx.point_value
    
    pnl_notional = pos.shift(1) * close.shift(1) * point_value * ret
    
    ctx.put(
        FeatureKey("execution", "pnl_notional"),
        pnl_notional.fill_null(0.0),
        deps=[("execution", "actual_position"), ("transform", "returns"), ("raw", "close")],
        warmup=1,
        description=f"Notional PnL (point_value={point_value})",
    )
```

### 新增 compute_notional（名目本金）

```python
@register("compute_notional")
def compute_notional(ctx: Context) -> None:
    """
    Notional value = close * point_value.
    用於計算持倉的名目價值。
    """
    close = ctx.get(FeatureKey("raw", "close"))
    point_value = ctx.point_value
    notional = close * point_value
    
    ctx.put(
        FeatureKey("transform", "notional"),
        notional,
        deps=[("raw", "close")],
        warmup=0,
        description=f"Notional value (point_value={point_value})",
    )
```

### 新增 compute_position_value（持倉價值）

```python
@register("compute_position_value")
def compute_position_value(ctx: Context) -> None:
    """
    Position value = actual_position * close * point_value.
    實際持倉的名目價值。
    """
    pos = ctx.get_by_stage_name("execution", "actual_position")
    close = ctx.get(FeatureKey("raw", "close"))
    point_value = ctx.point_value
    
    value = pos * close * point_value
    
    ctx.put(
        FeatureKey("execution", "position_value"),
        value.fill_null(0.0),
        deps=[("execution", "actual_position"), ("raw", "close")],
        warmup=0,
        description=f"Position value (point_value={point_value})",
    )
```

---

## 使用範例

### 基本用法（預設百分比報酬）

```python
from apx import Wire, FeatureSpec
from apx.defaults import make_signal_profile

profile = make_signal_profile(
    name="my_strategy",
    signal_features=[
        FeatureSpec("breakout", {"lookback": 20}, "compute_breakout", [("raw", "close")], 20),
    ],
)

wire = Wire(profile)
# 不設定 contract_spec，使用預設 point_value=1.0
ctx = wire.run(bars)

# 取得百分比 PnL
pnl = ctx.get_by_stage_name("execution", "pnl")  # 百分比報酬
```

### 設定合約規格（名目本金）

```python
from apx import Wire
from apx.contract import ContractSpec, TAIFEX_MTX

wire = Wire(profile)

# 方式 1：使用預定義常數
wire.contract_spec = TAIFEX_MTX

# 方式 2：使用 dict
wire.contract_spec = {"point_value": 50, "tick_size": 1.0, "currency": "TWD"}

# 方式 3：建立 ContractSpec
wire.contract_spec = ContractSpec(point_value=50, currency="TWD")

ctx = wire.run(bars)
```

### 同時取得百分比和名目本金 PnL

在 profile 中同時加入兩種 PnL 計算：

```python
execution_features = [
    FeatureSpec("actual_position", {}, "compute_actual_position", [], 0),
    FeatureSpec("pnl_pct", {}, "compute_pnl_pct", [], 1),           # 百分比
    FeatureSpec("pnl_notional", {}, "compute_pnl_notional", [], 1), # 名目本金
    FeatureSpec("equity", {"initial": 1.0}, "compute_equity", [], 0),
    FeatureSpec("drawdown", {}, "compute_drawdown", [], 0),
]
```

使用時：

```python
wire = Wire(profile)
wire.contract_spec = TAIFEX_MTX  # point_value=50

ctx = wire.run(bars)

pnl_pct = ctx.get_by_stage_name("execution", "pnl_pct")           # 百分比
pnl_notional = ctx.get_by_stage_name("execution", "pnl_notional") # TWD 金額
```

### 計算持倉名目價值

```python
# 在 profile 中加入
FeatureSpec("notional", {}, "compute_notional", [("raw", "close")], 0),
FeatureSpec("position_value", {}, "compute_position_value", [], 0),

# 使用
notional = ctx.get_by_stage_name("transform", "notional")           # 每口名目價值
position_value = ctx.get_by_stage_name("execution", "position_value") # 持倉總價值
```

---

## API 總覽

### `apx.contract` 模組

| 名稱 | 類型 | 說明 |
|------|------|------|
| `ContractSpec` | `dataclass` | 合約規格（frozen，不可變） |
| `DEFAULT_CONTRACT_SPEC` | `ContractSpec` | 預設合約（point_value=1.0） |
| `TAIFEX_TX` | `ContractSpec` | 台指期大台（point_value=200） |
| `TAIFEX_MTX` | `ContractSpec` | 台指期小台（point_value=50） |
| `CME_ES` | `ContractSpec` | S&P 500 E-mini（point_value=50） |
| `CME_NQ` | `ContractSpec` | Nasdaq E-mini（point_value=20） |

### ContractSpec 屬性

| 屬性 | 類型 | 預設值 | 說明 |
|------|------|--------|------|
| `point_value` | `float` | `1.0` | 每點價值（合約乘數） |
| `tick_size` | `float` | `0.01` | 最小跳動單位 |
| `currency` | `str` | `"USD"` | 計價貨幣 |
| `margin_rate` | `float` | `1.0` | 保證金比率 |
| `exchange` | `str` | `""` | 交易所 |
| `extra` | `dict` | `{}` | 其他自訂屬性 |

### Wire 新增 API

| 屬性/方法 | 說明 |
|----------|------|
| `wire.contract_spec` | 取得/設定合約規格 |

### Context 新增 API

| 屬性/方法 | 說明 |
|----------|------|
| `ctx.contract_spec` | 取得合約規格 |
| `ctx.point_value` | 取得合約乘數（快捷方式） |

### 新增 Compute Functions

| 函式 | Stage | 說明 |
|------|-------|------|
| `compute_pnl_pct` | execution | 百分比 PnL |
| `compute_pnl_notional` | execution | 名目本金 PnL |
| `compute_notional` | transform | 名目價值 = close × point_value |
| `compute_position_value` | execution | 持倉價值 = position × notional |

---

## 向後相容性

| 情境 | 行為 |
|------|------|
| 不設定 `contract_spec` | 使用 `DEFAULT_CONTRACT_SPEC`（point_value=1.0） |
| 使用原有 `compute_pnl` | 預設 `use_notional=False`，行為不變 |
| 舊 profile 不含新 features | 不影響，可漸進式加入 |

---

## 實作順序

| Phase | 範圍 | 交付物 |
|-------|------|--------|
| C0 | ContractSpec dataclass | `src/apx/contract.py` |
| C1 | Wire.contract_spec property | 修改 `src/apx/wire.py` |
| C2 | Context.contract_spec / point_value | 修改 `src/apx/context.py` |
| C3 | compute_pnl_pct, compute_pnl_notional | 修改 `src/apx/compute/execution.py` |
| C4 | compute_notional, compute_position_value | 同上 |
| C5 | 預定義合約常數 | `src/apx/contract.py` |
| C6 | 更新 defaults.py 支援雙 PnL | 修改 `src/apx/defaults.py` |

---

## 未來擴展

1. **margin 計算**：`compute_margin_required = position_value * margin_rate`
2. **多幣別支援**：portfolio 層級的匯率轉換
3. **滑價模擬**：`slippage = tick_size * slippage_ticks`
4. **手續費計算**：`commission = position * commission_per_contract`
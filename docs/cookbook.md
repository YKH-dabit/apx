# Cookbook

常見使用情境的完整範例，每個 recipe 可以獨立複製執行。

---

## 建立自訂 compute 函數並註冊至 registry

```python
import polars as pl
from apx.compute import register
from apx.context import Context
from apx.core import FeatureKey


@register("compute_my_ma")
def compute_my_ma(ctx: Context, period: int = 20) -> None:
    """簡單移動平均線。"""
    close = ctx.get(FeatureKey("raw", "close"))
    ma = close.rolling_mean(window_size=period)
    ctx.put(
        key=FeatureKey("transform", "my_ma", {"period": period}),
        series=ma,
        deps=[("raw", "close")],
        warmup=period,
        description=f"SMA period={period}",
    )
```

建立好函數後，就可以在 FeatureSpec 中使用：

```python
from apx import ContainerProfile, FeatureSpec, StageProfile, Wire
import polars as pl

profile = ContainerProfile(
    name="ma_strategy",
    stages={
        "transform": StageProfile(
            name="indicators",
            stage="transform",
            features=[
                FeatureSpec(
                    name="my_ma",
                    params={"period": 20},
                    compute_fn="compute_my_ma",
                    deps=[("raw", "close")],
                    warmup=20,
                ),
            ],
        ),
    },
)

# 產生測試資料
bars = pl.DataFrame({
    "timestamp": range(100),
    "open": [100.0] * 100,
    "high": [101.0] * 100,
    "low": [99.0] * 100,
    "close": [100.0 + i * 0.1 for i in range(100)],
    "volume": [1000] * 100,
})

wire = Wire(profile)
ctx = wire.run(bars)

ma = ctx.get(FeatureKey("transform", "my_ma", {"period": 20}))
print(ma.tail(5))
```

---

## 從已存 Context 續算（continue_from）

適合把耗時的前置計算（如 transform）快取起來，快速重試後面的策略邏輯。

```python
import polars as pl
from apx import ContainerProfile, FeatureSpec, StageProfile, Wire
from apx.context import Context

# 假設已有 profile 與 bars（省略定義，參考上方）
bars = ...
profile = ...

wire = Wire(profile)

# 第一步：只跑到 transform，並儲存
ctx_transform = wire.run(bars, until_stage="transform")
ctx_transform.save("cache/transform")

# 之後每次調整 signal 參數，不需重跑 transform
ctx_transform = Context.load("cache/transform")
ctx_full = wire.continue_from(ctx_transform)

print(f"共 {len(ctx_full.keys())} 個特徵")
```

---

## 匯出與載入 Context（save / load）

```python
from apx.context import Context

# 儲存
ctx.save("runs/experiment_01")
# 產生：runs/experiment_01/data.parquet
#        runs/experiment_01/meta.json

# 載入
ctx2 = Context.load("runs/experiment_01")

# 確認特徵完整
print(ctx2.keys())
print(f"有效起始列：{ctx2.effective_start()}")

# 如果想覆蓋 meta，手動放一個 meta.yaml 即可
# runs/experiment_01/meta.yaml 會優先於 meta.json 被載入
```

---

## 使用 fork 進行多策略比較

在同一份 transform 基礎上，快速比較不同 signal 參數的效果。

```python
import polars as pl
from apx import ContainerProfile, FeatureSpec, StageProfile, Wire
from apx.context import Context
from apx.context_view import ContextView
from apx.core import FeatureKey

bars = ...   # OHLCV DataFrame
profile = ...  # 含 transform 與 signal 的 profile

wire = Wire(profile)

# 1. 跑到 transform 作為共同基礎
ctx_base = wire.run(bars, until_stage="transform")

# 2. 各自 fork，分別 patch signal 參數後繼續跑
wire_fast = Wire(profile)
wire_fast.patch("signal", "breakout", lookback=10)
ctx_fast = wire_fast.continue_from(ctx_base, from_stage="signal", fork_label="fast")

wire_slow = Wire(profile)
wire_slow.patch("signal", "breakout", lookback=50)
ctx_slow = wire_slow.continue_from(ctx_base, from_stage="signal", fork_label="slow")

# 3. 比較信號差異
view_fast = ContextView(ctx_fast)
view_slow = ContextView(ctx_slow)

signal_key = FeatureKey("signal", "breakout", {"lookback": 10})
# 注意：不同 key，這裡只是示意，實際要用各自的 key 查詢

fast_signal = view_fast.query(stage="signal")
slow_signal = view_slow.query(stage="signal")

print("Fast signal tail:\n", fast_signal.tail(5))
print("Slow signal tail:\n", slow_signal.tail(5))
```

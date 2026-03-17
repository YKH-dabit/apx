# Getting Started

本指南帶你從安裝到執行第一個 Pipeline，大約需要 10–15 分鐘。

## 環境需求

- Python >= 3.14
- [uv](https://docs.astral.sh/uv/)（套件管理器）

## 安裝

```bash
# 複製專案
git clone <repo-url>
cd apx

# 安裝所有 workspace package（核心框架 + 策略 + 實驗）
uv sync --all-packages
```

## 執行示範

安裝完成後，最快的方式是直接執行內建的示範：

```bash
# 以合成資料執行完整 Pipeline，並輸出績效報告
uv run python main.py
```

你會看到類似以下的輸出：

```
Context-Driven Feature Pipeline Demo

Running pipeline...
Context label: default_experiment
Features: 14
Effective start: 60

=== Pipeline Report ===
Sharpe:  1.23
Max DD:  -4.56%
...
```

## 第一個 Pipeline

以下是一個最小的完整範例：

```python
import polars as pl
from apx import ContainerProfile, FeatureSpec, StageProfile, Wire

# 1. 準備 OHLCV 資料（polars DataFrame）
bars = pl.DataFrame({
    "timestamp": range(200),
    "open":  [100.0] * 200,
    "high":  [101.0] * 200,
    "low":   [99.0]  * 200,
    "close": [100.0 + i * 0.01 for i in range(200)],
    "volume":[1000]  * 200,
})

# 2. 定義 Pipeline 設定（ContainerProfile）
profile = ContainerProfile(
    name="my_first_pipeline",
    stages={
        "transform": StageProfile(
            name="indicators",
            stage="transform",
            features=[
                FeatureSpec(
                    name="sigma",
                    params={"lookback": 20, "method": "ewma"},
                    compute_fn="compute_sigma",
                    deps=[("raw", "close")],
                    warmup=20,
                ),
            ],
        ),
    },
)

# 3. 建立 Wire 並執行
wire = Wire(profile)
ctx = wire.run(bars)

# 4. 取得結果
from apx.core import FeatureKey

sigma = ctx.get(FeatureKey("transform", "sigma", {"lookback": 20, "method": "ewma"}))
print(sigma.tail(5))
```

## 下一步

- [核心概念](concepts.md) — 了解 FeatureKey、Context、Profile、Wire 的設計
- [功能介紹](features.md) — 進階功能：fork、save/load、patch、continue_from
- [Cookbook](cookbook.md) — 常見情境的完整範例

## 其他示範指令

| 指令 | 說明 |
|------|------|
| `uv run python main.py` | 以合成資料執行完整 Pipeline 示範 |
| `uv run python demo.py` | 執行進階測試情境 |
| `uv run pytest tests/ -v` | 執行核心框架單元測試 |
| `uv run --package apx-strategies pytest strategies/tests/ -v` | 執行策略測試 |

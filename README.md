# AlphaContext

以 Context 驅動的特徵 Pipeline，用於 CTA 回測。所有中間輸出（原始價格、技術指標、信號、倉位計算、風控）統一以特徵欄位表示，具備結構化 Key 與自動依賴追蹤。

## 文件

| 文件 | 說明 |
|------|------|
| [Getting Started](docs/getting-started.md) | 安裝、第一個 Pipeline、示範指令 |
| [核心概念](docs/concepts.md) | FeatureKey、Context、Profile、Wire |
| [功能介紹](docs/features.md) | Fork、Save/Load、Patch、Continue From、ContextView |
| [Cookbook](docs/cookbook.md) | 自訂 compute 函數、策略比較、快取等常見情境 |

## 快速開始

```bash
uv sync --all-packages
uv run python main.py
```

## 使用範例

```python
from apx import ContainerProfile, FeatureSpec, StageProfile, Wire
from apx.context import Context
from apx.context_view import ContextView
from apx.reporting import generate_report

# 建立 Profile 並執行 Pipeline
profile = ContainerProfile(name="exp", stages={...})
wire = Wire(profile)
ctx = wire.run(bars)  # bars: 包含 OHLCV 的 polars DataFrame

# 查看結果
view = ContextView(ctx)
report = generate_report(view)
print(report)
```

## 示範指令

| 指令 | 說明 |
|------|------|
| `uv run python main.py` | 以合成資料執行完整 Pipeline 示範 |
| `uv run python demo.py` | 執行進階測試情境 |
| `uv run pytest tests/ -v` | 執行核心框架單元測試 |
| `uv run --package apx-strategies pytest strategies/tests/ -v` | 執行策略測試 |

## 專案結構

本專案採用 **uv workspace**，核心框架與策略研究分離管理：

```
apx/                              ← workspace root
├── pyproject.toml                ← 框架主設定（含 workspace 宣告）
├── src/apx/                      ← 核心框架
│   ├── core.py                   # FeatureKey, FeatureMeta
│   ├── context.py                # Context (put/get/fork/save/load)
│   ├── context_view.py           # 唯讀分析視圖
│   ├── profile.py                # FeatureSpec, StageProfile, ContainerProfile
│   ├── wire.py                   # Pipeline 組裝與執行
│   ├── compute/                  # 特徵計算（transform, signal, sizing, risk, execution）
│   ├── datasource/               # 資料源實作（finmind）
│   ├── evaluation/               # 績效指標
│   ├── robustness/               # 穩健性分析
│   └── reporting/                # 報告產生
├── tests/                        ← 核心框架測試
│
├── strategies/                   ← workspace member：交易策略
│   ├── pyproject.toml            # 依賴 apx（workspace 本地版本）
│   ├── src/apx_strategies/       # 策略程式碼
│   └── tests/                    # 策略測試
│
└── experiments/                  ← workspace member：實驗研究
    ├── pyproject.toml            # 依賴 apx（workspace 本地版本）
    ├── src/apx_experiments/      # 實驗程式碼
    └── notebooks/                # Jupyter / Marimo notebooks
```

## Workspace 說明

`strategies` 與 `experiments` 是獨立的 Python package，與框架共用同一個 `.venv` 與 `uv.lock`，但可各自管理額外依賴，不影響核心框架。

```bash
# 安裝所有 workspace package
uv sync --all-packages

# 在 strategies 加入額外依賴（不影響核心）
uv add --package apx-strategies scikit-learn

# 只執行 strategies 的測試
uv run --package apx-strategies pytest strategies/tests/
```

## 系統需求

- Python >= 3.14
- 主要依賴：polars, numpy, scipy, plotly, rich

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 常用指令

```bash
# 安裝所有 workspace package
uv sync --all-packages

# 執行核心框架測試
uv run pytest tests/ -v

# 執行單一測試
uv run pytest tests/test_context.py::test_context_put_get -v

# 執行策略測試
uv run --package apx-strategies pytest strategies/tests/ -v

# Ruff 檢查與自動修正
uv run ruff check src/ tests/
uv run ruff check --fix src/ tests/
uv run ruff format src/ tests/
```

> **規則**：所有 Python 程式碼在提交前必須通過 `ruff check`，每次編輯 `.py` 檔案後會自動執行檢查。

## 架構概覽

APX 是以 **Context** 為核心的特徵 Pipeline 框架，用於量化回測。

### Pipeline 流程

```
DataFrame (OHLCV)
    │
    ▼
Wire.run()
    │
    ├─ raw       → 原始價格欄位
    ├─ transform → 技術指標（sigma、momentum 等）
    ├─ signal    → 交易信號
    ├─ ensemble  → 信號聚合
    ├─ sizing    → 倉位計算
    ├─ risk      → 風控調整
    └─ execution → 最終執行欄位
         │
         ▼
      Context（含所有特徵欄位）
```

### 核心概念

**FeatureKey**（`core.py`）：特徵的唯一識別符。編碼為 `{stage}::{name}::{k=v,...}` 格式，作為 DataFrame 欄位名稱。params 排序以確保確定性。

**Context**（`context.py`）：以 polars DataFrame 儲存特徵，支援 `fork()`（寫時複製語意）。讀取時沿 base → overlay 鏈查找。`put()` 帶 warmup/deps/description；`save()`/`load()` 使用 parquet + meta.yaml。

**Profile 層級**（`profile.py`）：純資料類別，無邏輯。
`FeatureSpec` → `StageProfile` → `ContainerProfile`

**Wire**（`wire.py`）：接受 `ContainerProfile`，執行 `validate()`（DAG、deps、compute_fn 存在性）再 `run()`。支援 `patch()` 覆蓋參數、`continue_from()` 從已存 Context 續算。

**Compute 函數**：以字串 key 在 registry 中查找（如 `"apx.compute.transform.rolling_sigma"`）。所有 compute 函數需事先在 registry 中註冊。

### uv Workspace 結構

| Package | 路徑 | 用途 |
|---------|------|------|
| `apx` | `src/apx/` | 核心框架 |
| `apx-strategies` | `strategies/src/apx_strategies/` | 交易策略 |
| `apx-experiments` | `experiments/src/apx_experiments/` | 實驗研究 |

strategies 與 experiments 透過 `apx = { workspace = true }` 依賴本地框架。

### 資料源

`src/apx/datasource/finmind/` — FinMind API 整合，含 tick-to-OHLCV 轉換（支援 `partial` 避免 OOM）、交易日曆、連續合約處理。使用前需設定 `.env`。

## 測試規範

- 測試用 fixtures 定義在 `tests/conftest.py`：`synthetic_bars`（100 bars OHLCV）、`default_profile`、`ctx`
- 不使用 mock，直接操作 DataFrame
- FinMind 整合測試需要外部 API，預設跳過

## 重要細節

- Python >= 3.14（`match` 語句、新型態標註廣泛使用）
- polars 為主要資料結構，不使用 pandas
- `FeatureKey.params` 在比較與編碼時會排序，確保 `{"a":1,"b":2}` 與 `{"b":2,"a":1}` 視為相同
- Context metadata 載入優先順序：`meta.yaml` > `meta.yml` > `meta.json` > parquet internal

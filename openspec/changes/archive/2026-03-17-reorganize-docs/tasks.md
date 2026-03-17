## 1. 建立歸檔目錄並移動舊文件

- [x] 1.1 建立 `docs/archived/` 與 `docs/archived/spec/` 目錄
- [x] 1.2 移動根目錄的 `DATASOURCE_SPEC.md` 至 `docs/archived/`
- [x] 1.3 移動根目錄的 `EXTRA_COLUMNS_SPEC.md` 至 `docs/archived/`
- [x] 1.4 移動根目錄的 `IMPLEMENTATION_PLAN.md` 至 `docs/archived/`
- [x] 1.5 移動 `.spec/CONTEXT_BRANCHING_SPEC.md` 至 `docs/archived/spec/`
- [x] 1.6 移動 `.spec/CONTRACT_SPEC_DESIGN.md` 至 `docs/archived/spec/`
- [x] 1.7 移動 `.spec/PROFILE_FACTORY_SPEC.md` 至 `docs/archived/spec/`
- [x] 1.8 移動 `.spec/WORKFLOW_PLAN.md` 至 `docs/archived/spec/`
- [x] 1.9 移動 `docs/DATASOURCE_FINMIND_TESTING.md` 至 `docs/archived/`
- [x] 1.10 移動 `docs/DATASOURCE_TESTING.md` 至 `docs/archived/`
- [x] 1.11 移動 `docs/TESTING.md` 至 `docs/archived/`
- [x] 1.12 在每份歸檔文件頂部加入「> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。」

## 2. 撰寫 Getting Started 文件

- [x] 2.1 建立 `docs/getting-started.md`，包含環境需求與安裝步驟（`uv sync --all-packages`）
- [x] 2.2 加入「第一個 Pipeline」完整可執行範例（ContainerProfile → Wire.run() → 取得結果）
- [x] 2.3 加入執行示範指令說明（`main.py`、`demo.py`）

## 3. 撰寫核心概念文件

- [x] 3.1 建立 `docs/concepts.md`，說明 FeatureKey 概念（格式、用途、params 排序）
- [x] 3.2 加入 Context 概念說明（put/get、fork 語意、save/load）
- [x] 3.3 加入 Profile 概念說明（FeatureSpec → StageProfile → ContainerProfile 層級）
- [x] 3.4 加入 Wire 概念說明（validate → run 流程）
- [x] 3.5 加入 Pipeline 資料流圖示（raw → transform → signal → ensemble → sizing → risk → execution）

## 4. 撰寫功能介紹文件

- [x] 4.1 建立 `docs/features.md`，介紹 Context fork（何時用、如何用）
- [x] 4.2 加入 Context save/load 功能說明（parquet + meta.yaml）
- [x] 4.3 加入 Wire patch() 功能說明（覆蓋參數用途）
- [x] 4.4 加入 Wire continue_from() 功能說明（從已存 Context 續算）
- [x] 4.5 加入 ContextView 功能說明（唯讀分析視圖）

## 5. 撰寫 Cookbook 文件

- [x] 5.1 建立 `docs/cookbook.md`，加入「建立自訂 compute 函數並註冊至 registry」recipe
- [x] 5.2 加入「從已存 Context 續算（continue_from）」recipe
- [x] 5.3 加入「匯出與載入 Context（save/load）」recipe
- [x] 5.4 加入「使用 fork 進行多策略比較」recipe

## 6. 更新 README

- [x] 6.1 在 `README.md` 加入「文件」區段，包含 getting-started、concepts、features、cookbook 連結
- [x] 6.2 移除或更新 README 中指向已歸檔文件的引用（如 `docs/TESTING.md`）

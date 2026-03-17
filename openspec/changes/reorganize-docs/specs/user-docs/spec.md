## ADDED Requirements

### Requirement: 舊有設計文件歸檔
系統 SHALL 將所有 `*_SPEC.md`、`*_PLAN.md` 及 `.spec/` 下的文件移至 `docs/archived/`，並在每份歸檔文件頂部加入已歸檔的提示文字。

#### Scenario: 根目錄 SPEC/PLAN 文件移至歸檔
- **WHEN** 執行文件重整
- **THEN** `DATASOURCE_SPEC.md`、`EXTRA_COLUMNS_SPEC.md`、`IMPLEMENTATION_PLAN.md` 移至 `docs/archived/`

#### Scenario: .spec/ 內容移至歸檔
- **WHEN** 執行文件重整
- **THEN** `.spec/` 下所有 `.md` 文件移至 `docs/archived/spec/`

#### Scenario: docs/ 舊測試文件移至歸檔
- **WHEN** 執行文件重整
- **THEN** `docs/DATASOURCE_FINMIND_TESTING.md`、`docs/DATASOURCE_TESTING.md`、`docs/TESTING.md` 移至 `docs/archived/`

### Requirement: Getting Started 文件
系統 SHALL 提供 `docs/getting-started.md`，讓新使用者能在 15 分鐘內完成安裝並執行第一個 Pipeline。

#### Scenario: 文件包含安裝步驟
- **WHEN** 使用者閱讀 getting-started.md
- **THEN** 文件 MUST 包含 `uv sync --all-packages` 安裝指令

#### Scenario: 文件包含最小可執行範例
- **WHEN** 使用者閱讀 getting-started.md
- **THEN** 文件 MUST 包含一個完整可執行的 Pipeline 程式碼範例，涵蓋建立 Profile、執行 Wire.run()、取得結果

### Requirement: 核心概念文件
系統 SHALL 提供 `docs/concepts.md`，說明 FeatureKey、Context、Profile、Wire 四大核心概念。

#### Scenario: 每個概念有清楚說明
- **WHEN** 使用者閱讀 concepts.md
- **THEN** 每個核心概念 MUST 包含：概念定義、用途說明、簡短程式碼示意

#### Scenario: 說明 Pipeline 資料流
- **WHEN** 使用者閱讀 concepts.md
- **THEN** 文件 MUST 包含 Pipeline 各階段（raw → transform → signal → ensemble → sizing → risk → execution）的流程說明

### Requirement: 功能介紹文件
系統 SHALL 提供 `docs/features.md`，介紹 Context fork、save/load、Wire patch、continue_from 等進階功能。

#### Scenario: 每個功能有使用情境說明
- **WHEN** 使用者閱讀 features.md
- **THEN** 每項功能 MUST 說明「何時使用」及「如何使用」，並附程式碼範例

### Requirement: Cookbook 文件
系統 SHALL 提供 `docs/cookbook.md`，以常見使用情境為單位，提供可直接複製執行的完整範例。

#### Scenario: 每個 recipe 可獨立執行
- **WHEN** 使用者複製 cookbook.md 中的程式碼範例
- **THEN** 該範例 MUST 能獨立執行，不依賴其他 recipe 的變數或狀態

#### Scenario: 涵蓋常見情境
- **WHEN** 使用者閱讀 cookbook.md
- **THEN** 文件 MUST 包含至少以下情境：建立自訂 compute 函數、從已存 Context 續算、匯出與載入 Context

### Requirement: README 更新
系統 SHALL 更新 `README.md`，將文件區段的連結指向 `docs/` 下的新文件。

#### Scenario: README 包含文件導覽
- **WHEN** 使用者閱讀 README.md
- **THEN** README MUST 包含指向 getting-started.md、concepts.md、features.md、cookbook.md 的連結

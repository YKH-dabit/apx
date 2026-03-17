## Why

目前專案的技術設計文件（`.spec/`、`*_SPEC.md`、`*_PLAN.md`）散落在根目錄與隱藏資料夾，缺乏面向使用者的入門文件，導致新人無法快速上手框架。需要將舊有設計文件歸檔，並重新建立以使用者為中心的操作文件。

## What Changes

- 將以下文件移至 `docs/archived/`：
  - `.spec/` 下所有 `.md` 文件（CONTEXT_BRANCHING_SPEC.md、CONTRACT_SPEC_DESIGN.md、PROFILE_FACTORY_SPEC.md、WORKFLOW_PLAN.md）
  - 根目錄的 `DATASOURCE_SPEC.md`、`EXTRA_COLUMNS_SPEC.md`、`IMPLEMENTATION_PLAN.md`
  - `docs/` 下的測試紀錄文件（DATASOURCE_FINMIND_TESTING.md、DATASOURCE_TESTING.md、TESTING.md）
- 建立新的使用者文件結構於 `docs/`：
  - `docs/getting-started.md` — 安裝、最小範例、第一個 Pipeline
  - `docs/concepts.md` — 核心概念介紹（FeatureKey、Context、Profile、Wire）
  - `docs/features.md` — 主要功能介紹（fork、save/load、patch、continue_from）
  - `docs/cookbook.md` — 常見使用情境與範例程式碼
- 更新 `README.md` 指向新文件結構

## Capabilities

### New Capabilities

- `user-docs`: 面向使用者的操作文件，涵蓋 getting started、核心概念、功能介紹與 cookbook

### Modified Capabilities

（無現有 spec 需要更新）

## Impact

- `docs/` 目錄結構重整，舊有文件移至 `docs/archived/`
- `README.md` 文件連結更新
- 不影響任何程式碼或 API

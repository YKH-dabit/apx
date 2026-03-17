## Context

專案目前存在兩類文件混雜的問題：
1. **技術設計文件**（SPEC / PLAN）：記錄開發決策與內部設計，散落在根目錄與 `.spec/`，對一般使用者沒有幫助
2. **缺乏使用者文件**：`README.md` 過於簡略，新使用者無法從現有文件得知如何上手、核心概念為何、有哪些實用功能

目標是分離「設計文件」與「使用者文件」，讓 `docs/` 成為真正對使用者有用的參考資料。

## Goals / Non-Goals

**Goals:**
- 將所有舊有 SPEC / PLAN / 測試紀錄文件移至 `docs/archived/`，保留歷史但不干擾主流程
- 建立清晰的 `docs/` 使用者文件結構（getting started、concepts、features、cookbook）
- 更新 `README.md` 連結指向新文件

**Non-Goals:**
- 不修改任何程式碼或 API
- 不翻譯或轉化舊有設計文件的內容（純移動歸檔）
- 不建立 API 參考文件（屬於未來工作）

## Decisions

**決策 1：文件語言**
使用繁體中文撰寫，與現有 README.md 及 CLAUDE.md 一致。技術術語保留英文原名（如 FeatureKey、Context、Wire）以避免歧義。

**決策 2：文件結構**
採用扁平結構（`docs/*.md`），而非多層子目錄，降低導覽複雜度：
- `docs/getting-started.md`：安裝 → 第一個 Pipeline → 執行結果
- `docs/concepts.md`：FeatureKey、Context、Profile、Wire 四大核心概念
- `docs/features.md`：進階功能（fork、save/load、patch、continue_from、ContextView）
- `docs/cookbook.md`：常見情境的完整範例

**決策 3：歸檔方式**
直接移動至 `docs/archived/`，不改變檔名。`.spec/` 資料夾的內容移入後可保留原始目錄層級（`docs/archived/spec/`）。

**決策 4：Cookbook 風格**
以「情境 → 程式碼」為主結構，避免過多說明文字。每個 recipe 要能獨立複製執行。

## Risks / Trade-offs

- [舊有連結失效] 若其他文件引用 `DATASOURCE_SPEC.md` 等路徑，移動後會失效 → 移動前先搜尋是否有內部引用，必要時加入重導向說明
- [歸檔文件被誤認為現行文件] 使用者可能誤讀 `archived/` 內容 → 在每份歸檔文件頂部加入「此文件已歸檔，僅供歷史參考」的 callout

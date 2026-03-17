> **注意**：此文件已歸檔，僅供歷史參考，內容可能已過時。

---

# AlphaContext 測試說明

## 1. 總覽

### 測試目的

驗證 Context-Driven Feature Pipeline 各模組行為，確保：

- 核心資料結構（FeatureKey、FeatureMeta）編碼與相等性正確
- Context 的 copy-on-write、put/get、save/load 行為符合規格
- Wire 的 validate、run、patch 等操作正確
- 各 stage 的 compute 函數可正確註冊與執行
- evaluation、robustness、reporting 產出預期結構

### 驗證方式

- **手動執行**：`uv run python main.py` 可成功執行
- **互動式 Python**：在 REPL 中依下列情境逐項驗證
- **未來擴充**：可加入 pytest 自動化測試

### 前置條件

- 專案依賴已安裝：`uv sync`
- `uv run python main.py` 無錯誤、輸出報表、save/load 成功

---

## 2. 模組測試情境

| 模組 | 檔案 | 測試重點 |
|------|------|----------|
| core | `src/apx/core.py` | FeatureKey encode/from_column_name、FeatureMeta to_dict/from_dict、hash/eq |
| context | `src/apx/context.py` | put/get/has/keys/fork/snapshot、get_by_stage_name、effective_start、save/load |
| context_view | `src/apx/context_view.py` | `[]`、query、compare、df、meta、profile、dependency_graph |
| profile | `src/apx/profile.py` | FeatureSpec、StageProfile、ContainerProfile、ResolvedProfile、PatchRecord |
| wire | `src/apx/wire.py` | set_stage、patch、add_feature、remove_feature、validate、run、resolve |
| compute | `src/apx/compute/` | 各 compute 函數註冊、依賴解析、輸出寫入 ctx |
| engine | `src/apx/engine.py` | run_sequential_stage 介面 |
| evaluation | `src/apx/evaluation/` | evaluate_performance 回傳正確結構 |
| robustness | `src/apx/robustness/` | robustness_report 回傳 dict |
| reporting | `src/apx/reporting/` | generate_report 產出字串 |

---

## 3. 各模組具體測試情境

### core (FeatureKey, FeatureMeta)

**FeatureKey encode**

- `FeatureKey("raw", "close").encode()` → `"raw::close"`
- `FeatureKey("transform", "sigma", {"lookback": 60, "method": "ewma"}).encode()` → `"transform::sigma::lookback=60,method=ewma"`
- params 按 key 字母排序，確保同一組參數產出同一 string

**FeatureKey from_column_name**

- `FeatureKey.from_column_name("raw::close")` → `FeatureKey(stage="raw", name="close", params={})`
- `FeatureKey.from_column_name("transform::sigma::lookback=60,method=ewma")` → 正確解析 params
- encode 與 from_column_name 往返一致

**FeatureKey 相等與 hash**

- 相同 stage、name、params（sorted）的 FeatureKey 相等
- 可作為 dict key（hashable）

**FeatureMeta**

- `to_dict()` 產出可 JSON 序列化的 dict
- `from_dict(d, column_name)` 可正確還原

---

### context

**put / get**

- `ctx.put(key, series, deps=[], warmup=0, description="")` 後，`ctx.get(key)` 可讀回相同 series
- 不存在的 key 呼叫 `get` 會 raise `KeyError`

**has / keys**

- `ctx.has(key)` 回傳 feature 是否存在
- `ctx.keys()` 列出全部 feature
- `ctx.keys(stage="raw")`、`ctx.keys(name="close")` 可篩選

**get_by_stage_name**

- 依 (stage, name) 匹配，params 忽略
- 例如 `ctx.get_by_stage_name("transform", "sigma")` 可取得任一 params 的 sigma

**fork (copy-on-write)**

- `child = ctx.fork()` 後，child 的 overlay 為空
- `child.get(key)` 可從 base 取得 parent 的 feature
- `child.put(key, new_series)` 寫入 overlay，之後 `child.get(key)` 回傳新值
- overlay 會遮蔽 base 的同名 column

**snapshot**

- 合併 base chain + overlay 成完整 DataFrame
- 無 base 時回傳自身 _df

**effective_start**

- 回傳所有 feature 的 max(warmup)

**save / load**

- `ctx.save("runs/test")` 寫入 `data.parquet` 與 `meta.json`
- `loaded = Context.load("runs/test")` 讀回
- `len(loaded.keys()) == len(ctx.keys())`，資料一致

---

### context_view

**`[]` 語法糖**

- `view["raw", "close"]` 或 `view[("raw", "close")]` 取得 series
- `view[FeatureKey("raw", "close")]` 亦可

**query**

- `view.query(stage="raw")` 回傳該 stage 的 sub-DataFrame
- `view.query(name="close")` 篩選 name

**compare**

- `view.compare(other_view, key)` 回傳兩 Context 同一 feature 的對比 DataFrame

**df / meta / profile**

- `view.df` 為 snapshot
- `view.meta` 為 metadata dict
- `view.profile` 為 ResolvedProfile 或 None

**dependency_graph**

- 回傳鄰接表：`{column_name: [dep_column_names]}`

---

### profile

**FeatureSpec**

- 含 name、params、compute_fn、deps、warmup

**StageProfile**

- 含 name、stage、features: list[FeatureSpec]

**ContainerProfile**

- 含 name、stages: dict[str, StageProfile]

**ResolvedProfile / PatchRecord**

- ResolvedProfile 含 name、stages、patches、created_at
- PatchRecord 含 action、stage、feature_name、params、timestamp

---

### wire

**set_stage**

- `wire.set_stage("sizing", profile)` 替換整個 stage
- _patches 新增一筆 PatchRecord

**patch**

- `wire.patch("sizing", "target_position", kelly=0.30)` 更新該 feature 的 params
- 未提及的 key 不動

**add_feature / remove_feature**

- `wire.add_feature("signal", spec)` 新增 feature
- `wire.remove_feature("signal", "breakout")` 移除 feature

**validate**

- `wire.validate()` 回傳 `list[str]`，空 list 表示通過
- 檢查：dependency 完整性、stage 順序、無環、compute_fn 存在、params 型別
- raw stage 的 (raw, close) 等視為已存在

**run**

- `ctx = wire.run(bars)` 執行 pipeline
- ctx 含 raw（OHLCV）+ 各 stage 的 feature
- ctx._profile 為 resolve() 結果

**resolve**

- 回傳 ResolvedProfile，含 patch 後的最終狀態

---

### compute

**Registry**

- `from apx.compute import get_registry` 取得 `_FN_REGISTRY`
- 各 compute 函數已透過 `@register("compute_xxx")` 註冊

**各 stage compute 函數**

- raw：compute_raw_ohlcv（Wire.run 直接灌入 OHLCV，不經 registry）
- transform：compute_sigma、compute_atr、compute_skew、compute_adx、compute_vov、compute_returns
- signal：compute_breakout、compute_ma_crossover、compute_rsi
- ensemble：compute_composite_signal
- sizing：compute_target_position、compute_vol_estimate、compute_kelly_effective
- risk：compute_risk_dampen、compute_stop_triggered、compute_final_position
- execution：compute_actual_position、compute_pnl、compute_equity、compute_drawdown

**驗證**

- run 後對應 feature 存在於 ctx
- 各 feature 的 series 長度與 bars 一致

---

### engine

**run_sequential_stage**

- `run_sequential_stage(ctx, stage_name, bars)` 可呼叫
- stage_name 為 sizing、risk、execution 時執行對應 compute
- 提供未來逐 bar 計算的整合介面

---

### evaluation

**evaluate_performance**

- `evaluate_performance(view)` 回傳 `PerformanceMetrics`
- 含 total_return、sharpe_ratio、max_drawdown、win_rate、n_bars
- 從 ContextView 取 execution/pnl、execution/equity 等計算

---

### robustness

**robustness_report**

- `robustness_report(view)` 回傳 `dict`
- 含 n_features、effective_start、profile

---

### reporting

**generate_report**

- `generate_report(view)` 回傳 `str`
- 含 "=== Backtest Report ==="、Total Return、Sharpe Ratio、Max Drawdown、Win Rate、Bars

---

## 4. 端對端驗證

1. 執行 `uv run python main.py`
2. 確認：無錯誤、輸出報表、save/load 成功
3. 驗證：`len(loaded.keys()) == len(ctx.keys())`（例如 19 features）
4. 驗證：`ctx.effective_start()` 為正整數（例如 60）

---

## 5. 未來擴充

### 加入 pytest 時的建議

**目錄結構**

```
tests/
├── __init__.py
├── test_core.py
├── test_context.py
├── test_context_view.py
├── test_profile.py
├── test_wire.py
├── test_compute.py
└── test_e2e.py
```

**依賴**

```toml
[dependency-groups]
dev = ["ruff>=0.8.0", "pytest>=8.0.0"]
```

**執行**

```bash
uv run pytest tests/ -v
```

### CI 整合建議

- 在 CI 中執行 `uv run pytest tests/`
- 可加入 `uv run python main.py` 作為 smoke test
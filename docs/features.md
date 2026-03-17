# 功能介紹

本文介紹 APX 的進階功能。基本用法請先閱讀[核心概念](concepts.md)。

---

## Fork

**何時用**：需要在同一份基礎資料上嘗試不同的策略參數，但不想重跑整個 Pipeline。

`fork()` 實作「寫時複製」語意：子 Context 讀取時先看自己的 overlay，沒有才往 base 找；寫入只影響子 Context，不動父 Context。

```python
# 先執行到 transform 階段
ctx_base = wire.run(bars, until_stage="transform")

# fork 出兩個子版本，各自跑不同的 signal 參數
ctx_a = ctx_base.fork(label="fast_signal")
ctx_b = ctx_base.fork(label="slow_signal")

# 在 ctx_a 放入快速信號（lookback=10）
# 在 ctx_b 放入慢速信號（lookback=50）
# ctx_base 完全不受影響
```

`fork()` 不會複製 DataFrame，只建立一層 overlay 指標，所以成本很低。

---

## Save / Load

**何時用**：想把跑完的 Context 存起來，下次直接載入，不用重跑 Pipeline。

```python
# 儲存
ctx.save("runs/my_experiment")
# 產生：runs/my_experiment/data.parquet
#        runs/my_experiment/meta.json
```

```python
# 載入
from apx.context import Context

ctx = Context.load("runs/my_experiment")
print(len(ctx.keys()), "個特徵已載入")
```

**Metadata 載入順序**（優先度高到低）：

1. `meta.yaml`
2. `meta.yml`
3. `meta.json`
4. parquet 內嵌 metadata

這讓你可以手動編輯 `meta.yaml` 覆蓋設定，而不用修改 parquet 檔案。

---

## Wire.patch()

**何時用**：已有一個 Profile，但想快速調整某個特徵的參數，不想重新建立整個 Profile。

```python
wire = Wire(profile)

# 調整 transform 階段的 sigma 特徵，將 lookback 改為 30
wire.patch("transform", "sigma", lookback=30)

# 執行（patch 後的設定會生效）
ctx = wire.run(bars)
```

`patch()` 是就地修改（in-place），並且會記錄 PatchRecord 到 Context 的 metadata 中，方便事後追蹤是哪些參數被改動過。

多次 patch 同一個特徵，參數會累積合併（後面的 patch 覆蓋前面）：

```python
wire.patch("transform", "sigma", lookback=30)
wire.patch("transform", "sigma", method="rolling")
# 最終 sigma 的 params: {"lookback": 30, "method": "rolling"}
```

---

## Wire.continue_from()

**何時用**：已有一個跑到一半的 Context（如只跑到 `transform`），想繼續跑後面的階段，或用不同設定重跑後半段。

```python
# 先跑到 transform（耗時的指標計算）
ctx_transform = wire.run(bars, until_stage="transform")
ctx_transform.save("runs/transform_cache")

# 下次直接載入，繼續跑 signal 之後的階段
ctx_transform = Context.load("runs/transform_cache")
ctx_full = wire.continue_from(ctx_transform)
```

也可以明確指定從哪個階段開始，跑到哪個階段結束：

```python
ctx_partial = wire.continue_from(
    ctx_transform,
    from_stage="signal",
    until_stage="sizing",
    fork_label="signal_to_sizing",
)
```

`continue_from()` 內部會呼叫 `fork()`，因此原始 Context 不受影響。

---

## ContextView

**何時用**：在分析階段，想用更方便的語法讀取特徵，或比較兩個 Context 的差異。

```python
from apx.context_view import ContextView

view = ContextView(ctx)

# 以 tuple 語法取得特徵（不用建立 FeatureKey 物件）
close = view["raw", "close"]
sigma = view["transform", "sigma", {"lookback": 20, "method": "ewma"}]

# 取得某個階段的所有特徵，回傳 DataFrame
transform_df = view.query(stage="transform")

# 比較兩個 Context 的同一特徵
view_a = ContextView(ctx_a)
view_b = ContextView(ctx_b)
diff = view_a.compare(view_b, FeatureKey("transform", "sigma", {"lookback": 20}))
```

`ContextView` 是唯讀的，不提供 `put()` 操作，適合在 Pipeline 執行完成後的分析與視覺化使用。

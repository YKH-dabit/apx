# FinMind Data List 完整清單

> 原始頁面: https://finmind.github.io
> 自動整理自 FinMind 文檔

---

## 🇹🇼 台灣市場 - 74 種資料集

**相關文檔：** [技術詳解](./taiwan_market_technical.md) | [籌碼面](./taiwan_market_chip.md) | [基本面](./taiwan_market_fundamental.md) | [衍生商品](./taiwan_market_derivative.md) | [即時行情](./taiwan_market_real_time.md) | [可轉債](./taiwan_market_convertible_bond.md) | [其他](./taiwan_market_others.md)

### 技術面 Technical

- 台股總覽 `TaiwanStockInfo`
- 台股總覽(含權證) `TaiwanStockInfoWithWarrant`
- 台股權證標的對照表 `TaiwanStockInfoWithWarrantSummary`
- 台股交易日 `TaiwanStockTradingDate`
- 台灣股價資料表 `TaiwanStockPrice`
- 台灣還原股價資料表 `TaiwanStockPriceAdj`
- 台灣股價歷史逐筆資料表 `TaiwanStockPriceTick`
- 個股 PER、PBR 資料表 `TaiwanStockPER`
- 每 5 秒委託成交統計 `TaiwanStockStatisticsOfOrderBookAndTrade`
- 台股加權指數 `TaiwanVariousIndicators5Seconds`
- 當日沖銷交易標的及成交量值 `TaiwanStockDayTrading`
- 加權、櫃買報酬指數 `TaiwanStockTotalReturnIndex`
- 台灣個股十年線資料表 `TaiwanStock10Year`
- 台股分 K 資料表 `TaiwanStockKBar`
- 台股週 K 資料表 `TaiwanStockWeekPrice`
- 台股月 K 資料表 `TaiwanStockMonthPrice`
- 每 5 秒指數統計 `TaiwanStockEvery5SecondsIndex`
- 台股暫停交易公告 `TaiwanStockSuspended`
- 暫停先賣後買當沖預告表 `TaiwanStockDayTradingSuspension`

### 籌碼面 Chip

- 個股融資融劵表 `TaiwanStockMarginPurchaseShortSale`
- 整體市場融資融劵表 `TaiwanStockTotalMarginPurchaseShortSale`
- 個股三大法人買賣表 `TaiwanStockInstitutionalInvestorsBuySell`
- 整體三大市場法人買賣表 `TaiwanStockTotalInstitutionalInvestors`
- 外資持股表 `TaiwanStockShareholding`
- 股權持股分級表 `TaiwanStockHoldingSharesPer`
- 借券成交明細 `TaiwanStockSecuritiesLending`
- 暫停融券賣出表(融券回補日) `TaiwanStockMarginShortSaleSuspension`
- 信用額度總量管制餘額表 `TaiwanDailyShortSaleBalances`
- 證券商資訊表 `TaiwanSecuritiesTraderInfo`
- 台股分點資料表(query by 股票代碼) `TaiwanStockTradingDailyReport`
- 台股分點資料表(query by 券商代碼) `TaiwanStockTradingDailyReport`
- 台股權證分點資料表(query by 股票代碼) `TaiwanStockWarrantTradingDailyReport`
- 台股權證分點資料表(query by 券商代碼) `TaiwanStockWarrantTradingDailyReport`
- 台股八大行庫買賣表 `TaiwanstockGovernmentBankBuySell`
- 台灣大盤融資維持率 `TaiwanTotalExchangeMarginMaintenance`
- 當日卷商分點統計表 `TaiwanStockTradingDailyReportSecIdAgg`
- 公布處置有價證券表 `TaiwanStockDispositionSecuritiesPeriod`

### 基本面 Fundamental

- 現金流量表 `TaiwanStockCashFlowsStatement`
- 綜合損益表 `TaiwanStockFinancialStatements`
- 資產負債表 `TaiwanStockBalanceSheet`
- 股利政策表 `TaiwanStockDividend`
- 除權除息結果表 `TaiwanStockDividendResult`
- 月營收表 `TaiwanStockMonthRevenue`
- 減資恢復買賣參考價格 `TaiwanStockCapitalReductionReferencePrice`
- 台灣股價市值表 `TaiwanStockMarketValue`
- 台灣股票下市櫃表 `TaiwanStockDelisting`
- 台股市值比重表 `TaiwanStockMarketValueWeight`
- 台股分割後參考價 `TaiwanStockSplitPrice`
- 台灣股票變更面額恢復買賣參考價格 `TaiwanStockParValueChange`

### 衍生性金融商品 Derivative

- 期貨、選擇權日成交資訊總覽 `TaiwanFutOptDailyInfo`
- 期貨日成交資訊 `TaiwanFuturesDaily`
- 選擇權日成交資訊 `TaiwanOptionDaily`
- 期貨交易明細表 `TaiwanFuturesTick`
- 選擇權交易明細表 `TaiwanOptionTIck`
- 期貨三大法人買賣 `TaiwanFuturesInstitutionalInvestors`
- 選擇權三大法人買賣 `TaiwanOptionInstitutionalInvestors`
- 期貨夜盤三大法人買賣 `TaiwanFuturesInstitutionalInvestorsAfterHours`
- 選擇權夜盤三大法人買賣 `TaiwanOptionInstitutionalInvestorsAfterHours`
- 期貨各卷商每日交易 `TaiwanFuturesDealerTradingVolumeDaily`
- 選擇權各卷商每日交易 `TaiwanOptionDealerTradingVolumeDaily`
- 期貨大額交易人未沖銷部位 `TaiwanFuturesOpenInterestLargeTraders`
- 選擇權大額交易人未沖銷部位 `TaiwanOptionOpenInterestLargeTraders`
- 期貨價差行情表 `TaiwanFuturesSpreadTrading`
- 期貨最後結算價 `TaiwanFuturesFinalSettlementPrice`
- 選擇權最後結算價 `TaiwanOptionFinalSettlementPrice`

### 即時資料 RealTime

- 台股即時資訊 `taiwan_stock_tick_snapshot`
- 期貨、選擇權即時報價總覽 `TaiwanFutOptTickInfo`
- 台股期貨即時資訊 `taiwan_futures_snapshot`
- 台股選擇權即時資訊 `taiwan_options_snapshot`

### 可轉換公司債 ConvertibleBond

- 可轉債總覽 `TaiwanStockConvertibleBondInfo`
- 可轉債日成交資訊 `TaiwanStockConvertibleBondDaily`
- 可轉債三大法人日交易資訊 `TaiwanStockConvertibleBondInstitutionalInvestors`
- 可轉債每日總覽資訊 `TaiwanStockConvertibleBondDailyOverview`

### 其他 Others

- 相關新聞 `TaiwanStockNews`
- 台灣每月景氣對策信號表 `TaiwanBusinessIndicator`
- 個體公司所屬產業鏈 `TaiwanStockIndustryChain`

---

## 🇯🇵 日本市場 - 2 種資料集

**相關文檔：** [技術詳解](./jp_market_technical.md)

- 日本股票清單列表 `JapanStockInfo`
- 日本股價資料表 `JapanStockPrice`

---

## 🇪🇺 歐洲市場 - 2 種資料集

**相關文檔：** [技術詳解](./eu_market_technical.md)

- 歐洲股票清單列表 `EuropeStockInfo`
- 歐洲股價資料表 `EuropeStockPrice`

---

## 🇺🇸 美國市場 - 3 種資料集

**相關文檔：** [技術詳解](./us_market_technical.md)

- 美國股票清單列表 `USStockInfo`
- 美國股價分 K 資料表 `USStockPriceMinute`
- 美國股價資料表 `USStockPrice`

---

## 🇬🇧 英國市場 - 2 種資料集

**相關文檔：** [技術詳解](./uk_market_technical.md)

- 英國股票清單列表 `UKStockInfo`
- 英國股價資料表 `UKStockPrice`

---

## 📚 其他資源

- [通用指標 - 其他](./others.md)
- [通用指標 - 政府債券收益率](./government_bonds_yield.md)
- [通用指標 - 材料指數](./materials.md)
- [通用指標 - 利率資料](./interest_rate.md)
- [通用指標 - 匯率資料](./exchange_rate.md)

---

## 🔧 API 快速參考

> 自動整理自 https://finmind.github.io

### API 基本資訊

**API Base URL:** `https://api.finmindtrade.com/api/v4/data`

### Endpoints

| 功能 | Method | Endpoint |
|---|---|---|
| 登入取得 Token | POST | `/api/v4/login` |
| 獲取資料 | GET | `/api/v4/data` |
| 查詢參數清單 | GET | `/api/v4/datalist` |
| 欄位中英對照 | GET | `/api/v4/translation` |

### 獲取資料參數

| 參數 | 型別 | 必填 | 說明 |
|---|---|---|---|
| dataset | str | ✅ | 資料集名稱 |
| data_id | str | ❌ | 資料代碼（如股票代號）|
| start_date | str | ❌ | 起始日期 YYYY-MM-DD |
| end_date | str | ❌ | 結束日期 YYYY-MM-DD |
| token | str | ❌ | 登入後取得的 token（提高用量）|

---

## 📊 總計統計

| 市場 | 資料集數量 |
|------|-----------|
| 🇹🇼 台灣 | 74 |
| 🇯🇵 日本 | 2 |
| 🇪🇺 歐洲 | 2 |
| 🇺🇸 美國 | 3 |
| 🇬🇧 英國 | 2 |
| **總計** | **83** |


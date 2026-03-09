# FinMind API Simplified Documentation

## General API Information

**Base URL:** `https://api.finmindtrade.com`

**Authentication:**
Required for most endpoints. Obtain a token via the login endpoint.

- **Endpoint:** `POST /api/v4/login`
- **Headers:** `Content-Type: application/x-www-form-urlencoded`
- **Body:** `user_id=YOUR_USER_ID&password=YOUR_PASSWORD`

**Standard Data Fetching Endpoint:**

- **Endpoint:** `GET /api/v4/data`
- **Common Parameters:**
  - `dataset`: (Required) The name of the dataset.
  - `data_id`: (Optional) The specific ID (e.g., stock code like `2330`).
  - `start_date`: (Optional) YYYY-MM-DD.
  - `end_date`: (Optional) YYYY-MM-DD.
  - `token`: (Optional) Your API token.

---

## 🇹🇼 Taiwan Market (台灣市場)

### Technical (技術面)

#### TaiwanStockInfo (台股總覽)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockInfo`
- **Description:** List of all Taiwan stocks (listed, OTC, emerging) with names, codes, and industry categories.
- **Notes:** Updated daily at 01:30.
- **Response Example:**
  ```json
  [
    {
      "industry_category": "ETF",
      "stock_id": "0050",
      "stock_name": "元大台灣50",
      "type": "twse",
      "date": "2021-10-05"
    }
  ]
  ```

#### TaiwanStockInfoWithWarrant (台股總覽-含權證)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockInfoWithWarrant`
- **Description:** List of all Taiwan stocks and warrants. Large dataset (>50,000 records).
- **Notes:** Updated daily at 01:30.
- **Response Example:**
  ```json
  [
    {
      "industry_category": "ETF",
      "stock_id": "0050",
      "stock_name": "元大台灣50",
      "type": "twse",
      "date": "2021-10-05"
    }
  ]
  ```

#### TaiwanStockInfoWithWarrantSummary (台股權證標的對照表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockInfoWithWarrantSummary&data_id=2330&start_date=2020-04-06`
- **Description:** Correspondence table for warrants.
- **Notes:** Updated daily at 01:30.
- **Response Example:**
  ```json
  [
    {
      "stock_id": "052018",
      "date": "2023-07-18",
      "close": 0.0,
      "target_stock_id": "2330",
      "target_close": 0.0,
      "type": "認購",
      "fulfillment_method": "美式",
      "end_date": "2025-07-15",
      "fulfillment_start_date": "2023-07-18",
      "fulfillment_end_date": "2025-07-17",
      "exercise_ratio": 0.1,
      "fulfillment_price": 0.0
    }
  ]
  ```

#### TaiwanStockTradingDate (台股交易日)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockTradingDate`
- **Description:** List of trading dates for the Taiwan stock market.
- **Notes:** Updated Mon-Fri at 18:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2005-01-03"
    }
  ]
  ```

#### TaiwanStockPrice (股價日成交資訊)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockPrice&data_id=2330&start_date=2020-04-02&end_date=2020-04-12`
- **Description:** Daily transaction information for Taiwan stocks.
- **Notes:** Data range: 1994-10-01 to now. Updated Mon-Fri at 17:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-06",
      "stock_id": "2330",
      "Trading_Volume": 59712754,
      "Trading_money": 16324198154,
      "open": 273.0,
      "max": 275.5,
      "min": 270.0,
      "close": 275.5,
      "spread": 4.0,
      "Trading_turnover": 19971.0
    }
  ]
  ```

#### TaiwanStockPriceAdj (台灣還原股價資料表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockPriceAdj&data_id=2330&start_date=2020-04-02&end_date=2020-04-12`
- **Description:** Adjusted daily transaction information for Taiwan stocks.
- **Notes:** Data range: 1994-10-01 to now. Updated Mon-Fri at 17:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-06",
      "stock_id": "2330",
      "Trading_Volume": 59712754,
      "Trading_money": 16324198154,
      "open": 273.0,
      "max": 275.5,
      "min": 270.0,
      "close": 275.5,
      "spread": 4.0,
      "Trading_turnover": 19971.0
    }
  ]
  ```

#### TaiwanStockPriceTick (台灣股價歷史逐筆資料表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockPriceTick&data_id=2330&start_date=2020-01-02`
- **Description:** Tick-by-tick historical transaction data.
- **Notes:** Data range: 2019-01-01 to now. Single request returns one day of data. Updated Mon-Fri at 15:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-01-02",
      "stock_id": "2330",
      "deal_price": 332.5,
      "volume": 520,
      "Time": "09:00:00.000",
      "TickType": "0"
    }
  ]
  ```

#### TaiwanStockPER (個股PER、PBR資料表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockPER&data_id=2330&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Price-to-Earnings Ratio (PER), Price-to-Book Ratio (PBR), and dividend yield.
- **Notes:** Data range: 2005-10-01 to now. Updated Mon-Fri at 18:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-01-02",
      "stock_id": "2330",
      "dividend_yield": 2.36,
      "PER": 26.69,
      "PBR": 5.54
    }
  ]
  ```

#### TaiwanStockStatisticsOfOrderBookAndTrade (每5秒委託成交統計)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockStatisticsOfOrderBookAndTrade&start_date=2021-01-07`
- **Description:** Statistics of order book and trades every 5 seconds.
- **Notes:** Data range: 2005-01-01 to now. Single request returns one day of data.
- **Response Example:**
  ```json
  [
    {
      "Time": "09:00:00",
      "TotalBuyOrder": "298618",
      "TotalBuyVolume": 3229222,
      "TotalSellOrder": 365465,
      "TotalSellVolume": 1730137,
      "TotalDealOrder": 0,
      "TotalDealVolume": 0,
      "TotalDealMoney": 0,
      "date": "2021-01-07"
    }
  ]
  ```

#### TaiwanVariousIndicators5Seconds (台股加權指數)

- **Request:**
`GET /api/v4/data?dataset=TaiwanVariousIndicators5Seconds&start_date=2020-07-01`
- **Description:** TAIEX index every 5 seconds.
- **Notes:** Data range: 2005-01-01 to now. Single request returns one day of data.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-07-01 09:00:00",
      "TAIEX": 11621.2
    }
  ]
  ```

#### TaiwanStockDayTrading (當日沖銷交易標的及成交量值)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockDayTrading&data_id=2330&start_date=2020-04-02&end_date=2020-04-12`
- **Description:** Day trading volume and value for Taiwan stocks.
- **Notes:** Data range: 2014-01-01 to now. Updated Mon-Fri at 21:30.
- **Response Example:**
  ```json
  [
    {
      "stock_id": "2330",
      "date": "2020-04-06",
      "BuyAfterSale": "Y",
      "Volume": 8122000,
      "BuyAmount": 2215280000,
      "SellAmount": 2218094500
    }
  ]
  ```

#### TaiwanStockTotalReturnIndex (加權、櫃買報酬指數)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockTotalReturnIndex&data_id=TAIEX&start_date=2020-04-02&end_date=2020-04-12`
- **Description:** Total return index for TAIEX or TPEx.
- **Notes:** Data range: 2003-01-01 to now. Updated Mon-Fri at 16:50. `data_id` can be `TAIEX` or `TPEx`.
- **Response Example:**
  ```json
  [
    {
      "price": 18356.5,
      "stock_id": "TAIEX",
      "date": "2020-04-06"
    }
  ]
  ```

#### TaiwanStock10Year (台灣個股十年線資料表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStock10Year&data_id=2330&start_date=2020-04-02&end_date=2020-04-12`
- **Description:** Average price calculated from 2500 trading days.
- **Notes:** Data range: 2011-01-24 to now. Updated Mon-Fri at 20:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-06",
      "stock_id": "2330",
      "close": 150.16
    }
  ]
  ```

#### TaiwanStockKBar (台股分 K 資料表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockKBar&data_id=2330&start_date=2023-09-22`
- **Description:** 1-minute K-bar data for Taiwan stocks.
- **Notes:** Data range: 2019-01-01 to now. Single request returns one day of data. Updated Mon-Fri at 15:50.
- **Response Example:**
  ```json
  [
    {
      "date": "2023-09-22",
      "minute": "09:00:00",
      "stock_id": "2330",
      "open": 523.0,
      "high": 524.0,
      "low": 522.0,
      "close": 524.0,
      "volume": 3893.0
    }
  ]
  ```

#### TaiwanStockEvery5SecondsIndex (每 5 秒指數統計)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockEvery5SecondsIndex&start_date=2025-05-09`
- **Description:** Index statistics every 5 seconds by industry.
- **Notes:** Data range: 2005-01-03 to now. Single request returns one day of data.
- **Response Example:**
  ```json
  [
    {
      "date": "2025-05-09",
      "time": "09:00:00",
      "stock_id": "Automobile",
      "price": 358.19,
      "kind": "twse"
    }
  ]
  ```

#### TaiwanStockSuspended (台股暫停交易公告)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockSuspended&start_date=2017-04-01&end_date=2025-01-01`
- **Description:** Announcements of suspended trading due to major information, shareholder meetings, etc.
- **Notes:** Data range: 2011-10-06 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2017-04-19",
      "stock_id": "1101",
      "suspension_time": "8:00",
      "resumption_date": "2017-04-21",
      "resumption_time": "8:00"
    }
  ]
  ```

#### TaiwanStockDayTradingSuspension (暫停先賣後買當沖預告表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockDayTradingSuspension&start_date=2024-12-01&end_date=2025-01-01`
- **Description:** Pre-announcements of suspended "sell first, buy later" day trading (e.g., due to dividends).
- **Notes:** Data range: 2014-06-01 to now.
- **Response Example:**
  ```json
  [
    {
      "stock_id": "00940",
      "date": "2024-12-27",
      "end_date": "2025-01-03",
      "reason": "除息"
    }
  ]
  ```

---

### Chip (籌碼面)

#### TaiwanStockMarginPurchaseShortSale (個股融資融劵表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockMarginPurchaseShortSale&data_id=2330&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Margin purchase and short sale data for individual stocks.
- **Notes:** Data range: 2001-01-01 to now. Updated Mon-Fri at 21:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-06",
      "stock_id": "2330",
      "MarginPurchaseBuy": 1914,
      "MarginPurchaseSell": 1269,
      "MarginPurchaseTodayBalance": 26285,
      "ShortSaleBuy": 0,
      "ShortSaleSell": 0,
      "ShortSaleTodayBalance": 0
    }
  ]
  ```

#### TaiwanStockTotalMarginPurchaseShortSale (整體市場融資融劵表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockTotalMarginPurchaseShortSale&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Market-wide margin purchase and short sale data.
- **Notes:** Data range: 2001-01-01 to now. Updated Mon-Fri at 21:00.
- **Response Example:**
  ```json
  [
    {
      "TodayBalance": 5463820,
      "YesBalance": 5471770,
      "buy": 236127,
      "date": "2020-04-01",
      "name": "MarginPurchase",
      "Return": 10986,
      "sell": 233091
    }
  ]
  ```

#### TaiwanStockInstitutionalInvestorsBuySell (個股三大法人買賣表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockInstitutionalInvestorsBuySell&data_id=2330&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Buy/sell volume by institutional investors for individual stocks.
- **Notes:** Data range: 2005-01-01 to now. Updated Mon-Fri at 20:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-01",
      "stock_id": "2330",
      "buy": 31304729,
      "name": "Foreign_Investor",
      "sell": 29057663
    }
  ]
  ```

#### TaiwanStockTotalInstitutionalInvestors (整體三大市場法人買賣表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockTotalInstitutionalInvestors&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Market-wide buy/sell volume by institutional investors.
- **Notes:** Data range: 2004-04-01 to now. Updated Mon-Fri at 15:00.
- **Response Example:**
  ```json
  [
    {
      "buy": 33759089839,
      "date": "2020-04-01",
      "name": "Foreign_Investor",
      "sell": 38466572585
    }
  ]
  ```

#### TaiwanStockShareholding (外資持股表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockShareholding&data_id=2330&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Foreign investment holding information.
- **Notes:** Data range: 2004-02-01 to now. Updated Mon-Fri at 21:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-01",
      "stock_id": "2330",
      "stock_name": "台積電",
      "ForeignInvestmentSharesRatio": 75.66,
      "NumberOfSharesIssued": 25930380458
    }
  ]
  ```

#### TaiwanStockHoldingSharesPer (股權持股分級表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockHoldingSharesPer&data_id=2330&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Shareholding concentration data by levels.
- **Notes:** Data range: 2001-01-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-01",
      "stock_id": "2330",
      "HoldingSharesLevel": "1-999",
      "people": 165122,
      "percent": 0.12,
      "unit": 33289900
    }
  ]
  ```

#### TaiwanStockSecuritiesLending (借券成交明細)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockSecuritiesLending&data_id=2330&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Securities lending transaction details.
- **Notes:** Data range: 2001-05-01 to now. Updated Mon-Fri at 15:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-01",
      "stock_id": "2330",
      "transaction_type": "議借",
      "volume": 1330,
      "fee_rate": 1.36,
      "close": 271.5
    }
  ]
  ```

#### TaiwanStockMarginShortSaleSuspension (暫停融券賣出表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockMarginShortSaleSuspension&data_id=0050&start_date=2015-01-01&end_date=2015-04-12`
- **Description:** Announcements of suspended short selling (e.g., due to dividend distribution).
- **Notes:** Data range: 2015-01-01 to now. Updated Mon-Fri at 21:00.
- **Response Example:**
  ```json
  [
    {
      "stock_id": "0050",
      "date": "2015-10-20",
      "end_date": "2015-10-23",
      "reason": "分配收益"
    }
  ]
  ```

#### TaiwanDailyShortSaleBalances (信用額度總量管制餘額表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanDailyShortSaleBalances&data_id=2330&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Daily balances for short sales and securities lending.
- **Notes:** Data range: 2005-07-01 to now. Updated Mon-Fri at 21:00.
- **Response Example:**
  ```json
  [
    {
      "stock_id": "2330",
      "MarginShortSalesCurrentDayBalance": 24000,
      "SBLShortSalesCurrentDayBalance": 48434858,
      "date": "2020-04-01"
    }
  ]
  ```

#### TaiwanSecuritiesTraderInfo (證券商資訊表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanSecuritiesTraderInfo`
- **Description:** Information about securities traders (brokers).
- **Notes:** Used for querying specific broker transactions.
- **Response Example:**
  ```json
  [
    {
      "securities_trader_id": "1020",
      "securities_trader": "合庫",
      "date": "2011-12-02",
      "address": "...",
      "phone": "02-27528000"
    }
  ]
  ```

#### TaiwanStockTradingDailyReport (台股分點資料表)

- **Request:**
`GET /api/v4/taiwan_stock_trading_daily_report?data_id=2330&date=2022-06-16`
- **Description:** Daily transaction reports by broker branches.
- **Notes:** Single request returns one day. Data range: 2021-06-30 to now. Updated Mon-Fri at 21:00. Can query by `data_id` (stock) or `securities_trader_id` (broker).
- **Response Example:**
  ```json
  [
    {
      "securities_trader": "合庫",
      "price": 508.0,
      "buy": 4000,
      "sell": 2000,
      "securities_trader_id": "1020",
      "stock_id": "2330",
      "date": "2022-06-16"
    }
  ]
  ```

#### TaiwanStockWarrantTradingDailyReport (台股權證分點資料表)

- **Request:**
`GET /api/v4/taiwan_stock_warrant_trading_daily_report?data_id=084655&date=2023-06-21`
- **Description:** Daily warrant transaction reports by broker branches.
- **Notes:** Single request returns one day. Data range: 2023-06-21 to now. Updated Mon-Fri at 01:00 or 23:00.
- **Response Example:**
  ```json
  [
    {
      "securities_trader": "元富",
      "price": 2.48,
      "buy": 0,
      "sell": 4000,
      "securities_trader_id": "5920",
      "stock_id": "084655",
      "date": "2023-06-21"
    }
  ]
  ```

#### TaiwanstockGovernmentBankBuySell (台股八大行庫買賣表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockGovernmentBankBuySell&start_date=2023-01-17`
- **Description:** Buy/sell data for the eight major government-linked banks.
- **Notes:** Single request returns one day. Data range: 2021-06-30 to now. Updated Mon-Fri at 23:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2023-01-17",
      "stock_id": "0050",
      "buy_amount": 43992298.6,
      "sell_amount": 53309904.25,
      "buy": 372595,
      "sell": 451744,
      "bank_name": "兆豐"
    }
  ]
  ```

#### TaiwanTotalExchangeMarginMaintenance (台灣大盤融資維持率)

- **Request:**
`GET /api/v4/data?dataset=TaiwanTotalExchangeMarginMaintenance&start_date=2020-04-01&end_date=2020-05-01`
- **Description:** Overall market margin maintenance ratio.
- **Notes:** Data range: 2001-01-05 to now. Updated Mon-Fri at 21:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2024-04-01",
      "TotalExchangeMarginMaintenance": 166.007
    }
  ]
  ```

#### TaiwanStockTradingDailyReportSecIdAgg (當日卷商分點統計表)

- **Request:**
`GET /api/v4/taiwan_stock_trading_daily_report_secid_agg?data_id=2330&securities_trader_id=1020&start_date=2024-07-01&end_date=2024-07-15`
- **Description:** Aggregated transaction statistics for a stock at a specific broker branch.
- **Notes:** Data range: 2021-06-30 to now. Updated Mon-Fri at 21:00.
- **Response Example:**
  ```json
  [
    {
      "securities_trader": "合庫",
      "securities_trader_id": "1020",
      "stock_id": "2330",
      "date": "2024-07-01",
      "buy_volume": 12157,
      "sell_volume": 12460,
      "buy_price": 968.08,
      "sell_price": 973.84
    }
  ]
  ```

#### TaiwanStockDispositionSecuritiesPeriod (公布處置有價證券表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockDispositionSecuritiesPeriod&data_id=6477&start_date=2025-01-01&end_date=2025-02-01`
- **Description:** List of securities under disposition measures.
- **Notes:** Data range: 2001-01-01 to now. Updated Mon-Sat 20:00~23:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2025-01-09",
      "stock_id": "6477",
      "stock_name": "安集",
      "disposition_cnt": 1,
      "condition": "...",
      "measure": "第一次處置",
      "period_start": "2025-01-10",
      "period_end": "2025-02-05"
    }
  ]
  ```

---

### Fundamental (基本面)

#### TaiwanStockFinancialStatements (綜合損益表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockFinancialStatements&data_id=2330&start_date=2019-01-01`
- **Description:** Comprehensive income statements.
- **Notes:** Data range: 1990-03-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-03-31",
      "stock_id": "2330",
      "type": "EPS",
      "value": 2.37,
      "origin_name": "基本每股盈餘（元）"
    }
  ]
  ```

#### TaiwanStockBalanceSheet (資產負債表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockBalanceSheet&data_id=2330&start_date=2019-01-01`
- **Description:** Balance sheets.
- **Notes:** Data range: 2011-12-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-03-31",
      "stock_id": "2330",
      "type": "AccountsPayable",
      "value": 2.71009e+10,
      "origin_name": "應付帳款"
    }
  ]
  ```

#### TaiwanStockCashFlowsStatement (現金流量表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockCashFlowsStatement&data_id=2330&start_date=2019-01-01`
- **Description:** Cash flow statements.
- **Notes:** Data range: 2008-06-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-03-31",
      "stock_id": "2330",
      "type": "NetIncomeBeforeTax",
      "value": 6.81817e+10,
      "origin_name": "本期稅前淨利（淨損）"
    }
  ]
  ```

#### TaiwanStockDividend (股利政策表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockDividend&data_id=2330&start_date=2019-01-01`
- **Description:** Dividend policy details.
- **Notes:** Data range: 2005-05-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-06-30",
      "stock_id": "2330",
      "year": "107年",
      "CashEarningsDistribution": 8.0,
      "CashExDividendTradingDate": "2019-06-24"
    }
  ]
  ```

#### TaiwanStockDividendResult (除權除息結果表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockDividendResult&data_id=2330&start_date=2019-01-01`
- **Description:** Results of ex-rights and ex-dividends.
- **Notes:** Data range: 2003-05-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-06-24",
      "stock_id": "2330",
      "before_price": 248.5,
      "after_price": 240.5,
      "stock_and_cache_dividend": 8.0
    }
  ]
  ```

#### TaiwanStockMonthRevenue (月營收表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockMonthRevenue&data_id=2330&start_date=2019-01-01`
- **Description:** Monthly revenue data.
- **Notes:** Data range: 2002-02-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-04-01",
      "stock_id": "2330",
      "country": "Taiwan",
      "revenue": 79721587000,
      "revenue_month": 3,
      "revenue_year": 2019
    }
  ]
  ```

#### TaiwanStockCapitalReductionReferencePrice (減資恢復買賣參考價格)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockCapitalReductionReferencePrice&data_id=2327&start_date=2010-01-01`
- **Description:** Reference prices after capital reduction.
- **Notes:** Data range: 2011-01-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2013-09-18",
      "stock_id": "2327",
      "PostReductionReferencePrice": 10.28,
      "ReasonforCapitalReduction": "Cash refund"
    }
  ]
  ```

#### TaiwanStockMarketValue (台灣股價市值表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockMarketValue&data_id=2330&start_date=2023-01-01&end_date=2024-01-01`
- **Description:** Market capitalization data.
- **Notes:** Data range: 2004-01-01 to now. Updated Mon-Fri at 23:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2023-01-03",
      "stock_id": "2330",
      "market_value": 1.174646e+13
    }
  ]
  ```

#### TaiwanStockDelisting (台灣股票下市櫃表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockDelisting`
- **Description:** List of delisted stocks.
- **Notes:** Data range: 2001-01-01 to now. Updated Mon-Fri at 23:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2005-10-04",
      "stock_id": "1204",
      "stock_name": "津津"
    }
  ]
  ```

#### TaiwanStockMarketValueWeight (台股市值比重表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockMarketValueWeight&data_id=2330&start_date=2024-01-01&end_date=2025-01-01`
- **Description:** Market cap weighting rankings.
- **Notes:** Data range: 2024-10-30 to now. Updated monthly at 23:45 on specific days.
- **Response Example:**
  ```json
  [
    {
      "rank": 1,
      "stock_id": "2330",
      "stock_name": "台積電",
      "weight_per": 36.8397,
      "date": "2024-10-30",
      "type": "twse"
    }
  ]
  ```

#### TaiwanStockSplitPrice (台股分割後參考價)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockSplitPrice`
- **Description:** Reference prices after stock splits.
- **Notes:** Updated Mon-Fri at 18:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2024-12-11",
      "stock_id": "00632R",
      "type": "反分割",
      "before_price": 3.28,
      "after_price": 22.96
    }
  ]
  ```

#### TaiwanStockParValueChange (台灣股票變更面額恢復買賣參考價格)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockParValueChange&start_date=2020-01-01`
- **Description:** Reference prices after par value changes.
- **Notes:** Data range: 2020-01-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-08-17",
      "stock_id": "8070",
      "stock_name": "長華",
      "before_close": 190.0,
      "after_ref_close": 19.0
    }
  ]
  ```

---

### Derivative (衍生性金融商品)

#### TaiwanFutOptDailyInfo (期貨、選擇權日成交資訊總覽)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFutOptDailyInfo`
- **Description:** Overview of daily transaction information for futures and options.
- **Response Example:**
  ```json
  [
    {
      "code": "AAA",
      "type": "TaiwanOptionDaily",
      "name": "南亞1000股選擇權"
    }
  ]
  ```

#### TaiwanFuturesDaily (期貨日成交資訊)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesDaily&data_id=TX&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Daily transaction data for futures.
- **Notes:** Data range: 1998-07-01 to now. Updated Mon-Fri at 16:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-01",
      "futures_id": "TX",
      "contract_date": "202004",
      "open": 9588.0,
      "close": 9552.0,
      "volume": 116273.0,
      "trading_session": "position"
    }
  ]
  ```

#### TaiwanOptionDaily (選擇權日成交資訊)

- **Request:**
`GET /api/v4/data?dataset=TaiwanOptionDaily&data_id=TXO&start_date=2020-04-01&end_date=2020-04-02`
- **Description:** Daily transaction data for options.
- **Notes:** Data range: 2001-12-01 to now. Updated Mon-Fri at 16:30.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-01",
      "option_id": "TXO",
      "contract_date": "202004W1",
      "strike_price": 8300.0,
      "call_put": "put",
      "open": 0.1,
      "close": 0.1,
      "volume": 325.0
    }
  ]
  ```

#### TaiwanFuturesTick (期貨交易明細表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesTick&data_id=MTX&start_date=2020-04-01`
- **Description:** Tick-by-tick futures transaction data.
- **Notes:** Single request returns one day. Data range: 2011-01-03 to now. Updated Mon-Fri at 06:00.
- **Response Example:**
  ```json
  [
    {
      "contract_date": "202004",
      "date": "2020-04-01 00:00:01",
      "futures_id": "MTX",
      "price": 9641.0,
      "volume": 2
    }
  ]
  ```

#### TaiwanOptionTick (選擇權交易明細表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanOptionTick&data_id=OCO&start_date=2019-09-05`
- **Description:** Tick-by-tick options transaction data.
- **Notes:** Single request returns one day. Data range: 2011-01-03 to now. Updated Mon-Fri at 06:00.
- **Response Example:**
  ```json
  [
    {
      "ExercisePrice": 20.5,
      "PutCall": "P",
      "contract_date": "202004",
      "date": "2020-04-01 10:26:58",
      "option_id": "OCO",
      "price": 0.29,
      "volume": 1
    }
  ]
  ```

#### TaiwanFuturesInstitutionalInvestors (期貨三大法人買賣)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesInstitutionalInvestors&data_id=TX&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Futures buy/sell data by institutional investors.
- **Notes:** Data range: 2018-06-05 to now. Updated Mon-Fri at 18:00.
- **Response Example:**
  ```json
  [
    {
      "name": "TX",
      "date": "2020-04-01",
      "institutional_investors": "自營商",
      "long_deal_volume": 15050,
      "short_deal_volume": 15325
    }
  ]
  ```

#### TaiwanOptionInstitutionalInvestors (選擇權三大法人買賣)

- **Request:**
`GET /api/v4/data?dataset=TaiwanOptionInstitutionalInvestors&data_id=TXO&start_date=2020-04-01&end_date=2020-04-12`
- **Description:** Options buy/sell data by institutional investors.
- **Notes:** Data range: 2018-06-05 to now. Updated Mon-Fri at 16:00.
- **Response Example:**
  ```json
  [
    {
      "name": "TXO",
      "date": "2020-04-01",
      "call_put": "買權",
      "institutional_investors": "自營商",
      "long_deal_volume": 139973,
      "short_deal_volume": 163094
    }
  ]
  ```

#### TaiwanFuturesInstitutionalInvestorsAfterHours (期貨夜盤三大法人買賣)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesInstitutionalInvestorsAfterHours&data_id=TX&start_date=2021-10-12&end_date=2024-04-12`
- **Description:** After-hours futures buy/sell data by institutional investors.
- **Notes:** Data range: 2021-10-12 to now. Updated Mon-Sat at 05:00.
- **Response Example:**
  ```json
  [
    {
      "futures_id": "TX",
      "date": "2021-10-12",
      "institutional_investors": "自營商",
      "long_deal_volume": 1690,
      "short_deal_volume": 1516
    }
  ]
  ```

#### TaiwanOptionInstitutionalInvestorsAfterHours (選擇權夜盤三大法人買賣)

- **Request:**
`GET /api/v4/data?dataset=TaiwanOptionInstitutionalInvestorsAfterHours&data_id=TXO&start_date=2021-10-12&end_date=2024-04-12`
- **Description:** After-hours options buy/sell data by institutional investors.
- **Notes:** Data range: 2021-10-12 to now. Updated Mon-Sat at 05:00.
- **Response Example:**
  ```json
  [
    {
      "option_id": "TXO",
      "date": "2021-10-12",
      "call_put": "CALL",
      "institutional_investors": "自營商",
      "long_deal_volume": 14018,
      "short_deal_volume": 14478
    }
  ]
  ```

#### TaiwanFuturesDealerTradingVolumeDaily (期貨各卷商每日交易)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesDealerTradingVolumeDaily&data_id=TX&start_date=2020-07-01&end_date=2020-10-02`
- **Description:** Daily transaction volume for futures by broker.
- **Notes:** Data range: 2021-04-01 to now. Updated Mon-Fri at 19:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-07-01",
      "dealer_code": "F001000",
      "dealer_name": "國泰期貨",
      "futures_id": "TX",
      "volume": 1789,
      "is_after_hour": false
    }
  ]
  ```

#### TaiwanOptionDealerTradingVolumeDaily (選擇權各卷商每日交易)

- **Request:**
`GET /api/v4/data?dataset=TaiwanOptionDealerTradingVolumeDaily&data_id=TXO&start_date=2020-07-01&end_date=2020-10-02`
- **Description:** Daily transaction volume for options by broker.
- **Notes:** Data range: 2021-04-01 to now. Updated Mon-Fri at 18:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-07-01",
      "dealer_code": "F001000",
      "dealer_name": "國泰期貨",
      "option_id": "TXO",
      "volume": 17478,
      "is_after_hour": false
    }
  ]
  ```

#### TaiwanFuturesOpenInterestLargeTraders (期貨大額交易人未沖銷部位)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesOpenInterestLargeTraders&data_id=TJF&start_date=2024-09-01&end_date=2024-09-02`
- **Description:** Open interest data for large traders in futures.
- **Notes:** Data range: 1998-07-01 to now. Updated Mon-Fri at 16:30.
- **Response Example:**
  ```json
  [
    {
      "name": "東證期貨",
      "contract_type": "202409",
      "market_open_interest": 125,
      "date": "2024-09-02",
      "futures_id": "TJF"
    }
  ]
  ```

#### TaiwanOptionOpenInterestLargeTraders (選擇權大額交易人未沖銷部位)

- **Request:**
`GET /api/v4/data?dataset=TaiwanOptionOpenInterestLargeTraders&data_id=CA&start_date=2024-09-01&end_date=2024-09-02`
- **Description:** Open interest data for large traders in options.
- **Notes:** Data range: 1998-07-01 to now. Updated Mon-Fri at 16:30.
- **Response Example:**
  ```json
  [
    {
      "contract_type": "202409",
      "market_open_interest": 0,
      "date": "2024-09-02",
      "put_call": "call",
      "name": "南亞",
      "option_id": "CA"
    }
  ]
  ```

#### TaiwanFuturesSpreadTrading (期貨價差行情表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesSpreadTrading&data_id=TX&start_date=2024-01-01&end_date=2024-12-31`
- **Description:** Spread trading data for futures.
- **Notes:** Data range: 2007-10-08 to now. Updated every 3 hours on Mon-Fri.
- **Response Example:**
  ```json
  [
    {
      "date": "2024-01-02",
      "futures_id": "TX",
      "contract_date": "202401/202402",
      "open": -85.0,
      "close": -78.0,
      "trading_session": "position"
    }
  ]
  ```

#### TaiwanFuturesFinalSettlementPrice (期貨最後結算價)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFuturesFinalSettlementPrice&data_id=TX&start_date=2024-01-01&end_date=2024-12-31`
- **Description:** Final settlement prices for futures.
- **Notes:** Data range: 1998-01-01 to now. Updated every 3 hours on Mon-Fri.
- **Response Example:**
  ```json
  [
    {
      "date": "2024-01-17",
      "contract_month": "202401",
      "futures_id": "TX",
      "settlement_price": 17881.0
    }
  ]
  ```

#### TaiwanOptionFinalSettlementPrice (選擇權最後結算價)

- **Request:**
`GET /api/v4/data?dataset=TaiwanOptionFinalSettlementPrice&data_id=TXO&start_date=2024-01-01&end_date=2024-12-31`
- **Description:** Final settlement prices for options.
- **Notes:** Data range: 2001-01-01 to now. Updated every 3 hours on Mon-Fri.
- **Response Example:**
  ```json
  [
    {
      "date": "2024-01-17",
      "contract_month": "202401",
      "option_id": "TXO",
      "settlement_price": 17881.0
    }
  ]
  ```

---

### Real-Time (即時資料)

#### taiwan_stock_tick_snapshot (台股即時資訊)

- **Request:**
`GET /api/v4/taiwan_stock_tick_snapshot?data_id=2330`
- **Description:** Real-time stock tick snapshots.
- **Notes:** Updated approximately every 10 seconds.
- **Response Example:**
  ```json
  [
    {
      "close": 610.0,
      "high": 614.0,
      "low": 608.0,
      "volume": 1,
      "date": "2021-12-08 10:31:23.098000",
      "stock_id": "2330"
    }
  ]
  ```

#### TaiwanFutOptTickInfo (期貨、選擇權即時報價總覽)

- **Request:**
`GET /api/v4/data?dataset=TaiwanFutOptTickInfo`
- **Description:** Real-time overview for futures and options.
- **Notes:** Currently supports TAIEX futures and options.
- **Response Example:**
  ```json
  [
    {
      "code": "CAO00675R3",
      "callput": "賣權",
      "date": "2023/06",
      "name": "南亞股票選擇權",
      "expire_price": 67.5
    }
  ]
  ```

#### taiwan_futures_snapshot (台股期貨即時資訊)

- **Request:**
`GET /api/v4/taiwan_futures_snapshot?data_id=TXF`
- **Description:** Real-time futures snapshots.
- **Notes:** Updated approximately every 30 seconds.
- **Response Example:**
  ```json
  [
    {
      "close": 16762.0,
      "volume": 1,
      "date": "2023-06-03 04:59:59.243",
      "futures_id": "TXFR1"
    }
  ]
  ```

#### taiwan_options_snapshot (台股選擇權即時資訊)

- **Request:**
`GET /api/v4/taiwan_options_snapshot?data_id=TXO`
- **Description:** Real-time options snapshots.
- **Notes:** Updated approximately every 30 seconds.
- **Response Example:**
  ```json
  [
    {
      "close": 46.0,
      "volume": 17,
      "date": "2023-06-02 13:07:35.299",
      "options_id": "TXO14300T3"
    }
  ]
  ```

---

### Convertible Bond (可轉換公司債)

#### TaiwanStockConvertibleBondInfo (可轉債總覽)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockConvertibleBondInfo`
- **Description:** Overview of convertible bonds.
- **Response Example:**
  ```json
  [
    {
      "cb_id": "12101",
      "cb_name": "大成一",
      "InitialDateOfConversion": "2007-10-22",
      "DueDateOfConversion": "2012-09-11",
      "IssuanceAmount": 1000000000
    }
  ]
  ```

#### TaiwanStockConvertibleBondDaily (可轉債日成交資訊)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockConvertibleBondDaily&data_id=15131&start_date=2020-04-01&end_date=2020-04-10`
- **Description:** Daily transaction data for convertible bonds.
- **Response Example:**
  ```json
  [
    {
      "cb_id": "15131",
      "cb_name": "中興電一",
      "close": 104.0,
      "unit": 116,
      "date": "2020-04-01"
    }
  ]
  ```

#### TaiwanStockConvertibleBondInstitutionalInvestors (可轉債三大法人日交易資訊)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockConvertibleBondInstitutionalInvestors&data_id=15131&start_date=2020-04-01&end_date=2020-04-10`
- **Description:** Daily buy/sell data by institutional investors for convertible bonds.
- **Response Example:**
  ```json
  [
    {
      "Foreign_Investor_Overbuy": 0,
      "Investment_Trust_Overbuy": 0,
      "Dealer_self_Overbuy": 0,
      "Total_Overbuy": 0,
      "cb_id": "14361",
      "date": "2020-04-06"
    }
  ]
  ```

#### TaiwanStockConvertibleBondDailyOverview (可轉債每日總覽資訊)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockConvertibleBondDailyOverview&data_id=15131&start_date=2020-04-01&end_date=2020-04-10`
- **Description:** Comprehensive daily overview for convertible bonds.
- **Response Example:**
  ```json
  [
    {
      "cb_id": "15131",
      "cb_name": "中興電一",
      "date": "2020-04-01",
      "ConversionPrice": 27.7,
      "IssuanceAmount": 1.5e+09
    }
  ]
  ```

---

### Others (其他)

#### TaiwanStockNews (相關新聞表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockNews&data_id=2330&start_date=2020-04-01`
- **Description:** News related to specific Taiwan stocks.
- **Notes:** Single request returns one day.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-04-01 00:00:00",
      "stock_id": "2330",
      "source": "Yahoo奇摩新聞",
      "title": "..."
    }
  ]
  ```

#### TaiwanBusinessIndicator (台灣每月景氣對策信號表)

- **Request:**
`GET /api/v4/data?dataset=TaiwanBusinessIndicator&start_date=2024-04-01&end_date=2025-01-01`
- **Description:** Monthly business indicators for Taiwan.
- **Notes:** Data range: 1982-01-01 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2024-01-01",
      "leading": 92.32,
      "monitoring": 27.0,
      "monitoring_color": "G"
    }
  ]
  ```

#### TaiwanStockIndustryChain (個體公司所屬產業鏈)

- **Request:**
`GET /api/v4/data?dataset=TaiwanStockIndustryChain`
- **Description:** Industry chain information for individual companies.
- **Response Example:**
  ```json
  [
    {
      "stock_id": "1218",
      "industry": "食品",
      "sub_industry": "加工食品",
      "date": "2025-03-30"
    }
  ]
  ```

---

## 🇯🇵 Japan Market (日本市場)

#### JapanStockInfo (日本股票清單列表)

- **Request:**
`GET /api/v4/data?dataset=JapanStockInfo`
- **Description:** List of all Japanese stocks with names, codes, and sectors.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-01-14",
      "stock_id": "1301.T",
      "Exchange": "XTKS",
      "Sector": "Food Products",
      "stock_name": "Kyokuyo Co. Ltd."
    }
  ]
  ```

#### JapanStockPrice (日本股價資料表)

- **Request:**
`GET /api/v4/data?dataset=JapanStockPrice&data_id=7203.T&start_date=2020-06-16&end_date=2021-06-16`
- **Description:** Daily transaction information for Japanese stocks.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-06-16",
      "stock_id": "7203.T",
      "Adj_Close": 1347.98,
      "Close": 1404.2,
      "Volume": 36452000
    }
  ]
  ```

---

## 🇪🇺 Europe Market (歐洲市場)

#### EuropeStockInfo (歐洲股票清單列表)

- **Request:**
`GET /api/v4/data?dataset=EuropeStockInfo`
- **Description:** List of all European stocks with names, codes, and markets.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-01-14",
      "stock_id": "2CRSI.PA",
      "Market": "Euronext Paris",
      "stock_name": "2CRSI"
    }
  ]
  ```

#### EuropeStockPrice (歐洲股價資料表)

- **Request:**
`GET /api/v4/data?dataset=EuropeStockPrice&data_id=AALB.AS&start_date=2020-06-16&end_date=2021-06-16`
- **Description:** Daily transaction information for European stocks.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-06-16",
      "stock_id": "AALB.AS",
      "Adj_Close": 26.82,
      "Close": 28.37,
      "Volume": 603839
    }
  ]
  ```

---

## 🇺🇸 US Market (美國市場)

#### USStockInfo (美國股票清單列表)

- **Request:**
`GET /api/v4/data?dataset=USStockInfo`
- **Description:** List of all US stocks with names, codes, and sectors.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-01-10",
      "stock_id": "A",
      "Country": "United States",
      "IPOYear": "1999",
      "stock_name": "Agilent Technologies, Inc."
    }
  ]
  ```

#### USStockPriceMinute (美國股價分 K 資料表)

- **Request:**
`GET /api/v4/data?dataset=USStockPriceMinute&data_id=^DJI&start_date=2022-06-16`
- **Description:** 1-minute K-bar data for US stocks.
- **Notes:** Updated daily at 08:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2022-06-16 13:31:00",
      "stock_id": "^DJI",
      "close": 30082.5,
      "volume": 1686944
    }
  ]
  ```

#### USStockPrice (美國股價資料表)

- **Request:**
`GET /api/v4/data?dataset=USStockPrice&data_id=^DJI&start_date=2020-06-16&end_date=2021-06-16`
- **Description:** Daily transaction information for US stocks.
- **Notes:** Updated daily at 08:00.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-06-16",
      "stock_id": "^DJI",
      "Close": 26290.0,
      "Volume": 489500000
    }
  ]
  ```

---

## 🇬🇧 UK Market (英國市場)

#### UKStockInfo (英國股票清單列表)

- **Request:**
`GET /api/v4/data?dataset=UKStockInfo`
- **Description:** List of all UK stocks with names and codes.
- **Response Example:**
  ```json
  [
    {
      "date": "2019-01-31",
      "stock_id": "01IC.L",
      "Country": "USD",
      "stock_name": "QUEBEC FRN20"
    }
  ]
  ```

#### UKStockPrice (英國股價資料表)

- **Request:**
`GET /api/v4/data?dataset=UKStockPrice&data_id=BP.L&start_date=2020-06-16&end_date=2021-06-16`
- **Description:** Daily transaction information for UK stocks.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-06-16",
      "stock_id": "BP.L",
      "Adj_Close": 290.26,
      "Close": 321.65,
      "Volume": 55470516
    }
  ]
  ```

---

## 📚 Global Indicators & Resources (其他資源)

#### CnnFearGreedIndex (恐懼與貪婪指數)

- **Request:**
`GET /api/v4/data?dataset=CnnFearGreedIndex&start_date=2021-01-01&end_date=2021-01-10`
- **Description:** CNN Fear & Greed Index data.
- **Notes:** Data range: 2011-01-03 to now.
- **Response Example:**
  ```json
  [
    {
      "date": "2021-01-04",
      "fear_greed": 53,
      "fear_greed_emotion": "neutral"
    }
  ]
  ```

#### GovernmentBondsYield (美國國債收益率)

- **Request:**
`GET /api/v4/data?dataset=GovernmentBondsYield&data_id=United States 1-Month&start_date=2020-01-01`
- **Description:** Yield data for various US government bonds.
- **Notes:** `data_id` can be `United States 1-Month`, `United States 10-Year`, etc.
- **Response Example:**
  ```json
  [
    {
      "date": "2020-01-02",
      "name": "United States 1-Month",
      "value": 1.53
    }
  ]
  ```

#### GoldPrice (黃金價格表)

- **Request:**
`GET /api/v4/data?dataset=GoldPrice&start_date=2020-01-01&end_date=2020-01-02`
- **Description:** Gold price data.
- **Response Example:**
  ```json
  [
    {
      "Price": 1517.2,
      "date": "2020-01-01 00:00:01"
    }
  ]
  ```

#### CrudeOilPrices (原油資料表)

- **Request:**
`GET /api/v4/data?dataset=CrudeOilPrices&data_id=WTI&start_date=2020-01-01&end_date=2020-01-08`
- **Description:** Crude oil price data (Brent or WTI).
- **Response Example:**
  ```json
  [
    {
      "date": "2020-01-02",
      "name": "WTI",
      "price": 61.17
    }
  ]
  ```

#### InterestRate (央行利率)

- **Request:**
`GET /api/v4/data?dataset=InterestRate&data_id=FED&start_date=1982-01-01`
- **Description:** Central bank interest rates for various countries.
- **Notes:** `data_id` can be `BOE`, `RBA`, `FED`, `PBOC`, `ECB`, `BOJ`, etc.
- **Response Example:**
  ```json
  [
    {
      "country": "FED",
      "date": "1982-09-27",
      "full_country_name": "Federal Reserve",
      "interest_rate": 10.25
    }
  ]
  ```

#### TaiwanExchangeRate (外幣對台幣匯率)

- **Request:**
`GET /api/v4/data?dataset=TaiwanExchangeRate&data_id=USD&start_date=2006-01-01`
- **Description:** Exchange rates for various currencies against TWD.
- **Notes:** `data_id` can be `USD`, `JPY`, `EUR`, `CNY`, etc.
- **Response Example:**
  ```json
  [
    {
      "date": "2006-01-02",
      "currency": "USD",
      "cash_buy": 32.47,
      "cash_sell": 33.005,
      "spot_buy": -99.0,
      "spot_sell": -99.0
    }
  ]
  ```


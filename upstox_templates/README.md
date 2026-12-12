# Upstox response templates (reference stock: HDFC Bank)

Documented HTTP 200 response shapes for the data the screener needs, with request URLs filled in for HDFC Bank
(`HDFCBANK`, ISIN `INE040A01034`, instrument key `NSE_EQ|INE040A01034`).

**The 200 bodies are Upstox's documentation examples (other companies/instruments). Field names and types are real;
the numbers are not HDFC Bank data.** Replace them by a live call once an access token is available.

## Mapping to the flow diagram (Eraser: "Trading Project Flow Diagram")

| Flow box | Upstox call | Template |
|---|---|---|
| Fetch fundamentals of all 750 stocks: Income statement | `GET /v2/fundamentals/:isin/income-statement?time_period=quarterly` | `01_income_statement_quarterly.json` |
| ... Competitors | `GET /v2/fundamentals/:isin/competitors` | `02_competitors.json` |
| ... Key ratios (PE, PB etc.) | `GET /v2/fundamentals/:isin/key-ratios` | `03_key_ratios.json` |
| ... Balance sheet | `GET /v2/fundamentals/:isin/balance-sheet` | `07_balance_sheet.json` |
| ... Cash flow | `GET /v2/fundamentals/:isin/cash-flow` | `08_cash_flow.json` |
| ... Corporate actions | `GET /v2/fundamentals/:isin/corporate-actions` | `09_corporate_actions.json` |
| Fetch OHLC + volume (candles) | `GET /v3/historical-candle/:instrument_key/days/1/:to/:from` | `05_historical_candles_stock_daily.json` |
| Fetch index prices (NIFTY) | same call, index key | `06_historical_candles_index_daily.json` |

Extras: `04_company_profile.json` (Upstox sector label). `00_instrument_keys.json` holds real keys from Upstox's NSE
instrument master (HDFC Bank, `NIFTY TOTAL MKT`, `Nifty 50`, `Nifty 500`).

## Mapping to the screening steps (as drawn)

| Step | Computation | Data |
|---|---|---|
| 1. PAT margin filter | latest-quarter PAT vs PAT over the last 1 year | `01_` (`net_profit`, `revenue`) |
| 2. Compare with NIFTY returns, 6M / 1Y | `close[t] / close[t-6M or 1Y] - 1` for stock and index | `05_`, `06_` |
| 3. Current price > 100 DMA | mean of last 100 daily closes | `05_` |
| 4. Peer analysis (sector + sub-sector) | stock % return >= median % return of peers | `02_` for Upstox peers, plus `05_` for each peer; or the NSE tier peer sets in `data/nifty750_with_industry_tiers_2026-12-08.csv` |

Local indicators in the diagram (20/50/100 DMA/SMA/EMA, Bollinger Bands, RSI, 52-week high/low, price return) are all
computed from the daily candles; no extra API is needed.

## Differences between the diagram and the meeting notes (to confirm)
- **Step 1:** the diagram checks latest-quarter PAT against the last 1 year; the meeting notes say PAT margin (PAT / total income) at its all-time high.
- **Step 2:** the diagram compares 6M and 1Y returns with NIFTY; the notes mention the 1Y return only.
- **Step 4:** the diagram tests the stock's % price return against the peer median; the notes test PAT margin against the industry average. These need different data (peer candles vs peer income statements).
- **Order:** the diagram runs the PAT margin filter first, the notes list it second.
- **Benchmark:** the diagram says NIFTY; the universe index is `NIFTY TOTAL MKT` (750 stocks), `Nifty 50` is the other candidate.

## Things to verify on the first live call
- Quarterly `revenue` equals total income (incl. other income), so `net_profit / revenue` matches PAT / total income. For HDFC Bank, check what "revenue" means for a bank.
- How many quarters of history the income statement returns.
- Balance sheet and cash flow are documented as yearly only.
- Whether candles are adjusted for splits and bonuses (use `09_corporate_actions.json` ex-dates to test).
- How many competitors the Competitors call returns, and how they compare with the NSE Basic Industry peer set.
- Which token type the Fundamentals endpoints accept.

Sources: https://upstox.com/developer/api-documentation/ (Fundamentals and Historical Candle Data V3 pages),
https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz

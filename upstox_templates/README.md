# Upstox response templates (reference stock: HDFC Bank)

Documented HTTP 200 response shapes for the data the screener needs, with request URLs filled in for HDFC Bank
(`HDFCBANK`, ISIN `INE040A01034`, instrument key `NSE_EQ|INE040A01034`).

**The 200 bodies are Upstox's documentation examples (other companies/instruments). Field names and types are real;
the numbers are not HDFC Bank data.** Replace them by a live call once an access token is available.

## What each entry-filter needs

| # | Entry criterion | Upstox call | Template file | Computation |
|---|---|---|---|---|
| 1 | PAT margin at all-time high (latest quarter) | Income Statement, `time_period=quarterly` | `01_income_statement_quarterly.json` | `net_profit / revenue` per quarter; latest quarter vs max of history |
| 2 | PAT margin above industry average | Competitors, then Income Statement per competitor | `02_competitors.json`, `01_...` | average of competitors' latest-quarter margin; compare |
| 3 | 1-year price return above Nifty | Historical Candle V3, stock and index | `05_...stock_daily.json`, `06_...index_daily.json` | `close[t] / close[t-1y] - 1` for both; stock > index |
| 4 | CMP above 100 DMA | Historical Candle V3, stock | `05_...stock_daily.json` | mean of last 100 daily closes; close > that |

Extras: `03_key_ratios.json` (sector benchmark for P/E, P/B, ROA, ROE, ROCE, EV/EBITDA; no PAT margin) and
`04_company_profile.json` (Upstox sector label). `00_instrument_keys.json` holds real keys from Upstox's NSE
instrument master (HDFC Bank, `NIFTY TOTAL MKT`, `Nifty 50`, `Nifty 500`).

## Things to verify on the first live call
- Quarterly `revenue` equals total income (incl. other income), so `net_profit / revenue` matches the client's PAT / total income. For HDFC Bank, check what "revenue" means for a bank.
- How many quarters of history the income statement returns (limits the all-time-high lookback).
- Whether candles are adjusted for splits and bonuses.
- How many competitors the Competitors call returns, and how they compare with the NSE Basic Industry peer set in `data/nifty750_with_industry_tiers_2026-12-08.csv`.
- Which token type the Fundamentals endpoints accept.

Sources: https://upstox.com/developer/api-documentation/ (Fundamentals and Historical Candle Data V3 pages),
https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz

"""4-step screener. Run: python3 screener/run_screener.py

Step 1  Latest-quarter PAT margin is positive and at an all-time high
        (higher than every earlier quarter in our data: 3 to 7 quarters per stock)
Step 2  1-year price return beats the average of all Nifty 750 stocks (equal-weighted)
Step 3  Latest close is above the 100-day moving average
Step 4  1-year return beats the industry average (equal-weighted)

Writes passed_stocks.csv, failed_stocks.csv and industry_performance.csv into screener/.
"""
import csv
import os
from collections import Counter, defaultdict
from statistics import mean, median

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
UNIVERSE = os.path.join(ROOT, "data", "nifty750_with_industry_tiers_2026-12-08.csv")
PRICES = os.path.join(ROOT, "merged", "nifty750_prices.csv")
FUNDAMENTALS = os.path.join(ROOT, "merged", "nifty750_fundamentals.csv")
OUT = os.path.join(ROOT, "screener")

INDEX = "NIFTY500"
LATEST = "2026-09-30"
MIN_EARLIER_QUARTERS = 3       # fewer than this and "all-time high" means nothing
YEAR_START_BY = "2025-12-12"   # price history must start by this date for a 1-year return
SIX_MONTHS_AGO = "2026-06-09"
DMA_DAYS = 100
MIN_STOCKS = 6                 # smaller industries are compared with their sector average

STEPS = {1: "Step 1: PAT margin", 2: "Step 2: Return vs 750 average", 3: "Step 3: 100 DMA", 4: "Step 4: Industry average"}

universe = [r for r in csv.DictReader(open(UNIVERSE, encoding="utf-8")) if not r["Symbol"].startswith("DUMMY")]

closes = defaultdict(list)     # symbol -> [(date, close)], blank closes skipped
for r in csv.DictReader(open(PRICES, encoding="utf-8")):
    if r["close"]:
        closes[r["symbol"]].append((r["date"], float(r["close"])))
for series in closes.values():
    series.sort()

pat = defaultdict(dict)        # symbol -> {quarter_end: PAT, Rs crore}
margin = defaultdict(dict)     # symbol -> {quarter_end: PAT margin %}
for r in csv.DictReader(open(FUNDAMENTALS, encoding="utf-8")):
    if r["pat_cr"]:
        pat[r["symbol"]][r["quarter_end"]] = float(r["pat_cr"])
    if r["pat_margin_pct"]:
        margin[r["symbol"]][r["quarter_end"]] = float(r["pat_margin_pct"])

index = dict(closes[INDEX])


def index_close(date):
    """Nifty 500 close on the date, or the last one before it."""
    return index[max(d for d in index if d <= date)]


def returns(symbol, since):
    """(stock %, Nifty %) from the first close on/after `since` to the latest close."""
    series = closes.get(symbol, [])
    window = [p for p in series if p[0] >= since]
    if len(window) < 2:
        return None, None
    (d0, c0), (d1, c1) = window[0], window[-1]
    return 100 * (c1 / c0 - 1), 100 * (index_close(d1) / index_close(d0) - 1)


stats = {}
for u in universe:
    s = u["Symbol"]
    series = closes.get(s, [])
    full_year = bool(series) and series[0][0] <= YEAR_START_BY
    r1y, n1y = returns(s, "2025-12-10") if full_year else (None, None)
    r6m, n6m = returns(s, SIX_MONTHS_AGO) if series and series[0][0] <= SIX_MONTHS_AGO else (None, None)
    dma = sum(c for _, c in series[-DMA_DAYS:]) / DMA_DAYS if len(series) >= DMA_DAYS else None
    # a very large one-day move usually means a demerger or an unadjusted corporate action
    jumps = [d for (_, a), (d, b) in zip(series, series[1:]) if b / a < 0.65 or b / a > 1.6]
    stats[s] = dict(r1y=r1y, n1y=n1y, r6m=r6m, n6m=n6m, dma=dma,
                    last=series[-1][1] if series else None,
                    flag="check price jump on " + " ".join(jumps) if jumps else "")

groups = {lvl: defaultdict(list) for lvl in ("Industry", "Sector")}
for u in universe:
    for lvl in groups:
        groups[lvl][u[lvl]].append(u["Symbol"])


def average_return(symbols):
    """Equal-weighted: every stock with a 1-year return counts the same."""
    values = [stats[m]["r1y"] for m in symbols if stats[m]["r1y"] is not None]
    return (mean(values) if values else None), len(values)


def benchmark(u):
    """(group name, average 1-year return, stocks in the average) used for step 4."""
    avg, n = average_return(groups["Industry"][u["Industry"]])
    if n >= MIN_STOCKS:
        return "Industry: " + u["Industry"], avg, n
    avg, n = average_return(groups["Sector"][u["Sector"]])
    return "Sector: " + u["Sector"], avg, n


# step 2 benchmark: every stock with a full year of prices counts the same
market_avg, market_count = average_return([u["Symbol"] for u in universe])


def earlier_margins(s):
    return [v for d, v in margin.get(s, {}).items() if d < LATEST]


def step1(s):
    q = margin.get(s, {})
    earlier = earlier_margins(s)
    if LATEST not in q or len(earlier) < MIN_EARLIER_QUARTERS:
        return "no data: quarterly PAT margin missing"
    if q[LATEST] <= 0:
        return "latest quarter is a loss (margin %.2f%%)" % q[LATEST]
    if q[LATEST] <= max(earlier):
        return "latest PAT margin %.2f%% below all-time high %.2f%%" % (q[LATEST], max(earlier))


def step2(s):
    x = stats[s]
    if x["r1y"] is None:
        return "no data: less than 1 year of prices"
    if x["r1y"] <= market_avg:
        return "1Y return %.2f%% not above Nifty 750 average %.2f%%" % (x["r1y"], market_avg)


def step3(s):
    x = stats[s]
    if x["dma"] is None:
        return "no data: fewer than 100 days of prices"
    if x["last"] <= x["dma"]:
        return "close %.2f below 100 DMA %.2f" % (x["last"], x["dma"])


def step4(s, average, count):
    if count < 2:
        return "no data: no other stock to compare with"
    if stats[s]["r1y"] <= average:
        return "1Y return %.2f%% not above industry average %.2f%%" % (stats[s]["r1y"], average)


fmt = lambda v: "" if v is None else "%.2f" % v
passed, failed = [], []
for u in universe:
    s = u["Symbol"]
    x = stats[s]
    group, average, count = benchmark(u)
    q = margin.get(s, {})
    earlier = earlier_margins(s)
    row = {
        "symbol": s, "name": u["Company Name"], "isin": u["ISIN Code"],
        "sector": u["Sector"], "industry": u["Industry"], "basic_industry": u["Basic Industry"],
        "latest_pat_cr": fmt(pat.get(s, {}).get(LATEST)),
        "latest_pat_margin_pct": fmt(q.get(LATEST)),
        "previous_high_pat_margin_pct": fmt(max(earlier) if earlier else None),
        "quarters_compared": len(earlier) + (LATEST in q),
        "return_1y_pct": fmt(x["r1y"]), "avg_750_1y_pct": fmt(market_avg), "nifty_1y_pct": fmt(x["n1y"]),
        "return_6m_pct": fmt(x["r6m"]), "nifty_6m_pct": fmt(x["n6m"]),
        "close": fmt(x["last"]), "dma_100": fmt(x["dma"]),
        "benchmark_group": group, "benchmark_stocks": count, "industry_avg_1y_pct": fmt(average),
        "note": x["flag"],
    }
    # steps run in order; a stock is recorded at the first one it fails
    for number, check in ((1, step1), (2, step2), (3, step3), (4, lambda sym: step4(sym, average, count))):
        reason = check(s)
        if reason:
            failed.append(dict(failed_stage=STEPS[number], reason=reason, **row))
            break
    else:
        passed.append(row)

passed.sort(key=lambda r: -float(r["return_1y_pct"]))
failed.sort(key=lambda r: (r["failed_stage"], r["sector"], r["symbol"]))
columns = list(passed[0] if passed else failed[0])
for name, rows, cols in (("passed_stocks.csv", passed, columns),
                         ("failed_stocks.csv", failed, ["symbol", "name", "failed_stage", "reason"] +
                          [c for c in columns if c not in ("symbol", "name", "failed_stage", "reason")])):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

# industry performance table
nifty_1y = returns(INDEX, "2025-12-10")[0]
passed_symbols = {r["symbol"] for r in passed}
table = []
for industry, members in groups["Industry"].items():
    if not industry:
        continue
    rated = sorted((m for m in members if stats[m]["r1y"] is not None), key=lambda m: stats[m]["r1y"])
    if not rated:
        continue
    values = [stats[m]["r1y"] for m in rated]
    six = [stats[m]["r6m"] for m in members if stats[m]["r6m"] is not None]
    margins = [margin[m][LATEST] for m in members if LATEST in margin.get(m, {})]
    sector = next(u["Sector"] for u in universe if u["Industry"] == industry)
    table.append({
        "sector": sector, "industry": industry,
        "stocks": len(members), "stocks_with_1y_return": len(rated),
        "weighting": "equal-weighted",
        "avg_return_1y_pct": fmt(mean(values)), "median_return_1y_pct": fmt(median(values)),
        "avg_return_6m_pct": fmt(mean(six) if six else None),
        "nifty500_1y_pct": fmt(nifty_1y), "avg_minus_nifty_pct": fmt(mean(values) - nifty_1y),
        "stocks_beating_nifty": sum(v > nifty_1y for v in values),
        "median_pat_margin_pct": fmt(median(margins) if margins else None),
        "best_stock": rated[-1], "best_return_pct": fmt(values[-1]),
        "worst_stock": rated[0], "worst_return_pct": fmt(values[0]),
        "used_in_step4": "yes" if len(rated) >= MIN_STOCKS else "no, sector average used (fewer than %d stocks)" % MIN_STOCKS,
        "stocks_passed_screener": sum(m in passed_symbols for m in members),
    })
table.sort(key=lambda r: -float(r["avg_return_1y_pct"]))
with open(os.path.join(OUT, "industry_performance.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["rank"] + list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(dict(rank=i, **r) for i, r in enumerate(table, 1))

print("Nifty 750 average 1Y return %.2f%% (equal-weighted, %d stocks)" % (market_avg, market_count))
print("universe %d | passed %d | failed %d" % (len(universe), len(passed), len(failed)))
by_stage = Counter(r["failed_stage"] for r in failed)
nodata = Counter(r["failed_stage"] for r in failed if r["reason"].startswith("no data"))
left = len(universe)
for n in STEPS:
    k = STEPS[n]
    print("%-26s in %3d | failed %3d (of which no data %d) | through %3d" % (k, left, by_stage[k], nodata[k], left - by_stage[k]))
    left -= by_stage[k]

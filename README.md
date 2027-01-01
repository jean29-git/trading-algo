# trading-algo

I test trading ideas in Python, with costs, and write down what fails. Right now I'm watching a
2s10s flattener on US Treasuries.

Everything here is a backtest. Nothing has been traded.

## The rates trade: a 2s10s flattener

Sell the 2-year, buy the 10-year, same DV01. If the Fed keeps hiking, the 2-year rises more than the
10-year and the trade makes money. If the Fed stops early, the 2-year falls faster and it loses.

I checked the 13 hiking cycles since 1983, entering the day after the second hike:

![Flattener by cycle](results/flattener.png)

Over 6 months it made 52bp on average in the 6 long cycles and lost 35bp in the 7 short ones. Across
all 13 it made 5bp, with a margin of error of 18bp, after financing but before trading costs. That
isn't an edge. You have to be right that the Fed keeps going.

My view is that it does. I'd enter after the January 27, 2027 meeting if the Fed hikes, doesn't
hint at a pause, and 2s10s is below 35bp. Stop 25bp, target 40bp. The main risk is weak jobs data
that makes the Fed stop early, like in 1984 (-103bp).

[The full trade](docs/flattener.md)

## Five strategies

| Strategy | Backtest | Return / yr | Sharpe | Status |
|---|---|---|---|---|
| Trend following, 8 ETFs | 2008-2026 | 3.4% | 0.47 | Kept |
| Intraday mean reversion, 10 ETFs | 2016-2026 | -13.7% | -2.82 | Dropped |
| Short SPY volatility | 2006-2026 | -0.7% | -0.23 | Dropped |
| FX carry, momentum, value | 2006-2026 | -0.5% | -0.10 | Dropped |
| Long/short US stocks | 2006-2026 | -0.3% | -0.08 | Dropped |

After costs, Sharpe above T-bills. Returns for the four I dropped don't include interest on cash.
For those four, I set the rules and a 0.5 Sharpe minimum before running anything.

## Trend following

Hold an ETF if it's up over 12 months, otherwise T-bills. Sized by 1 / 60-day vol, rebalanced
on Fridays, 5bp costs, no leverage. SPY, EFA, EEM, TLT, IEF, GLD, DBC, UUP.

| 2008-2026 | Trend | 60/40 | Same ETFs, always held |
|---|---|---|---|
| Return / yr | 3.4% | 8.5% | 4.7% |
| Vol | 4.5% | 11.3% | 5.7% |
| Sharpe | 0.47 | 0.66 | 0.60 |
| Max drawdown | -7.7% | -31.4% | -12.5% |

![Trend following](results/trend_following.png)

It has a lower return and a lower Sharpe than 60/40. It loses less in a crash, but it costs you return.
It made 3.1% from September 2008 to the low on March 9, 2009 (60/40 lost 27.7%) and 1.4% from January
2022 to the low on October 12 (60/40 lost 20.6%).

I can't show that the timing has skill. Holding the same ETFs at a constant 65%, with no timing, gives
about the same return and a better Sharpe (0.60). [Eleven checks](docs/trend_following.md)

## What I dropped

**[Intraday mean reversion](docs/intraday.md).** Bought sharp dips, sold the bounce. There was no edge,
and trading five times a day cost 12% a year. I learned to look at turnover before anything else.

**[Short volatility](docs/short_volatility.md).** Sold straddles at 14.8 vol, realized 11.7. The spikes
and the spreads cost more than that. My VIX exit didn't help: by the time it triggers, vol has already
jumped.

**[FX](docs/fx.md).** Long two currencies, short two, against the dollar. Earned the carry, then lost
more than half of it on spot and the rest on costs. Carry pays until a crash: the worst month was
October 2008, short yen.

**[Long/short US stocks](docs/us_stocks.md).** Bought cheap, rising and profitable stocks, shorted the
opposite. It made 0.4% a year before costs, and costs were about 0.65%. Only profitability made money,
and not enough to carry the other two. Well-known signals aren't enough on their own.

## Run it

Python 3.9 or later.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python src/rates_data.py && python src/hiking_cycles.py   # flattener, 13 cycles
python src/flattener_trade.py                             # flattener on the latest curve
python src/data.py && python src/backtest.py              # trend following
python src/robustness.py                                  # its checks, about a minute
python src/vol_data.py && python src/vol_backtest.py      # short volatility
python src/stocks_data.py && python src/stocks_backtest.py   # US stocks

for t in tests/*.py; do python $t; done                   # all tests
```

These download fresh data, so your numbers will be slightly different from mine. Trend following above
stops on November 10, 2026. Run to December 31, it's 3.3% a year with a Sharpe of 0.45.

`src/rebalance.py` turns the trend weights into orders for an Alpaca paper account. I haven't sent any.
Intraday needs a free Alpaca key (see `.env.example`), and FX needs two
files [saved by hand](docs/fx.md#data).

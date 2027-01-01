"""Settings for every strategy, in one place."""

# ---------------------------------------------------------------------------
# Trend following. Standard values, chosen once before seeing any results.
# ---------------------------------------------------------------------------

UNIVERSE = {
    "SPY": "US equities (S&P 500)",
    "EFA": "Developed ex-US equities (Europe, Japan)",
    "EEM": "Emerging market equities",
    "TLT": "Long US Treasuries (20y+)",
    "IEF": "Intermediate US Treasuries (7-10y)",
    "GLD": "Gold",
    "DBC": "Broad commodities basket (energy, metals, ags)",
    "UUP": "US dollar index (long USD vs EUR, JPY, GBP...)",
}
CASH_TICKER = "BIL"   # 1-3 month T-bills: where money goes when an ETF is switched off

LOOKBACK_DAYS = 252   # trend signal: return over the past 12 months
VOL_DAYS = 60         # volatility window, about 3 months
REBALANCE_DAY = 4     # trade once a week, at Friday's close (Mon=0 ... Fri=4)
COST_BPS = 5          # spread + slippage per dollar traded. SPY costs less, DBC and UUP more


# ---------------------------------------------------------------------------
# Intraday mean reversion. Rules: docs/intraday.md
# ---------------------------------------------------------------------------

INTRADAY_UNIVERSE = {    # the 10 most liquid US ETFs, for the tightest spreads
    "SPY": "S&P 500",
    "QQQ": "Nasdaq 100 (large-cap tech)",
    "IWM": "Russell 2000 (US small caps)",
    "DIA": "Dow Jones 30",
    "XLF": "US financials sector",
    "XLE": "US energy sector",
    "XLK": "US technology sector",
    "TLT": "Long US Treasuries (20y+)",
    "GLD": "Gold",
    "EEM": "Emerging market equities",
}

INTRADAY_START_DATE = "2016-01-01"  # Alpaca's stock history begins in 2016
INTRADAY_BAR_MINUTES = 15           # 26 bars in a full trading day

INTRADAY_MA_BARS = 20         # moving average and standard deviation over the last 20 bars
INTRADAY_ENTRY_SIGMA = 2.0    # buy when a bar closes 2 standard deviations below the average
INTRADAY_STOP_SIGMA = 1.0     # stop 1 standard deviation below the entry price
INTRADAY_REGIME_DAYS = 200    # only trade an ETF whose last daily close is above its 200-day average

INTRADAY_RISK_PER_TRADE = 0.005  # hitting the stop loses 0.5% of capital
INTRADAY_MAX_POSITION = 0.25     # never more than 25% of capital in one ETF
INTRADAY_COST_BPS = 2            # per side. Stress test at double


# ---------------------------------------------------------------------------
# Short SPY volatility. Rules: docs/short_volatility.md
# ---------------------------------------------------------------------------

VOL_CRASH_MOVE = -0.20        # crash scenario: SPY -20% instantly...
VOL_CRASH_VOL_MULT = 3.0      # ...and implied vol x3...
VOL_CRASH_VOL_CAP = 1.50      # ...capped at 150%
VOL_CRASH_LIMIT = 0.15        # size so that scenario loses at most 15% of capital

# Measured on real 2024-2026 option prices by src/check_real_options.py, before the backtest.
VOL_IV_SCALE = 0.837          # at-the-money SPY implied vol = 83.7% of the VIX
VOL_OPTION_HALF_SPREAD = 0.09 # $ per share per option, paid on every option trade
VOL_OPTION_HALF_SPREAD_STRESS = 0.18
VOL_HEDGE_COST_BPS = 1        # SPY share trades for the delta hedge


# ---------------------------------------------------------------------------
# FX: carry, momentum, value. Rules: docs/fx.md
# ---------------------------------------------------------------------------

FX_CURRENCIES = ["EUR", "GBP", "JPY", "AUD", "CAD"]  # each traded against USD
FX_START_DATE = "2006-04-01"     # first month with every data source available
FX_SPLIT_DATE = "2016-08-01"     # the pass bar needs a profit in both halves

FX_MOMENTUM_DAYS = 63            # 3-month spot return
FX_FAIR_VALUE_DAYS = 250         # rolling window of the price-vs-yields line (~1 year)
FX_FAIR_VALUE_MIN_DAYS = 200     # fewer valid days than this: no score
FX_YIELD_LAG_DAYS = 2            # pair each price with the yield from 2 days earlier
FX_MAX_STALE_DAYS = 5            # carry a missing yield forward this long at most

FX_PER_SIDE = 2                  # long the best 2, short the worst 2
FX_SIDE_WEIGHT = 0.50            # 50% of capital long, 50% short: no leverage
FX_VOL_DAYS = 60                 # volatility window for sizing
FX_DRIFT_LIMIT = 0.05            # resize a side if a position is 5% of capital off target

FX_COST_BPS = 2                  # per side, per dollar traded
FX_FINANCING = 0.005             # broker's markup per year on the size of open positions
FX_COST_BPS_STRESS = 4
FX_FINANCING_STRESS = 0.010


# ---------------------------------------------------------------------------
# Long/short US stocks. Rules: docs/us_stocks.md
# ---------------------------------------------------------------------------

STOCKS_SCORES = ["value", "momentum", "profitability"]   # a third of the capital each
STOCKS_START = "2006-04"
STOCKS_SPLIT = "2016-08"             # first month of the second half
STOCKS_END = "2026-10"
STOCKS_MIN_SHARPE = 0.5              # the pass bar
STOCKS_SIDE_WEIGHT = 0.50            # 50% of capital long, 50% short: no leverage

# Share of each side replaced every month. My estimates: the data doesn't show trading.
STOCKS_TURNOVER = {"value": 0.05, "momentum": 0.40, "profitability": 0.05}

STOCKS_COST_BPS = 10                 # per dollar traded
STOCKS_BORROW = 0.005                # yearly fee on the stocks we short
STOCKS_COST_BPS_STRESS = 20
STOCKS_BORROW_STRESS = 0.010

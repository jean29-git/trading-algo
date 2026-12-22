"""
Strategy settings, in one place so nothing is hidden inside the code.

The universe: 8 ETFs, each standing in for one macro asset class.
A trend-following fund trades futures on these markets; ETFs let us
do the same thing with a normal brokerage account.
"""

UNIVERSE = {
    # Equities
    "SPY": "US equities (S&P 500)",
    "EFA": "Developed ex-US equities (Europe, Japan)",
    "EEM": "Emerging market equities",
    # Rates / duration
    "TLT": "Long US Treasuries (20y+), a bet on falling long-end yields",
    "IEF": "Intermediate US Treasuries (7-10y)",
    # Real assets
    "GLD": "Gold",
    "DBC": "Broad commodities basket (energy, metals, ags)",
    # FX
    "UUP": "US dollar index (long USD vs EUR, JPY, GBP...)",
}

# Where idle cash sits: BIL holds 1-3 month US Treasury bills, so it earns
# roughly the Fed funds rate. Holding it (instead of plain cash) is also
# exactly what we will do live on Alpaca, so the backtest matches reality.
CASH_TICKER = "BIL"

# Backtest starts once every ETF has trading history (UUP launched Feb 2007).
START_DATE = "2007-03-01"

# ---------------------------------------------------------------------------
# Strategy parameters. Chosen ONCE, before looking at any results, using
# standard values from the trend-following literature. We do not tune them
# to make the backtest look better (that would be overfitting).
# ---------------------------------------------------------------------------

LOOKBACK_DAYS = 252   # trend signal: return over the past ~12 months (252 trading days)
VOL_DAYS = 60         # volatility estimate: past ~3 months of daily returns
REBALANCE_DAY = 4     # trade once a week, at Friday's close (Mon=0 ... Fri=4)

# Trading cost per dollar traded, covering bid-ask spread + slippage.
# Alpaca charges no commission, but you still cross the spread. Big ETFs
# like SPY trade at ~1bp spreads; DBC and UUP are wider. 5bp (0.05%) is a
# deliberately conservative average.
COST_BPS = 5


# ===========================================================================
# BOOK 2 (tactical): intraday mean reversion.
# Full rules and the reasoning behind each one: docs/book2_design.md,
# written and committed BEFORE any Book 2 data was downloaded.
# ===========================================================================

# The 10 most liquid US ETFs: tightest bid-ask spreads, which is what
# matters most when you trade several times a day.
BOOK2_UNIVERSE = {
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

BOOK2_START_DATE = "2016-01-01"  # Alpaca's historical stock data begins in 2016
BOOK2_BAR_MINUTES = 15           # one bar = 15 minutes; 26 bars in a full trading day

# Signal and exits (standard Bollinger Band values, fixed up front)
BOOK2_MA_BARS = 20         # moving average and standard deviation over the last 20 bars
BOOK2_ENTRY_SIGMA = 2.0    # buy when a bar closes 2 standard deviations below the average
BOOK2_STOP_SIGMA = 1.0     # stop-loss 1 standard deviation below the entry price
BOOK2_REGIME_DAYS = 200    # only trade an ETF whose last daily close is above its 200-day average

# Risk and costs
BOOK2_RISK_PER_TRADE = 0.005  # hitting the stop loses 0.5% of Book 2's capital
BOOK2_MAX_POSITION = 0.25     # never more than 25% of the book in one ETF
BOOK2_COST_BPS = 2            # cost per side (spread + slippage); stress test at 4bp


# ===========================================================================
# BOOK 2, ATTEMPT #2: volatility risk premium (short delta-hedged SPY straddle).
# Rules: docs/book2_attempt2_vol_premium.md, committed before any backtest.
# The two MEASURED numbers come from src/check_real_options.py (real 2024-2026
# Alpaca option prices), fixed before the strategy backtest ran.
# ===========================================================================

VOL_TARGET_DAYS = 30          # sell the monthly expiry ~1 month out
VOL_CRASH_MOVE = -0.20        # crash scenario: SPY -20% instantly...
VOL_CRASH_VOL_MULT = 3.0      # ...and implied vol x3...
VOL_CRASH_VOL_CAP = 1.50      # ...capped at 150%
VOL_CRASH_LIMIT = 0.15        # size so that scenario loses at most 15% of the book

VOL_IV_SCALE = 0.837          # MEASURED: real at-the-money SPY implied vol = 83.7% of the VIX
VOL_OPTION_HALF_SPREAD = 0.09 # MEASURED: $ per share per option, paid on every option trade
VOL_OPTION_HALF_SPREAD_STRESS = 0.18
VOL_HEDGE_COST_BPS = 1        # SPY share trades for the delta hedge


# ===========================================================================
# BOOK 3: the FX scorecard (carry + momentum + fair value, long/short vs USD).
# Rules: docs/book3_fx_scorecard.md, committed before any backtest.
# ===========================================================================

BOOK3_CURRENCIES = ["EUR", "GBP", "JPY", "AUD", "CAD"]  # each traded against USD
BOOK3_START_DATE = "2006-04-01"     # first month with every data source available
BOOK3_SPLIT_DATE = "2016-08-01"     # the pass bar needs a profit in both halves

# Signals
BOOK3_MOMENTUM_DAYS = 63            # 3-month spot return
BOOK3_FAIR_VALUE_DAYS = 250         # rolling window of the price-vs-yields line (~1 year)
BOOK3_FAIR_VALUE_MIN_DAYS = 200     # fewer valid days than this: no score
BOOK3_YIELD_LAG_DAYS = 2            # pair each price with the yield from 2 days earlier
BOOK3_MAX_STALE_DAYS = 5            # carry a missing yield forward this long at most

# Portfolio
BOOK3_PER_SIDE = 2                  # long the best 2, short the worst 2
BOOK3_SIDE_WEIGHT = 0.50            # 50% of the book long, 50% short: no leverage
BOOK3_VOL_DAYS = 60                 # volatility window for sizing
BOOK3_DRIFT_LIMIT = 0.05            # resize a side if a position is 5% of the book off target

# Costs, and the stress test (double)
BOOK3_COST_BPS = 2                  # per side, per dollar traded
BOOK3_FINANCING = 0.005             # broker's markup per year on the size of open positions
BOOK3_COST_BPS_STRESS = 4
BOOK3_FINANCING_STRESS = 0.010


# ===========================================================================
# BOOK 4: long/short US stocks (value + momentum + profitability).
# Rules: docs/book4_stock_scores.md, committed before any backtest.
# ===========================================================================

BOOK4_SCORES = ["value", "momentum", "profitability"]   # one mini-book each, equal capital
BOOK4_START = "2006-04"             # first month of the official test
BOOK4_SPLIT = "2016-08"             # first month of the second half
BOOK4_END = "2026-10"               # last month of the official test
BOOK4_MIN_SHARPE = 0.5              # the pass bar
BOOK4_SIDE_WEIGHT = 0.50            # 50% of the book long, 50% short: no leverage

# Share of each side replaced every month. ASSUMPTIONS: the data doesn't show trading.
BOOK4_TURNOVER = {"value": 0.05, "momentum": 0.40, "profitability": 0.05}

# Costs, and the stress test (double)
BOOK4_COST_BPS = 10                 # per dollar traded
BOOK4_BORROW = 0.005                # yearly fee on the stocks we short
BOOK4_COST_BPS_STRESS = 20
BOOK4_BORROW_STRESS = 0.010

# Book 4: long/short US stocks, design

*Drafted 2026-12-22, before any return was computed or looked at. So far we have only
checked that the data exists, how the portfolios are built, which dates they cover and
which stocks can be shorted. Once committed, these rules are locked.*

## The idea

Large US stocks that are **cheap**, **rising** or **very profitable** have tended to beat
those that are expensive, falling or unprofitable. Buy the first group, short the second,
and earn the difference whether the market goes up or down.

**Why it might beat Book 3:** a small edge spread over hundreds of stocks shows up more
reliably than one spread over five currencies.

**Who might be on the other side?** Investors who overpay for exciting stories (value), react
slowly to news (momentum) or overlook solid, boring businesses (profitability). Part of the
return may also be payment for risk: value can lose for years, and momentum can crash.

## Two steps

1. **This document: does the edge exist?** Test it on free academic portfolios.
2. **Only if it passes:** build a live version that picks real stocks, with its own written
   rules, before any paper order.

## The rules

| Rule | Choice | Why |
|---|---|---|
| Universe | "Big" US stocks: above the median size of NYSE stocks | Liquid and easier to short |
| Score 1: value | Accounting (book) value / market value. Long the top 30%, short the bottom 30% | The standard academic definition |
| Score 2: momentum | Return over the past 12 months, skipping the latest month. Same 30% / 30% | Standard. The latest month tends to reverse |
| Score 3: profitability | Operating profit / book value. Same 30% / 30% | Standard |
| Combining | Three separate mini-books, one third of the capital each | Equal weights: nothing to tune |
| Sizing | Longs total 50% of the book, shorts 50%, reset every month | No overall bet in dollars on the market |
| Refresh | Momentum monthly; value and profitability once a year, at the end of June | How the academic portfolios are built |
| Leverage | None: longs + shorts = 100% of the book | Same as Book 3 |
| Stop-loss | None | Size is the protection, as in Book 3 |

**Changed from the first sketch:** the plan was to average the three scores for each stock.
The free data has portfolios for each score, not individual stocks, so we run three
mini-books instead. The live version must do the same, so that we trade what we tested.

## The math

Each month, for each mini-book:

    spread = return of the top 30% - return of the bottom 30%

    book return = 50% x average of the three spreads - costs

This is already a return **above cash**, because the longs and shorts cancel out in dollars.
No interest is credited on the cash in the account.

## Data (free)

Ken French's data library, October 2026 version, monthly value-weighted returns:

| Score | File | Columns used |
|---|---|---|
| Value | `6_Portfolios_2x3` | BIG HiBM, BIG LoBM |
| Momentum | `6_Portfolios_ME_Prior_12_2` | BIG HiPRIOR, BIG LoPRIOR |
| Profitability | `6_Portfolios_ME_OP_2x3` | BIG HiOP, BIG LoOP |

- **Built from CRSP,** which keeps companies that later went bust. A list of today's stocks
  would leave them out and make the results look too good.
- **No look-ahead by construction:** momentum uses returns up to a month before the trade.
  Value and profitability use accounts from the previous calendar year, traded from July.
- **Value-weighted:** bigger companies count for more, so a few giants can drive a portfolio.

## Costs (fixed up front)

The files show returns but not trading, so the amount traded is an assumption.

| | Official | Stress |
|---|---|---|
| Cost per dollar traded | 10bp | 20bp |
| Stocks replaced each month, momentum | 40% of each side | same |
| Stocks replaced each month, value and profitability | 5% of each side | same |
| Fee to borrow the shorted stocks | 0.5% a year | 1.0% a year |

- Replacing a stock means two trades: selling the old one and buying the new one.
- In total: about **0.65% a year** official and **1.3%** under stress.
- The turnover numbers are our own estimates, meant to be on the high side. We could not
  open the tables of the main study on this (Novy-Marx and Velikov, 2016) to check them.
- Alpaca charges no borrow fee on easy-to-borrow stocks. We assume a fee anyway, because
  history was not free.

## The backtest and what we report

- **Period:** April 2006 to October 2026, the same start as Book 3.
- **Official result:** the three mini-books combined, after costs. One version, one run.
- **Also reported, not selectable:** before costs; each score alone; by year; worst month;
  worst drawdown; correlation between the scores, with the stock market and with Book 1; and
  the full history since 1963, for context.
- If one score or another period does better, we do **not** switch to it.

**Why not start earlier?** Data goes back to 1963, but the early years are when these effects
were discovered, and they are known to look good. We also believe value did well after the
2000 tech bust, so starting then could flatter the result.

**What we already know:** this is not a blind test. These signals are famous, and it is
public knowledge that momentum crashed in 2009 and value struggled in the late 2010s. Both
are inside our test period.

## What counts as "it works"

All three are needed, the same bar as Book 3:

1. Sharpe after costs of at least **0.5**, and
2. positive return under **stress** costs, and
3. positive return after costs in **both halves** (Apr 2006 - Jul 2016, and
   Aug 2016 - Oct 2026).

**How sure can we be?** The margin of error on the Sharpe is about +/-0.22. This is also the
project's **fourth** attempt. With no real edge at all, one attempt would reach 0.5 by luck
about 1% of the time, and at least one of four about 5% of the time.

**How much could it make?** Not a lot in dollars. Without leverage, we expect the book's
volatility to be roughly 3-6% a year, so a Sharpe of 0.5 would mean about 1.5-3% a year
above cash. The goal is an edge that doesn't depend on the market going up.

**If it fails,** we report it, close Book 4 and don't build the stock picker. No tweaks and no
second run.

## Checks before believing any result

1. Data report: dates, missing months, units, and the right columns.
2. Rebuild French's published value factor from the same file, and check that it matches.
3. Tests on made-up data with a known answer: signs, costs, monthly reset, pass/fail bar.
4. An independent review of the code by a separate AI agent.
5. **The official run waits until Book 1's first orders are in.**

## If it passes: the live version (paper only)

Its detailed rules get written and committed separately, before any order. Fixed already:

- The same three mini-books, equal thirds, 50% long and 50% short, no leverage.
- Real stocks from the 500 largest US companies that Alpaca lists as easy to borrow.
- Prices from Alpaca, company accounts from the SEC.
- About 25 stocks per side in each mini-book. That is fewer than the academic portfolios
  hold, so live results will be noisier than the test.
- Orders shown first, sent only by me.
- **Review trigger:** at a 10% loss from the peak, no new trades until a written review.
- At least one month on paper before any discussion of real money.

# Book 3: the FX scorecard, design

*Drafted 2026-12-20, before any signal was computed or any backtest was run. So far
we have only checked that the data exists, how far back it goes, how late it is
published, and what trading costs look like. The git history of this file is the
proof that the rules were not tuned to the results.*

## The idea

Every day, score five currencies against the US dollar on three things: do they pay
more interest, are they rising, and are they cheap compared with what interest rates
imply? Buy the two best, short the two worst.

**Who might be on the other side?** Companies that hedge, central banks and funds
that must trade currencies for reasons other than profit. We also get paid for
taking risk: carry loses suddenly when investors panic. Neither guarantees an edge,
and research suggests returns on many of these trades have shrunk over time.

## The rules

| Rule | Choice | Why |
|---|---|---|
| Universe | EUR, GBP, JPY, AUD, CAD, each against USD | Very liquid, with free official daily yields |
| Score 1: carry | Foreign 2-year yield minus US 2-year yield | Higher-yielding currencies pay you to hold them |
| Score 2: momentum | Spot return over the last 63 trading days (3 months) | Middle of the standard 1-12 month range, fits holding for days to weeks |
| Score 3: fair value | Minus the gap between the actual price and the price implied by yields (formula below) | Cheap versus rates scores high |
| Combining | Turn each score into a z-score across the currencies that day, then take the simple average | Equal weights: nothing to tune |
| Positions | Long the top 2, short the bottom 2 | Half the book long, half short: no overall bet on the dollar |
| Holding rule | Keep a long until it drops out of the top 3; keep a short until it leaves the bottom 3 | Avoids paying costs each time two close scores swap places |
| Sizing | Longs total 50% of the book, shorts 50%. Within each side, weight by 1 / 60-day volatility | Same risk-parity logic as Book 1 |
| Resizing | Only when that side's holdings change, or a position drifts more than 5% of the book from its target | Fewer trades |
| Leverage | None: longs + shorts = 100% of the book at each resize | If all four positions moved 10% against us at once, we would lose 10% |
| Stop-loss | None in the strategy | Book 2 showed that exiting after a shock can lock in the loss. Size is the protection |

## The math

Prices are in US dollars per unit of foreign currency, so "up" always means the
foreign currency got stronger (the yen quote is flipped).

**Z-score:** `(currency's score - average score) / standard deviation of the scores`,
across the currencies available that day.

**Fair value:** over the last 250 trading days, fit a line for each currency:

    log(price) = a + b x (foreign 2-year yield - US 2-year yield) + gap

The fair value score is `-(today's gap) / (standard deviation of the gaps)`.
A price below the line means cheap, so a positive score.

If `b` is zero or negative, higher foreign yields went with a *weaker* currency. The
model then makes no economic sense, so that currency's fair value score is 0 that
day. The fit needs at least 200 valid days.

**Daily P&L of a position**, as a share of the book:

    weight x (spot return + (foreign policy rate - US policy rate) x days / 360) - costs

Weight is negative for a short. The carry *signal* uses 2-year yields because they
hold the market's expectations; the interest *earned* uses policy rates because
positions are financed overnight. No interest is credited on the cash in the account.

## Timing: no look-ahead

- **Trade price:** the ECB reference rate on day *t* (set around 14:15 Central
  European time).
- **Prices in the signal:** up to day *t-1*.
- **Yields in the signal:** up to day *t-3*. On 2026-12-20 the Australian and Canadian
  files stopped at Dec 16, so fresher yields would not be available live.
- In the fair value fit, each price is paired with the yield from two business days
  earlier, so history and live use the same alignment.
- Missing yields are carried forward for 5 business days at most. After that, the
  currency is not traded until data returns.
- **Known gap:** the Australian 2-year yield is missing from late May to early
  September 2013. AUD drops out and the other four are ranked.

## Data (all free)

| Data | Source | Starts |
|---|---|---|
| FX prices | ECB reference rates (Yahoo has clear errors in 2008) | used from 2004 |
| US 2-year | US Treasury | used from 2004 |
| Euro area 2-year | ECB, AAA government curve | Sep 2004 |
| UK 2-year | Bank of England curve | before 2004 |
| Japan 2-year | Ministry of Finance | before 2004 |
| Australia 2-year | Reserve Bank of Australia (two files) | 1995 |
| Canada 2-year | Bank of Canada | 2001 |
| Policy rates | Bank for International Settlements (euro: ECB overnight rate, see below) | Japan from Mar 2006 |

## Changes and coding decisions (added 2026-12-21, before any backtest run)

One **data change** from the rules above, and the details they left open:

- **Euro interest rate (change):** the BIS policy rate for the euro is the rate the ECB
  charges banks, which never went below 0%. Actual euro overnight rates fell to about
  -0.5% and stayed negative until 2022. The euro therefore uses the actual overnight
  rate (EONIA, then the euro short-term rate from Oct 2019, both from the ECB).
- **Japan's policy rate** is blank at the BIS from April 2013 to September 2016. The last
  value is carried forward; rates were close to zero throughout.
- **Australian yields** are saved by hand, because the Reserve Bank of Australia refuses
  automated downloads.
- **Four currencies only** (AUD missing): a long is closed when it falls into the bottom
  2, a short when it rises into the top 2. With five currencies this is exactly the
  "top 3 / bottom 3" rule. **Fewer than four:** hold nothing.
- **Fair value with no opinion:** when a currency's fair value score is 0 because the
  model makes no sense, it is left out of that day's fair value comparison and then given
  exactly 0, the average. Otherwise its 0 could become the *worst* z-score of the day
  whenever the other four look cheap, which is not neutral.
- **AUD is out for about a year, not 3.5 months:** the 2013 gap also leaves too few days
  for the fair value fit (200 of 250), so AUD should only return around June 2014.
- **Any currency without fresh data is closed,** not frozen. Japan's long May 2019 holiday
  leaves its yield blank for one day, so a yen position could be closed there.
- **Drift check:** each day, a position is compared with the size it would get today. If
  it is off by more than 5% of the book, that whole side is resized.
- **Volatility:** standard deviation of daily returns, up to day *t-1*, like the prices.
- **Weekends:** interest is counted per night, so Friday to Monday earns three.

## Costs (fixed up front)

- **Trading:** 2bp of the amount traded, per side. **Stress: 4bp.**
- **Financing markup:** brokers pay less interest than they charge. Assume 0.5% a
  year on the total size of open positions. **Stress: 1.0%.**
- Both are assumptions, not quotes. If the practice account shows higher costs
  *before* the backtest runs, the higher number replaces them.

## Checks before believing any result

1. Data report: gaps, stale values, suspicious jumps.
2. Tests on made-up data with a known answer, for each score, the holding rule, the
   sizing and the P&L (including the sign of a short yen position).
3. Look-ahead test: changing future data must not change past positions.
4. An independent review of the code by a separate AI agent that is not shown our
   reasoning, looking for look-ahead and sign errors.

## The backtest and what we report

- **Period:** April 2006 to today.
- **Official result:** the combined scorecard after costs. One version, one run.
- **Also reported, not selectable:** before costs; each score alone; by currency; by
  year; worst day; correlation with Book 1; P&L split into spot, interest and costs.
- If one score does better alone, we do **not** switch to it.

## What counts as "it works"

All three are needed:

1. Sharpe after costs of at least **0.5**, and
2. positive return under **stress** costs, and
3. positive return after costs in **both halves** (Apr 2006 - Jul 2016, and
   Aug 2016 - today), because these returns may have faded.

**How sure can we be?** With about 20 years of data, a measured Sharpe has a margin of
error of roughly +/-0.22 (one standard error). A strategy whose true Sharpe is exactly
0.5 would miss the first bar about half the time. A pass is evidence, not proof.

**If it fails,** we report it as is and don't tweak it. It may still run on paper, clearly
labelled "failed its backtest", to practise running a book.

## Going live (paper only)

- **Venue:** Alpaca cannot short EUR, GBP, AUD or CAD ETFs. First choice is an OANDA
  practice account, if I can open one with API access. Otherwise, a simulated
  ledger at the ECB rate, labelled as simulated.
- **Orders:** shown first, sent only after I confirm.
- **Shadow veto:** I can write "I would veto this trade" with a reason before it goes
  on. The algo trades anyway, and the vetoes are scored later. This measures whether
  my reading of the news adds value without breaking the test.
- **Review trigger:** at a 10% loss from the peak, no new trades until a written review.
- At least one month on paper before any discussion of real money.

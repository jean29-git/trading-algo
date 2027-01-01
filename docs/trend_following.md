# Trend following: does it hold up?

Questions written 2026-12-24, before running any of these checks. I already knew the main
result (Sharpe 0.47) and that always holding the same ETFs did better (0.60).

Each check changes one thing and reruns the backtest. **The strategy doesn't change, whatever
comes out.** If another setting looks better, I report it and don't switch.

| Question | Check | I'd worry if |
|---|---|---|
| 1. What if the signal is late? | Trade Friday on a signal 1, 2 or 5 days old | 1 day costs more than 0.10 of Sharpe |
| 2. What if trading costs more? | 0, 5, 10, 20, 40bp | Sharpe is below 0.3 at 10bp |
| 3. What if I traded another day? | Monday to Friday | Best and worst day are more than 0.15 apart |
| 4. What if I'd picked other settings? | 3 to 18 month trend, 20 to 120 day vol | Mine is the best one, or its neighbours fall below half |
| 4b. What if I'd kept optimising? | Every January, switch to the trend length that did best so far | It clearly beats mine |
| 5. Is it all one market? | Remove one ETF at a time | Sharpe falls below 0.25 without one of them |
| 6. Does it work in both halves? | Split in the middle, plus six crises | One half is at or below zero |
| 7. Is it just holding less risk? | 60/40 with T-bills at the same vol. Same ETFs at the same average size, no timing | Either one beats it |
| 8. Is the timing better than luck? | 1,000 runs with the same signals on the wrong dates | It beats fewer than 90% of them |
| 9. How sure am I of the Sharpe? | 5,000 rebuilt histories from 3-month blocks | The 90% range includes zero |
| 10. I tested five ideas. Is the best one just lucky? | Best of five made-up strategies with no edge | They reach my Sharpe more than 5% of the time |

## Results

Run once on 2026-12-24. March 2008 to November 10, 2026, after 5bp costs, Sharpe above T-bills.

**It's built correctly and the settings don't matter much, but I can't show that the timing has
skill.** Eight checks came out fine. The three that ask about skill didn't (7, 8 and 10).

| Check | Result | |
|---|---|---|
| 1. Late signal | 0.42 with a signal one day old, against 0.47 | Fine |
| 2. Costs | 0.40 at 10bp, 0.26 at 20bp, zero at about 40bp | Fine |
| 3. Trading day | 0.42 (Thursday) to 0.51 (Tuesday) | Fine |
| 4. Settings | 0.34 to 0.61 across 18 versions. Mine is in the middle | Fine |
| 4b. Re-picking every year | 0.52 against 0.51. It picked 3 months every single year | Fine |
| 5. One market | Lowest is 0.33, without SPY | Fine |
| 6. Two halves | 0.38, then 0.57 | Fine |
| 7. Just less risk? | 60/40 at the same vol: 0.66. Same ETFs at 65%, no timing: 0.60 | **Worry** |
| 8. Timing or luck? | Beats 66% of the wrong-date runs on Sharpe | **Worry** |
| 9. Range | 0.17 to 0.79, so above zero | Fine |
| 10. Best of five | Five worthless ideas reach 0.47 about 10% of the time | **Worry** |

### Holding less does almost the same job

The strategy is 65% invested on average. Holding the same ETFs at a constant 65%:

| | Trend | Same ETFs at 65%, no timing |
|---|---|---|
| Return / yr | 3.4% | 3.5% |
| Vol | 4.5% | 3.7% |
| Sharpe | 0.47 | 0.60 |
| Max drawdown | -7.7% | -8.0% |

So "it cuts the drawdown" isn't enough on its own. Holding less cuts it too.

![Trend against simpler mixes](../results/trend_robustness.png)

### What the timing does do

It made money when almost everything fell for months:

| | Trend | Same ETFs at 65%, no timing | 60/40 |
|---|---|---|---|
| Sep 1, 2008 to Mar 9, 2009 | +3.1% | -4.5% | -27.7% |
| Jan 3 to Oct 12, 2022 | +1.4% | -6.2% | -20.6% |

Both periods end at the stock market's low. Run to the end of the month, trend made 2.8% and 1.1%.

Its worst loss is also smaller than in 99% of the wrong-date runs. The price is the quiet years
and the sharp rebounds, like 2009 (-1.9%) and 2016 (-1.5%).

### Next to 60/40

I added this question after seeing the results, so it counts for less. Half 60/40 and half trend
has a Sharpe of 0.71, against 0.66 for 60/40 alone, and the worst loss goes from -31.4% to -15.6%.
The Sharpe gain is too small to prove anything.

## What I'm not doing

Switching to the 3-month trend. It had the best Sharpe (0.60), but choosing it now would be
choosing the winner after the race.

## Limits

- The random-date test slides all the signals by the same number of days. Some of those runs line
  up well by chance, so even a good strategy wouldn't beat 100% of them.
- The range in check 9 depends on the method. Shuffling single days instead of 3-month blocks
  gives about 0.1 to 0.9.
- 35 of the 976 Fridays had no trade because the market was closed.
- The backtest trades at the same close it uses for the signal. Check 1 says this is worth about
  0.05 of Sharpe.
- These eight ETFs exist today and I picked them knowing that.

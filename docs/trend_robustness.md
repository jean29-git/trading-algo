# 1. Trend following: does it hold up?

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

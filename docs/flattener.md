# 2s10s flattener

Yields as of December 28, 2026. I haven't put this trade on.

2s10s is the 10-year Treasury yield minus the 2-year. A flattener sells the 2-year and buys the
10-year with the same DV01. It makes money when the gap shrinks, and about nothing when both
yields move together.

## Idea

The 2-year mostly follows what the Fed will do over the next two years. The 10-year looks past
that. If the Fed keeps hiking, the 2-year rises more and the curve flattens. If the Fed stops early,
the market prices cuts, the 2-year falls faster than the 10-year, and the flattener loses.

So it's a bet that the Fed hikes more than the market already expects.

## The 13 hiking cycles since 1983

Entry the day after the second hike. P&L in bp: +50 means $5,000 on $100 of DV01 per leg.

| First hike | 2s10s at entry | 3 months | 6 months | 12 months |
|---|---|---|---|---|
| **Long cycles** | | | | |
| Mar 1988 | 135 | +44 | +85 | +146 |
| Feb 1994 | 165 | +7 | -3 | +21 |
| Jun 1999 | 58 | +8 | +35 | +77 |
| Jun 2004 | 205 | +40 | +101 | +144 |
| Dec 2015 | 138 | +6 | +42 | +67 |
| Mar 2022 | 38 | +61 | +53 | +77 |
| **Short cycles** | | | | |
| Mar 1983 | 112 | +8 | -31 | -58 |
| Mar 1984 | 79 | +32 | -103 | -170 |
| Jan 1985 | 145 | -47 | -65 | -14 |
| Jul 1985 | 161 | 0 | +74 | +13 |
| May 1986 | 88 | -67 | -51 | -23 |
| Jan 1987 | 109 | -37 | -42 | -71 |
| Aug 1987 | 124 | -30 | -31 | +32 |
| **Average, 6 long** | | +28 | +52 | +89 |
| **Average, 7 short** | | -20 | -35 | -42 |
| **Average, all 13** | | +2 | **+5** | +18 |
| Margin of error, all 13 | | 11 | **18** | 25 |

![Flattener by cycle](../results/flattener.png)

**Costs:** financing, carry and roll are included. Trading costs aren't. I'd guess about 1bp for a
round trip.

- **+5bp with an error of 18 isn't an edge.** The long cycles paid and the short ones lost, but
  you only know which one you're in afterwards. I call a cycle long if hikes lasted 6 months or more.
- **Waiting for one more hike didn't help.** Entering only if the Fed also hiked at its next meeting
  made -15bp over 6 months (error 15). Five of the seven short cycles passed that filter. Counting
  the 1988 hike that came 8 days after the meeting, it's -8.
- **The 1980s aren't a great match.** Six of the seven short cycles had a first or second hike of an
  eighth of a point or less. Without them it's +30 (error 26) over 7 cycles. I looked at that after
  seeing the results, so I don't count it.
- **Real bonds:** the table resets the trade every day to an exact 2-year and 10-year. Buying two
  bonds and holding them for 6 months made +11 (error 14).

## My trade

The Fed hiked on September 16 and December 9, to 4.00-4.25%. 2s10s is at 19bp, down from 74bp
on January 30.

My view is that it keeps hiking. Core PCE inflation is [3.4%](https://fred.stlouisfed.org/series/PCEPILFE),
the highest since 2023, and the Fed's own [median forecast](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20261209.htm)
is 4.6% at the end of 2027. This is a view. The table above doesn't prove it.

| | |
|---|---|
| Entry | After the January 27 meeting, if the Fed hikes, doesn't hint at a pause, and 2s10s is below 35bp |
| Size | Half: $50 of DV01 per leg, about $259k of 2-year against $63k of 10-year |
| Stop | 2s10s 25bp above entry, about -$1,250 |
| Target | 2s10s 40bp below entry, about +$2,000 |
| Time | Out after 6 months, or 3 months without a hike |
| Carry | -4.6bp over 3 months if the curve doesn't move |

- **Why wait:** on December 29 futures priced about 80-85% for a January hike, so being early pays little, and
  a weak jobs or inflation report before then would steepen the curve.
- **Why this stop:** in their first year, the long cycles never went more than 16bp against the
  trade. The short ones went 29 to 176bp. I picked 25 knowing that, so it isn't tested.
- **Why this target:** from 19bp it needs an inverted curve. That happened in 4 of the 6 long cycles.

**Main risk:** jobs turn weak and the Fed stops early. In 1984 it hiked until August, then cut,
and the trade lost 103bp in 6 months.

**Other risk:** a lot of it may be done. No long cycle started this flat (the lowest was 38bp, in
2022), and futures already priced about two and a half more hikes.

## Run it

```bash
python src/rates_data.py        # Fed curve, fed funds, latest yields
python src/hiking_cycles.py     # the table and the chart
python src/flattener_trade.py   # size, carry and P&L on the latest curve
```

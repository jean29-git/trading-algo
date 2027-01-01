"""
How did a 2s10s flattener do in past hiking cycles?

Sell the 2-year and buy the 10-year with the same DV01, the day after the Fed's second
hike. P&L is in bp: +50 means $5,000 on a trade with $100 of DV01 per leg. It includes
financing, carry and roll, but not trading costs.

Run from the project folder:   python src/hiking_cycles.py
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import curve as c
from rates_data import CURVE_FILE, FUNDS_FILE

RESULTS = Path(__file__).resolve().parent.parent / "results"
LONG_CYCLE_DAYS = 182        # from first to last hike. Only known afterwards
MONTHS = (3, 6, 12)

# First scheduled Fed meeting after each cycle's second hike (Fed historical calendars).
NEXT_MEETING = {
    "1983-03": "1983-07-13", "1984-03": "1984-07-17", "1985-01": "1985-03-26",
    "1985-07": "1985-10-01", "1986-05": "1986-07-09", "1987-01": "1987-05-19",
    "1987-08": "1987-09-22", "1988-03": "1988-05-17", "1994-02": "1994-05-17",
    "1999-06": "1999-10-05", "2004-06": "2004-09-21", "2015-12": "2017-02-01",
    "2022-03": "2022-06-15",
}


def load():
    """One row per trading day, with the daily P&L of a flattener in bp."""
    table = pd.read_csv(CURVE_FILE, index_col=0, parse_dates=True)
    table = table[table["SVENY10"].notna()]          # the 10-year starts in August 1971
    funds = pd.read_csv(FUNDS_FILE, index_col=0, parse_dates=True)
    funding = funds["effective"].ffill().reindex(table.index)
    params = table[c.PARAMS]
    days = pd.DataFrame({"funding": funding}, index=table.index)
    days["slope"] = (c.zero_yield(params, 10) - c.zero_yield(params, 2)) * 100
    # Reset every day to an exact 2-year and 10-year with equal DV01. real_bonds() checks
    # this against bonds bought once and held.
    legs = {y: c.constant_maturity_pnl(params, funding, table.index, y) for y in (2, 10)}
    days["pnl"] = legs[10] - legs[2]
    return days, funds["target"].dropna(), params


# --- The Fed ---

def decision_moves(target):
    """Changes in the Fed's rate, dated on the day the Fed decided.

    From 2017 FRED dates a change on the day it takes effect, one day after the
    announcement. Before that the two are the same day.
    """
    change = target.diff()
    change = change[change.notna() & (change.abs() > 1e-9)]
    dates = [d - pd.Timedelta(days=1) if d.year >= 2017 else d for d in change.index]
    return pd.Series(change.values, index=pd.DatetimeIndex(dates))


def hiking_cycles(moves):
    """Group hikes that have no cut in between. A cut ends the cycle."""
    cycles, hikes = [], []
    for date, move in moves.items():
        if move > 0:
            hikes.append(date)
        elif hikes:
            cycles.append({"hikes": hikes, "cut": date})
            hikes = []
    if hikes:
        cycles.append({"hikes": hikes, "cut": None})    # still going
    return cycles


def is_long(cycle):
    return (cycle["hikes"][-1] - cycle["hikes"][0]).days >= LONG_CYCLE_DAYS


def full_size(cycle, moves):
    """Were the first two hikes at least a quarter point each? In the 1980s many were smaller."""
    return all(moves[d] >= 0.25 - 1e-9 for d in cycle["hikes"][:2])


def hike_at(moves, meeting):
    """Did the Fed hike at this meeting? Before 1994 the change could come up to a week later."""
    meeting = pd.Timestamp(meeting)
    window = moves[(moves.index >= meeting - pd.Timedelta(days=1))
                   & (moves.index <= meeting + pd.Timedelta(days=7))]
    return window.index[0] if len(window) and (window > 0).all() else None


# --- The trade ---

def next_day(index, date):
    """First trading day strictly after `date`: we trade the day after we learn something."""
    i = index.searchsorted(pd.Timestamp(date), side="right")
    return index[i] if i < len(index) else None


def hold(days, entry, months):
    """Buy at the close of `entry`, hold for `months`. None if it isn't finished yet."""
    if entry is None:
        return None
    exit_ = next_day(days.index, entry + pd.DateOffset(months=months) - pd.Timedelta(days=1))
    if exit_ is None:
        return None
    running = days["pnl"][(days.index > entry) & (days.index <= exit_)].cumsum()
    return {"entry": entry, "exit": exit_, "pnl": running.iloc[-1], "low": min(0.0, running.min())}


def real_bonds(params, funding, entry, exit_):
    """The same trade with two par bonds, bought once and held to the exit (in bp)."""
    held = (exit_ - entry).days / 365
    window = funding[(funding.index >= entry) & (funding.index <= exit_)]
    nights = np.diff(window.index.values).astype("timedelta64[D]").astype(float)
    borrowed = np.prod(1 + window.values[:-1] / 100 * nights / 360)
    out = {}
    for years in (2, 10):
        coupon = c.par_yield(params.loc[entry], years)
        coupons = coupon / 2 * int(held / 0.5)
        end = c.bond_price(params.loc[exit_], coupon, years, elapsed=held) + coupons
        out[years] = (end - 100 * borrowed) / c.bond_dv01(params.loc[entry], coupon, years)
    return out[10] - out[2]


def study(days, moves, params):
    """One row per finished cycle with at least two hikes."""
    rows = {}
    for cycle in hiking_cycles(moves):
        if len(cycle["hikes"]) < 2 or cycle["cut"] is None:
            continue
        name = f"{cycle['hikes'][0]:%Y-%m}"
        entry = next_day(days.index, cycle["hikes"][1])
        six = hold(days, entry, 6)
        row = {"type": "long" if is_long(cycle) else "short",
               "full size": full_size(cycle, moves), "entry": entry.date(),
               "2s10s": days["slope"][entry]}
        row.update({f"{m}m": hold(days, entry, m)["pnl"] for m in MONTHS})
        row["low 12m"] = hold(days, entry, 12)["low"]
        row["bonds 6m"] = real_bonds(params, days["funding"], entry, six["exit"])
        # The same trade, but only if the Fed hikes again at its next meeting.
        meeting = NEXT_MEETING[name]
        hike = hike_at(moves, meeting)
        later = next_day(days.index, max(hike, pd.Timestamp(meeting))) if hike is not None else None
        row["wait 6m"] = hold(days, later, 6)["pnl"] if later is not None else 0.0
        row["hiked again"] = hike is not None
        rows[name] = row
    return pd.DataFrame(rows).T


def average(x):
    """Average, its standard error, and the number of wins."""
    x = x.astype(float)
    return f"{x.mean():+.0f} (error {x.std() / len(x) ** 0.5:.0f}), {(x > 0).sum()} wins of {len(x)}"


# --- Chart ---

def chart(table):
    colors = {"long": "#2a78d6", "short": "#eb6834"}
    pnl = table["6m"].astype(float)
    fig, ax = plt.subplots(figsize=(10, 5))
    for kind, label in (("long", "Long cycle: 6 months or more of hikes"),
                        ("short", "Short cycle: the Fed stopped early")):
        where = np.flatnonzero(table["type"] == kind)
        ax.bar(where, pnl.iloc[where], color=colors[kind], width=0.7, label=label)
    for i, value in enumerate(pnl):
        ax.annotate(f"{value:+.0f}", (i, value), xytext=(0, 4 if value > 0 else -4),
                    textcoords="offset points", ha="center",
                    va="bottom" if value > 0 else "top", fontsize=10, color="#333333")
    ax.axhline(0, color="#666666", lw=0.9)
    ax.axhline(pnl.mean(), color="#333333", lw=1.2, ls=(0, (4, 3)))
    error = pnl.std() / len(pnl) ** 0.5
    ax.annotate(f"Average {pnl.mean():+.0f}bp\n(error {error:.0f})", (len(pnl) - 0.5, pnl.mean()), xytext=(4, 0),
                textcoords="offset points", va="center", fontsize=10, color="#333333",
                annotation_clip=False)
    ax.set_xticks(range(len(pnl)))
    ax.set_xticklabels([f"{pd.Timestamp(name):%b\n%Y}" for name in table.index], fontsize=10)
    ax.set_xlim(-0.6, len(pnl) - 0.5)
    ax.set_ylim(-125, 130)
    ax.set_xlabel("First hike of the cycle", color="#333333")
    ax.set_ylabel("bp", color="#333333")
    ax.set_title("2s10s flattener, 6 months from the day after the Fed's second hike",
                 loc="left", fontsize=13, fontweight="bold")
    ax.legend(frameon=False, loc="upper left")
    ax.grid(axis="y", color="#ececec")
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    fig.savefig(RESULTS / "flattener.png", dpi=160)
    plt.close(fig)


def main():
    days, target, params = load()
    table = study(days, decision_moves(target), params)
    print(f"Flattener P&L in bp, entry the day after the second hike. Curve data to {days.index[-1].date()}\n")
    print(table.to_string(float_format=lambda x: f"{x:.0f}"))

    groups = {"long": table[table["type"] == "long"], "short": table[table["type"] == "short"],
              "all": table, "first two hikes of 25bp or more": table[table["full size"].astype(bool)]}
    for column, label in [(f"{m}m", f"{m} months") for m in MONTHS] + [
            ("bonds 6m", "6 months, two bonds bought once and held"),
            ("wait 6m", "6 months, only if the Fed hikes at its next meeting (0 if it doesn't)")]:
        print(f"\n{label}")
        for name, group in groups.items():
            print(f"  {name:33s}{average(group[column])}")

    RESULTS.mkdir(exist_ok=True)
    chart(table)
    print(f"\nChart saved to {RESULTS / 'flattener.png'}")


if __name__ == "__main__":
    main()

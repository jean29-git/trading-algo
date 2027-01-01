"""
Today's 2s10s flattener: size, carry, break-even, stop and target. Nothing is sent anywhere.

The Fed's curve file runs about a week behind, so the latest official yields are printed
next to it.

Run from the project folder:   python src/flattener_trade.py
"""

import pandas as pd

import curve as c
from hiking_cycles import load
from rates_data import LATEST_FILE

DV01 = 50.0                  # dollars per bp, each leg
STOP, TARGET = 25, 40        # bp of 2s10s from the entry. Why: docs/flattener.md


def leg_pnl(params, funding, years, face, horizon, shift):
    """Dollars made by owning a new par bond for `horizon` years if its yield moves by `shift` bp."""
    coupon = c.par_yield(params, years)
    later = c.bond_price(params, coupon, years, elapsed=horizon, shift=shift)
    return face / 100 * (later - 100 * (1 + funding / 100 * horizon * 365 / 360))


def flattener_pnl(params, funding, trade, shift2, shift10, horizon=0.25):
    """Dollars made by the whole trade: long the 10-year, short the 2-year."""
    legs = trade["legs"]
    return (leg_pnl(params, funding, 10, legs[10]["face"], horizon, shift10)
            - leg_pnl(params, funding, 2, legs[2]["face"], horizon, shift2))


def main():
    days, _, table = load()
    params, funding = table.iloc[-1], days["funding"].iloc[-1]
    trade = c.flattener(params, funding, dv01=DV01)
    two, ten = trade["legs"][2], trade["legs"][10]
    latest = pd.read_csv(LATEST_FILE, index_col=0, parse_dates=True).iloc[-1]
    spot = (latest["DGS10"] - latest["DGS2"]) * 100

    print(f"2s10s flattener, ${DV01:.0f} of DV01 per leg\n")
    print(f"{'':24s}{'Sell 2-year':>12s}{'Buy 10-year':>13s}{'2s10s':>8s}")
    print(f"{'Fed curve ' + str(days.index[-1].date()):24s}{two['yield']:11.2f}%{ten['yield']:12.2f}%{trade['spot']:6.0f}bp")
    print(f"{'Official  ' + str(latest.name.date()):24s}{latest['DGS2']:11.2f}%{latest['DGS10']:12.2f}%{spot:6.0f}bp")
    print(f"{'Face':24s}{two['face']:12,.0f}{ten['face']:13,.0f}")
    print(f"{'Carry and roll, 3m, bp':24s}{two['carry_roll']:12.1f}{ten['carry_roll']:13.1f}{trade['carry_roll']:+8.1f}")
    print(f"\nBreak-even 2s10s in 3 months: {trade['breakeven']:.0f}bp on the Fed curve (now {trade['spot']:.0f}bp)")

    print("\nP&L after 3 months ($). Down: change in 2s10s. Across: both yields also move by")
    moves = (-100, -50, 0, 50, 100)
    print(f"{'':>8s}" + "".join(f"{m:>+9d}bp" for m in moves))
    for change in (-40, -20, 0, 20, 40):             # split evenly between the two legs
        cells = [flattener_pnl(params, funding, trade, m - change / 2, m + change / 2) for m in moves]
        print(f"{change:>+6d}bp" + "".join(f"{x:>11,.0f}" for x in cells))

    print(f"\nFrom the latest official level of {spot:.0f}bp:")
    print(f"  Target {spot - TARGET:.0f}bp, about +${TARGET * DV01:,.0f}")
    print(f"  Stop   {spot + STOP:.0f}bp, about -${STOP * DV01:,.0f}")


if __name__ == "__main__":
    main()

"""Position sizing for XAUUSD CFD/spot contracts. All contract facts are parameters (brokers differ)."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Contract:
    oz_per_lot: float = 100.0     # 1.00 standard lot = 100 oz on most brokers
    min_lot: float = 0.01
    lot_step: float = 0.01
    leverage: float = 100.0
    max_margin_frac: float = 0.5  # never commit more than this share of equity as margin


def size_position(equity: float, entry: float, stop: float, risk_pct: float, max_risk_pct: float,
                  c: Contract = Contract()):
    """Returns dict(lots, risk_usd, risk_pct_actual, status, note).
    status: OK | MIN_LOT (rounded UP to the minimum lot, still under max_risk_pct) | SKIP_TOO_SMALL | SKIP_MARGIN | SKIP_BAD_INPUT"""
    stop_dist = abs(entry - stop)
    if equity <= 0 or stop_dist <= 0 or entry <= 0:
        return dict(lots=0.0, risk_usd=0.0, risk_pct_actual=0.0, status="SKIP_BAD_INPUT", note="bad input")
    per_lot = stop_dist * c.oz_per_lot                      # $ lost per 1.00 lot if the stop is hit
    raw = equity * risk_pct / 100.0 / per_lot
    lots = math.floor(raw / c.lot_step + 1e-9) * c.lot_step
    lots = round(lots, 6)
    status, note = "OK", ""
    if lots < c.min_lot:
        min_risk_pct = c.min_lot * per_lot / equity * 100.0
        if min_risk_pct <= max_risk_pct:
            lots, status = c.min_lot, "MIN_LOT"
            note = f"target {risk_pct:g}% is below one {c.min_lot:g}-lot step; using the minimum ({min_risk_pct:.2f}% risk)"
        else:
            need = c.min_lot * per_lot / (max_risk_pct / 100.0)
            return dict(lots=0.0, risk_usd=0.0, risk_pct_actual=0.0, status="SKIP_TOO_SMALL",
                        note=f"minimum lot would risk {min_risk_pct:.1f}% (> {max_risk_pct:g}% cap); needs about ${need:,.0f} equity")
    margin = lots * c.oz_per_lot * entry / c.leverage
    while lots > c.min_lot - 1e-12 and margin > equity * c.max_margin_frac:
        lots = round(lots - c.lot_step, 6); margin = lots * c.oz_per_lot * entry / c.leverage
    if lots < c.min_lot - 1e-12 or margin > equity * c.max_margin_frac:
        return dict(lots=0.0, risk_usd=0.0, risk_pct_actual=0.0, status="SKIP_MARGIN",
                    note=f"margin ${margin:,.0f} exceeds {c.max_margin_frac:.0%} of equity at 1:{c.leverage:g}")
    risk_usd = lots * per_lot
    return dict(lots=lots, risk_usd=risk_usd, risk_pct_actual=risk_usd / equity * 100.0, status=status, note=note)

"""
EMA-crossover trend engine for XAU/USD (shared by the backtest AND the live bot, so they cannot drift apart).

Rules (all decisions on CLOSED bars only):
  * signal bar i closes:  s = sign(EMA_fast - EMA_slow).  A change of s = a cross.
  * fill at the NEXT bar's open (backtest).  Live bot alerts at the signal-bar close ("market now").
  * entry gets a hard protective stop = entry -/+ stop_mult * ATR(atr_n) measured on the signal bar.
  * a cross against the position closes it at the next open (and flips it if side == 'both').
  * after a stop-out the bot stays flat until the NEXT cross (no re-entry into the same trend).
  * stop is checked on every bar INCLUDING the entry bar; if a bar gaps through the stop we exit at the open.
Costs: `cost` = round-trip price units per oz (spread+slippage), charged on every trade.
"""
from dataclasses import dataclass
import numpy as np, pandas as pd


@dataclass(frozen=True)
class Params:
    fast: int = 12
    slow: int = 26
    side: str = "both"        # 'both' | 'long'
    atr_n: int = 14
    stop_mult: float = 3.0
    warmup: int = 60          # bars before the first signal is trusted


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().values


def atr(h, l, c, n=14):
    pc = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().values


def simulate(bars: pd.DataFrame, p: Params, cost: float = 0.30):
    """bars: columns open/high/low/close, ascending datetime index (closed bars only).
    Returns (trades: list[dict], state: dict) -- state has the open position and any pending order."""
    o, h, l, c = (bars[k].values.astype(float) for k in ("open", "high", "low", "close"))
    n = len(c)
    ef, es, a = ema(c, p.fast), ema(c, p.slow), atr(h, l, c, p.atr_n)
    sgn = np.sign(ef - es)
    idx = bars.index
    pos = None            # dict(side, entry, stop, i, ts)
    pending = None        # dict(action='enter'|'exit', side, stop_dist)  executes at next open
    trades = []

    def close_pos(i, px, why):
        nonlocal pos
        gross = (px - pos["entry"]) * pos["side"]
        trades.append(dict(side=pos["side"], entry_ts=pos["ts"], entry=pos["entry"], stop=pos["stop"],
                           exit_ts=idx[i], exit=px, reason=why, gross=gross, net=gross - cost,
                           risk=abs(pos["entry"] - pos["stop"]), bars=i - pos["i"]))
        pos = None

    for i in range(n):
        # A) execute orders decided on the previous close at this bar's open
        if pending is not None:
            for act in pending:
                if act["action"] == "exit" and pos is not None:
                    close_pos(i, o[i], "cross")
                elif act["action"] == "enter" and pos is None:
                    d = act["side"]; sd = act["stop_dist"]
                    pos = dict(side=d, entry=o[i], stop=o[i] - d * sd, i=i, ts=idx[i])
            pending = None
        # B) protective stop on this bar (entry bar included)
        if pos is not None:
            if pos["side"] == 1 and l[i] <= pos["stop"]:
                close_pos(i, min(pos["stop"], o[i]), "stop")
            elif pos["side"] == -1 and h[i] >= pos["stop"]:
                close_pos(i, max(pos["stop"], o[i]), "stop")
        # C) signal at this bar's close
        if i >= max(p.slow, p.warmup) and sgn[i] != 0 and sgn[i - 1] != 0 and sgn[i] != sgn[i - 1]:
            want = int(sgn[i]) if (p.side == "both" or sgn[i] == 1) else 0
            orders = []
            if pos is not None and pos["side"] != want:
                orders.append(dict(action="exit"))
            if want != 0 and (pos is None or pos["side"] != want):
                orders.append(dict(action="enter", side=want, stop_dist=p.stop_mult * a[i]))
            pending = orders or None
    state = dict(position=pos, pending=pending, last_ts=idx[-1] if n else None,
                 ema_fast=ef[-1] if n else None, ema_slow=es[-1] if n else None, atr=a[-1] if n else None,
                 regime=int(sgn[-1]) if n else 0)
    return trades, state


def stats(trades, years):
    if not trades:
        return dict(n=0)
    t = pd.DataFrame(trades)
    r = (t.net / t.risk).values
    gp, gl = t.net[t.net > 0].sum(), -t.net[t.net < 0].sum()
    eq = np.cumsum(r); dd = (np.maximum.accumulate(eq) - eq).max()
    pct = (t.net / t.entry * 100).sum()
    return dict(n=len(t), win=round((t.net > 0).mean() * 100, 1), avgR=round(r.mean(), 3), totR=round(r.sum(), 1),
                PF=round(gp / gl, 2) if gl > 0 else np.inf, maxDD_R=round(dd, 1), annPct=round(pct / years, 1),
                stops=int((t.reason == "stop").sum()))

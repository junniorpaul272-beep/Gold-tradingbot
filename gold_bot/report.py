"""Human-readable run report (printed to the Actions log and written to the run's Summary page)."""
import numpy as np, pandas as pd
from .engine import ema, atr
from .sizing import size_position


def _f(x, d=2):
    return f"{x:,.{d}f}"


def build_report(bars, params, accounts, st, contract, msgs, info=None, n_1h=None, last_1h=None, now=None, new_bars=0, fetch_error=None):
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    L = []
    w = L.append
    w(f"## Gold bot run report  ({now:%Y-%m-%d %H:%M} UTC / {now.tz_convert('Africa/Lagos'):%H:%M} Lagos)")
    if fetch_error:
        w(f"**DATA ERROR:** {fetch_error}\nNo decision made this run.")
        return "\n".join(L)
    c = bars.close.values; h = bars.high.values; l = bars.low.values
    ef, es, a = ema(c, params.fast), ema(c, params.slow), atr(h, l, c, params.atr_n)
    sgn = np.sign(ef - es)
    last = bars.index[-1]
    nxt = last + pd.Timedelta("8h")
    age_h = (now - (last + pd.Timedelta("4h"))).total_seconds() / 3600
    w("\n### Data")
    w(f"- Symbol XAU/USD | 1h bars fetched: {n_1h} | last 1h bar: {last_1h} | credits used/left: {(info or {}).get('credits_used')}/{(info or {}).get('credits_left')}")
    w(f"- Last CLOSED 4h bar: {last:%Y-%m-%d %H:%M} UTC (closed {age_h:.1f}h ago) | next 4h bar closes {nxt:%Y-%m-%d %H:%M} UTC")
    w(f"- New closed bars processed this run: {new_bars}")
    w("\n### Last 6 closed 4h bars")
    w("| bar start (UTC) | open | high | low | close | EMA fast | EMA slow |\n|---|---|---|---|---|---|---|")
    for i in range(len(bars) - 6, len(bars)):
        w(f"| {bars.index[i]:%m-%d %H:%M} | {_f(bars.open.iloc[i])} | {_f(h[i])} | {_f(l[i])} | {_f(c[i])} | {_f(ef[i])} | {_f(es[i])} |")
    cross_idx = [i for i in range(1, len(sgn)) if sgn[i] != sgn[i - 1] and sgn[i] != 0]
    lc = cross_idx[-1] if cross_idx else None
    reg = "UP (fast above slow)" if sgn[-1] > 0 else "DOWN (fast below slow)"
    gap = ef[-1] - es[-1]
    w("\n### Indicators on the latest closed bar")
    w(f"- Close {_f(c[-1])} | EMA{params.fast} {_f(ef[-1])} | EMA{params.slow} {_f(es[-1])} | gap {gap:+.2f} ({gap / a[-1]:+.2f} ATR)")
    w(f"- Trend regime: {reg}")
    if lc is not None:
        w(f"- Last cross: {bars.index[lc]:%Y-%m-%d %H:%M} UTC, {len(sgn) - 1 - lc} bars ago ({'bullish' if sgn[lc] > 0 else 'bearish'})")
    prev_gap = ef[-2] - es[-2]
    w(f"- Gap trend: {prev_gap:+.2f} -> {gap:+.2f} ({'widening' if abs(gap) > abs(prev_gap) else 'narrowing, cross risk' if abs(gap) < abs(prev_gap) else 'flat'})")
    w(f"- ATR{params.atr_n} {_f(a[-1])} | stop distance {params.stop_mult:g} x ATR = {_f(params.stop_mult * a[-1])}")
    just_crossed = len(sgn) > 1 and sgn[-1] != sgn[-2]
    want = int(sgn[-1]) if (params.side == "both" or sgn[-1] > 0) else 0
    w("\n### Entry conditions (new signal needs ALL)")
    w(f"- {'YES' if just_crossed else 'NO '} EMA cross on this bar's close")
    w(f"- {'YES' if want != 0 else 'NO '} direction allowed by mode '{params.side}'" + ("" if want else " (short blocked in long-only)"))
    w(f"- {'YES' if len(bars) > max(params.slow, params.warmup) else 'NO '} enough history ({len(bars)} bars)")
    w(f"- {'YES' if age_h < 2 else 'NO '} data fresh (latest bar closed {age_h:.1f}h ago)")
    w(f"- Result: {'SIGNAL' if just_crossed and want else 'no signal this bar'}")
    w("\n### If a signal fired right now, sizing would be")
    d = want or int(sgn[-1]) or 1
    stop = c[-1] - d * params.stop_mult * a[-1]
    for k, ac in accounts.items():
        eq = st["accounts"][k]["equity"]
        s = size_position(eq, c[-1], stop, ac["risk_pct"], ac["cap_pct"], contract)
        out = f"{s['lots']:.2f} lots, risk ${s['risk_usd']:,.2f} ({s['risk_pct_actual']:.2f}%)" if s["lots"] else "SKIP"
        w(f"- {ac['label']} (equity ${eq:,.2f}, target {ac['risk_pct']:g}%, cap {ac['cap_pct']:g}%): {s['status']} -> {out}" + (f" | {s['note']}" if s["note"] else ""))
    w("\n### Accounts (paper)")
    for k, ac in accounts.items():
        a_ = st["accounts"][k]; p = a_["position"]
        line = f"- {ac['label']}: equity ${a_['equity']:,.2f} | closed {a_['closed']} (wins {a_['wins']}) | skipped {a_['skipped']} | "
        if p:
            upl = (c[-1] - p["entry"]) * p["side"] * p["lots"] * contract.oz_per_lot
            line += (f"OPEN {'LONG' if p['side'] == 1 else 'SHORT'} {p['lots']:.2f} lots @ {_f(p['entry'])}, stop {_f(p['stop'])} "
                     f"({abs(c[-1] - p['stop']):.2f} away), unrealised ${upl:+,.2f}")
        else:
            line += "flat"
        w(line)
    w("\n### Events this run")
    w("\n".join(f"- {m}" for m in msgs) if msgs else "- none (no new signal, stop or exit)")
    return "\n".join(L)

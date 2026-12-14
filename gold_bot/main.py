"""One run = one look at the market. Safe to call as often as you like: it only acts when a NEW closed 4h bar exists."""
import json, os, sys
import pandas as pd
from . import config as C
from . import data, ledger, notify, report
from .engine import simulate


def _fmt(x):
    return f"{x:,.2f}"


def process_bar(bars, ts, st, accounts, params, contract, cost, trade_log, msgs):
    """Handle ONE newly closed bar `ts` (bars includes it as the last row)."""
    bar = bars.loc[ts].to_dict(); close = bar["close"]
    # 1) protective stops from the bar that just closed
    for k, acct in st["accounts"].items():
        px = ledger.check_stop(acct, bar) if acct["position"] and pd.Timestamp(acct["position"]["ts"]) < ts else None
        if px is not None:
            rec = ledger.close_position(acct, px, ts, "stop", contract, cost, trade_log)
            msgs.append(f"[{accounts[k]['label']}] STOP HIT @ {_fmt(px)}  pnl ${rec['pnl']:+,.2f}  equity ${rec['equity']:,.2f}")
    # 2) signal on this close
    _, s = simulate(bars, params, cost)
    for order in (s["pending"] or []):
        if order["action"] == "exit":
            for k, acct in st["accounts"].items():
                if acct["position"]:
                    rec = ledger.close_position(acct, close, ts, "cross", contract, cost, trade_log)
                    msgs.append(f"[{accounts[k]['label']}] EXIT (EMA cross) @ ~{_fmt(close)}  pnl ${rec['pnl']:+,.2f}  equity ${rec['equity']:,.2f}")
        else:
            d, sd = order["side"], order["stop_dist"]
            stop = close - d * sd
            for k, acct in st["accounts"].items():
                if acct["position"]:
                    continue
                r = ledger.open_position(acct, accounts[k], d, close, stop, ts, contract)
                z = r["sizing"]; side = "BUY" if d == 1 else "SELL"
                if r["kind"] == "SKIP":
                    msgs.append(f"[{accounts[k]['label']}] {side} signal SKIPPED: {z['note']}")
                else:
                    msgs.append(f"[{accounts[k]['label']}] {side} XAUUSD @ ~{_fmt(close)}  stop {_fmt(stop)} ({_fmt(sd)} away)  "
                                f"lots {z['lots']:.2f}  risk ${z['risk_usd']:,.2f} ({z['risk_pct_actual']:.2f}%)"
                                + (f"\n   note: {z['note']}" if z["note"] else ""))
    return s


def run_once(bars4h, state_dir=None, send=True, params=None, accounts=None, contract=None, cost=None):
    state_dir = state_dir or C.STATE_DIR
    params, accounts = params or C.PARAMS, accounts or C.ACCOUNTS
    contract, cost = contract or C.CONTRACT, C.COST_PER_OZ if cost is None else cost
    sp, tp = os.path.join(state_dir, "state.json"), os.path.join(state_dir, "trades.jsonl")
    st = ledger.load(sp, accounts)
    bars = bars4h.iloc[-C.RUN_BARS:]
    last = bars.index[-1]
    msgs, trade_log = [], []
    if st["last_bar"] is None:                       # first run: no historical alerts
        _, s = simulate(bars, params, cost)
        reg = {1: "UP (fast EMA above slow)", -1: "DOWN (fast EMA below slow)", 0: "flat"}[s["regime"]]
        msgs.append(f"Gold bot online. Last closed 4h bar {last:%Y-%m-%d %H:%M} UTC, close {_fmt(bars.close.iloc[-1])}. "
                    f"Trend regime: {reg}. Not entering mid-trend; waiting for the next EMA {params.fast}/{params.slow} cross. "
                    f"Mode: {params.side}. Accounts: " + ", ".join(a["label"] for a in accounts.values()))
    else:
        prev = pd.Timestamp(st["last_bar"])
        for ts in bars.index[bars.index > prev]:
            process_bar(bars.loc[:ts], ts, st, accounts, params, contract, cost, trade_log, msgs)
    st["last_bar"] = str(last)
    ledger.save(sp, st)
    if trade_log:
        with open(tp, "a") as f:
            for r in trade_log:
                f.write(json.dumps(r) + "\n")
    if msgs and send:
        notify.send("\n".join(msgs), C.TELEGRAM_TOKEN, C.TELEGRAM_CHAT)
    return msgs, st


def _publish(text):
    print(text)
    p = os.getenv("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a") as f:
            f.write(text + "\n")


def main():
    try:
        d, info = data.fetch_1h(C.SYMBOL, C.TWELVE_KEY, C.FETCH_1H_BARS)
    except Exception as e:
        _publish(report.build_report(None, C.PARAMS, C.ACCOUNTS, None, C.CONTRACT, [], fetch_error=e))
        raise
    raw = d[C.SYMBOL]
    bars = data.to_closed_4h(raw)
    prev = ledger.load(os.path.join(C.STATE_DIR, "state.json"), C.ACCOUNTS)["last_bar"]
    new_bars = len(bars[bars.index > pd.Timestamp(prev)]) if prev else 0
    msgs, st = run_once(bars)
    _publish(report.build_report(bars.iloc[-C.RUN_BARS:], C.PARAMS, C.ACCOUNTS, st, C.CONTRACT, msgs, info,
                                 len(raw), raw.index[-1], new_bars=new_bars))


if __name__ == "__main__":
    sys.exit(main())

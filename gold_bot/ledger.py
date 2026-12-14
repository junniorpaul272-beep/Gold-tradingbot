"""Paper ledger per account. State is JSON (committed by the workflow); every close is appended to trades.jsonl."""
import json, os
from .sizing import size_position


def load(path, accounts):
    if os.path.exists(path):
        with open(path) as f:
            st = json.load(f)
    else:
        st = dict(last_bar=None, accounts={})
    for k, a in accounts.items():
        st["accounts"].setdefault(k, dict(equity=a["start"], position=None, closed=0, wins=0, skipped=0, peak=a["start"]))
    return st


def save(path, st):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(st, f, indent=1, default=str)


def open_position(acct, cfg, side, entry, stop, ts, contract):
    """Returns (msg_dict) and mutates acct. status SKIP_* leaves the account flat."""
    s = size_position(acct["equity"], entry, stop, cfg["risk_pct"], cfg["cap_pct"], contract)
    if s["status"].startswith("SKIP"):
        acct["skipped"] += 1
        return dict(kind="SKIP", sizing=s)
    acct["position"] = dict(side=side, entry=entry, stop=stop, lots=s["lots"], ts=str(ts), risk_usd=s["risk_usd"])
    return dict(kind="ENTER", sizing=s)


def close_position(acct, px, ts, why, contract, cost_per_oz, trade_log):
    p = acct["position"]
    oz = p["lots"] * contract.oz_per_lot
    pnl = (px - p["entry"]) * p["side"] * oz - cost_per_oz * oz
    acct["equity"] += pnl
    acct["peak"] = max(acct["peak"], acct["equity"])
    acct["closed"] += 1; acct["wins"] += pnl > 0
    acct["position"] = None
    rec = dict(entry_ts=p["ts"], exit_ts=str(ts), side=p["side"], entry=p["entry"], exit=px, lots=p["lots"],
               reason=why, pnl=round(pnl, 2), equity=round(acct["equity"], 2), r=round(pnl / p["risk_usd"], 2) if p["risk_usd"] else None)
    trade_log.append(rec)
    return rec


def check_stop(acct, bar):
    """bar: dict(open,high,low,close). Returns stop fill price or None. Gap through stop fills at the open."""
    p = acct["position"]
    if not p:
        return None
    if p["side"] == 1 and bar["low"] <= p["stop"]:
        return min(p["stop"], bar["open"])
    if p["side"] == -1 and bar["high"] >= p["stop"]:
        return max(p["stop"], bar["open"])
    return None

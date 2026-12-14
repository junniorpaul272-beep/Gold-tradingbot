"""Twelve Data fetch (free tier friendly). One request can carry several symbols: cost = 1 credit per symbol."""
import time
import pandas as pd
import requests

URL = "https://api.twelvedata.com/time_series"


class FeedError(Exception):
    pass


def fetch_1h(symbols, key, outputsize=3000, retries=3, session=None, sleep=time.sleep):
    """Returns (dict symbol->DataFrame[open,high,low,close] UTC index, info{credits_used, credits_left})."""
    syms = [symbols] if isinstance(symbols, str) else list(symbols)
    params = dict(symbol=",".join(syms), interval="1h", outputsize=outputsize, apikey=key,
                  timezone="UTC", format="JSON", order="ASC")
    get = (session or requests).get
    last = "unknown"
    for a in range(retries):
        try:
            r = get(URL, params=params, timeout=30)
        except Exception as e:
            last = f"network: {e}"; sleep(2 ** a); continue
        if r.status_code == 429:
            last = "429 rate limit (8/min or 800/day)"; sleep(20 * (a + 1)); continue
        try:
            js = r.json()
        except Exception as e:
            last = f"bad json: {e}"; sleep(2 ** a); continue
        info = dict(credits_used=r.headers.get("api-credits-used"), credits_left=r.headers.get("api-credits-left"))
        if js.get("status") == "error" or js.get("code") in (400, 401, 403, 404, 429):
            last = f"{js.get('code')}: {js.get('message')}"
            if js.get("code") in (400, 401, 403, 404):
                raise FeedError(last)          # plan/symbol/key problems will not fix themselves
            sleep(20 * (a + 1)); continue
        out = {}
        blocks = {syms[0]: js} if len(syms) == 1 else js
        for s in syms:
            b = blocks.get(s)
            if not b or "values" not in b:
                msg = (b or {}).get("message", "missing from response")
                raise FeedError(f"{s}: {msg}")
            df = pd.DataFrame(b["values"])
            df.index = pd.to_datetime(df["datetime"], utc=True)
            df = df[["open", "high", "low", "close"]].astype(float).sort_index()
            out[s] = df[~df.index.duplicated()]
        return out, info
    raise FeedError(last)


def to_closed_4h(df1h, now=None, rule="4h"):
    """Resample 1h -> 4h (UTC aligned) and keep only bars whose full window has ended."""
    now = pd.Timestamp.now(tz="UTC") if now is None else pd.Timestamp(now, tz="UTC") if pd.Timestamp(now).tzinfo is None else pd.Timestamp(now).tz_convert("UTC")
    # a 1h bar is closed only once its hour has finished
    d = df1h[df1h.index + pd.Timedelta(hours=1) <= now]
    d = d[~((d.high == d.low) & (d.open == d.close))]      # flat filler bars
    b = d.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    step = pd.Timedelta(rule)
    return b[b.index + step <= now]

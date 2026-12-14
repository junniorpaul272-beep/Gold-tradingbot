"""Run once with your key: proves whether XAU/USD and GBP/USD can be pulled together on YOUR Twelve Data plan."""
import os, sys, time
from gold_bot import data

key = os.getenv("TWELVE_DATA_KEY") or (sys.argv[1] if len(sys.argv) > 1 else "")
if not key:
    sys.exit("set TWELVE_DATA_KEY")
for label, syms in (("XAU/USD alone", ["XAU/USD"]), ("GBP/USD alone", ["GBP/USD"]), ("BOTH in one request", ["XAU/USD", "GBP/USD"])):
    try:
        out, info = data.fetch_1h(syms, key, outputsize=50, retries=1)
        print(f"OK   {label}: " + ", ".join(f"{s} {len(d)} bars last {d.index[-1]}" for s, d in out.items()) + f" | credits {info}")
    except Exception as e:
        print(f"FAIL {label}: {e}")
    time.sleep(8)

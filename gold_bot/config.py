"""All tunables in one place. Strategy numbers come from research/optimize.py (4h EMA plateau, not a single best cell)."""
import os
from .engine import Params
from .sizing import Contract

SYMBOL = "XAU/USD"
COMPANION_SYMBOL = "GBP/USD"        # only used by feed_check.py (proves both can be pulled on one key)
FETCH_1H_BARS = 3000                # ~125 days of 1h -> ~750 4h bars; 1 credit per symbol per call
TF_RULE = "4h"                      # resampled from 1h, aligned to 00/04/08/12/16/20 UTC
RUN_BARS = 600                      # 4h bars fed to the engine each run (EMA/ATR warm-up is ample)

# default 'both'; 'long' made about the same money with half the trades in research (shorts net ~0). Change here.
PARAMS = Params(fast=12, slow=26, side=os.getenv("GOLD_SIDE", "both"), atr_n=14, stop_mult=3.0)
COST_PER_OZ = 0.30                  # round-trip $/oz assumed (spread+slippage); matches the backtest
CONTRACT = Contract()               # 100 oz/lot, 0.01 min lot. Cent/micro brokers: edit oz_per_lot / min_lot.

# risk_pct = target risk per trade, cap = max risk allowed when forced up to the minimum lot.
ACCOUNTS = {
    "5k":  dict(label="$5,000", start=5000.0, risk_pct=1.0, cap_pct=3.0, mode="trade"),
    "2k":  dict(label="$2,000", start=2000.0, risk_pct=1.0, cap_pct=4.0, mode="trade"),
    # $20 cannot size a protective 3xATR stop on a 0.01 lot (risk is $20-100+ per trade). Alert-only/paper:
    "20":  dict(label="$20",    start=20.0,   risk_pct=2.0, cap_pct=10.0, mode="trade"),
}
STATE_DIR = os.getenv("GOLD_STATE_DIR", "state")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT = os.getenv("TELEGRAM_CHAT_ID", "")
TWELVE_KEY = os.getenv("TWELVE_DATA_KEY", "")

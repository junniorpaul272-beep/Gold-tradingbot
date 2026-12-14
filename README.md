# Gold trend bot (XAU/USD, 4h EMA 12/26 crossover)

Alerts + paper ledger for three account sizes ($5,000 / $2,000 / $20). It does not place orders; you take the trade on your demo/live account.

## Strategy
- 4h bars (built from Twelve Data 1h, aligned 00/04/08/12/16/20 UTC). Decisions on closed bars only.
- Fast EMA 12 crosses slow EMA 26 -> enter in that direction (default both sides; `GOLD_SIDE=long` for long only).
- Hard stop 3 x ATR(14). Cross against you -> exit (and flip). After a stop-out, wait for the next cross.
- Sizing: 1% risk per trade (lots rounded down); if below 0.01 lot, uses 0.01 only when its risk is within the account's cap, else the trade is skipped and the alert says why.

## Setup
1. New repo, copy this folder. Secrets: `TWELVE_DATA_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (same ones as your other bots).
2. Run the **feed-check** workflow once. It tests XAU/USD alone, GBP/USD alone and both in one request, and prints credits.
3. cron-job.org: POST to `https://api.github.com/repos/<you>/<repo>/actions/workflows/gold_bot.yml/dispatches` with body `{"ref":"main"}` at minute 02 of hours 0,4,8,12,16,20 UTC (6 runs/day = 6 credits/day).
4. The first run only sends a status message (no history alerts, and it never enters mid-trend).

## Files
`gold_bot/engine.py` (shared by backtest and live), `sizing.py`, `data.py`, `ledger.py`, `main.py`; `backtest.py`; `research/` (parameter grid, account sim); `tests/` (`pytest`).

## Honest limits
- Edge came largely from gold's 2020-26 uptrend; shorts net about zero; 2020-23 returns were small (+2.5-6%/yr), 2023-26 strong (+18-23%/yr). Expect long flat/losing stretches.
- Costs assumed $0.30/oz round trip. Check your broker's spread.
- Not tested live against Twelve Data (no network where this was built).

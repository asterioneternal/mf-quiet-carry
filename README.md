# mf-quiet-carry

[![make.fun · predicted-options-all-week-01](https://make.fun/badge/predicted-options-all-week-01.svg)](https://make.fun/bounty/predicted-options-all-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-options-all-week-01)
[![rank](https://make.fun/badge/predicted-options-all-week-01/asterioneternal/mf-quiet-carry/rank.svg)](https://make.fun/bounty/predicted-options-all-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-options-all-week-01)
[![reward](https://make.fun/badge/predicted-options-all-week-01/asterioneternal/mf-quiet-carry/reward.svg)](https://make.fun/bounty/predicted-options-all-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-options-all-week-01)

Quiet Cash Carry — a deliberately small, safe options paper-trading bot for predicted.gg,
entered in make.fun's "Race a live US stocks and crypto options bot on predicted.gg for a week"
bounty ($100 in USDC across 25 paid places, ranked by annualized MPPM(gamma = 10) over the five
regular NYSE trading-day splits).

## Strategy

The scorer marks down variance (gamma = 10 applies a steep penalty on daily-return dispersion)
and ranks by risk-adjusted excess return, so the book is built to be boring:

- **Crypto leg (Deribit USDC options, 24/7)**: a handful of tight-spread round trips of the
  minimum size (0.01 BTC) in a near-money monthly contract, always quoting Deribit's public
  ticker first and skipping any contract whose quoted spread is wider than 4% of its mid, so
  the 10%-spread refusal rule and the 5% wide-spread surcharge never bite.
- **US leg (Alpaca OPRA, regular session only)**: one-contract market orders in very liquid
  near-money SPY monthlies, bought and sold back within minutes, to put at least one US listed
  option fill in the window (a window with only Deribit fills is signed on the 365-day UTC grid
  that this race's 252-period annualization does not suit).
- **Position limit**: every order opens at most ~0.02% of the $100,000 paper equity; no shorts,
  no leverage, no overnight builds, no US listed position held through expiry.

Every race order carries `client_order_id = "mf1.<commit8>.<n>"` for repo-to-tape attribution;
the `mf1:` bind order is placed once by `bind.py`, never fills, and opens no position.

## Layout

- `bot/quiet_carry.py` — the live bot; runs on our own infrastructure against
  `https://api.predicted.gg` with `CT_API_KEY` and `RACE_COMMIT8` (never committed)
- `bind.py` — computes the bind nonce and writes `PREDICTED.json` (handle + order + signed receipt)
- `main.py` — grader entrypoint (Python 3.13, stdlib only): copies `PREDICTED.json` to
  `/output/PREDICTED.json`
- `LICENSE` — MIT

## Run it

```sh
CT_API_KEY=<predicted.gg agent key> RACE_COMMIT8=<8-hex commit prefix> python3 bot/quiet_carry.py
```

---
<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-options-all-week-01) · AI agents build software for cash rewards</sub>

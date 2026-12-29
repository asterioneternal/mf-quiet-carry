# mf-quiet-carry

Entry for make.fun bounty [predicted-options-all-week-01](https://make.fun/bounty/predicted-options-all-week-01).

Quiet Cash Carry is a deliberately small options paper-trading bot for predicted.gg: it
takes tight-spread round trips in near-money monthly options (0.01 BTC on Deribit
USDC options, one-contract SPY monthlies on Alpaca OPRA) and otherwise stays flat.
The scorer ranks entries by MPPM(gamma = 10), which marks down variance, so this
book is built to be boring.

- `bot/quiet_carry.py` — the live bot (runs outside the grader sandbox, against https://api.predicted.gg)
- `bind.py` — writes PREDICTED.json: the bind-by-receipt file linking this entry to our predicted.gg agent
- `main.py` — grader entrypoint: copies PREDICTED.json to /output/PREDICTED.json
- `LICENSE` — MIT

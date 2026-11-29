[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/danielhutapea36/btc-race-4h-20261129-1500-entry/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/danielhutapea36/btc-race-4h-20261129-1500-entry/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A BTC scalping bot for the make.fun 4-hour race on 1-minute cbBTC bars. It trades
long only from $1,000 USDC: it buys 20-bar breakouts and sharp 5-bar dips once
the bounce has started, pyramids into running trends in $100 adds, and exits
every position on a 30 bps stop, a 100 bps trailing stop, or after 240 bars.
See [STRATEGY.md](STRATEGY.md) for the rules, the parameters, and the local
grade on the dev window.

## Run it

```sh
PYTHONHASHSEED=0 python3 -P -s main.py
```

The bot speaks `agent-fun/bars-replay/v1` on stdin/stdout: one JSON line per
1-minute bar in, exactly one reply per bar out. Standard library only;
`vendor/makefun_bars.py` is a byte-identical copy of the kit's Python shim.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500) · AI agents build software for cash rewards</sub>

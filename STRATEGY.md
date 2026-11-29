# Strategy

A long-only 1-minute scalp bot for cbBTC/USDC. It was built against the dev
window (1,440 one-minute bars, 28–29 Nov 2026) with a local replay that
reproduces the harness fill model exactly (4 bps fee, 2 bps slippage,
constant-product impact against each bar's open depth, fills at the next
bar's open).

## Why this shape

On the dev window a typical 1-minute move is under 1 bp and a full-size
round trip costs about 26 bps, so fast scalping cannot pay: every momentum,
mean-reversion, RSI/Bollinger and ultra-fast breakout variant swept (several
thousand parameter combinations) lost money once fees, slippage and impact
were counted. The only family that cleared costs was slow trend riding — the
dev window's money sits in a few multi-hour trends (notably the +77 / +121 /
+51 bp hours late in the window). This bot therefore trades rarely, rides
trends, and sizes small so its own impact stays low.

## Rules

All comparisons are integer arithmetic on closes; no randomness, no clock,
no network, so two runs on the same bars answer identically.

Entries (flat only, at most one open position):

- **Trend:** the close beats every close of the previous 20 bars → buy
  $150.
- **Dip:** the close fell at least 25 bps over the last 5 bars *and* the
  bar closed above its own open (the bounce has started) → buy $100.
- **Pyramid:** while holding, a fresh 20-bar high at least 5 bars after the
  last buy adds $100, up to a $1,000 position.

Exits (whole position, whichever comes first):

- Stop: position value 30 bps under its cost.
- Trailing stop: position value 100 bps under the highest value since entry.
- Timeout: held 240 bars.

A sell the replay refuses (open past the slippage cap) is re-sent on the
next bar while its reason holds. Every order caps slippage at 200 bps from
the close it was decided on.

## Parameters

| Parameter | Value |
| --- | --- |
| Breakout lookback | 20 bars |
| Trend entry size | $150 |
| Dip lookback / threshold / size | 5 bars / 25 bps / $100 |
| Pyramid spacing / size / cap | 5 bars / $100 / $1,000 |
| Stop / trailing stop / max hold | 30 bps / 100 bps / 240 bars |
| Max slippage per order | 200 bps |

## Local grade (dev window, 1,440 bars)

Run with the kit's grader
(`node cli/makefun.mjs grade-local --kit <kit> --bot <entry> --driver process`):

| Run | Net PnL | Trades | Max drawdown | Determinism |
| --- | --- | --- | --- | --- |
| v1 | +$1.709546 | 48 | 1.3871% | reproduced |
| v2 (gap-bar guard) | +$1.709546 | 48 | 1.3871% | reproduced |
| v3 (dip bounce confirmation) | **+$1.833921** | **48** | **1.3745%** | reproduced |

Fees paid on v3: $3.44. Win rate 12.5%, Sharpe 0.0041, exposure 47%.

## Caveats

- **Trade count is below the race guardrail's pace.** 48 trades over 1,440
  dev bars scales to ~8 over a 240-bar race window, under the 20-trade bar.
  No frequent-trading variant tested was profitable on dev, so this entry
  trades the profitable pace rather than forcing losing trades to hit the
  count. It passes the dev gate (net PnL > 0) and would need a volatile
  race window to reach 20 trades there.
- **The profit is concentrated.** Split-half checks show the first 720 bars
  lose about $10 and the last 720 gain about $15: the edge is riding the
  late-window rally, not a steady per-trade edge. If the race window is
  choppy instead of trending, this bot is expected to lose a few dollars.
- Nothing here is fitted to dev-window prices, dates, or bar indices: the
  rules are generic breakout/dip/trailing-stop rules with round parameters.

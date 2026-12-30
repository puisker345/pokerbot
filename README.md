# GamesGone poker bot

A standard-library Python bot for multiplayer No-Limit Hold'em, built for the Imperial AI Society hackathon in 2026. It combines smoothed opponent statistics, action-conditioned Monte Carlo equity and heuristic betting decisions under a 10 ms decision budget.

The most instructive later correction is small: when rejection sampling exhausted its proposal pool, the fallback could give several opponents the same cards. The current bot samples only from the remaining legal deck. A reproducible stress example shows the original dealing 15 cards with only 9 distinct values, and the correction dealing 15 distinct cards.

## Try it

Use Python 3.12 or later. The bot, engine and examples need no external packages. From the repository root:

    python -m tools.demo
    python -m tools.reproduce_bug
    python -m tools.play --hands 100 --seed 42 --fixed-iters 64

The deterministic decision example holds Ah–Kd on 7c–8d–9s, uses 128 samples, estimates a showdown share of 0.45703125 and raises to 40 chips. Its opponent's VPIP estimate is (12 + 2) / (40 + 5) = 0.311111. The forced-exhaustion example deals four opponent hands without reusing cards.

The play command runs an eight-seat synthetic table against the supplied house bots. It fixes their RNGs and uses a fixed equity iteration count. This is an offline functional example; it does not enforce the tournament deadline or establish playing strength.

For the supplied subprocess runner, including its 10 ms deadline and 10 s round bank:

    python third_party/pokerbots_kit/local_sim.py bot.py --rounds 1 --hands 100 --timeout 10 --seed 42

That path uses wall-clock sampling and unseeded child-process random opponents, so a fixed table seed does not make every action repeatable. The portfolio helpers are added later; the supplied runner is preserved unchanged.

## Where to read

| Start here | What it explains |
|---|---|
| [bot.py](bot.py) | Self-contained corrected 9f entry point: opponent state, preflop rules, equity and action selection |
| [Algorithm walkthrough](docs/ALGORITHM.md) | Information flow, smoothed estimates, sampling and approximate EV |
| [Validation and timings](docs/VALIDATION.md) | Exact commands, evidence, timing boundaries and remaining limitations |
| [Project history](docs/PROJECT_HISTORY.md) | Original candidates and later changes; uncertain final submission |
| [Original snapshots](history/README.md) | Historical 9d/9f sources and provenance |
| [Supplied kit](third_party/README.md) | Tournament engine, protocol, rules and house bots |

The root bot is corrected 9f because it is the later available candidate. Corrected [9d](variants/bot_v9d.py) remains available with the same card fix. This choice is not evidence that 9f was the final submission or the stronger policy.

## Tests

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install -r requirements-test.txt
    .venv/Scripts/python.exe -m pytest -q

On macOS/Linux, use .venv/bin/python instead. Tests cover card uniqueness on three streets, exhausted/ordinary ranges, fixed-iteration replay, observed-statistic updates, evaluator comparisons, legal engine play in three betting structures, chip conservation and source provenance.

The offline workflow runs on Linux/Python 3.12 and Windows/Python 3.13. It checks the examples and subprocess protocol as well as tests; CI does not assert a machine-independent latency bound.

## Runtime and limitations

Monte Carlo work normally targets at most roughly 3 ms, scaled by remaining bank and recent call timings. The routine still has a 16-sample minimum, and transport, learning, scheduling and fallback work cost time. A budget is not a hard guarantee.

Measured results include deadline overruns; [the full timing record](docs/VALIDATION.md) retains them. The original source's stronger timing comments are historical claims, not current guarantees.

This is an exploitative heuristic policy, not an equilibrium solver. Opponent ranges and bet-size EV use approximations; up to four opponents are sampled and extra seats receive a heuristic penalty. An unconditioned fallback restores legal deals without making the estimator an exact posterior sampler. No new win-rate or historical speedup claim is made.

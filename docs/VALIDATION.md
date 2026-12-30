# Validation and timing

## Functional checks

A fresh Windows/Python 3.13.15 environment installed only requirements-test.txt. The documented test command passed 65 cases in 0.40 s. Tests cover:

- 50 card-deal/replay cases: corrected 9d/9f × flop/turn/river × one to four opponents × ordinary/exhausted ranges, plus fixed-iteration determinism.
- Smoothed opponent-count updates, exact wheel/flush/kicker/double-paired-board checks and 1,500 sampled evaluator-order comparisons per candidate against the supplied kit.
- Thirty-hand engine runs for each candidate under no-limit, pot-limit and fixed-limit betting, with raw action checks, inner decision-exception detection and chip conservation.
- Repeated deterministic illustration, preserved original/vendor hashes, and AST comparison showing that the current algorithm differs from the original only by the documented fallback correction.

The evaluator comparison is against the supplied implementation, not an independent proof. The short engine runs do not exhaust all game states. Broad exception handling inside hand-end learning is inherited; the current inner-decision instrumentation does not certify every learning path.

    python -m pip install -r requirements-test.txt
    python -m pytest -q
    python -m tools.demo
    python -m tools.reproduce_bug
    python -m tools.play --hands 100 --seed 42 --fixed-iters 64

Recorded [decision](../results/demo.json), [original-versus-corrected stress case](../results/card-regression.json) and [100-hand example](../results/play-example.json) are later synthetic examples. Their chip outcomes are not evidence of strategy strength.

## Latency reproduction

The final limit is user-confirmed as 10 ms, communicated in person. The bundled kit includes transport in that boundary and uses a 10 s bank per round. An 8 s internal planning bank leaves some intended headroom, but does not cover all external overhead.

Measurements below used Python 3.13.15 on Windows 11, Intel Core Ultra 7 256V, eight logical processors. Candidates and timing modes were run sequentially. Machine load, scheduling and the time-based iteration count can change results. Quantiles use the nearest-rank definition.

    python -m tools.benchmark --mode in-process --hands 1000 --rounds 2 --warmup 50 --seed 1901 --hardware "Intel Core Ultra 7 256V" --out results/local/in-process.json
    python -m tools.benchmark --mode subprocess --hands 1000 --rounds 1 --seed 1903 --hardware "Intel Core Ultra 7 256V" --out results/local/subprocess.json

### In-process Agent.act

One separate 50-hand warm-up, then two 1,000-hand tables per candidate. Cards and seven house policies' RNGs are seeded. Only Agent.act is measured; startup, JSON/pipe transport and hand-end learning are excluded. This mode does not enforce a hard deadline. Raw candidate returns and exceptions caught by Agent.act are counted.

| Candidate | Decisions | p50 ms | p95 ms | p99 ms | Max ms | >10 ms |
|---|---:|---:|---:|---:|---:|---:|
| 9d | 3,774 | 0.0235 | 3.0541 | 3.0735 | 3.2699 | 0 |
| 9f | 3,779 | 0.0262 | 3.0577 | 3.1038 | 20.7764 | 2 |

No internal decision exceptions or illegal returns were counted in these samples. [Full per-street results and source fingerprints](../results/latency-in-process.json).

### Supplied subprocess boundary

One 1,000-hand table per candidate, no separate warm-up; first calls are included. The unchanged kit enforces 10 ms and a 10 s bank and reports its own errors/timeouts. Measurements include its JSON/pipe/thread path; startup is separate. The table seed controls shuffling and house selection, while the random house bot uses an unseeded RNG in its child process.

| Candidate | Measured calls | p50 ms | p95 ms | p99 ms | Max ms | Kit timeouts | Kit errors | Bank-out calls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 9d | 1,985 | 0.1464 | 3.1989 | 3.2603 | 3.5209 | 0 | 0 | 0 |
| 9f | 1,901 | 0.1414 | 3.2051 | 3.2936 | 3.6424 | 0 | 0 | 0 |

Neither candidate ended dead or with a load error. Requested-decision and measured-call counts are both retained in the [raw result](../results/latency-subprocess.json); dead/bank-out calls need not have a measured response. A kit timeout count and the number of observed calls over 10 ms are distinct counters: queue scheduling can produce an over-deadline return without incrementing the timeout counter.

### Earlier results retained

The [earlier corrected in-process review](../results/earlier-review-in-process.json) used seven scripted call/occasional-minimum-raise opponents, rather than the newly packaged house-policy mix. It recorded 0 calls over 10 ms for both candidates, across 4,168 and 4,060 decisions. The [earlier subprocess review](../results/earlier-review-subprocess.json) recorded one 9d timeout and zero 9f timeouts, across 1,949 and 1,904 decisions.

These earlier samples are preserved rather than replaced by the new sample. They used the same corrected candidate algorithm with its earlier descriptive header. The new in-process 9f sample includes two calls over 10 ms despite a typical call taking far less; this is why no unconditional compliance claim is made. None of these samples is a controlled speedup comparison or establishes superiority of one candidate.

## What remains unestablished

- Historical final-submission identity and independent final standings evidence.
- General playing strength, Nash exploitability, statistical edge or reproduced historical replay gains.
- A bound on every decision under the original competition machine, scheduling and sandbox.
- Exact action-conditioned posterior sampling: escape/fallback behaviour and heuristic ranges remain approximations.

The offline CI checks installation, functional tests/examples and subprocess protocol on Linux/Python 3.12 and Windows/Python 3.13. It does not gate on a noisy timing threshold or treat a short house-bot game as a profitability test.

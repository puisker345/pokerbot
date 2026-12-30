# One decision through the bot

## Information and learning

The kit calls Agent.act with the bot's own two cards, the current board, public action history, stacks, bets, pot and legal-action bounds. It does not expose other seats' hidden cards. After the hand, on_hand_end learns from public actions and the cards revealed at showdown. A new Agent starts each table; seat-level state lasts that round.

[Opp](../bot.py#L239) stores action counts. VPIP (voluntarily entering the pot) is estimated as (vpip + 2) / (hands + 5), the mean of a Beta(2,3) update under a Bernoulli model. The prior starts at 0.4; 12 observed voluntary entries in 40 hands give 14/45. Similar smoothed rates describe raises, aggression, folds and selected showdown behaviour. These are pragmatic frequency estimates, not a full Bayesian posterior over strategies.

[_act](../bot.py#L536) reseeds the decision RNG using public state and the bot's own cards, records the current hand, and dispatches to preflop or postflop. Equal seeds are insufficient for exact replay while the stopping rule depends on elapsed time. Fixed iterations remove that source of variation in the examples.

## Preflop

[preflop](../bot.py#L562) maps the hand to one of 169 classes, looks up precomputed equity against different numbers/ranges of opponents and applies position/price rules. 9f adds counts for earlier live raisers and a conservative all-in re-raise filter relative to 9d. These are historical candidate differences; the repository does not establish their effect on tournament strength.

## Postflop equity

[equity](../bot.py#L707):

1. Exclude the hero's cards and visible board from a 52-card deck.
2. Sample a future board and a bounded pool of disjoint candidate holdings.
3. For up to four opponents, compare each pair's precomputed equity to a threshold from smoothed VPIP. A 15% escape probability prevents that threshold being absolute.
4. For the aggressor, optionally reject holdings whose current made-hand category does not meet the action-based requirement; an estimated bluff probability relaxes this condition.
5. When the proposal pool is exhausted, sample an unconditioned pair excluding the full board, hero and all previously dealt holdings.
6. Evaluate the completed hands. Record a win as 1, a tie as the hero's split share, or a loss as 0; average over deals.

Normal mode checks time after at least 16 iterations and stops by 250 iterations. Fixed-iteration mode instead uses the requested count. Opponents beyond the four explicitly sampled multiply the result by 0.85 per extra seat.

The rejection process and escape/fallback rules define an approximation. The final number is not a rigorously calibrated probability under a validated generative opponent model. Conditioning only on hand categories misses betting-line detail and selection effects; the extra-seat penalty is heuristic.

## Choosing an action

[postflop](../bot.py#L789) uses estimated equity, pot odds, opponent folds and special-case rules. Facing a bet, a common comparison is effective equity against call / (pot + call), plus a margin. More specific one-pair, aggression and multiway rules may take precedence.

When checked to, the generic branch compares checking with half-pot, three-quarter-pot and pot bets, occasionally adding an overbet against identified callers. Its approximate bet EV is:

    P(all fold) * pot
      + (1 - P(all fold)) * (equity_if_called * (pot + bet * (1 + expected_callers)) - bet)

The fold probabilities are multiplied across seats, and equity-if-called is shaded heuristically. The model does not solve future betting streets, jointly model correlated actions or optimise the full game tree. The deterministic example's raise comes from this branch.

[raise_to](../bot.py#L511) clamps raises to the state's bounds. The kit can normalise other answers, so tests inspect raw candidate returns before relying on that safety net. Agent.act also catches decision exceptions and falls back to check/fold; the offline player instruments the inner method so those exceptions cannot silently count as successful validation.

## Cost and trade-offs

For I equity iterations, K sampled opponents (at most four), bounded rejection work R and evaluator cost E on at most seven cards, work is approximately O(I × (R + K × E)). Per-deal storage is bounded by the 52-card deck; opponent counters grow with seats. The fallback scans at most 52 cards.

More sampling reduces Monte Carlo variance but consumes the decision deadline and round bank. It does not remove model bias. Legal fallback deals are essential even when a rare failure hardly affects average latency. The source keeps the competition's single-file structure so it can still be inspected and submitted through the original Agent interface.

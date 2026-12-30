# Project history

The bot was built for the GamesGone team at the Imperial AI Society hackathon in November 2026.

## What was available

The user identified 9d or 9f as the possible final candidate and recalls several variants being uploaded. The exact final submission is not established. The historical candidates are under history/originals; their fingerprints are recorded in history/provenance.json. Other intermediate versions and research notes exist outside this small portfolio repository.

9f adds the earlier-live-raiser count and a tight all-in re-raise filter to 9d. It is the default here because it is the later available candidate, not because this review established superior play. The user reports a team finish of 9th of 41; that result has not been independently verified here or assigned specifically to either candidate.

## Later portfolio work

- Corrected exhausted-range fallback in both candidates to prevent repeated cards.
- Replaced the current module header with a concise description and qualified timing statement; strategy descriptions remain in the historical snapshots.
- Added focused regressions, exact model examples, evaluator/engine integration checks, published-source fingerprints and an AST comparison limiting the runtime change to the fallback fix.
- Added deterministic examples, original-versus-corrected failure reproduction and separately scoped timing tools/results.
- Added current documentation and an offline CI workflow.

These changes are later portfolio work, not historical competition features or independently validated strategy improvements. Historic replay gains mentioned in source comments have not been reproduced as a controlled strength result in this repository.

The user confirms redistribution permission for the supplied code and competition kit/assets. The repository includes the original kit needed for offline reproduction. That permission is not a newly selected open-source licence; no licence has been invented for either the bot or the third-party kit.

The final decision limit is user-confirmed as 10 ms, communicated in person, consistent with the bundled kit. A different supplied archive states 25 ms; it is a historical discrepancy, not the limit used by the portfolio benchmarks.

**Contribution note:** Saim Khan wrote the initial codebase himself. In accordance with the hackathon guidelines, he used AI to flag potential issues, then personally made targeted code revisions and directed correctness testing.

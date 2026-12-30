# Maintenance

- Keep the competition Agent self-contained and standard-library-only.
- Preserve history/originals and third_party files byte-for-byte. Document vendor patches separately.
- Use fixed iterations for deterministic demonstrations. Time-budgeted runs depend on machine/load.
- Run python -m pytest -q, python -m tools.demo, and python -m tools.play --hands 30 --fixed-iters 16 before publishing behavioural changes.
- Distinguish timing samples from win-rate evidence and historical results. Do not claim guaranteed 10 ms compliance.
- Keep tokens, real hand histories, chat exports, private application reports and environment files outside Git.

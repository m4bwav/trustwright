bump: minor

- New: a judge at the stop. A Stop hook has a small model check every final answer against the turn's tool log, by `references/verify.md`, and sends it back once when it states something unchecked as fact, cites an unopened page, answers a different question, narrows a claim after a correction, or blames context size. On by default; the plugin option `judge` or `TRUSTWRIGHT_JUDGE=off` switches it off. Each judgement and its cost is logged to `judge.jsonl` in the data folder. Before, the verify method ran only when someone asked for it. Reason: owner decision 2026-12-11.

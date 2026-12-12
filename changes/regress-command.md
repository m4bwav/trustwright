bump: minor

- `trust.py regress run|list|diff`: run a private prompt set through `claude plugin eval`, once per model, and compare runs. Nothing runs without `--go`, the report is never uploaded, and no hook or workflow starts it. Before, there was no way to see what a model or harness release changed on your own prompts. Reason: owner decision 2026-12-12.

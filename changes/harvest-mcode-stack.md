bump: minor

- `trust.py stale <session.jsonl>` says whether a test ran after the last code edit in a session, how that run ended and which files changed since. `check --type code` and the skill's verify step name it. Reason: verify.md already asked for test output "after the last edit", but nothing checked it, and a run from before the last edit reads like proof (harvest of the evidence-first-review skill in MiniMax-AI/mcode-stack, MIT; idea only, no code taken). verify.md and the stop judge are unchanged.

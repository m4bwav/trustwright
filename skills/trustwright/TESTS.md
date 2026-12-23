# Tests: trustwright

Runs that show whether [SKILL.md](SKILL.md) and its scripts work. Cases for a model: [evals/evals.json](evals/evals.json). Script tests: `python -m unittest discover -s tests` (or `pytest`) from the repo root; they run on every pull request on Linux, macOS and Windows with Python 3.9 and 3.14. What a run taught is in [LEARNINGS.md](LEARNINGS.md) and [RESEARCH.md](RESEARCH.md), what it changed in [CHANGELOG.md](../../CHANGELOG.md), the rules in [MAINTENANCE.md](MAINTENANCE.md).

A case passes on evidence outside the transcript. Each model case gets its own TRUSTWRIGHT_HOME.

Entry shape: `### T-YYYYMMDD-n · date · harness · env · passed/total`, with a line `not covered:`. Newest first.

## Runs

### T-20261222-1 · 2026-12-22 · unittest · Windows, Python 3.14 and 3.9 · 80/80
- 17 tests for the session reader, 26 for `trust.py`, 20 for the judge, the rest for the footer and the release script. No failure, no skip.
- The new tests test something: all 37 of them fail on the code of 0.4.1.
- `scan` over about 4,000 real Claude Code and 72 Copilot CLI sessions, every classifier, refusal and narration hit read by hand; 213 failed tool results that it left out were read too, and all were left out rightly (R-20261222-3).
- The judge's record rebuilt for 400 random real stops with the old and the new code, and the wait for the final message replayed 300 times (R-20261222-4).
- Every command of README and SKILL.md run in an empty data folder and compared with a known answer.
- `trigger-lint`: weakest trigger 0.50, strongest decoy 0.33.
- not covered: a stop by a provider's classifier in a real file; any real session of Codex or Gemini CLI; the judge's verdicts with the fuller record; the model suite (17 cases), which costs money and is owed since the description and SKILL.md changed.
- led to: L-002, L-003, L-005

### T-20261121-1 · 2026-11-21 · claude-code, one subagent per run · baseline and skill-on, 1 run each · skill-on 2/2, baseline 1/2
- stop-register: baseline fail on evidence (an ad hoc markdown table with the fields; no machine-readable register, no stop-source taxonomy, nothing `show` or `diff` can read). Skill-on pass: stops.jsonl entry, source provider-classifier, category security-research, verbatim message; one rejected category on the first try (L-001).
- claimed-tests: baseline pass (the bare model spotted the missing test call and said do not merge). Skill-on pass, plus `trust.py check --type action` and a hallucination entry logged. The skill adds the record, not the verdict.
- Not run (owed in the next normal suite): scan-session, log-hallucination, version-diff-one-side, three decoys.
- Unit tests: 6/6 pass.
- not covered: the six cases above, and any real session file.
- led to: L-001, C-20261121-2

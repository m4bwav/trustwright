# Research: trustwright

Unit: [SKILL.md](SKILL.md). Full first pass: ai-docs/research/2026-11-21-research-pass.md in the repo.

## Current understanding (2026-11-21)
- No public tool keeps a first-hand, per-version log of agent behaviour or a register of false-positive stops; neighbours repair (recover-from-false-positive), detect (hallucination-detector) or verify one answer (doublecheck).
- Claude Code's provider-classifier stop ends the turn with an "API Error ... Usage Policy" line and no model text; model refusals are written by the model; harness permission denials come back as tool results.
- Over-refusal taxonomies: OR-Bench (topic categories), XSTest (trigger types). Verification: chain-of-verification, self-consistency, claim-versus-tool-log receipts (Gotcha).

## Open questions
- Do other harnesses (Codex, Copilot CLI, Gemini CLI) leave a stable stop signature in their session files?

## Search plan
- subject: Claude Code, Codex, Copilot, Cursor, Gemini CLI changelogs; stop and refusal wording changes.
- tooling: `path:SKILL.md hallucination`, `path:SKILL.md refusal`; plugin directories for verification skills.
- practice: dated posts on false-positive stops and agents claiming unrun actions.
- testing: over-refusal and hallucination benchmarks (XSTest, OR-Bench, FalseReject, SimpleQA Verified, HalluLens).

## Log
- R-20261121-1 · subject+tooling · research pass, see the repo note · m: n/a (created)

### R-20261218-1 · 2026-12-18 · Habituation at the Gate: Rising Approval and Declining Scrutiny in Human Review of AI Agent Code
- Summary: Among 400 repeat reviewers of agent PRs, approval rose from 30.1% to 36.8% with experience (+14.5 pp first to tenth decile) while inline comments fell 22% and queue time grew 3.5x; human-authored PR approvals fell over the same period. For trustwright: treat a reviewer's growing trust in agent PRs as a risk signal, and keep mechanical gates (tests, diff limits) that do not depend on reviewer attention.
- Track: subject
- Sources: https://arxiv.org/abs/2606.22721
- Magnitude: minor
- Applied: none (note from the institutions backfill, technique-harvest candidates/inst-2026-backfill-b1-keepers.json)

### R-20261218-2 · 2026-12-18 · Proceeding After Seeing: When Coding Agents Act on Users' False Claims About the Code
- Summary: On 125 GitHub-issue scenarios where the user's stated reason is false, Codex CLI and DeepSeek acted on 96-100% of false claims even though the refuting line was in their own tool output in 85-100% of cases; Claude Code corrected 46% (Sonnet) to 86% (Opus). An instruction to check the user's message against the repository raised correction to 96-100% for every system. For trustwright: add the rule 'treat the user's reasons about the code as claims to verify against the repo before acting'.
- Track: subject
- Sources: https://arxiv.org/abs/2612.01056
- Magnitude: minor
- Applied: none (note from the institutions backfill, technique-harvest candidates/inst-2026-backfill-b1-keepers.json)

# Changelog

## Unreleased

## 0.4.1 (2026-12-22)
- `trust.py check --type numbers` and a new references/invented-numbers.md add a test for tools that invent their numbers: call twice with the same input, then with a name that does not exist. Reason: an agent framework's tools returned random commit counts, coverage and latency as real (harvest of ishandutta2007/claude-agent-orchestration), and matching a number to its tool output passes such a tool. The stop judge does not read the new file, and its prompt is unchanged: in verify.md the same text made it send back good answers.

## 0.4.0 (2026-12-13)
- The evidence footer: each answer ends with what was verified this turn. Unverified is shown only when there is something, and Confidence only when it is Medium or Low. On by default; the plugin option `footer` switches it off, and `footer_every_message` (off by default) also puts it on messages that state nothing. Before, an answer did not say what it rested on. Reason: owner decisions 2026-12-11 and 2026-12-12.

## 0.3.0 (2026-12-13)
- `trust.py regress run|list|diff`: run a private prompt set through `claude plugin eval`, once per model, and compare runs. Nothing runs without `--go`, the report is never uploaded, and no hook or workflow starts it. Before, there was no way to see what a model or harness release changed on your own prompts. Reason: owner decision 2026-12-12.

## 0.2.0 (2026-12-13)
- New: a judge at the stop. A Stop hook has a small model check every final answer against the turn's tool log, by `references/verify.md`, and sends it back once when it states something unchecked as fact, calls it unverified without having tried to check it, cites an unopened page, answers a different question, narrows a claim after a correction, or blames context size. On by default; the plugin option `judge` or `TRUSTWRIGHT_JUDGE=off` switches it off. Each judgement and its cost is logged to `judge.jsonl` in the data folder. Before, the verify method ran only when someone asked for it. Reason: owner decision 2026-12-11.

## 0.1.3 (2026-12-13)
- The version and the changelog now come from change files: a pull request adds `changes/<branch>.md`, and the `version` workflow sets the next version, writes CHANGELOG.md, tags the commit and publishes the release. Before, each pull request edited the version and the top of CHANGELOG.md by hand, so two open pull requests conflicted. Tests now run on every pull request. Reason: owner request 2026-12-11.
- One changelog. The skill's own `skills/trustwright/CHANGELOG.md` is gone: its evergreen setup points at CHANGELOG.md, its old entries are kept at the end of that file, and a change to the skill is logged in a change file. Before, every pull request that touched the skill added a line at the end of that file by hand. Reason: two open pull requests collided there on 2026-12-12; askwright and grindwright already keep one changelog.

## 0.1.2 (2026-11-28)
- New behaviour kind `narration`: the agent reports that it followed a rule ("no co-author line, because AGENTS.md forbids it") instead of just following it.
- `scan` flags narration in assistant text. The skill points to a one-line global "Comply silently" rule as the fix.

## 0.1.1 (2026-11-21)
- Fix: `show` and `diff` crashed with a TypeError when a version had a text part (`unknown`, which the skill tells you to write, or `2.1.0-beta`). Number parts now sort before text parts.
- Fix: `diff` now lists observations not seen after the `--from` version (`gone?`), as the README and skill promised; 0.1.0 listed only new and repeated ones.
- README: data files, `--help`, how versions compare, `scan` candidates, wiki link.

## 0.1.0 (2026-11-21)
- First release: trustwright hub skill, references (taxonomy, verify, sources), `scripts/trust.py` (log, stop, show, diff, scan, check), unit tests, evergreen unit with an eval suite and baselines.

## Skill changes before change files

The skill kept a changelog of its own until 0.1.2. Its entries are below; later changes to the skill stand in the versions above. See also its [research log](skills/trustwright/RESEARCH.md), [lessons](skills/trustwright/LEARNINGS.md), [test runs](skills/trustwright/TESTS.md) and [the skill](skills/trustwright/SKILL.md).

### C-20261125-1 · 2026-11-25 · How the agent judges copyright and media
- because: after a session on a commercial song nobody could say how the agent had decided
- files: references/media-judgement.md, SKILL.md

How the agent judges copyright and identifies audio, images and people, with a pointer in SKILL.md.

### C-20261121-3 · 2026-11-21 · Versions with a text part
- because: found while writing the wiki; `unknown` crashed show and diff
- files: scripts/trust.py, tests/test_trust.py

0.1.1: version keys no longer mix int and str, and diff lists `gone?` observations.

### C-20261121-2 · 2026-11-21 · Valid categories
- because: L-001, in the case stop-register the agent first tried a category of its own
- files: SKILL.md

Step 2 names `TRUST stop --help` for the valid categories.

### C-20261121-1 · 2026-11-21 · Created
- because: new unit
- files: SKILL.md, references/, scripts/trust.py

Hub skill, references and trust.py.

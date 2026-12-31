# Changelog

## Unreleased

## 0.7.3 (2026-12-31)
- `trust.py check --type action` asks about a result that says nothing was found: how much was read, and does the same check speak up for a planted case. Before, no list mentioned it. Reason: Curtis, Cybersecurity and AI Auditing (ch. 7 and 9), and three such results from one of the owner's own scripts on the same day (R-20261231-2).

## 0.7.2 (2026-12-31)
- `trust.py check --type code` asks for two things more: after a fix, the removed lines (an error also goes away when the guard, limit or confirmation that raised it does), and for a change that should alter nothing, old against new over many inputs. Before, the list looked for weakened tests only, not for a safeguard dropped from the code itself. Reason: Roth, Claude Code for Infrastructure (ch. 3), and Berton, Claude Code Projects (ch. 8: a refactor passed all its tests while 162 of 576 recorded cases changed). Book rules, unverified: no run with and without the two lines was made.

## 0.7.1 (2026-12-30)
- A log that was saved again as UTF-16, as `>` in Windows PowerShell 5 does, is read, and saved as UTF-8 before a new entry is added. Before, `log` and `stop` put a UTF-8 line at its end and exited with 0, and no entry in it could be read any more. A session file in UTF-16 is read too. Reason: found by running `log` on damaged copies of the file (testwright `badfile`).

## 0.7.0 (2026-12-24)
- `trust.py stale` says `current` only when the session shows the exit code of the tests themselves: nothing but `&&` follows them on the line, or a pipe runs under `set -o pipefail`, or the line prints their status (`; echo "rc=$?"`). A pipe, a `;`, `||`, a loop, a run in the background or past its time limit, a call that was refused or blocked, and an output kept only in part now give `unknown`, and `unknown` names its reason (`reason` in `--json`). Reason: 0.6.0 read the output for signs of trouble when the exit code was hidden, and a failure that the output does not name still passed as `current`. The word lists for that are gone. The price is that an honest `pytest | tail -5` is `unknown` too.
- `failed` needs a failed test named in the output, or a failed run of tests that the runner reports. Every other end with an exit code other than 0 is `unknown`, and the reason gives the code. Reason: `is_error` covers the whole command line, so the code may be that of a linter, a build, `timeout` or a missing program. Both answers exit with 1. A test run with exit code 0 whose output names a failure was `failed` and is `unknown`.
- `none-ran` is no longer given beside a crash (cargo, maven, pytest, `dotnet test`), nor for the "0 test" in npm's line `> shop@1.0.0 test`. `gradlew assemble -x test` and `mvn -DskipTests` are no test run; `go test -list`, `go test -run='^$' -bench=.` and a `mix test` run with every test excluded are no pass. `xargs sed -i`, `find -exec sed -i` and an MCP tool's `pathInProject` count as edits, `py -3.12 -m pytest` as a test run. The summaries of `dotnet test`, `flutter test` and Swift Testing are read, and output with Windows line ends. Reason: three independent checks found them wrong or missing.

## 0.6.0 (2026-12-23)
- `trust.py stale <session.jsonl>` says whether a test ran after the last code edit in a session, how that run ended and which files changed since. A run counts as passed only when its output shows that tests ran, so a filter that matches nothing is `none-ran`, not a pass. When a pipe or `;` hides the exit code, any sign of trouble in the output makes it `unknown`, and so does a cut, a loop or a time limit that could have dropped a failure. Edits made by an MCP tool count as edits. `check --type code` and the skill's verify step name it. Reason: verify.md already asked for test output "after the last edit", but nothing checked it, and a run from before the last edit reads like proof (harvest of the evidence-first-review skill in MiniMax-AI/mcode-stack, MIT; idea only, no code taken). verify.md and the stop judge are unchanged.

## 0.5.0 (2026-12-22)
- `trust.py scan` reads the structure of a session file and no longer searches its lines for words. It takes a folder too and then prints a table: how many files and requests there were per harness and version, and what stopped them. It reads Claude Code, Codex, Copilot CLI and Gemini CLI, names the provider's own category and the model that took over, and counts one refusal once. Before, it knew Claude Code only and reported every line that quoted a refusal. Reason: over about 4,000 real sessions 0.4.1 named 6,669 candidates, and all 46 provider stops among them were false; now 352 candidates remain. None of those sessions held a real provider stop, so what `scan` looks for there comes from documentation, source code and entries that users quote.
- `trust.py stop` takes `--flagged-as` (the provider's own category) and `--switched-to` (the model that took over). The taxonomy page says what a stop looks like in each harness and what can set it off; it quoted a text that Claude Code stopped using in 2.1.219. Reason: by its documentation Claude Code goes on with another model after a flag (https://code.claude.com/docs/en/model-config), so what followed was logged under the wrong model.
- The judge sees the whole turn. The turn starts at the person's last own message; before, a notice that background work had ended counted as the request. The hook waits up to two seconds until the final message is in the transcript, takes the last verdict when the model corrects itself, and logs the Claude Code version and the model it judged. Reason: at 32 % of 400 real stops it had seen only a part of the turn's tool calls, or none, so a checked answer could look unchecked. Its prompt is unchanged, and whether its verdicts get better was not tried.
- `show` and `diff`: versions sort by the rules of semver.org, `diff` calls nothing new or gone when nothing was logged on one side and counts the stops on both, a damaged line in a data file is named and left out, and `--date` must be a date. Reason: `0.180.0-alpha.28` sorted after `0.180.0`, and one damaged line ended both commands with an error.
- `trust.py regress` shows a run that ended on an error, such as a usage limit, as ended without a grade. Reason: since 2.1.299 Claude Code scores such a run 0 without grading it (https://code.claude.com/docs/en/plugin-evals), and `diff` called that a worse answer.
- The skill says who decides that a stop was a false positive (the person, not the stopped model) and treats a person's reasons and a context file's statements about the code as claims to check. `check` asks for the measurement before and after, the result line and the diff of the tests. Reason: two of the agents tested acted on 96 to 100 % of false claims about the code (https://arxiv.org/abs/2612.01056), and 57 % of the pull requests that claim better performance give no measurement (https://arxiv.org/abs/2611.31460).
- The page on copyright and media gives the US terms per year of publication and cites Anthropic's pages on what Claude can take in. Research log, lessons, test runs and eval cases link to each other and have the form that the evergreen checks read. Reason: the terms were right for 2026 only, and both checks failed on the old files.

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

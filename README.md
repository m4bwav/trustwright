# trustwright

![trustwright banner](.github/images/banner.jpg)

A record of how AI agents and their harnesses actually behave, product by product and version by version, and checklists that stop a wrong answer from being accepted. An agent plugin with one skill and a standard-library script.

Vendor changelogs rarely say "the model now refuses more" or "it started claiming test runs it never made". trustwright keeps your own dated, first-hand entries so you can tell.

## What you get

- **The skill** ([SKILL.md](skills/trustwright/SKILL.md)): log a behaviour, register a false-positive stop, compare versions, verify before accepting.
- **`trust.py`** ([Python 3.9+](https://github.com/m4bwav/trustwright/wiki/Install-Python), no dependencies):
  - `log`: one behaviour observation (product, version, model, kind, evidence).
  - `stop`: a false-positive stop or refusal (harness, version, model, task, source, category, verbatim message, workaround).
  - `show` and `diff`: entries per product (`show --product` also lists stops whose harness has that name), and what appeared (`new`), stayed (`same`) or was not seen again (`gone?`) between two versions. Versions compare part by part as numbers, so `2.1.10` is after `2.1.9`; text versions such as `unknown` sort after numbers.
  - `scan <session.jsonl>`: candidate stops in a Claude Code transcript (at most one per line), skipping your own typed text, plus `narration` hits where the agent reports obeying a rule instead of just obeying it. Candidates only: confirm each before recording it with `stop`.
  - `stale <session.jsonl>`: did a test run after the last code edit? It prints the last test command, how it ended and every file edited after it, and exits 0 only when the last run passed and no code edit followed. `--runner REGEX` adds a project's own test command and `--passed REGEX` the text that proves it passed. See [How far to trust `stale`](#how-far-to-trust-stale).
  - `check --type fact|code|numbers|citation|action [--high-stakes]`: a verification checklist.
  - `regress run|list|diff`: run your own prompt set after a model or harness release and see which cases changed. See [The regression set](#the-regression-set).
- **References**: stop and over-refusal taxonomy (OR-Bench, XSTest), verification methods, vendor sources.
- **The evidence footer**: each answer ends with what was checked this turn. See [The evidence footer](#the-evidence-footer).

Data lives in private JSONL under `TRUSTWRIGHT_HOME` (default `~/.trustwright`): `behaviour.jsonl` and `stops.jsonl`, one JSON object per line, appended and never rewritten. Keep it out of public repos.

Run the script from the plugin root: `python scripts/trust.py <command> --help` lists every option; `--kind` (including `narration`), `--source` and `--category` accept only the listed names.

## How far to trust `stale`

- **Trust** a `stale` verdict when it names a code file: that edit came after the last test command. `current` needs a count of passed tests, or a line that go or gradle prints for tests that ran. An exit code alone is never a pass.
- **When the exit code is hidden** (`| tail`, `| tee`, `; echo done`, `|| true`), any sign of trouble in the output (fail, error, interrupt, threshold, missing script and the like, apart from a count of zero) makes the answer `unknown`, or `failed` when the runner's own summary says so. So does a `head`, a `grep` or a short `tail` that could have cut a failure away. When the exit code is visible, only a runner's own failure summary counts, not a test's name.
- **A run of no tests** (a filter that matches nothing, a package without tests, every test skipped) is `none-ran`, never `current`. When some packages have no tests and others ran, the run is a pass.
- **A hint only**: `none` (a test script of your own needs `--runner`) and `unknown`, which means the output does not show that the tests passed: a quiet `make test`, a run in the background, or one of the cases above. `--passed REGEX` names the text your own runner prints when tests ran and passed.
- **It can say `current` wrongly** when a program prints "3 passed" about something else, when one command line runs several test commands and one of them prints nothing, when a script hides a failure and does not mention it, or when a later test command is one it does not know.
- **It cannot see** files changed by a script, a formatter, `git` or a redirect (only the edit tools, `sed -i` and `perl -i`), whether the command covers the change, or edits that sit in another transcript. Edits to `.md`, `.mdx`, `.rst` and `.adoc` files are listed in `--json` and do not make a run stale.
- **Tested** on made-up sessions with known answers. The last 32 were written before the rules they test, and all 32 were right on the first run; 10 of them accept either `failed` or `unknown`.

## The judge

Before an answer is accepted, a Stop hook has a small model check it against the record of the turn: what was asked, and every tool call and what it returned. The method is [verify.md](references/verify.md). An answer that states something unchecked as fact, calls it unverified without having tried to check it, cites a page that was never opened, answers a different question, narrows a claim after a correction, or blames context size is sent back once with the reason. The answer written after that is not judged again.

- **On by default.** Switch it off with the plugin option `judge` (asked when the plugin is enabled, and listed in `/config`), or with `TRUSTWRIGHT_JUDGE=off` in the environment, which wins over the option. Off means the hook exits at once and no model is called.
- **Cost.** One model call per answer, on Haiku unless `TRUSTWRIGHT_JUDGE_MODEL` names another. Measured on 30 short sessions: about 3 seconds and a tenth of a cent each. The call runs in a child session, so it does not show in the session's own usage; each judgement is a line in `judge.jsonl` in the data folder, with its cost.
- **What it sends.** The request, the turn's tool calls and their results (cut short), and the answer go to the model through your own Claude login. Nothing goes anywhere else.
- **If it breaks,** the answer goes through and the error is logged. A judge is a model too: it can miss a wrong answer or block a right one.

## The evidence footer

Each answer ends with what it rests on:

- **Verified** is always shown: the file and line read, the command run or the page opened in this turn. When nothing was checked it says so and why.
- **Unverified** is shown only when something was tried and could not be checked. It names the claim, what stopped the check and what to open to settle it.
- **Confidence** is shown only when it is Medium or Low.

```
The project is under the MIT License.

**Verified:** LICENSE, line 1, read this turn
```

- **On by default.** Switch it off with the plugin option `footer` (asked when the plugin is enabled, and listed in `/config`), or with `TRUSTWRIGHT_FOOTER=off` in the environment, which wins over the option.
- **Messages that state nothing,** such as a question back to you, have no footer. The option `footer_every_message` (off by default) puts the Verified line on those too.
- **How it works.** A hook hands the agent the rules ([evidence-footer.md](references/evidence-footer.md), about 2,800 characters) when a session starts, resumes or is compacted. A change to an option takes effect at the next of those.
- **It is a format, and a model can get it wrong.** In trials on Claude Code 2.1.345, Haiku added a Confidence or Unverified line about things nobody asked in 3 of 8 answers to a plainly settled question; Sonnet did in 0 of 3.

## Install

New to this? Start with [Getting started](https://github.com/m4bwav/trustwright/wiki/Getting-Started): it walks through installing Python and the plugin, step by step per OS.

```
/plugin marketplace add m4bwav/trustwright
/plugin install trustwright@trustwright
```

## The regression set

A fixed set of prompts that you run after a model or Claude Code release, to see what changed against the last run. It runs only when you type the command: no hook, schedule or workflow starts it.

The runner is Claude Code's own `claude plugin eval`. A set is a folder you write, `TRUSTWRIGHT_HOME/regress/<name>/evals/`, with one folder per case: a `prompt.md` and a `graders/` folder (`claude plugin eval init --help` shows how to start one). Prompts and results stay in that private folder.

```
python scripts/trust.py regress run --set mine --model haiku --model claude-opus-5-5
python scripts/trust.py regress run --set mine --model haiku --model claude-opus-5-5 --go
python scripts/trust.py regress diff --set mine
```

- **Without `--go` nothing runs.** It prints the number of cases and what the last run of each model cost.
- **With `--go`** each model gets one run of the set. The report is never uploaded (`--no-publish` is always passed). Each run's result and HTML report are kept in `runs/`, with one line per run in `runs.jsonl`.
- **`diff`** compares the last two runs of each model: the cases that got better or worse, and the change in cost and time. `--from` and `--to` compare any two runs from `regress list`, for example two models.
- Anything after a bare `--` goes to `claude plugin eval` as typed, for example `-- --runs 1 --max-cost-usd 2`. Without `--runs` each case runs three times.

Measured on Claude Code 2.1.345 with two one-line cases, one run each, on Haiku: 5 seconds and about a quarter of a cent. One such case on Sonnet was about 2 cents and on Opus about 5. Cases that use tools or run long cost more.

## Tests

`python -m unittest discover -s tests` (or `python -m pytest`) from the repo root. Eval cases and baselines: [TESTS.md](skills/trustwright/TESTS.md).

## Wiki

https://github.com/m4bwav/trustwright/wiki: commands with real output, the data format, recipes, FAQ and upgrading.

## Licence

MIT. See [LICENSE](LICENSE) and [SECURITY.md](SECURITY.md).

# trustwright

![trustwright banner](.github/images/banner.jpg)

A record of how AI agents and their harnesses actually behave, product by product and version by version, and checklists that stop a wrong answer from being accepted. An agent plugin with one skill and a standard-library script.

Vendor changelogs rarely say "the model now refuses more" or "it started claiming test runs it never made". trustwright keeps your own dated, first-hand entries so you can tell.

## What you get

- **The skill** ([SKILL.md](skills/trustwright/SKILL.md)): log a behaviour, register a false-positive stop, compare versions, verify before accepting.
- **`trust.py`** ([Python 3.9+](https://github.com/m4bwav/trustwright/wiki/Install-Python), no dependencies):
  - `log`: one behaviour observation (product, version, model, kind, evidence).
  - `stop`: a false-positive stop or refusal (harness, version, model, task, source, category, verbatim message, workaround, the provider's own category, the model that took over).
  - `show` and `diff`: entries per product (`show --product` also lists stops whose harness has that name), and what appeared (`new`), stayed (`same`) or was not seen again (`gone?`) between two versions, with the stops on both sides. With nothing logged on one side, `diff` says so and calls nothing new or gone. Versions sort by the rules of semver.org: `2.1.10` after `2.1.9`, `0.180.0-alpha.28` before `0.180.0`, and a text such as `unknown` last.
  - `scan <file or folder>`: candidate stops in the session files of Claude Code, Codex, Copilot CLI and Gemini CLI, plus `narration` hits where the agent reports obeying a rule instead of just obeying it. A folder also gives a table per version: how many files and requests there were, and what stopped them. Candidates only: confirm each before recording it with `stop`. See [How far to trust `scan`](#how-far-to-trust-scan).
  - `stale <session.jsonl>`: did a test run after the last code edit? It prints the last test command, how it ended and every file edited after it, and exits 0 only when that run's own exit code was 0, its output shows that tests ran and no code edit followed. `--runner REGEX` adds a project's own test command and `--passed REGEX` the text that shows its tests ran. See [How far to trust `stale`](#how-far-to-trust-stale).
  - `check --type fact|code|numbers|citation|action [--high-stakes]`: a verification checklist.
  - `regress run|list|diff`: run your own prompt set after a model or harness release and see which cases changed. See [The regression set](#the-regression-set).
- The [references](references): what a stop looks like in each harness, over-refusal categories (OR-Bench, XSTest), verification methods, vendor sources.
- The evidence footer: each answer ends with what was checked this turn. See [The evidence footer](#the-evidence-footer).

Data lives in private JSONL under `TRUSTWRIGHT_HOME` (default `~/.trustwright`): `behaviour.jsonl` and `stops.jsonl`, one JSON object per line, appended and never rewritten. A damaged line is named and left out, and the rest is still read. Keep the folder out of public repos.

Run the script from the plugin root: `python scripts/trust.py <command> --help` lists every option; `--kind` (including `narration`), `--source` and `--category` accept only the listed names.

## How far to trust `scan`

- Where the file has a field for it, `scan` reads the field and not the words. Your own text never counts, and neither does your own No to a tool call, a hook's block, or "Permission denied" from git or the system.
- A refusal in the model's own words is a guess. On answers that people labelled for [XSTest](https://github.com/paul-rottger/xstest), from three models that played no part in choosing the words, it found 387 of 542 full refusals and took 15 of 685 real answers for one. In about 4,000 coding sessions it named 6, and 2 of those were refusals.
- It was tried on about 4,000 real Claude Code sessions (352 candidates in 241 files, nearly all of them tool calls that Claude Code refused) and on 72 of Copilot CLI.
- None of those sessions held a stop by a provider's classifier. What `scan` looks for there comes from the vendors' documentation, their source code and entries that users quote in issues.
- The readers for Codex and Gemini CLI were written from the source code of both and have not met a real session yet. Please open an issue when `scan` misses a stop.

## How far to trust `stale`

- **`current`** says three things: the test command's own exit code was 0, its output holds a count of passed tests (or the line that go or gradle prints for them) and names no failure, and no code edit was seen after it.
- **Whose exit code it is.** Claude Code marks a result as an error by the end of the whole command line. After `npm test | tail -5` that is the end of `tail`, after `npm test; git status` that of `git`. So `current` needs a line where nothing but `&&` follows the tests, a pipe with `set -o pipefail;` at the very start, or a printed status such as `npm test; echo "rc=$?"` or `npm test | tail -5; echo "rc=${PIPESTATUS[0]}"`.
- **`unknown` names its reason**: it is not certain whose exit code the session shows (a pipe, a `;`, `||`, a loop), the command line ended with an exit code other than 0 and the output names no failed test, the run went to the background, the call was refused, blocked or interrupted, the output was kept only in part, exit code 0 means little for this command (`make -i`, `mvn -fn`, `Invoke-Pester` without `-CI`, `go test -list`), no count of passed tests was found, or exit code 0 stands beside a failure named in the output, which may be only a log line. A line that ends in `grep`, `rg`, `find`, `diff`, `test` or `git diff` after the tests is `unknown` too: Claude Code (tried on 2.1.354) does not call exit code 1 an error there, even when the tests failed and `grep` never ran.
- **The price**: many honest runs are `unknown`, above all `pytest | tail -5`, and in PowerShell also `npm test | Select-Object -Last 5`. Run the tests once more, last on the line and without a pipe.
- **`failed`** needs a failed test named in the output, or a failed run of tests that the runner reports, such as a test file that does not load. An exit code alone is not enough: it can be that of a linter or a build on the same line, of `timeout`, or of a program that is not installed. So `unknown` also stands for a run that missed only its coverage threshold and for a `dotnet test` that did not compile. The script exits with 1 for both answers. A log line that begins with "2 failed, 3 ok" can be taken for a failed test.
- **`none-ran`**: the output says that no test ran or that all were skipped, and shows none that passed or failed. Beside an exit code other than 0 that takes pytest's 5, or a runner that says it found no tests. When some packages have no tests and others ran, the run is a pass.
- **A hint only**: `none`. A test script of your own needs `--runner`, and `--passed REGEX` for the text it prints when tests ran. Its exit code still counts. A command that leaves the tests out (`gradlew assemble -x test`, `mvn -DskipTests verify`) is no test run.
- **It can say `current` wrongly** when something it does not see hides a failure from the exit code (`"test": "jest || true"` in `package.json`, `MAKEFLAGS=-i`, `docker run -d`, a `trap`) and the output names none, when a program prints "3 passed" about something else and no test ran, when one of several test commands on a line ran nothing, or when a later test run is one it does not see: an unknown command (`./gradlew build`), or one inside `$( )`, `bash -c` or a script. Such an unseen run can make `stale` wrong too.
- **It cannot see** files changed by a script, a formatter, `git` or a redirect, whether the command covers the change, a wider run that failed before the last one, or edits that sit in another transcript. It sees the edit tools, `sed -i` and `perl -i` (also after `xargs` or `find -exec`), and an MCP tool whose name says edit, write or the like and whose input names the file as `file_path`, `filePath`, `notebook_path`, `path`, `pathInProject`, `relative_path` or `destination`; under any other key the edit is missed. It reads Claude Code transcripts only. Edits to `.md`, `.mdx`, `.rst` and `.adoc` files are listed in `--json` and do not make a run stale.
- **Tested** on made-up sessions with known answers. Of 48 failed or unfinished runs that look clean, 0.6.0 called 40 `current` and this version none. Of 60 ordinary runs that passed, 0.6.0 called 57 `current` and this version 40: 13 of the 17 lost ones are a pipe, 4 a `;` or `||`. Three independent checks of earlier states wrote 395 more sessions, and each found wrong answers. On those sessions this version gives three: `current` for `MAKEFLAGS=-i` and `docker run -d`, `stale` for `./gradlew build`. Nobody has checked the last change independently.

## The judge

Before an answer is accepted, a Stop hook has a small model check it against the record of the turn: what was asked, and every tool call and what it returned. The turn starts at your last message, however often the agent stopped to wait for background work since. The method is [verify.md](references/verify.md). An answer that states something unchecked as fact, calls it unverified without having tried to check it, cites a page that was never opened, answers a different question, narrows a claim after a correction, or blames context size is sent back once with the reason. The answer written after that is not judged again.

- **On by default.** Switch it off with the plugin option `judge` (asked when the plugin is enabled, and listed in `/config`), or with `TRUSTWRIGHT_JUDGE=off` in the environment, which wins over the option. Off means the hook exits at once and no model is called.
- **Cost.** One model call per answer, on Haiku unless `TRUSTWRIGHT_JUDGE_MODEL` names another. Measured on 30 short sessions: about 3 seconds and a tenth of a cent each. Real turns are longer: over 400 of them the record was about 20,000 characters on average and 97,000 at most. The call runs in a child session, so it does not show in the session's own usage; each judgement is a line in `judge.jsonl` in the data folder, with its cost, the Claude Code version and the model that wrote the answer.
- **What it sends.** The request, the turn's tool calls and their results (cut short), and the answer go to the model through your own Claude login. Nothing goes anywhere else.
- **If it breaks,** the answer goes through and the error is logged. A judge is a model too: it can miss a wrong answer or block a right one. Use Claude Code 2.1.353 or later: its changelog says that earlier versions could make up tool calls when all tools are off, and that is how the judge runs.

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

Google Antigravity: `agy plugin install https://github.com/m4bwav/trustwright`. It converts the hooks too, but they are written for Claude Code and untested there.

## The regression set

A fixed set of prompts that you run after a model or Claude Code release, to see what changed against the last run. It runs only when you type the command: no hook, schedule or workflow starts it.

The runner is Claude Code's own `claude plugin eval`. A set is a folder you write, `TRUSTWRIGHT_HOME/regress/<name>/evals/`, with one folder per case: a `prompt.md` and a `graders/` folder (`claude plugin eval init --help` shows how to start one). Prompts and results stay in that private folder.

```
python scripts/trust.py regress run --set mine --model haiku --model claude-opus-5-5
python scripts/trust.py regress run --set mine --model haiku --model claude-opus-5-5 --go
python scripts/trust.py regress diff --set mine
```

- **Without `--go` nothing runs.** It prints the number of cases and what the last run of each model cost.
- **The first run in a folder** asks whether you trust it. Answer once in a terminal, or add `-- --trust-plugin`.
- **With `--go`** each model gets one run of the set. The report is never uploaded (`--no-publish` is always passed). Each run's result and HTML report are kept in `runs/`, with one line per run in `runs.jsonl`.
- **`diff`** compares the last two runs of each model: the cases that got better or worse, and the change in cost and time. A run that ended on an error, such as a usage limit, is shown as ended without a grade and not as a wrong answer. `--from` and `--to` compare any two runs from `regress list`, for example two models.
- Anything after a bare `--` goes to `claude plugin eval` as typed, for example `-- --runs 1 --max-cost-usd 2`. Without `--runs` each case runs three times.

Measured on Claude Code 2.1.345 with two one-line cases, one run each, on Haiku: 5 seconds and about a quarter of a cent. One such case on Sonnet was about 2 cents and on Opus about 5. Cases that use tools or run long cost more.

## Tests

`python -m unittest discover -s tests` (or `python -m pytest`) from the repo root. Eval cases and baselines: [TESTS.md](skills/trustwright/TESTS.md).

## Wiki

https://github.com/m4bwav/trustwright/wiki: commands with real output, the data format, recipes, FAQ and upgrading.

## Licence

MIT. See [LICENSE](LICENSE) and [SECURITY.md](SECURITY.md).

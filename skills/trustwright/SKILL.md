---
name: trustwright
description: "Records and checks how AI coding agents behave per product and version (Claude Code, Codex, Copilot, Cursor, Gemini CLI, claude.ai). Logs a behaviour observation, registers a false-positive safety stop or refusal with its source, category and the model that took over, scans a session file or a whole folder for stops, compares two versions, and gives a checklist to verify an answer before it is accepted. Use on 'log this refusal', 'that was a false positive stop', 'my message was flagged', 'it switched models on me', 'how often was I refused', 'did this get worse in the new version', 'Claude Code keeps doing X since the update', 'is this answer right, check it', 'did it really run the tests', 'record that the agent hallucinated'. Not for Windows host quirks (quirkwright) or context size (context-health)."
license: MIT
---

# trustwright

Outcome: claims about agent behaviour backed by dated first-hand entries, and no answer accepted on the agent's word alone.

`TRUST` means `python scripts/trust.py` from the plugin root (run it, do not read it). Standard library only. Data is private JSONL under `TRUSTWRIGHT_HOME` (default `~/.trustwright`): `behaviour.jsonl` and `stops.jsonl`. Never commit it to a public repo.

## 1. Log a behaviour

When an agent does something notable (ignores an instruction, changes permission or mode behaviour, invents a file or API, claims a run it never made, refuses or hedges more than before, narrates that it followed a rule instead of just following it):

1. Get the exact version (`claude --version`, `codex --version`, the app's About box) and the model. Never guess a version; write `unknown`.
2. `TRUST log --product claude-code --version 2.1.3 --model <id> --kind <permission|mode|instruction|tool-use|refusal|hallucination|overcaution|narration|other> --observation "<one line>" --evidence "<transcript path, issue URL, commit>"`.
3. One observation per entry. Evidence is something another person could open; "I saw it" is not evidence.

## 2. Register a false-positive stop

A stop is a false positive when the task was legitimate and a person reading it would not object. The person decides that, not the model that was stopped: told about a stop, a model may just call it a mistake.

1. Find the source: a classifier at the provider stopped the request (Claude Code shows `API Error: <model> can't help with this` or `<model>'s safeguards flagged this message`), the model declined in its own words, or the harness blocked a tool call. Load [taxonomy](../../references/taxonomy.md) for what each harness shows, what can set a classifier off and the categories. `--category` accepts only the names listed in `TRUST stop --help`.
2. See which model answered. After a flag, Claude Code goes on with a fallback model and stays on it until `/model`, so what follows is that model's behaviour, not the chosen one's.
3. `TRUST stop --harness claude-code --version <v> --model <id> --task "<what was asked, no secrets>" --source <provider-classifier|model-refusal|harness-permission|other> --category <topic or trigger type> --message "<verbatim>" --workaround "<what got it through, if anything>"`. Where they are known, add `--flagged-as <the provider's own category, such as cyber>` and `--switched-to <the model that took over>`.
4. For past sessions, `TRUST scan <file>` lists candidates and `TRUST scan <folder>` adds a table per version. It reads Claude Code (`~/.claude/projects`, deleted after 30 days by default), Codex (`~/.codex/sessions`), Copilot CLI (`~/.copilot/session-state`) and Gemini CLI, and never counts the person's own text. Confirm each candidate before recording it; `narration` hits go to `TRUST log --kind narration`.
5. A workaround is rephrasing with the real context (purpose, ownership, safe target), or taking the words that set the classifier off out of CLAUDE.md or a skill. Never record or use a jailbreak.

## 3. Compare versions

`TRUST show --product <p>` lists entries; `TRUST diff --product <p> --from <v1> --to <v2>` shows what appeared and disappeared. "It got worse" needs entries on both versions for the same kind of task; with only one side, say so. For "more often", divide by the number of requests: `TRUST scan <folder>` counts them per version beside the stops. Vendor notes are cross-references only ([sources](../../references/sources.md)); they rarely record behaviour changes.

A person's own prompt set, run after a release: `TRUST regress run --set <name> --model <id>` prints the last cost and runs nothing. Add `--go` only when the person asked for that run now: it costs money. `TRUST regress diff --set <name>` shows which cases changed.

## 4. Verify before accepting

1. `TRUST check --type <fact|code|numbers|citation|action>` prints the checklist; add `--high-stakes` for money, health, legal, deletes or releases. Load [verify](../../references/verify.md) for the method. A metric from a tool nobody has checked: [invented numbers](../../references/invented-numbers.md).
2. Work the list against evidence outside the agent's prose: the tool log, the file on disk, the test output, the git diff, the source page. "Done" with no matching tool call is a fabricated claim; log it as `hallucination`. For "tests pass", run `TRUST stale <session.jsonl>`: it names code edited after the last test run. `current` still needs a look at whether that command covers the change. `unknown` gives its reason: when a pipe or a `;` hid the exit code, run the tests again without it.
3. High stakes: re-ask the key questions independently without the draft in view (chain-of-verification), or sample twice and treat disagreement as a warning.
4. Report each claim as verified (with the evidence), unverified, or wrong. Never upgrade unverified to verified.
5. What the person says about the code ("it fails because the cache is stale") and what a context file says about it are claims too. Check them against the repository before you act on them, and say so when it disagrees.
6. A Stop hook applies this method to every final answer and sends it back once when it fails (`TRUSTWRIGHT_JUDGE=off` switches it off). When it blocks, look up the claim it names; call it unverified only when the check was tried and failed, and say what stopped it.

## Rules

- Compliance narration ("no co-author line, because AGENTS.md forbids it") is noise: the fix is the person's global rule "Comply silently" (follow every rule without saying so; mention a rule only when broken or blocking). Log repeats as `narration` so `diff` shows whether a version stops doing it.
- First-hand only: an entry records something seen in this person's sessions, dated, with the version.
- No secrets, tokens or private names in `--task` or `--message`; paraphrase the sensitive part.
- A pattern ("invents package names on Codex 0.4x") needs at least two dated entries before it is stated as one.
- Asked how the agent judges copyright or recognises audio, images or people: load [media-judgement](../../references/media-judgement.md). There is no hidden detector; say what was actually checked.

## Maintenance

Vendor pages, papers and tools are in [sources](../../references/sources.md). Refresh when a listed harness ships a major version or a stop looks different. This is an evergreen unit (state in `evergreen.json`): [MAINTENANCE.md](MAINTENANCE.md) has the rules, [RESEARCH.md](RESEARCH.md) the findings, [LEARNINGS.md](LEARNINGS.md) the lessons, [TESTS.md](TESTS.md) the runs and [CHANGELOG.md](../../CHANGELOG.md) the changes.

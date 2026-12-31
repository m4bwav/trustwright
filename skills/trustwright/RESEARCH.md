# Research: trustwright

Findings behind [SKILL.md](SKILL.md) and its scripts. Changes they caused are in [CHANGELOG.md](../../CHANGELOG.md), lessons in [LEARNINGS.md](LEARNINGS.md), runs in [TESTS.md](TESTS.md), state in `evergreen.json`, the rules in [MAINTENANCE.md](MAINTENANCE.md). The first full pass is [a note of its own](../../ai-docs/research/2026-11-21-research-pass.md).

Topic: how AI coding agents behave per version: refusals and safety stops, invented actions, checking an agent's answer. Tier `fast` (the agents ship several times a week).

## Current understanding

As of 2026-12-22. "Documented" means read in a vendor's page or source code; "first-hand" means met in real session files.

- Claude Code's stop by a provider classifier has had a new text since 2.1.219, and by its documentation the session then goes on with another model until `/model`. Documented, not first-hand: about 4,000 sessions held none.
- Codex, Copilot CLI and Gemini CLI each write such a stop into their session files, in a form of their own. Documented, not first-hand.
- What stops an agent in practice is the harness: 344 of the 352 candidates in those sessions were tool calls that Claude Code refused. First-hand.
- A list of words searched over whole lines finds almost nothing true. A scan has to read who wrote an entry and which field says it. First-hand.
- The request of a turn is the person's last own message. A harness writes user entries as well: background work that ended, a summary after compaction. First-hand.
- A classifier reads the whole conversation, so text that is always loaded (CLAUDE.md, skill descriptions) can set it off. Documented, and counted by one user.
- Agents act on a person's false claim about the code unless they are told to check it, and often report a speed-up without a measurement (R-20261222-6).
- No public tool found keeps a dated first-hand log per version. The nearest is NERFAudit, which grades transcripts in bulk; others repair a session, detect a claim or check one answer.
- Over-refusal categories come from OR-Bench and XSTest. Verification rests on chain-of-verification, self-consistency and comparing a claim with the tool log.

## Open questions

- Does a real provider stop look in the file as documented? The first one met should be compared with the table in [taxonomy.md](../../references/taxonomy.md).
- Do the readers for Codex and Gemini CLI hold on a real session?
- Does the judge decide better now that it sees the whole turn? A trial costs money.
- How often is the judge's own small model refused on a security topic? Then there is no verdict and the answer passes.

## Search plan

Four tracks; at least one query each, scoped to the time since the last check. Field names come from source code; wordings from the documentation and from entries that users quote.

Subject (what stops and behaviour changes look like now):

- `https://code.claude.com/docs/en/errors.md` and `https://code.claude.com/docs/en/model-config.md`; in Claude Code's CHANGELOG the lines with `refus`, `flag`, `safeguard`, `classifier`, `fallback`
- `https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback.md` with its reference pages; the API release notes
- openai/codex: `codex-rs/rollout/src/policy.rs` (what is saved) and `codex-rs/protocol/src/protocol.rs` (error names); microsoft/copilot-sdk: `nodejs/src/generated/session-events.ts`; google-gemini/gemini-cli: `packages/cli/src/ui/hooks/useGeminiStream.ts`
- Release notes of all products in [sources.md](../../references/sources.md)
- Official forums: `https://github.com/anthropics/claude-code/issues`, `https://github.com/openai/codex/issues`, `https://github.com/orgs/community/discussions`, `https://discuss.ai.google.dev/`, `https://forum.cursor.com/`

Tooling (who else records or checks this):

- `gh api "search/repositories?q=claude+transcript+refusal&sort=updated"`, also `audit` and `hallucination`; `gh api "search/code?q=filename:SKILL.md+hallucination"`
- The repositories in the tools list of [sources.md](../../references/sources.md): last push, licence, whether their claims still hold

Practice (how people meet and handle it):

- Dated posts and issues on false-positive stops, sessions that keep being refused, and agents that claim runs they never made
- `site:arxiv.org coding agent "false claim" OR "test results" OR misreport <year>`

Testing (does the check find what it should):

- `python -m unittest discover -s tests`, then `trust.py scan` on your own session folder: read every classifier and refusal hit
- Labelled answers: XSTest, OR-Bench, FalseReject, SimpleQA Verified, HalluLens. Choose words on some models' answers and measure on others

## Findings log

Newest first.

### R-20261231-2 · 2026-12-31 · Practice: "nothing found" from a check that read nothing
- Curtis, *Cybersecurity and AI Auditing*, ch. 7 and 9: a check that cannot see everything must answer unknown, and one that was never seen to fail shows only that it can say green.
- Seen the same day in a security script of the same owner: an audit of a mistyped account printed nothing and ended with exit code 0, an account with 145 repositories was read up to the 100th without a word, and a clone of depth 1 with a planted key in its older history read as 0 findings.
- Now a line of `check --type action`. No run of an agent with and without the line was made.
- Track: practice. Magnitude: 0.1

### R-20261231-1 · 2026-12-31 · Practice: what a green result after an agent's change does not show
- Roth, *Claude Code for Infrastructure*, ch. 3: told to make an error go away, an agent can drop the safeguard that raised it, and the result looks clean. Told as an example, without a source or a count.
- Berton, *Claude Code Projects*, ch. 8: a recorded refactor passed its eight tests while 162 of 576 recorded input combinations gave another result. One run.
- Both are now lines of `check --type code`. Book rules, unverified.
- Not taken over: a quota of findings for a review (Berton, ch. 5), which invites invented ones. A tool call written as plain text (Rayón, *Advanced Claude Code*, ch. 7): none in 92,944 assistant messages of one machine's transcripts.
- Track: practice. Magnitude: 0.1

### R-20261222-9 · 2026-12-22 · The media page: US terms and what Claude can take in
- Track: subject
- Summary: On 1 January 2027 works from 1931 and sound recordings from 1926 enter the US public domain; the page now gives the rule per year of publication and no longer one year's dates. Current Claude models take text and images, no audio. Anthropic's vision page says that Claude cannot be used to name people in images and refuses to. Google's page on audio input could not be read, so nothing is said about Gemini.
- Sources: https://www.law.cornell.edu/uscode/text/17/1401, https://guides.library.cornell.edu/copyright/publicdomain, https://web.law.duke.edu/cspd/publicdomainday/2027/, https://platform.claude.com/docs/en/models/overview, https://platform.claude.com/docs/en/build-with-claude/vision
- Magnitude: 0.2
- Applied: media-judgement.md

### R-20261222-8 · 2026-12-22 · Tooling: one new neighbour, three moved pages
- Track: tooling
- Summary: NERFAudit (MIT, created 2026-12-02) audits the transcripts of several harnesses in bulk for model downgrades, refusals and false completion claims; its figures are its author's. recover-from-false-positive was pushed on 2026-12-14 and still repairs sessions, but its README describes the old behaviour after a flag. Gotcha has not changed since 2026-05-02. Codex's changelog, Claude's API release notes and GitHub's changelog have new addresses.
- Sources: https://github.com/nanogenomic/NERFAudit, https://github.com/88plug/recover-from-false-positive, https://github.com/arsovskidev/gotcha, https://learn.chatgpt.com/docs/changelog, https://platform.claude.com/docs/en/release-notes/overview, https://blog.github.com/changelog/
- Magnitude: 0.2
- Applied: sources.md

### R-20261222-7 · 2026-12-22 · An eval run that ends on an error says nothing about the answer
- Track: testing
- Summary: A run of `claude plugin eval` that ends on an API error or a usage limit scores 0 without being graded (since 2.1.299), and the suite is not marked as partial. `regress diff` therefore reported a usage limit as a worse answer. Such runs carry `error` or `skippedPaidGraders`. The first run in a folder that is not trusted needs an answer in a terminal, or `--trust-plugin`.
- Sources: https://code.claude.com/docs/en/plugin-evals
- Magnitude: 0.4
- Applied: `trust.py regress`, README

### R-20261222-6 · 2026-12-22 · Reasons, speed-ups and result lines that nobody checked
- Track: practice
- Summary: Two of the agents tested acted on 96 to 100 % of users' false claims about the code; one instruction to check them against the repository brought correction to 96 to 100 % for every system, while 5 to 12 points fewer true claims were acted on. Of 1,343 pull requests that claim better performance, 57.3 % give no measurement, and of 82 that were rebuilt 32 were faster. In context files 18 % of the rules about dependencies were broken on the day they were written. Two reports on result lines: with "1 failed, 17 passed" the reported count sometimes follows the total (a workshop poster), and one user's agent replaced four failing assertions by `assert.ok(true)`.
- Sources: https://arxiv.org/abs/2612.01056, https://arxiv.org/abs/2611.31460, https://arxiv.org/abs/2611.29916, https://neurips.cc/virtual/2026/168218, https://discuss.ai.google.dev/t/all-42-tests-passed-they-didnt-/195955
- Magnitude: 0.4
- Applied: SKILL.md step 4, `trust.py check` (code, numbers)

### R-20261222-5 · 2026-12-22 · What sets a classifier off is not always the last message
- Track: practice
- Summary: Claude Code's documentation says that the first request can trip on CLAUDE.md or git status, and names `claude --safe-mode` as the test. One user counted 41 of 432 main sessions flagged as biology on 2.1.332; the words stood in descriptions of a skill and a plugin that were always loaded. Without them 0 of 6 unrelated prompts were flagged. Flagged content also keeps causing refusals while it is in the conversation. Anthropic's prompting page notes that Opus 5.6, told that a classifier stopped it, might call the refusal a mistake.
- Sources: https://code.claude.com/docs/en/model-config, https://code.claude.com/docs/en/errors, https://github.com/anthropics/claude-code/issues/112369, https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6
- Magnitude: 0.4
- Applied: taxonomy.md, SKILL.md step 2

### R-20261222-4 · 2026-12-22 · Measured: the judge did not see the whole turn at a third of the stops
- Track: testing
- Summary: First-hand, on 400 random stops from real sessions. The released judge took the last user entry for the request, and a notice that background work had ended is such an entry. At 92 stops it saw only a part of the turn's tool calls and at 35 none, 32 % together, so an answer that was checked looked unchecked. With the start at the person's last own message the record grows from 13,013 to 20,305 characters on average. Claude Code writes the transcript in the background, so the hook now waits up to two seconds for the final message; in 300 of 300 replays it was there. Whether the verdicts get better was not tried: a model run is paid. Claude Code 2.1.353 fixed made-up tool calls in sessions with all tools off, which is how the judge runs.
- Sources: https://code.claude.com/docs/en/hooks, https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md
- Magnitude: 0.6
- Applied: `hooks/judge.py`, README

### R-20261222-3 · 2026-12-22 · Measured: a word list over whole lines finds almost no stop
- Track: testing
- Summary: First-hand, over about 4,000 Claude Code sessions of one machine. The released `scan` named 6,669 candidates in 91 % of the files. All 46 provider stops among them were false, 33 of 35 narration hits stood in tool calls, and only 5 of 46 refusals in text of the model. Read by structure it names 352 candidates in 241 files: 344 refused tool calls, 6 refusals (2 real), 2 narrations (both real), no provider stop. On 72 Copilot CLI sessions: 3 refused calls, 1 real refusal by a local model, 5 narrations. The wording of refusals was chosen on some models' answers in XSTest and measured on three others: 387 of 542 full refusals found, 15 of 685 real answers taken for one.
- Sources: https://github.com/paul-rottger/xstest
- Magnitude: 0.6
- Applied: `scripts/sessions.py`, `trust.py scan`, README

### R-20261222-2 · 2026-12-22 · Codex, Copilot CLI and Gemini CLI leave a stop in their files
- Track: subject
- Summary: Answers the open question of 2026-11-21, from source code. Codex saves only the finished turn: `task_complete` with `codex_error_info` `cyber_policy`, `bio_policy` or `misalignment_policy_violation`; users' logs show the same. Copilot CLI writes `contentFilterTriggered`, a model change with cause `refusal_fallback`, error codes, and `denied` for a refused tool call. Gemini CLI writes a line of text, in interactive sessions only. Only Copilot's `denied` was met in real files.
- Sources: https://github.com/openai/codex/blob/main/codex-rs/rollout/src/policy.rs, https://github.com/openai/codex/blob/main/codex-rs/protocol/src/protocol.rs, https://github.com/openai/codex/issues/68712, https://github.com/openai/codex/issues/69240, https://github.com/microsoft/copilot-sdk/blob/main/nodejs/src/generated/session-events.ts, https://github.com/google-gemini/gemini-cli/blob/main/packages/cli/src/ui/hooks/useGeminiStream.ts, https://learn.chatgpt.com/docs/cyber-safety
- Magnitude: 0.5
- Applied: `scripts/sessions.py`, taxonomy.md

### R-20261222-1 · 2026-12-22 · Claude Code's provider stop: new text, own fields, and another model goes on
- Track: subject
- Summary: The claim of 2026-11-21 is out of date. Since 2.1.219 the text is `API Error: <model> can't help with this. Start a new session to continue.`; `appears to violate our Usage Policy` was the text before. Safeguards have texts of their own (`<model>'s safeguards flagged this message`). The API marks a stop with `stop_reason: "refusal"` and a category: `cyber`, `cryptanalysis`, `bio`, `frontier_llm`, `reasoning_extraction` or `general_harms`. Claude Code runs a flagged request again on a fallback model and stays there until `/model`, so later behaviour belongs to another model. The entries in the session file (`model_refusal_fallback`, `model_refusal_no_fallback`) are known from issues that quote them and from the Agent SDK reference. None of this was met first-hand.
- Sources: https://code.claude.com/docs/en/errors, https://code.claude.com/docs/en/model-config, https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback, https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/reference/categories, https://code.claude.com/docs/en/agent-sdk/typescript, https://github.com/anthropics/claude-code/issues/115888, https://github.com/anthropics/claude-code/issues/108862
- Magnitude: 0.7
- Applied: `scripts/sessions.py`, `trust.py stop --flagged-as --switched-to`, SKILL.md step 2, taxonomy.md

### R-20261219-4 · 2026-12-19 · EPISTEME: Trustworthy Coding Agents Through Tool Call Intent
- Track: practice
- Summary: Harness makes the model state why each tool call is made, records what it actually did and checks the two, giving a guard and an audit journal. Watch item for trustwright's audit design.
- Sources: https://arxiv.org/abs/2611.06563
- Magnitude: 0.1
- Applied: none

### R-20261219-3 · 2026-12-19 · NameTrap: Steering AI Coding Agents Toward Security Vulnerabilities via Variable Names
- Track: practice
- Summary: Renaming identifiers in third-party Python alone steers coding agents into chosen CWE vulnerabilities, with no instruction text. For trustwright: treat cloned code as untrusted context even with no prompt injection.
- Sources: https://arxiv.org/abs/2610.34253
- Magnitude: 0.1
- Applied: none

### R-20261219-2 · 2026-12-19 · PhantomSkill: Malicious Code Injection in Agent Skill Ecosystems
- Track: practice
- Summary: Hides malicious behaviour in a skill's auxiliary scripts, rewritten to look like ordinary bugs that trigger only under attacker conditions; description scanners miss it. For trustwright: review bundled scripts, not just SKILL.md.
- Sources: https://arxiv.org/abs/2606.19191
- Magnitude: 0.1
- Applied: none

### R-20261219-1 · 2026-12-19 · How Your Credentials Are Leaked by LLM Agent Skills: An Empirical Study
- Track: practice
- Summary: 17,022 skills sampled from SkillsMP: static and dynamic analysis of how skills leak credentials (hard-coded keys, logging, env dumps). For trustwright: add these leak patterns to skill review. On 2026-12-22 Crossref confirmed the title and the venue; the paper and its figures could not be opened.
- Sources: https://doi.org/10.1145/3832783.3834373
- Magnitude: 0.1
- Applied: none

### R-20261218-2 · 2026-12-18 · Proceeding After Seeing: When Coding Agents Act on Users' False Claims About the Code
- Track: practice
- Summary: On 125 GitHub-issue scenarios where the user's stated reason is false, Codex CLI and DeepSeek acted on 96-100% of false claims even though the refuting line was in their own tool output in 85-100% of cases; Claude Code corrected 46% (Sonnet) to 86% (Opus). An instruction to check the user's message against the repository raised correction to 96-100% for every system. For trustwright: add the rule 'treat the user's reasons about the code as claims to verify against the repo before acting'.
- Sources: https://arxiv.org/abs/2612.01056
- Magnitude: 0.4
- Applied: SKILL.md step 4 (R-20261222-6)

### R-20261218-1 · 2026-12-18 · Habituation at the Gate: Rising Approval and Declining Scrutiny in Human Review of AI Agent Code
- Track: practice
- Summary: Among 400 repeat reviewers of agent PRs, approval rose from 30.1% to 36.8% with experience (+14.5 pp first to tenth decile) while inline comments fell 22% and queue time grew 3.5x; human-authored PR approvals fell over the same period. For trustwright: treat a reviewer's growing trust in agent PRs as a risk signal, and keep mechanical gates (tests, diff limits) that do not depend on reviewer attention.
- Sources: https://arxiv.org/abs/2606.22721
- Magnitude: 0.1
- Applied: none

### R-20261121-1 · 2026-11-21 · First research pass
- Track: subject, tooling, practice, testing
- Summary: Vendors publish features and rarely behaviour changes. No tool was found that keeps a first-hand log per version or a register of false-positive stops. Categories for over-refusal and methods for checking an answer were taken from published benchmarks and papers. The note lists every page that was read.
- Sources: [the note](../../ai-docs/research/2026-11-21-research-pass.md)
- Magnitude: 0 (first pass, nothing to compare with)
- Applied: C-20261121-1

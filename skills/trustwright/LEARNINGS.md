# Learnings: trustwright

Lessons that shaped [SKILL.md](SKILL.md), `scripts/` and `hooks/`, newest first. Findings from the web live in [RESEARCH.md](RESEARCH.md), changes in [CHANGELOG.md](../../CHANGELOG.md), test runs in [TESTS.md](TESTS.md).

## Active

### L-005 · 2026-12-22 · `documented-is-not-seen`: say which stops nobody has met
- Trigger: the volatile claim of this unit quoted a text that Claude Code had stopped using in 2.1.219, and the scan had been "confirmed" only on a made-up session
- Hypothesis: a wording read in one place was written down like something observed, so nobody asked when it was last seen
- Rule: mark every signature as documented or first-hand. The first real example is compared with the table in taxonomy.md and corrects it
- Evidence: R-20261222-1, R-20261222-3
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22

### L-004 · 2026-12-22 · `verify-md-is-the-judge-prompt`: do not add a check there
- Trigger: a check for invented numbers was first written into verify.md, and the judge then sent back good answers that quoted one tool call
- Hypothesis: the hook pastes verify.md whole into the judge's prompt, so every sentence in it works as a ground to block
- Rule: a new check goes into `trust.py check`, SKILL.md or a page the judge does not read. verify.md changes only together with a paid trial before and after
- Evidence: version 0.4.1 in the changelog, `tests/test_judge.py`
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22

### L-003 · 2026-12-22 · `last-user-entry-is-not-the-request`: a harness writes user entries too
- Trigger: at 32 % of 400 real stops the judge saw only a part of the turn's tool calls, or none, and could take a checked answer for an unchecked one
- Hypothesis: a notice that background work ended, a summary after compaction and the output of `/model` are saved as entries of the user, and the hook took the last one for the request
- Rule: a turn starts at the last text the person typed; tell it by the fields of the entry (`sessions.typed`) and test it with every kind of entry that nobody typed
- Evidence: R-20261222-4, `tests/test_judge.py`
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22

### L-002 · 2026-12-22 · `words-of-a-whole-line`: a scan must know who wrote the text
- Trigger: `scan` named 6,669 candidates in about 4,000 sessions. All 46 provider stops among them were false: the words stood in files the agent had read, in tool calls and in notes about refusals
- Hypothesis: the scan was tried on a fixture of six lines, where nothing quotes anything
- Rule: read the field first (kind of entry, error mark, stop reason), then the words, and only in text of the right author. Before a release run it over real sessions and read every rare hit. Choose words on some labelled answers and measure them on others
- Evidence: R-20261222-3, `tests/test_sessions.py`
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-12-22

### L-001 · 2026-11-21 · `category-choices-hidden`: name the command that lists the allowed values
- Trigger: in the case stop-register the agent passed `--category network-security-tooling`, and the script rejected it
- Hypothesis: the list of categories stood only in taxonomy.md and in the script
- Rule: where an option takes fixed values, SKILL.md names the `--help` that prints them
- Evidence: T-20261121-1, C-20261121-2
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-11-21

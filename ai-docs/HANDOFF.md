# Handoff: trustwright

Updated 2026-12-22. Released versions and their reasons are in [CHANGELOG.md](../CHANGELOG.md).

## Where things are

- `scripts/trust.py`: the commands. `scripts/sessions.py`: the readers for the session files of four harnesses, used by `scan` and by the judge.
- `hooks/judge.py` (checks each final answer) and `hooks/footer.py` (the evidence footer).
- `skills/trustwright/` with its [research log](../skills/trustwright/RESEARCH.md), [lessons](../skills/trustwright/LEARNINGS.md) and [test runs](../skills/trustwright/TESTS.md); the pages it loads are in `references/`.

## How a change goes out

Add one file under `changes/` (see [its README](../changes/README.md)). After the merge the `version` workflow sets the version, tags it and publishes the release.

## Open

1. No provider stop has been met in a real session file yet. Compare the first one with the table in [taxonomy.md](../references/taxonomy.md) and correct the table and `sessions.py`.
2. The readers for Codex and Gemini CLI were written from source code and need one real session each.
3. The model suite (17 cases) is owed, and so is a trial of the judge with the fuller record. Both cost money.
4. The wiki describes 0.1.1: `narration`, `regress`, the judge, the footer, the change files and the new `scan` are missing there.
5. `trust.py stale` gives `current` only when the tests' own exit code 0 is in the session, and `failed` only when the output names a failed test (repaired 2026-12-23). Three independent checks the same day each found faults; the change after the third has not been checked. Try new sessions against `FAILED` and `outcome` in `scripts/trust.py`: a failed test in the words of a runner that `FAILED` does not know, or another command's line that it takes for a failed test.

## Do not

- Do not add a check to `references/verify.md` without a trial: the judge gets that page whole as its prompt (lesson L-004).

# Changelog

## Unreleased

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
The skill kept a changelog of its own until 0.1.2. Its entries, as written:
- C-20261121-1 · created: hub skill, references, trust.py. because: new unit.
- C-20261121-2 · step 2 names `TRUST stop --help` for valid categories. because: skill-on eval stop-register first tried a free-text category (L-001).
- C-20261121-3 · 0.1.1: trust.py version keys no longer mix int and str (`unknown` crashed show and diff); diff lists `gone?` observations. because: found while writing the wiki; regression tests in tests/test_trust.py.
- C-20261125-1 · references/media-judgement.md: how the agent judges copyright and identifies audio, images and people, with a SKILL.md pointer. because: user asked to record it after a session on a commercial song.

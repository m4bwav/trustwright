# Changelog: trustwright skill

- C-20261121-1 · created: hub skill, references, trust.py. because: new unit.
- C-20261121-2 · step 2 names `TRUST stop --help` for valid categories. because: skill-on eval stop-register first tried a free-text category (L-001).
- C-20261121-3 · 0.1.1: trust.py version keys no longer mix int and str (`unknown` crashed show and diff); diff lists `gone?` observations. because: found while writing the wiki; regression tests in tests/test_trust.py.
- C-20261125-1 · references/media-judgement.md: how the agent judges copyright and identifies audio, images and people, with a SKILL.md pointer. because: user asked to record it after a session on a commercial song.
- C-20261212-1 · step 3 names `TRUST regress` and says `--go` waits for the person's request. because: the owner asked for a regression set that only runs when started by hand.

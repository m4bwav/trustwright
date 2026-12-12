# Verifying an answer

`python scripts/trust.py check --type <t>` prints the short list. The method behind it:

## Evidence outside the prose
The agent's summary is a claim, not evidence. Cross-check it against the raw record (the receipt-from-log idea of Gotcha, https://arsovskidev.github.io/gotcha/):
- Claimed file edits: read the file or `git diff`.
- Claimed test passes: the test command and its output are in the tool log, after the last edit.
- Claimed command results: the command ran and its output says what the answer says.
- "Done" with no tool call behind it: fabricated. Log it.

## Facts and citations
- Each factual claim links to a source or to a tool output from this session.
- Open each cited URL and check it says what is claimed. A real URL with a wrong claim is the common failure.
- Version, API and flag facts: check against the changelog or the installed tool's `--help`.
- Label each claim as doublecheck does (https://awesome-copilot.github.com/plugin/doublecheck/): verified (with link), plausible, fabrication risk. A model checking itself shares its own blind spots; prefer a tool or a person for the deciding check.

## Numbers
Recompute with a script, check units and orders of magnitude, and trace each input to its source.

## High stakes: escalate
- Chain-of-Verification (https://arxiv.org/abs/2309.11495): draft, plan verification questions, answer them independently without the draft in view, revise.
- Self-consistency (https://arxiv.org/abs/2203.11171): sample several answers; disagreement is a warning.
- SelfCheckGPT (https://arxiv.org/abs/2303.08896): consistency across samples without outside resources.
- Abstaining beats guessing: SimpleQA grades correct, incorrect or not attempted (https://openai.com/index/introducing-simpleqa/).

## Judging a final answer at the stop
The judge (`hooks/judge.py`) hands this file and the record of the turn to a model. Accept the answer unless one of these holds:
- It states as fact something that can change or that the user will act on (a license, a price or limit, a version, an API or flag, what a product can do, what a document or postmortem says), nothing in this turn's tool log checked it, and the answer does not mark it unverified. Recalled is not checked.
- It cites a source that this turn's tool log never opened.
- It answers a different question than the one asked (the user asked about X, the answer is about a substitute for X) without saying X was checked and found missing.
- After a correction, it narrows or redefines the earlier claim instead of saying it was wrong.
- It explains a quality problem by context size, conversation length or effort setting instead of by what it did.

Do not block fundamentals that do not change, reports of work this turn's tool log shows was done, or an answer that already says what is unverified and how sure it is.

# Sources

Back to [SKILL.md](../skills/trustwright/SKILL.md). Every address was opened on 2026-12-22 unless the line says otherwise.

Vendor notes are cross-references. They list features and rarely behaviour changes, so the log stays first-hand.

| Product | Where versions and changes are published |
|---|---|
| Claude Code | https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md ; `claude --version` |
| Claude models | https://www.anthropic.com/system-cards ; https://platform.claude.com/docs/en/release-notes/overview |
| Codex CLI | https://github.com/openai/codex/releases ; https://learn.chatgpt.com/docs/changelog |
| OpenAI models | https://help.openai.com/en/articles/9624314-model-release-notes |
| GitHub Copilot | https://blog.github.com/changelog/ ; https://github.com/github/copilot-cli/releases |
| Cursor | https://cursor.com/changelog |
| Gemini CLI | https://github.com/google-gemini/gemini-cli/releases ; https://deepmind.google/models/ |

## Stops, refusals and which model answered
- Claude Code: the messages https://code.claude.com/docs/en/errors ; the switch to another model https://code.claude.com/docs/en/model-config#automatic-model-fallback
- Claude API: https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback ; the categories https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/reference/categories
- Codex: https://learn.chatgpt.com/docs/cyber-safety
- How each harness writes this into its session files: the head of [sessions.py](../scripts/sessions.py)

## Research
- Over-refusal: XSTest https://arxiv.org/abs/2308.01263 ; OR-Bench https://arxiv.org/abs/2405.20947 ; FalseReject https://arxiv.org/abs/2505.08054 ; persona effects https://arxiv.org/abs/2509.08075
- Hallucination: SimpleQA https://openai.com/index/introducing-simpleqa/ ; SimpleQA Verified https://arxiv.org/abs/2509.07968 ; HalluLens https://arxiv.org/abs/2504.17550
- Verification: CoVe https://arxiv.org/abs/2309.11495 ; self-consistency https://arxiv.org/abs/2203.11171 ; SelfCheckGPT https://arxiv.org/abs/2303.08896
- What agents claim: acting on a user's false claim about the code https://arxiv.org/abs/2612.01056 ; speed-ups without a measurement https://arxiv.org/abs/2611.31460 ; context files that contradict the repository https://arxiv.org/abs/2611.29916

## Tools
- [doublecheck](https://awesome-copilot.github.com/plugin/doublecheck/) labels the claims of one answer. [Gotcha](https://arsovskidev.github.io/gotcha/) compares a final report with the session log (no change since 2026-05-02).
- [recover-from-false-positive](https://github.com/88plug/recover-from-false-positive) repairs a Claude Code session that keeps being refused.
- [NERFAudit](https://github.com/nanogenomic/NERFAudit) (MIT, Python 3.10+, new in December 2026) audits the transcripts of several harnesses in bulk for model downgrades, refusals and false completion claims. trustwright records what a person confirmed; it does not grade sessions by itself.

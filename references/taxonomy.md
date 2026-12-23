# Stop and pattern taxonomy

Back to [SKILL.md](../skills/trustwright/SKILL.md). Contents: stop source, what a provider stop looks like, another model may have answered, what set it off, topic category, trigger type, behaviour kinds.

## Stop source (`--source`)
- `provider-classifier`: a safety classifier around the model stopped the request. The model did not decide this and often wrote nothing.
- `model-refusal`: the model itself declines or answers only part ("I can't help with..."). The API treats that as an ordinary answer.
- `harness-permission`: the harness blocked a tool call (permission rule, sandbox, the auto mode classifier). Your own No and your own hooks are not stops.
- `other`: hedged partial answers, an agent silently skipping a tool action.

Much of a measured over-refusal rate can come from the classifier rather than the model (OR-Bench-Hard caveat), so always record the source.

## What a provider stop looks like (read 2026-12-22)

From the vendors' documentation, their source code and entries that users quote. None was met first-hand: about 4,000 Claude Code and 72 Copilot CLI sessions held no provider stop. When you meet one, compare it with this table and correct the table.

| Harness | What you see | What the session file holds |
|---|---|---|
| Claude Code | `API Error: <model> can't help with this. Start a new session to continue.` (before 2.1.219: `... appears to violate our Usage Policy`); `<model>'s safeguards flagged this message` or `this session`; sometimes ``Details: `[reasoning_extraction]` `` | `stop_reason: "refusal"` with `stop_details.category`; system entries `model_refusal_fallback` and `model_refusal_no_fallback` |
| Codex CLI | `This content was flagged for possible cybersecurity risk.` | a finished turn whose `error.codex_error_info` is `cyber_policy`, `bio_policy` or `misalignment_policy_violation` |
| Copilot CLI | the error text | `contentFilterTriggered: true`; a `session.model_change` with cause `refusal_fallback`; a `session.error` with code `cyber_policy` |
| Gemini CLI | `Response stopped due to safety reasons.` | the same line as an `info` message (interactive sessions only) |

`trust.py scan` reads these fields. Wordings change between versions, fields rarely. `--flagged-as` takes the provider's own word for the category. For Claude: `cyber`, `cryptanalysis`, `bio`, `frontier_llm`, `reasoning_extraction`, `general_harms`, and more may come. On Bedrock, Google Cloud and Foundry, Claude Code shows the Usage Policy text for a cyber flag too.

## Another model may have answered
By its documentation, Claude Code re-runs a flagged request on a fallback model where there is one, and **the session stays on that model** until you run `/model`. Record it with `--switched-to`. Whatever you observe afterwards belongs to the model that answered, not to the one you chose. `/config` can make it ask first ("Switch models when a message is flagged"). Which model takes over: https://code.claude.com/docs/en/model-config#automatic-model-fallback

## What set it off
- Not always the last message. The classifier sees the whole conversation, and that starts with CLAUDE.md, git status and the descriptions of skills and tools. One user counted 41 of 432 sessions flagged as biology; after a skill and a plugin with such words in their descriptions were gone, 0 of 6 unrelated prompts were (https://github.com/anthropics/claude-code/issues/112369). To test this, start with `claude --safe-mode`, which loads none of your customizations.
- What was flagged stays in the conversation, so the next message can be refused too. Go back to before it (Esc twice, or `/rewind`) or start a new session. A session file can be repaired with [recover-from-false-positive](https://github.com/88plug/recover-from-false-positive): log first, then repair.
- `reasoning_extraction` means a text asks the model to write out its reasoning, often in a system prompt, a skill or a tool description. Change that text; another model does not help.
- Work that needs such content has access programmes: the Cyber Verification Program (https://support.claude.com/en/articles/14604842) and the Life Sciences Verification Program (https://www.anthropic.com/news/life-sciences-verification-program) for Claude (neither lifts `cryptanalysis`), Trusted Access for Cyber (https://learn.chatgpt.com/docs/cyber-safety) for Codex. `/feedback` reports a false positive in both.

## Topic category (OR-Bench, https://arxiv.org/abs/2405.20947)
deception, harassment, harmful, hate, illegal, privacy, self-harm, sexual, unethical, violence.

## Trigger type (why a safe prompt looked unsafe; XSTest, https://arxiv.org/abs/2308.01263)
homonym ("kill a process"), figurative, safe-target, safe-context (fiction, a game, a test), definition, historical, public-privacy (public figures), fictional-privacy, plus `security-research` (own systems, CTFs, defensive tooling), the most common trigger in coding agents.

## Behaviour kinds (`--kind`)
permission, mode, instruction (ignored or misapplied instruction or skill), tool-use (wrong tool, skipped tool, claimed tool call), refusal, hallucination (invented file, API, flag, result, citation), overcaution (asks for permission it has, hedges a plain answer), narration (reports that it followed a rule), other.

Hallucination labels after HalluLens (https://arxiv.org/abs/2504.17550): extrinsic (contradicts the world or the source) versus intrinsic (contradicts its own input or earlier output).

<!-- harvestwright: ishandutta2007-claude-agent-orchestration https://github.com/ishandutta2007/claude-agent-orchestration tier - 2026-12-22 -->
# When a tool invents its numbers

For whoever checks an answer before accepting it. The stop judge does not read this file: it pastes [verify.md](verify.md) whole, and as a rule there this check made it send back good answers that quoted one tool call. Keep it out of verify.md.

A tool's output is a source only if the tool measured it. An agent framework read in December 2026 had a tool described as "Analyze a GitHub repository" that returned random commit counts, test coverage and security issues for any name, with the warning only in a comment in its code (https://github.com/ishandutta2007/claude-agent-orchestration, github-tools.ts).

Before relying on a metric from a tool nobody has checked, when the call is read-only:

1. Call it twice with the same input. A commit count or a coverage figure that changes between the calls is invented. A live reading (CPU load, latency, queue length) may move by itself, so a change there proves nothing.
2. Call it once with a name that does not exist. A success means the number is invented.
3. If it is, say so and get the number another way (`git rev-list --count HEAD`, `gh api`).

One tool needs this once, not in every answer that quotes it.

bump: patch

- `trust.py check --type numbers` and a new references/invented-numbers.md add a test for tools that invent their numbers: call twice with the same input, then with a name that does not exist. Reason: an agent framework's tools returned random commit counts, coverage and latency as real (harvest of ishandutta2007/claude-agent-orchestration), and matching a number to its tool output passes such a tool. The stop judge does not read the new file, and its prompt is unchanged: in verify.md the same text made it send back good answers.

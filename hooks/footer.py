#!/usr/bin/env python3
"""trustwright evidence footer: at the start of a session, hand the agent the footer rules.

On unless the plugin option `footer` is off; TRUSTWRIGHT_FOOTER in the environment wins over the option.
The option `footer_every_message` (TRUSTWRIGHT_FOOTER_EVERY_MESSAGE) is off by default.
Prints nothing when off or when anything goes wrong, so the session is untouched. Standard library only.
"""
import json
import os
import sys
from pathlib import Path

OFF = {"off", "0", "no", "false"}
RULES = Path(__file__).resolve().parent.parent / "references" / "evidence-footer.md"
QUIET = "A message that states nothing (a question back to the user, an acknowledgement) gets none either."
EVERY = "Every final message carries the Verified line, even one that states nothing."
LEAD = "trustwright: follow these rules for every final message in this session.\n\n"


def option(env, name, default):
    for key in ("TRUSTWRIGHT_" + name, "CLAUDE_PLUGIN_OPTION_" + name):
        value = (env.get(key) or "").strip().lower()
        if value:
            return value not in OFF
    return default


def rules(env):
    if not option(env, "FOOTER", True):
        return ""
    text = RULES.read_text(encoding="utf-8")
    if option(env, "FOOTER_EVERY_MESSAGE", False):
        text = text.replace(QUIET, EVERY)
    return LEAD + text.strip()


def main():
    try:
        text = rules(os.environ)
    except Exception:
        text = ""
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

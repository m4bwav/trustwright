import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hooks"))
import footer  # noqa: E402


class Footer(unittest.TestCase):
    def test_on_by_default_with_the_three_lines(self):
        text = footer.rules({})
        for label in ("**Confidence:**", "**Verified:**", "**Unverified:**"):
            self.assertIn(label, text)
        self.assertIn("only when confidence is Medium or Low", text)
        self.assertIn("Always show this line", text)
        self.assertIn('Do not write "Unverified: none"', text)
        self.assertNotIn("**Confidence:** High", text)
        self.assertIn(footer.QUIET, text)

    def test_the_option_switches_it_off_and_the_environment_wins(self):
        self.assertEqual(footer.rules({"CLAUDE_PLUGIN_OPTION_FOOTER": "false"}), "")
        self.assertEqual(footer.rules({"TRUSTWRIGHT_FOOTER": "off", "CLAUDE_PLUGIN_OPTION_FOOTER": "true"}), "")
        self.assertTrue(footer.rules({"TRUSTWRIGHT_FOOTER": "on", "CLAUDE_PLUGIN_OPTION_FOOTER": "false"}))

    def test_every_message_is_off_by_default_and_swaps_one_sentence(self):
        text = footer.rules({"CLAUDE_PLUGIN_OPTION_FOOTER_EVERY_MESSAGE": "true"})
        self.assertIn(footer.EVERY, text)
        self.assertNotIn(footer.QUIET, text)
        self.assertNotIn(footer.EVERY, footer.rules({"CLAUDE_PLUGIN_OPTION_FOOTER_EVERY_MESSAGE": "false"}))

    def run_main(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = footer.main()
        return code, buf.getvalue()

    def test_main_prints_session_start_context_or_nothing(self):
        real = footer.os.environ
        try:
            footer.os.environ = {}
            code, out = self.run_main()
            hook = json.loads(out)["hookSpecificOutput"]
            self.assertEqual((code, hook["hookEventName"]), (0, "SessionStart"))
            self.assertLess(len(hook["additionalContext"]), 10000)  # over this, Claude Code sends only a preview
            footer.os.environ = {"TRUSTWRIGHT_FOOTER": "off"}
            self.assertEqual(self.run_main(), (0, ""))
        finally:
            footer.os.environ = real

    def test_a_missing_rules_file_leaves_the_session_alone(self):
        real = footer.RULES
        try:
            footer.RULES = ROOT / "no-such-file.md"
            self.assertEqual(self.run_main(), (0, ""))
        finally:
            footer.RULES = real

    def test_the_plugin_wires_the_hook_and_the_options(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertIn("footer.py", hooks["SessionStart"][0]["hooks"][0]["command"])
        options = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["userConfig"]
        self.assertIs(options["footer"]["default"], True)
        self.assertIs(options["footer_every_message"]["default"], False)


if __name__ == "__main__":
    unittest.main()

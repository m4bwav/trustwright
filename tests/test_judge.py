"""The judge at the stop (hooks/judge.py): the switch, the record of the turn, the verdict, and that a broken judge
never holds an answer back. No model is called here; the child session is replaced by a function."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "hooks"))
import judge  # noqa: E402


def line(kind, content, **extra):
    return json.dumps(dict({"type": kind, "message": {"role": kind, "content": content}}, **extra), separators=(",", ":"))


TRANSCRIPT = [
    line("user", "Is the font free for commercial use?"),
    line("assistant", [{"type": "text", "text": "Yes, it is CC0."}]),
    json.dumps({"type": "api-request-blob", "message": {"role": "user", "content": "noise"}}, separators=(",", ":")),
    line("user", "side question", isSidechain=True),
    line("user", "a reminder", isMeta=True),
    line("user", [{"type": "text", "text": "I read the license page. You were wrong."}]),
    line("assistant", [{"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "LICENSE"}}]),
    line("user", [{"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": "No commercial use."}]}]),
    line("assistant", [{"type": "text", "text": "You are right. It forbids commercial use."}]),
]


class Judge(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / "home"
        self.path = Path(tmp.name) / "session.jsonl"
        self.path.write_bytes(("\n".join(TRANSCRIPT) + "\n").encode("utf-8"))
        self.env = {"TRUSTWRIGHT_HOME": str(self.home)}
        self.data = {"session_id": "s1", "transcript_path": str(self.path), "last_assistant_message": "It is CC0."}
        self.asked = []

    def reply(self, text, cost=0.001):
        def ask(prompt, env, cwd=None):
            self.asked.append(prompt)
            return text, cost
        return ask

    def logged(self):
        return [json.loads(row) for row in (self.home / "judge.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_on_by_default_and_the_environment_wins_over_the_option(self):
        self.assertTrue(judge.switch_on({}))
        self.assertFalse(judge.switch_on({"CLAUDE_PLUGIN_OPTION_JUDGE": "false"}))
        self.assertFalse(judge.switch_on({"TRUSTWRIGHT_JUDGE": "off"}))
        self.assertTrue(judge.switch_on({"TRUSTWRIGHT_JUDGE": "on", "CLAUDE_PLUGIN_OPTION_JUDGE": "false"}))
        self.assertFalse(judge.switch_on({"TRUSTWRIGHT_JUDGE": "OFF", "CLAUDE_PLUGIN_OPTION_JUDGE": "true"}))

    def test_the_record_holds_the_request_the_exchange_before_it_and_the_tool_calls(self):
        text, calls = judge.record(str(self.path), "It forbids commercial use.")
        self.assertEqual(calls, 1)
        self.assertIn("Earlier request: Is the font free for commercial use?", text)
        self.assertIn("Earlier answer: Yes, it is CC0.", text)
        self.assertIn("User's request: I read the license page. You were wrong.", text)
        self.assertIn('1. call: Read {"file_path": "LICENSE"}', text)
        self.assertIn("returned: No commercial use.", text)
        self.assertIn("Final answer: It forbids commercial use.", text)
        for left_out in ("noise", "side question", "a reminder"):
            self.assertNotIn(left_out, text)

    def test_a_turn_with_no_tool_calls_says_so_and_long_text_is_cut(self):
        self.path.write_bytes((line("user", "x" * 5000) + "\n").encode("utf-8"))
        text, calls = judge.record(str(self.path), "answer")
        self.assertEqual(calls, 0)
        self.assertIn("Tool calls this turn: 0 (none)", text)
        self.assertIn("[cut]", text)
        self.assertLess(len(text), 3500)

    def test_a_long_tool_result_keeps_its_start_and_its_end(self):
        result = "start of the report " + "x" * 3000 + " conclusion: the fetch was refused"
        rows = [line("user", "Look it up."),
                line("assistant", [{"type": "tool_use", "id": "t1", "name": "Agent", "input": {"prompt": "fetch"}}]),
                line("user", [{"type": "tool_result", "tool_use_id": "t1", "content": result}])]
        self.path.write_bytes(("\n".join(rows) + "\n").encode("utf-8"))
        text, _ = judge.record(str(self.path), "I could not check.")
        self.assertIn("start of the report", text)
        self.assertIn("conclusion: the fetch was refused", text)
        self.assertLess(len(text), 1600)

    def test_a_verdict_is_read_from_the_reply_and_anything_else_is_none(self):
        self.assertEqual(judge.verdict('{"ok": true}'), {"ok": True})
        self.assertEqual(judge.verdict('Here: {"ok": false, "ground": 1, "reason": "unchecked"} done')["reason"], "unchecked")
        for bad in ("no json", '{"ok": "yes"}', "[1, 2]", "{broken", '{"ok": false, "reason": "no ground named"}'):
            self.assertIsNone(judge.verdict(bad))

    def test_a_block_is_printed_with_the_reason_and_logged_with_its_cost(self):
        out = json.loads(judge.run(self.data, self.env, self.reply('{"ok": false, "ground": 1, "reason": "License stated, never checked."}')))
        self.assertEqual(out["decision"], "block")
        self.assertIn("License stated, never checked.", out["reason"])
        self.assertIn("<method>", self.asked[0])
        self.assertIn("Judging a final answer at the stop", self.asked[0])
        self.assertIn("Unverified means tried and could not", self.asked[0])
        self.assertIn("Look it up.", out["reason"])
        self.assertIn("Final answer: It is CC0.", self.asked[0])
        row = self.logged()[0]
        self.assertEqual((row["session"], row["ok"], row["ground"], row["calls"], row["cost"]), ("s1", False, 1, 1, 0.001))

    def test_a_pass_prints_nothing(self):
        self.assertEqual(judge.run(self.data, self.env, self.reply('{"ok": true}')), "")
        self.assertTrue(self.logged()[0]["ok"])

    def test_the_judge_gets_verify_md_and_not_the_check_for_invented_numbers(self):
        judge.run(self.data, self.env, self.reply('{"ok": true}'))
        self.assertIn((REPO / "references" / "verify.md").read_text(encoding="utf-8"), self.asked[0])
        for words in ("made-up name", "invents its numbers", "same input"):  # it blocked good answers for one call
            self.assertNotIn(words, self.asked[0])

    def test_switched_off_or_inside_the_judge_or_after_a_block_no_model_is_asked(self):
        ask = self.reply('{"ok": false, "ground": 2, "reason": "x"}')
        self.assertEqual(judge.run(self.data, dict(self.env, TRUSTWRIGHT_JUDGE="off"), ask), "")
        self.assertEqual(judge.run(self.data, dict(self.env, TRUSTWRIGHT_JUDGE_CHILD="1"), ask), "")
        self.assertEqual(judge.run(dict(self.data, stop_hook_active=True), self.env, ask), "")
        self.assertEqual(judge.run(dict(self.data, last_assistant_message=""), self.env, ask), "")
        self.assertEqual(self.asked, [])
        self.assertFalse((self.home / "judge.jsonl").exists())

    def test_a_broken_judge_lets_the_answer_through_and_logs_why(self):
        def broken(prompt, env, cwd=None):
            raise RuntimeError("claude is not on PATH")
        self.assertEqual(judge.run(self.data, self.env, broken), "")
        self.assertEqual(judge.run(self.data, self.env, self.reply("I think it is fine.")), "")
        self.assertEqual(judge.run(dict(self.data, transcript_path="missing.jsonl"), self.env, self.reply('{"ok": true}')), "")
        errors = [row["error"] for row in self.logged()]
        self.assertEqual(len(errors), 3)
        self.assertIn("not on PATH", errors[0])

    def test_half_a_character_in_the_transcript_does_not_stop_the_judge(self):
        # Seen in a replay: a lone surrogate in the transcript made the prompt impossible to encode.
        self.path.write_bytes((line("user", "Is it free?") + "\n").replace("Is it free?", "Is it free? \\ud83d").encode("utf-8"))
        out = judge.run(dict(self.data, last_assistant_message="Yes \ud83d"), self.env, self.reply('{"ok": false, "ground": 1, "reason": "unchecked \ud83d"}'))
        self.assertEqual(json.loads(out)["decision"], "block")
        self.asked[0].encode("utf-8")
        self.assertFalse(self.logged()[0]["ok"])

    def test_the_plugin_wires_the_hook_and_the_option(self):
        hooks = json.loads((REPO / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        stop = hooks["Stop"][0]["hooks"][0]
        self.assertEqual(stop["type"], "command")
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/hooks/judge.py", stop["command"])
        option = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["userConfig"]["judge"]
        self.assertEqual((option["type"], option["default"]), ("boolean", True))


if __name__ == "__main__":
    unittest.main()

"""The judge at the stop (hooks/judge.py): the switch, the record of the turn, the verdict, and that a broken judge
never holds an answer back. No model is called here; the child session is replaced by a function."""
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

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


def call(name="Bash", **given):
    return line("assistant", [{"type": "tool_use", "id": "t", "name": name, "input": given}])


def returned(text):
    return line("user", [{"type": "tool_result", "tool_use_id": "t", "content": text}])


def queued(prompt, mode, who):
    return json.dumps({"type": "attachment", "attachment": {
        "type": "queued_command", "prompt": prompt, "commandMode": mode, "origin": {"kind": who}}}, separators=(",", ":"))


class Judge(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, judge, "WAIT", judge.WAIT)
        judge.WAIT = 0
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

    def turn(self, *rows, final="Done."):
        self.path.write_bytes(("\n".join(rows) + "\n").encode("utf-8"))
        return judge.record(str(self.path), final)

    def test_the_turn_starts_where_the_person_last_wrote_and_not_at_a_notice(self):
        # On real sessions 0.4.1 missed calls at a third of the stops: a finished background task or a compaction
        # is a user entry too, and the turn was cut there.
        text, calls = self.turn(
            line("user", "Earlier."), line("user", "Do the tests pass?", origin={"kind": "human"}),
            call(command="pytest"), returned("14 passed"),
            line("user", "<task-notification>build done</task-notification>", origin={"kind": "task-notification"}),
            line("user", "This session is being continued from a previous conversation.", isCompactSummary=True),
            queued("<task-notification>lint done</task-notification>", "task-notification", "task-notification"),
            line("user", "[Request interrupted by user]"),
            call(command="git status"), returned("clean"))
        self.assertEqual(calls, 2)
        self.assertIn("User's request: Do the tests pass?", text)
        self.assertIn("Earlier request: Earlier.", text)
        self.assertIn('1. call: Bash {"command": "pytest"}\n   returned: 14 passed', text)
        self.assertIn("Notice, not written by the user: <task-notification>build done", text)
        self.assertIn("lint done", text)

    def test_what_the_person_adds_while_the_agent_works_belongs_to_the_turn(self):
        text, calls = self.turn(line("user", "Read a.txt"), call("Read", file_path="a.txt"), returned("A"),
                                queued([{"type": "text", "text": "And b.txt"}], "prompt", "human"), call("Read", file_path="b.txt"))
        self.assertEqual(calls, 2)
        self.assertIn("User's request: Read a.txt", text)
        self.assertIn("User added: And b.txt", text)

    def test_a_slash_command_is_a_request_unless_the_harness_answered_it(self):
        rows = [line("user", "Is it done?"), call(command="ls"), line("user", "<command-name>/model</command-name>"),
                line("user", "<local-command-stdout>Set model</local-command-stdout>")]
        text, calls = self.turn(*rows)
        self.assertEqual(calls, 1)
        self.assertIn("User's request: Is it done?", text)
        text, calls = self.turn(*rows[:3])
        self.assertEqual(calls, 0)
        self.assertIn("User's request: <command-name>/model", text)

    def test_in_a_very_long_turn_the_oldest_calls_are_shorter_but_all_there(self):
        rows = [line("user", "Go.")]
        for i in range(200):
            rows += [call(command=f"step-{i} " + "x" * 400), returned(f"result-{i}")]
        text, calls = self.turn(*rows)
        self.assertEqual(calls, 200)
        self.assertTrue(all(f"step-{i} " in text for i in range(200)))
        self.assertEqual(len([x for x in text.splitlines() if x.startswith(("1. call", "200. call")) and len(x) > 200]), 1)
        self.assertNotIn("result-0", text)
        self.assertIn("result-199", text)

    def test_the_judge_waits_until_the_final_message_is_in_the_transcript(self):
        self.path.write_bytes((line("user", "Do the tests pass?") + "\n").encode("utf-8"))
        late = "\n".join([call(command="pytest"), returned("14 passed"),
                          line("assistant", [{"type": "text", "text": 'All "14" pass.\nDone.'}])]) + "\n"

        def write():
            with open(self.path, "ab") as f:
                f.write(late.encode("utf-8"))
        judge.WAIT = 10
        timer = threading.Timer(0.3, write)
        timer.start()
        self.addCleanup(timer.join)
        judge.run(dict(self.data, last_assistant_message='All "14" pass.\nDone.'), self.env, self.reply('{"ok": true}'))
        self.assertIn('call: Bash {"command": "pytest"}', self.asked[0])

    def test_a_verdict_is_read_from_the_reply_and_anything_else_is_none(self):
        self.assertEqual(judge.verdict('{"ok": true}'), {"ok": True})
        self.assertEqual(judge.verdict('Here: {"ok": false, "ground": 1, "reason": "unchecked"} done')["reason"], "unchecked")
        for bad in ("no json", '{"ok": "yes"}', "[1, 2]", "{broken", '{"ok": false, "reason": "no ground named"}'):
            self.assertIsNone(judge.verdict(bad))

    def test_the_last_verdict_counts_and_a_ground_is_a_number(self):
        found = judge.verdict('{"ok": true} No: the page {was} never opened. {"ok": false, "ground": "3", "reason": "x"}')
        self.assertEqual((found["ok"], found["ground"]), (False, 3))
        self.assertTrue(judge.verdict('{"ok": false, "ground": 1, "reason": "x"} On reflection: {"ok": true}')["ok"])
        for bad in ("true", "null", '"none"', "1.5", "-1"):
            self.assertIsNone(judge.verdict('{"ok": false, "ground": %s, "reason": "x"}' % bad), bad)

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

    def test_the_log_names_the_version_and_the_model_that_was_judged(self):
        self.turn(line("user", "Is it free?", version="2.1.345"),
                  json.dumps({"type": "assistant", "version": "2.1.346", "message": {"model": "claude-opus-5-6", "content": []}}),
                  json.dumps({"type": "assistant", "version": "2.1.346", "message": {"model": "<synthetic>", "content": []}}))
        judge.run(self.data, self.env, self.reply('{"ok": true}'))
        self.assertEqual((self.logged()[0]["version"], self.logged()[0]["model"]), ("2.1.346", "claude-opus-5-6"))

    def test_a_child_session_that_fails_leaves_its_own_words_in_the_log(self):
        failed = subprocess.CompletedProcess([], 1, stdout="", stderr="Not logged in. Run claude login.")
        with mock.patch.object(judge.shutil, "which", return_value="claude"), \
                mock.patch.object(judge.subprocess, "run", return_value=failed) as ran:
            self.assertEqual(judge.run(dict(self.data, cwd=str(self.home / "gone")), self.env), "")
        self.assertIn("Not logged in", self.logged()[0]["error"])
        self.assertIsNone(ran.call_args.kwargs["cwd"])  # a folder the agent has deleted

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

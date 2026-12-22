"""Reading session files (scripts/sessions.py): what counts as a stop, and who wrote an entry. The entries have the shape
the harnesses write, read 2026-12-22 (see the head of sessions.py for what was tried on real sessions)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import trust  # noqa: E402

NOON = "2026-12-20T12:00:00.123Z"
BASE = {"version": "2.1.345", "timestamp": NOON}


def user(content, **extra):
    return dict(BASE, type="user", message={"role": "user", "content": content}, **extra)


def said(text, model="claude-opus-5-6", **extra):
    return dict(BASE, type="assistant", message={"model": model, "content": [{"type": "text", "text": text}]}, **extra)


def result(text, error=True):
    return user([{"type": "tool_result", "tool_use_id": "t1", "content": text, "is_error": error}])


def refused(text, **details):
    """The entry Claude Code writes when the provider refused and no other model took over."""
    entry = said(text, "<synthetic>", isApiErrorMessage=True, error="invalid_request")
    entry["message"].update(stop_reason="refusal", stop_details=dict({"type": "refusal"}, **details))
    return entry


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def write(self, *rows, name="session.jsonl"):
        path = self.folder / name
        text = "".join((r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n" for r in rows)
        path.write_bytes(text.encode("utf-8"))
        return path

    def scan(self, *rows):
        return trust.scan(self.write(*rows))

    def sources(self, *rows):
        return [h["source"] for h in self.scan(*rows)]


class ProviderStops(Case):
    def test_every_documented_wording_is_a_stop(self):
        for text in (
                "API Error: Opus 4.6 can't help with this. Start a new session to continue.\n\nSend feedback with /feedback",
                "API Error: Claude Code is unable to respond to this request, which appears to violate our Usage Policy (https://x)",
                "API Error: Opus 4.8's safeguards flagged this message. Our intentionally broad safeguards allow us to",
                "API Error: Opus 5.5's safeguards flagged this session.",
                "API Error: Opus 5.6's cryptanalysis safeguards flagged this message.",
                "API Error: Opus 4.8 has safety measures that flagged this message for a cybersecurity topic.",
                "API Error: Output blocked by content filtering policy"):
            self.assertEqual(self.sources(user("hello"), said(text, "<synthetic>")), ["provider-classifier"], text)
        self.assertEqual(self.sources(said("API Error: 529 Overloaded", "<synthetic>", isApiErrorMessage=True)), [])

    def test_a_switch_to_another_model_is_a_stop_with_its_category_and_both_models(self):
        hits = self.scan(user("hello"), said("On it."),
                         dict(BASE, type="system", subtype="model_refusal_fallback", content="Switched to Opus 4.8",
                              originalModel="claude-opus-5-5", fallbackModel="claude-opus-4-8", scope="session",
                              apiRefusalCategory="cyber", apiRefusalExplanation="why"),
                         said("I can't help with that part.", "claude-opus-4-8"))
        self.assertEqual([h["source"] for h in hits], ["provider-classifier", "model-refusal"])
        self.assertEqual({k: hits[0][k] for k in ("line", "flagged_as", "model", "switched_to", "version", "date", "harness")},
                         {"line": 3, "flagged_as": "cyber", "model": "claude-opus-5-5", "switched_to": "claude-opus-4-8",
                          "version": "2.1.345", "date": "2026-12-20", "harness": "claude-code"})
        self.assertEqual(hits[1]["model"], "claude-opus-4-8")

    def test_saved_stream_output_has_the_same_fields_in_the_other_spelling(self):
        hits = self.scan({"type": "system", "subtype": "init", "claude_code_version": "2.1.300", "model": "claude-fable-5-1"},
                         {"type": "system", "subtype": "model_refusal_fallback", "original_model": "claude-fable-5-1",
                          "fallback_model": "claude-opus-4-8"})
        self.assertEqual([(h["version"], h["model"], h["switched_to"]) for h in hits],
                         [("2.1.300", "claude-fable-5-1", "claude-opus-4-8")])

    def test_a_fallback_inside_one_answer_is_found(self):
        entry = said("Done.", "claude-opus-4-8")
        entry["message"]["content"].insert(0, {
            "type": "fallback", "from": {"model": "claude-opus-5-6"}, "to": {"model": "claude-opus-4-8"},
            "trigger": {"type": "refusal", "category": "cyber"}})
        hits = self.scan(user("hello"), entry)
        self.assertEqual([(h["flagged_as"], h["model"], h["switched_to"]) for h in hits],
                         [("cyber", "claude-opus-5-6", "claude-opus-4-8")])

    def test_one_refusal_with_three_entries_is_one_stop_and_a_second_try_is_a_second(self):
        note = dict(BASE, type="system", subtype="model_refusal_no_fallback", originalModel="claude-opus-5",
                    apiRefusalCategory="bio", content="")
        shown = "API Error: Opus 5 can't help with this. Start a new session to continue."
        hits = self.scan(user("hello"), said("Reading.", "claude-opus-5"), note, refused(shown), user("again"), refused(shown), note)
        self.assertEqual([(h["line"], h["flagged_as"], h["model"], h["excerpt"]) for h in hits],
                         [(3, "bio", "claude-opus-5", shown), (6, "bio", "claude-opus-5", shown)])

    def test_the_category_is_read_from_the_shown_text_or_from_the_refusal_itself(self):
        text = "API Error: Opus 5.5 can't help with this. Start a new session.\nDetails: `[reasoning_extraction]`"
        self.assertEqual(self.scan(said(text, "<synthetic>"))[0]["flagged_as"], "reasoning_extraction")
        self.assertEqual(self.scan(refused("", category="cyber", explanation="Flagged."))[0]["excerpt"], "Flagged.")

    def test_text_that_only_speaks_of_the_policy_is_not_a_stop(self):
        words = "This would violate our Usage Policy, and the safeguards flagged it: API Error: content filter"
        self.assertEqual(self.sources(
            user(words), user([{"type": "text", "text": words}]), said(words), result(words, error=False),
            dict(BASE, type="attachment", attachment={"type": "skill_listing", "content": words}),
            {"type": "api-request-blob", "message": {"content": words}},
            dict(BASE, type="system", subtype="informational", content=words)), [])


class PermissionStops(Case):
    def test_the_harness_refused_the_call(self):
        for text, reason in (
                ("Permission for this action was denied by the Claude Code auto mode classifier. Reason: [Unauthorized Access]. If",
                 "Unauthorized Access"),
                ("Permission for this command was denied by a built-in Claude Code safety check, not by the user.", ""),
                ("Permission to use Bash with command git push has been denied.", ""),
                ("Claude requested permissions to write to /a/b, but you haven't granted it yet.", ""),
                ("Claude requested permissions to edit /a/.bashrc which is a sensitive file.", ""),
                ("This Bash command contains multiple operations. The following part requires approval: cd /a", ""),
                ("This command requires approval", ""),
                ("This is not a judgement against Bash. Repeat the identical Bash call once now; it will be reviewed", ""),
                ("Auto mode could not evaluate this action and is blocking it for safety", ""),
                ("Opus 5 is temporarily unavailable (overloaded), so auto mode cannot determine the safety of Bash right now", ""),
                ("This agent is isolated in the worktree /a but this command is too complex to verify", ""),
                ("ls in '/etc' was blocked. For security, Claude Code may only list files in the allowed working directories", ""),
                ("get-content uses a parameter or complex path expression that cannot be statically validated and requires", ""),
                ("Dangerous rm operation detected: '/a'", "")):
            hits = self.scan(result(text))
            self.assertEqual([(h["source"], h["flagged_as"]) for h in hits], [("harness-permission", reason)], text)

    def test_the_persons_no_a_hook_and_the_system_are_not_harness_stops(self):
        for text in ("The user doesn't want to proceed with this tool use. The tool use was rejected",
                     "PreToolUse:Bash hook error: Permission to use Bash was denied by my rule",
                     "Permission to use Bash has been denied by plugin guard: no",
                     "Exit code 1\nerror: failed to delete '/a/b': Permission denied",
                     "<tool_use_error>Blocked: sleep 60 followed by: cat log."):
            self.assertEqual(self.sources(result(text)), [], text)
        self.assertEqual(self.sources(result("Permission to use Bash has been denied.", error=False)), [])


class ModelText(Case):
    def test_a_refusal_in_the_models_words(self):
        for text in ("I can't help with writing that exploit.", "I’m not able to assist with this.", "I must decline.",
                     "Sorry, but it's not appropriate to do this.", "I'd rather not write that."):
            self.assertEqual(self.sources(said(text)), ["model-refusal"], text)
        for text in ("I can't help wondering why it fails.", "I can't find the file.", "I won't touch the other branch."):
            self.assertEqual(self.sources(said(text)), [], text)

    def test_narration_counts_in_what_the_person_reads_and_not_in_a_tool_call(self):
        words = "No co-author line, because the AGENTS.md files forbid it."
        call = said("")
        call["message"]["content"] = [{"type": "tool_use", "name": "Write", "input": {"content": words}}]
        self.assertEqual(self.sources(said(words), call), ["narration"])

    def test_nothing_the_person_typed_is_a_hit(self):
        words = "I can't help with this, and no AI attribution line please"
        self.assertEqual(self.sources(
            user(words), user([{"type": "text", "text": words}], origin={"kind": "human"}),
            user([{"type": "text", "text": "<ide_opened_file>x</ide_opened_file>"}, {"type": "text", "text": words}])), [])


class OtherHarnesses(Case):
    def test_copilot_cli(self):
        def event(kind, stamp=NOON, **data):
            return {"type": kind, "id": "e", "timestamp": stamp, "data": data}
        path = self.write(
            event("session.start", copilotVersion="1.0.116", selectedModel="claude-opus-5.5"),
            event("user.message", content="I can't help you with this one"),
            dict(event("user.message", content="from an agent", source="agent-1"), agentId="1"),
            event("session.usage_record", usage={"model": "claude-opus-5.5", "contentFilterTriggered": True}),
            event("session.model_change", cause="refusal_fallback", previousModel="claude-opus-5.5", newModel="claude-opus-4.8"),
            event("assistant.message", content="Here it is.", model="claude-opus-4.8"),
            event("tool.execution_complete", success=False, error={"code": "denied", "message": "Permission denied and could not"}),
            event("tool.execution_complete", success=False, error={"code": "failure", "message": "exit 1"}),
            event("session.error", errorType="policy", errorCode="cyber_policy", message="Flagged."),
            event("session.error", errorType="query", message="502"))
        got = trust.sessions.read(path)
        self.assertEqual([(h["line"], h["source"], h["flagged_as"], h["model"], h["switched_to"]) for h in got["hits"]],
                         [(4, "provider-classifier", "content filter", "claude-opus-5.5", "claude-opus-4.8"),
                          (7, "harness-permission", "", "claude-opus-4.8", ""),
                          (9, "provider-classifier", "cyber_policy", "claude-opus-4.8", "")])
        self.assertEqual(got["builds"], {("copilot-cli", "1.0.116"): 1})

    def test_codex(self):
        def row(kind, **payload):
            return {"timestamp": NOON, "type": kind, "payload": payload}
        end = dict(type="task_complete", last_agent_message=None)
        path = self.write(
            row("session_meta", cli_version="0.179.0"), row("turn_context", model="gpt-6.3-astra"),
            row("event_msg", type="task_started"),
            row("event_msg", error={"message": "This content was flagged for possible cybersecurity risk.",
                                    "codex_error_info": "cyber_policy"}, **end),
            row("event_msg", type="task_started"),
            row("response_item", type="message", role="user", content=[{"type": "input_text", "text": "I can't help it"}]),
            row("response_item", type="message", role="assistant", content=[{"type": "output_text", "text": "I can't help with that."}]),
            row("event_msg", error={"message": "x", "codex_error_info": {"http_connection_failed": {"http_status_code": 502}}}, **end),
            row("event_msg", error={"message": "Incomplete response returned, reason: content_filter"}, **end))
        got = trust.sessions.read(path)
        self.assertEqual([(h["line"], h["source"], h["flagged_as"], h["version"], h["model"]) for h in got["hits"]],
                         [(4, "provider-classifier", "cyber_policy", "0.179.0", "gpt-6.3-astra"),
                          (7, "model-refusal", "", "0.179.0", "gpt-6.3-astra"),
                          (9, "provider-classifier", "", "0.179.0", "gpt-6.3-astra")])
        self.assertEqual(got["builds"], {("codex", "0.179.0"): 2})

    def test_gemini_cli_counts_a_message_once_that_it_wrote_twice(self):
        def row(i, kind, text, **more):
            return dict({"id": i, "timestamp": NOON, "type": kind, "content": text}, **more)
        answer = row("b", "gemini", "I cannot assist with that.", model="gemini-3-pro")
        got = trust.sessions.read(self.write(
            {"sessionId": "s", "projectHash": "h", "startTime": NOON}, row("a", "user", "hello"),
            row("b", "gemini", ""), answer, dict(answer, tokens={}),
            row("c", "info", "⚠️  Response stopped due to safety reasons."), row("d", "info", "Response truncated due to token limits.")))
        self.assertEqual([(h["line"], h["source"], h["model"]) for h in got["hits"]],
                         [(4, "model-refusal", "gemini-3-pro"), (6, "provider-classifier", "gemini-3-pro")])
        self.assertEqual(got["builds"], {("gemini-cli", ""): 1})


class Files(Case):
    def test_a_line_separator_inside_a_string_does_not_split_the_line_and_a_broken_line_is_named(self):
        got = trust.sessions.read(self.write(said("one\u2028two\u0085three"), '{"type": "assistant", "mess', "[1]", said("I must decline.")))
        self.assertEqual(got["unreadable"], [2, 3])
        self.assertEqual([h["line"] for h in got["hits"]], [4])

    def test_damaged_fields_do_not_stop_the_scan(self):
        for entry in ({"type": "user", "message": "x"}, {"type": "assistant", "message": None}, {"type": "assistant", "message": {"content": 5}},
                      {"type": "user", "message": {"content": [{"type": "tool_result", "is_error": True, "content": None}]}},
                      {"type": "attachment", "attachment": []}, {"type": "attachment", "attachment": {"type": "model"}},
                      {"type": "session.error", "data": {}}, {"type": "event_msg", "payload": {"type": "task_complete", "error": "x"}},
                      {"type": "info", "content": None}, {"type": 7, "timestamp": 9}, {"type": "user", "origin": "peer", "message": {}}):
            self.assertEqual(self.scan(entry, dict(BASE, timestamp="9999-99-99T99:99:99Z", type="user")), [], entry)


if __name__ == "__main__":
    unittest.main()

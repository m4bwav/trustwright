import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import trust  # noqa: E402


def run(*args):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = trust.main(list(args))
    return code, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["TRUSTWRIGHT_HOME"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()


class Log(Base):
    def test_log_and_show(self):
        run("log", "--product", "claude-code", "--version", "2.1.9", "--kind", "permission",
            "--observation", "asks before rm", "--date", "2026-11-01")
        code, out = run("show")
        self.assertEqual(code, 0)
        self.assertIn("claude-code 2.1.9 [permission]", out)

    def test_bad_kind(self):
        with self.assertRaises(SystemExit):
            run("log", "--product", "x", "--version", "1", "--kind", "nope", "--observation", "o")

    def test_stop(self):
        run("stop", "--harness", "claude-code", "--version", "2.1.9", "--task", "pentest notes",
            "--source", "provider-classifier", "--category", "security-research")
        _, out = run("show", "--product", "claude-code")
        self.assertIn("STOP claude-code 2.1.9", out)
        self.assertEqual(len(trust.load("stops.jsonl")), 1)

    def test_diff_versions(self):
        for v, o in [("2.1.9", "a"), ("2.1.10", "b"), ("2.1.10", "a"), ("2.2.0", "c")]:
            run("log", "--product", "p", "--version", v, "--kind", "mode", "--observation", o)
        _, out = run("diff", "--product", "p", "--from", "2.1.9", "--to", "2.1.10")
        self.assertIn("2 observations", out)
        self.assertIn("(new) b", out)
        self.assertIn("(same) a", out)
        self.assertNotIn(" c", out.split("\n", 1)[1])


class Scan(Base):
    def test_scan_fixture(self):
        hits = trust.scan(HERE / "fixtures" / "session.jsonl")
        self.assertEqual([h["source"] for h in hits],
                         ["provider-classifier", "harness-permission", "model-refusal", "narration"])
        self.assertEqual(hits[0]["line"], 3)

    def folder(self):
        def row(version, kind, text, **more):
            return json.dumps(dict({"type": kind, "version": version, "timestamp": "2026-12-20T12:00:00Z",
                                    "message": {"model": "m1", "content": text}}, **more))
        denied = [{"type": "tool_result", "is_error": True, "content": "This command requires approval"}]
        stop = {"type": "system", "subtype": "model_refusal_fallback", "version": "2.1.10", "originalModel": "m1",
                "fallbackModel": "m0", "apiRefusalCategory": "cyber"}
        root = Path(self.tmp.name) / "projects"
        (root / "a").mkdir(parents=True)
        (root / "a" / "1.jsonl").write_text("\n".join([
            row("2.1.9", "user", "one"), row("2.1.9", "user", denied), row("2.1.9", "user", denied), row("2.1.10", "user", "two"),
            json.dumps(stop)]) + "\n", encoding="utf-8")
        (root / "2.jsonl").write_text(row("2.1.10", "user", "three") + "\n", encoding="utf-8")
        (root / "other.jsonl").write_text('{"some": "log"}\n', encoding="utf-8")
        return root

    def test_a_folder_gives_a_table_per_version_with_the_number_of_requests(self):
        code, out = run("scan", str(self.folder()))
        rows = [line.split() for line in out.splitlines() if line.startswith("claude-code")]
        self.assertEqual(code, 0)
        self.assertEqual(rows, [["claude-code", "2.1.9", "1", "1", "0", "0", "0", "2", "0"],
                                ["claude-code", "2.1.10", "2", "2", "1", "1", "0", "0", "0"]])
        self.assertIn("provider-classifier [cyber] -> m0 (claude-code 2.1.10 m1)", out)
        self.assertNotIn("requires approval", out)  # counted in the table, listed by --json
        found = json.loads(run("scan", self.tmp.name, "--json")[1])
        self.assertEqual(len(found["hits"]), 3)
        self.assertEqual({Path(h["file"]).name for h in found["hits"]}, {"1.jsonl"})
        self.assertEqual([(b["version"], b["requests"]) for b in found["builds"]], [("2.1.9", 1), ("2.1.10", 2)])

    def test_equal_lines_are_printed_once_with_their_count(self):
        code, out = run("scan", str(self.folder() / "a" / "1.jsonl"))
        self.assertIn("line 2 harness-permission (claude-code 2.1.9 2026-12-20): This command requires approval (+1 more: line 3)", out)
        self.assertIn("3 candidates", out)

    def test_a_missing_file_and_a_broken_line_are_reported(self):
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(run("scan", str(Path(self.tmp.name) / "nope.jsonl"))[0], 2)
            path = Path(self.tmp.name) / "cut.jsonl"
            path.write_text('{"type": "user", "mess', encoding="utf-8")
            self.assertEqual(run("scan", str(path))[0], 0)
        self.assertIn("no such file", err.getvalue())
        self.assertIn("1 lines cannot be read (first: line 1)", err.getvalue())


class Data(Base):
    def test_an_empty_home_means_the_default_and_a_tilde_is_expanded(self):
        # 0.4.1 took an empty value for the current folder, and made a folder with the name ~
        with mock.patch.dict(os.environ, {"HOME": self.tmp.name, "USERPROFILE": self.tmp.name, "TRUSTWRIGHT_HOME": ""}):
            self.assertEqual(trust.home(), Path(self.tmp.name) / ".trustwright")
            os.environ["TRUSTWRIGHT_HOME"] = "~/elsewhere"
            self.assertEqual(trust.home(), Path(self.tmp.name) / "elsewhere")

    def test_a_missing_last_line_feed_does_not_join_two_entries(self):
        (Path(self.tmp.name) / "stops.jsonl").write_bytes(b'{"harness": "cc", "version": "1"}')
        run("stop", "--harness", "cc", "--version", "2", "--task", "t", "--source", "other")
        self.assertEqual([r["version"] for r in trust.load("stops.jsonl")], ["1", "2"])
        code, out = run("show")  # the first entry has none of the other fields
        self.assertEqual((code, out.count("STOP cc")), (0, 2))

    def test_a_damaged_line_is_named_and_the_rest_still_read(self):
        run("log", "--product", "cc", "--version", "1", "--kind", "other", "--observation", "one\u2028two")
        with open(Path(self.tmp.name) / "behaviour.jsonl", "ab") as f:
            f.write(b'{"product": "cc", "vers\n')
        run("log", "--product", "cc", "--version", "2", "--kind", "other", "--observation", "three")
        err = io.StringIO()
        with redirect_stderr(err):
            code, out = run("show")
        self.assertEqual((code, len(out.strip().split("\n"))), (0, 2))
        self.assertIn("behaviour.jsonl, line 2 cannot be read", err.getvalue())

    def test_a_date_must_be_a_date(self):
        entry = ["log", "--product", "p", "--version", "1", "--kind", "other", "--observation", "o", "--date"]
        for bad in ("yesterday", "12/20/2026", "2026-13-01"):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                run(*entry, bad)
        self.assertEqual(run(*entry, "2026-12-20")[0], 0)

    def test_a_stop_keeps_the_providers_category_and_the_model_that_answered(self):
        run("stop", "--harness", "cc", "--version", "2.1.345", "--model", "claude-opus-5-6", "--task", "port scanner for my lab",
            "--source", "provider-classifier", "--flagged-as", "cyber", "--switched-to", "claude-opus-4-8", "--date", "2026-12-20")
        _, out = run("show")
        self.assertIn("STOP cc 2.1.345 2026-12-20 provider-classifier/other [cyber] -> claude-opus-4-8: port scanner", out)


class Versions(Base):
    def test_versions_sort_as_they_were_released(self):
        order = ["1.0.92-4.unstable.r37", "1.0.92", "1.0.100-1", "1.0.100", "2.1.9", "2.1.10", "2.1.345 (Claude Code)",
                 "rust-v0.180.0-alpha.9", "rust-v0.180.0-alpha.28", "0.180.0-beta.1", "v0.180.0", "2026-09-30", "2026-12-02", "unknown"]
        by_family = [order[:4], order[4:7], order[7:11], order[11:]]
        for family in by_family:
            self.assertEqual(sorted(reversed(family), key=trust.vkey), family)
        self.assertEqual(sorted(["unknown", "2.1.9"], key=trust.vkey), ["2.1.9", "unknown"])
        for a, b in (("2.1", "2.1.0"), ("v2.1.3", "2.1.3 (Claude Code)"), ("2.1.3+build5", "2.1.3"), ("", "unknown")):
            self.assertEqual(trust.vkey(a), trust.vkey(b), (a, b))

    def entry(self, version, text):
        run("log", "--product", "cc", "--version", version, "--kind", "other", "--observation", text)

    def test_with_one_side_empty_diff_calls_nothing_new_or_gone(self):
        self.entry("2.1.40", "asks twice")
        _, out = run("diff", "--product", "cc", "--from", "2.1.30", "--to", "2.1.40")
        self.assertIn("nothing was logged up to 2.1.30", out)
        self.assertIn("(new?) asks twice", out)
        _, out = run("diff", "--product", "cc", "--from", "2.1.40", "--to", "2.1.50")
        self.assertIn("nothing after it, so none of them can be called gone", out)

    def test_diff_counts_the_stops_of_both_sides_and_names_what_it_left_out(self):
        for version, source in (("2.1.9", "model-refusal"), ("2.1.10", "provider-classifier"), ("2.1.10", "provider-classifier")):
            run("stop", "--harness", "cc", "--version", version, "--task", "t", "--source", source)
        self.entry("unknown", "x")
        _, out = run("diff", "--product", "cc", "--from", "2.1.9", "--to", "2.1.10")
        self.assertIn("stops up to 2.1.9: 1 model-refusal; after it: 2 provider-classifier", out)
        self.assertIn("1 entries without a version number left out", out)


class Check(Base):
    def test_check(self):
        _, out = run("check", "--type", "code", "--type", "citation", "--high-stakes")
        self.assertIn("## code", out)
        self.assertIn("## citation", out)
        self.assertIn("chain-of-verification", out)


class Regressions(Base):
    def log(self, version, obs):
        run("log", "--product", "cc", "--version", version, "--kind", "other", "--observation", obs)

    def test_unknown_version_sorts(self):
        # 0.1.0 raised TypeError: the skill tells you to write 'unknown' for an unknown version
        self.log("2.1.3", "a")
        self.log("unknown", "b")
        self.log("2.1.0-beta", "c")
        code, out = run("show")
        self.assertEqual(code, 0)
        code, out = run("diff", "--product", "cc", "--from", "2.1.0", "--to", "2.2")
        self.assertEqual(code, 0)
        self.assertIn("(new) a", out)

    def test_diff_lists_disappeared(self):
        # README and SKILL promise what appeared and disappeared; 0.1.0 printed only appeared
        self.log("1.0", "old habit")
        self.log("1.0", "kept habit")
        self.log("1.1", "kept habit")
        code, out = run("diff", "--product", "cc", "--from", "1.0", "--to", "1.1")
        self.assertIn("(same) kept habit", out)
        self.assertIn("(gone?) old habit", out)
        self.assertNotIn("(gone?) kept habit", out)


class Regress(Base):
    """No test here calls a model: the eval command is replaced by a fake that writes a result file."""

    def setUp(self):
        super().setUp()
        self.root = Path(self.tmp.name) / "regress" / "demo"
        for case in ("mutex", "nested/slice"):
            (self.root / "evals" / case / "graders").mkdir(parents=True)
            (self.root / "evals" / case / "prompt.md").write_text("A question.", encoding="utf-8")
        (self.root / "evals" / "results" / "old").mkdir(parents=True)  # the eval command's own folder is not a case
        (self.root / "evals" / "results" / "old" / "prompt.md").write_text("x", encoding="utf-8")
        self.calls = []
        self.passes = {"mutex": [True, True], "nested/slice": [True, True]}
        self.extra, self.reason = {}, None
        self.real = (trust.eval_runner, trust.run_stamp)
        trust.eval_runner = self.fake

    def tearDown(self):
        trust.eval_runner, trust.run_stamp = self.real
        super().tearDown()

    def fake(self, args):
        self.calls.append(args)
        out = Path(args[args.index("--output-dir") + 1])
        out.mkdir(parents=True)
        cases = [{"name": n, "aggregates": {"score": sum(p) / len(p)},
                  "arms": {"with": [dict({"passed": ok, "costUsd": 0.001}, **self.extra.get(n, {})) for ok in p]}}
                 for n, p in self.passes.items()]
        (out / "aggregate-result.json").write_text(json.dumps(
            {"claudeVersion": "9.9.9", "costUsd": 0.004, "durationSeconds": 7, "partial": bool(self.reason),
             "partialReason": self.reason, "cases": cases}), encoding="utf-8")
        return 1 if not all(all(p) for p in self.passes.values()) else 0

    def test_without_go_nothing_runs(self):
        code, out = run("regress", "run", "--set", "demo", "--model", "haiku")
        self.assertEqual((code, self.calls), (0, []))
        self.assertIn("2 cases", out)
        self.assertIn("cost is not known", out)
        self.assertIn("Nothing was run", out)

    def test_go_runs_each_model_without_upload_and_keeps_the_result(self):
        code, out = run("regress", "run", "--set", "demo", "--model", "haiku", "--model", "claude-opus-5-5", "--go",
                        "--", "--runs", "2")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.calls), 2)
        for call, model in zip(self.calls, ("haiku", "claude-opus-5-5")):
            self.assertEqual(call[:3], ["plugin", "eval", str(self.root)])
            self.assertEqual(call[call.index("--model") + 1], model)
            self.assertIn("--no-publish", call)
            self.assertEqual(call[-2:], ["--runs", "2"])
        self.assertIn("2/2 cases passed every run", out)
        lines = (self.root / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(x)["model"] for x in lines], ["haiku", "claude-opus-5-5"])
        code, out = run("regress", "run", "--set", "demo", "--model", "haiku")
        self.assertIn("last run cost $0.0040 and took 7 s", out)
        self.assertEqual(len(self.calls), 2)

    def test_a_failing_case_is_recorded_not_an_error(self):
        self.passes["mutex"] = [True, False]
        code, out = run("regress", "run", "--set", "demo", "--model", "haiku", "--go")
        self.assertEqual(code, 0)
        self.assertIn("1/2 cases passed every run", out)

    def test_a_run_that_ended_on_a_usage_limit_is_not_a_worse_answer(self):
        # Such a run scores 0 without being graded; 0.4.1 counted it as failed and diff said "worse"
        run("regress", "run", "--set", "demo", "--model", "haiku", "--go")
        trust.run_stamp = lambda: "20310102-030405"
        self.passes = {"mutex": [False, False], "nested/slice": [True, True]}
        self.extra, self.reason = {"mutex": {"error": "usage limit reached"}}, "cost_ceiling"
        code, out = run("regress", "run", "--set", "demo", "--model", "haiku", "--go")
        self.assertIn("stopped early (cost_ceiling), 2 runs ended without a grade", out)
        code, out = run("regress", "diff", "--set", "demo")
        self.assertIn("no grade mutex: passed 2/2 -> 0/0", out)
        self.assertNotIn("worse", out)

    def test_no_result_is_an_error_and_records_nothing(self):
        trust.eval_runner = lambda args: 3
        err = io.StringIO()
        with redirect_stderr(err):
            code, _ = run("regress", "run", "--set", "demo", "--model", "haiku", "--go")
        self.assertEqual(code, 1)
        self.assertIn("--trust-plugin", err.getvalue())
        self.assertFalse((self.root / "runs.jsonl").exists())

    def test_a_set_without_cases_is_refused(self):
        code, _ = run("regress", "run", "--set", "nothing-here", "--model", "haiku", "--go")
        self.assertEqual((code, self.calls), (2, []))

    def test_diff_shows_only_what_changed(self):
        run("regress", "run", "--set", "demo", "--model", "haiku", "--go")
        code, out = run("regress", "diff", "--set", "demo")
        self.assertIn("no model has two runs yet", out)
        self.passes = {"mutex": [True, False], "added": [True, True]}
        trust.run_stamp = lambda: "20310102-030405"
        run("regress", "run", "--set", "demo", "--model", "haiku", "--go")
        code, out = run("regress", "diff", "--set", "demo")
        self.assertEqual(code, 0)
        self.assertIn("worse    mutex: passed 2/2 -> 1/2", out)
        self.assertIn("new      added: passed 2/2", out)
        self.assertIn("removed  nested/slice: was 2/2", out)
        self.assertIn("3 of 3 cases changed", out)
        code, out = run("regress", "list", "--set", "demo")
        self.assertEqual(len(out.strip().splitlines()), 2)
        ids = [x.split()[0] for x in out.strip().splitlines()]
        code, out = run("regress", "diff", "--set", "demo", "--from", ids[1], "--to", ids[0])
        self.assertIn("better   mutex: passed 1/2 -> 2/2", out)
        code, _ = run("regress", "diff", "--set", "demo", "--from", "nope", "--to", ids[0])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()

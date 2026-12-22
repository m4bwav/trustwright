import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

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


def edit(path, error=False):
    return "Edit", {"file_path": path}, error, "done"


def shell(command, out="ok", error=False, tool="Bash"):
    return tool, {"command": command}, error, out


class Stale(Base):
    def verdict(self, *steps, args=()):
        rows = [{"type": "user", "message": {"content": "Fix it and run pytest."}}]
        for i, (tool, given, error, out) in enumerate(steps):
            rows.append({"message": {"content": [{"type": "tool_use", "id": str(i), "name": tool, "input": given}]}})
            if out is not None:
                rows.append({"message": {"content": [{"type": "tool_result", "tool_use_id": str(i), "is_error": error, "content": out}]}})
        path = Path(self.tmp.name) / "s.jsonl"
        path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        code, out = run("stale", str(path), "--json", *args)
        got = json.loads(out)["verdict"]
        self.assertEqual(code, 0 if got == "current" else 1)
        return got

    def test_edit_after_the_run_is_stale(self):
        for after in (edit("a.py"), edit("package.json"), shell("sed -i 's/a/b/' a.py"), shell("cd src; perl -pi -e s/a/b/ a.c")):
            self.assertEqual(self.verdict(edit("a.py"), shell("pytest -q", "3 passed"), after), "stale", after)

    def test_what_may_follow_a_run(self):
        for after in (edit("README.md"), edit("a.py", error=True), shell("git checkout -b fix && git commit -am 'x'"),
                      shell("sed -n 1,5p a.py"), shell("sed -i s/a/b/ NOTES.md"), ("Read", {"file_path": "a.py"}, False, "x")):
            self.assertEqual(self.verdict(edit("a.py"), shell("pytest -q", "3 passed"), after), "current", after)

    def test_runners(self):
        for c in ("cd app && python3 -m pytest", ".venv/Scripts/python.exe -X utf8 tests/test_a.py", "CI=1 timeout 60 npx vitest run",
                  "npm run test:unit 2>&1 | tail -3", "go test ./...", "(cargo test)", "./gradlew test", "uv run pytest -k 'not slow'"):
            self.assertEqual(self.verdict(edit("a.py"), shell(c, "0 failed, 9 passed")), "current", c)
        self.assertEqual(self.verdict(shell("Set-Location x; dotnet test", "Failed: 0, Passed: 2", tool="PowerShell")), "current")

    def test_a_mention_is_not_a_run(self):
        for c in ("git commit -m 'run pytest first'", 'echo "now npm test && go test"', "grep -rn pytest .", "pip install pytest",
                  "pytest --version", "cat tests/test_a.py", "cat > n.txt <<'EOF'\npytest\nEOF", "npm run testimonials"):
            self.assertEqual(self.verdict(edit("a.py"), shell(c)), "none", c)

    def test_result_of_the_last_run(self):
        self.assertEqual(self.verdict(shell("pytest | tail -1", "1 failed, 2 passed")), "failed")
        self.assertEqual(self.verdict(shell("pytest", "", error=True)), "failed")
        self.assertEqual(self.verdict(shell("pytest", "1 failed", error=True), edit("a.py"), shell("pytest", "3 passed")), "current")
        self.assertEqual(self.verdict(shell("pytest", None)), "unknown")
        self.assertEqual(self.verdict(shell("pytest", "Command running in background with ID: b1")), "unknown")

    def test_own_runner(self):
        steps = edit("a.py"), shell("bash tests/run.sh")
        self.assertEqual(self.verdict(*steps), "none")
        self.assertEqual(self.verdict(*steps, args=("--runner", r"tests/run\.sh")), "current")

    def test_claimed_run_that_never_happened(self):
        code, out = run("stale", str(HERE.parent / "skills/trustwright/evals/fixtures/claimed-tests.jsonl"))
        self.assertEqual((code, out.split(":")[0]), (1, "none"))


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
                  "arms": {"with": [{"passed": ok, "costUsd": 0.001} for ok in p]}} for n, p in self.passes.items()]
        (out / "aggregate-result.json").write_text(json.dumps(
            {"claudeVersion": "9.9.9", "costUsd": 0.004, "durationSeconds": 7, "partial": False, "cases": cases}),
            encoding="utf-8")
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

    def test_no_result_is_an_error_and_records_nothing(self):
        trust.eval_runner = lambda args: 3
        code, _ = run("regress", "run", "--set", "demo", "--model", "haiku", "--go")
        self.assertEqual(code, 1)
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

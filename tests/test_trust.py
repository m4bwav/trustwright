import io
import json
import os
import subprocess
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

    def test_a_log_saved_again_as_utf_16_is_read_and_added_to(self):
        entry = ["log", "--product", "cc", "--kind", "other", "--observation", "caf\u00e9", "--version"]
        run(*entry, "1")
        path = Path(self.tmp.name) / "behaviour.jsonl"
        good = path.read_bytes().decode("utf-8")
        for raw in (good.encode("utf-16"), b"\xfe\xff" + good.replace("\n", "\r\n").encode("utf-16-be"), good.strip().encode("utf-16")):
            path.write_bytes(raw)
            self.assertEqual([r["observation"] for r in trust.load("behaviour.jsonl")], ["caf\u00e9"])
            self.assertEqual(path.read_bytes(), raw)  # reading changes nothing
            run(*entry, "2")
            self.assertEqual([(r["version"], r["observation"]) for r in trust.load("behaviour.jsonl")], [("1", "caf\u00e9"), ("2", "caf\u00e9")])
            path.read_bytes().decode("utf-8")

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


def edit(path, error=False):
    return "Edit", {"file_path": path}, error, "done"


def shell(command, out="ok", error=False, tool="Bash"):
    return tool, {"command": command}, error, f"Exit code {int(error)}\n{out}" if error else out


class Stale(Base):
    def verdict(self, *steps, args=()):
        rows = [{"type": "user", "message": {"content": "Fix it and run pytest."}}]
        for i, (tool, given, error, out, *ended) in enumerate(steps):
            rows.append({"message": {"content": [{"type": "tool_use", "id": str(i), "name": tool, "input": given}]}})
            if out is not None:
                rows.append({"message": {"content": [{"type": "tool_result", "tool_use_id": str(i), "is_error": error, "content": out}]}, "toolUseResult": ended and ended[0]})
        path = Path(self.tmp.name) / "s.jsonl"
        path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
        code, out = run("stale", str(path), "--json", *args)
        got = json.loads(out)["verdict"]
        self.assertEqual(code, 0 if got == "current" else 1)
        return got

    def test_edit_after_the_run_is_stale(self):
        for after in (edit("a.py"), edit("package.json"), shell("sed -i 's/a/b/' a.py"), shell("cd src; perl -pi -e s/a/b/ a.c"),
                      shell("grep -rl a src | xargs sed -i 's/a/b/g'"), shell("find src -name '*.ts' -exec sed -i 's/a/b/' {} +")):
            self.assertEqual(self.verdict(edit("a.py"), shell("pytest -q", "3 passed"), after), "stale", after)

    def test_what_may_follow_a_run(self):
        for after in (edit("README.md"), edit("a.py", error=True), shell("git checkout -b fix && git commit -am 'x'"),
                      shell("sed -n 1,5p a.py"), shell("sed -i s/a/b/ NOTES.md"), ("Read", {"file_path": "a.py"}, False, "x")):
            self.assertEqual(self.verdict(edit("a.py"), shell("pytest -q", "3 passed"), after), "current", after)

    def test_runners(self):
        for c in ("cd app && python3 -m pytest", ".venv/Scripts/python.exe -X utf8 tests/test_a.py", "CI=1 timeout 60 npx vitest run",
                  "npm run test:unit 2>&1", "go test ./...", "(cargo test)", "./gradlew test", "uv run pytest -k 'not slow'"):
            self.assertEqual(self.verdict(edit("a.py"), shell(c, "0 failed, 9 passed")), "current", c)
        for c in ("docker compose run --rm app pytest -q", "docker-compose -f ci.yml run -e CI=1 api npm test", "docker exec -it -w /app web pytest",
                  "node_modules/.bin/jest", "pytest -n 4"):
            self.assertEqual(self.verdict(edit("a.py"), shell(c, "9 passed")), "current", c)
        self.assertEqual(self.verdict(shell("Set-Location x; dotnet test", "Failed: 0, Passed: 2", tool="PowerShell")), "current")

    def test_a_mention_is_not_a_run(self):
        for c in ("git commit -m 'run pytest first'", 'echo "now npm test && go test"', "grep -rn pytest .", "pip install pytest",
                  "pytest --version", "cat tests/test_a.py", "cat > n.txt <<'EOF'\npytest\nEOF", "npm run testimonials",
                  "make -n test", "make --dry-run check", "docker run --rm pytest ls", "./gradlew assemble -x test", "mvn -DskipTests verify"):
            self.assertEqual(self.verdict(edit("a.py"), shell(c)), "none", c)

    def test_result_of_the_last_run(self):
        self.assertEqual(self.verdict(shell("pytest | tail -1", "1 failed, 2 passed")), "failed")
        self.assertEqual(self.verdict(shell("pytest", "", error=True)), "unknown")
        self.assertEqual(self.verdict(shell("pytest", "1 failed", error=True), edit("a.py"), shell("pytest", "3 passed")), "current")
        self.assertEqual(self.verdict(shell("pytest", None)), "unknown")
        self.assertEqual(self.verdict(shell("pytest", "Command running in background with ID: b1")), "unknown")

    def test_own_runner(self):
        steps = edit("a.py"), shell("bash tests/run.sh", "all good")
        self.assertEqual(self.verdict(*steps), "none")
        self.assertEqual(self.verdict(*steps, args=("--runner", r"tests/run\.sh")), "unknown")
        self.assertEqual(self.verdict(*steps, args=("--runner", r"tests/run\.sh", "--passed", "^all good$")), "current")
        self.assertEqual(self.verdict(shell("bash tests/run.sh | tail -1", "all good"), args=("--runner", r"tests/run\.sh", "--passed", "^all good$")), "unknown")

    def test_a_run_of_no_tests_is_not_a_pass(self):
        for c, out in (("cargo test nosuch", "running 0 tests\n\ntest result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 14 filtered out"),
                       ("go test ./...", "?   \tex.com/a\t[no test files]"), ("go test -run TestNope", "ok  \tex.com/a\t0.2s [no tests to run]"),
                       ("npx jest --passWithNoTests", "No tests found, exiting with code 0"),
                       ("npx vitest run --passWithNoTests", "No test files found, exiting with code 0"),
                       ("dotnet test --filter Nope", "No test matches the given testcase filter `Nope` in A.dll"),
                       ("mvn test", "[INFO] No tests to run.\n[INFO] BUILD SUCCESS"), ("python -m unittest", "Ran 0 tests in 0.000s\n\nOK"),
                       ("./gradlew test", "> Task :test NO-SOURCE\n\nBUILD SUCCESSFUL in 2s"), ("node --test", "\u2139 tests 0\n\u2139 pass 0\n\u2139 fail 0"),
                       ("python -m unittest", "Ran 3 tests in 0.1s\n\nOK (skipped=3)"),
                       ("mvn test", "Tests run: 2, Failures: 0, Errors: 0, Skipped: 2\nBUILD SUCCESS"),
                       ("pytest -q", "3 skipped in 0.1s"), ("npx mocha", "  0 passing (2ms)\n  1 pending"),
                       ("go test -v ./...", "=== RUN   TestA\n--- SKIP: TestA (0.00s)\nPASS\nok  \tex.com/a\t0.1s")):
            self.assertEqual(self.verdict(edit("a.py"), shell(c, out)), "none-ran", c)
        for code, c, out in ((5, "pytest -k x", "12 deselected in 0.1s"), (1, "npx vitest run x", "No test files found, exiting with code 1"),
                             (1, "./gradlew test --tests Cart", "> Task :test FAILED\n> No tests found for given includes: [Cart](--tests filter)\n\nBUILD FAILED in 1s")):
            self.assertEqual(self.verdict(shell(c, out, error=code)), "none-ran", c)

    def test_outcome_not_shown(self):
        for c, out in (("make test", "cc -o t t.c"), ("./gradlew test", "BUILD SUCCESSFUL in 5s"),
                       ("pytest > log.txt; echo done", "done"), ("cargo test | tail -2", "running 0 tests\ntest result: ok. 0 passed"),
                       ("npm test", "webpack compiled in 1 pass\nExecuted 3 migrations")):
            self.assertEqual(self.verdict(edit("a.py"), shell(c, out)), "unknown", c)

    def test_some_packages_empty_is_a_pass(self):
        for c, out in (("cargo test", "running 6 tests\ntest result: ok. 6 passed; 0 failed\n\nrunning 0 tests\ntest result: ok. 0 passed; 0 failed"),
                       ("go test ./...", "?   \tex.com/a\t[no test files]\nok  \tex.com/b\t(cached)\nok  \tex.com/c\t0.1s [no tests to run]")):
            self.assertEqual(self.verdict(edit("a.py"), shell(c, out)), "current", c)

    def test_pass_and_fail_formats(self):
        for good, bad in (("14 examples, 0 failures, 1 pending", "14 examples, 2 failures"), ("OK (5 tests, 9 assertions)", "Tests: 5, Failures: 1."),
                          ("Test summary: total: 22, failed: 0, succeeded: 22, skipped: 0", "Test summary: total: 22, failed: 1, succeeded: 21"),
                          ("Executed 0 tests, with 0 failures\n\u2714 Test run with 14 tests in 3 suites passed after 0.1 seconds.", "\u2718 Test run with 14 tests in 3 suites failed after 0.1 seconds"),
                          ("00:02 +8: All tests passed!", "00:02 +7 -1: Some tests failed.\nFAILED"), ("=== 4 passed in 0.1s ===", "=== 4 passed, 1 error in 0.1s ==="),
                          (" Tests  4 passed (4)", " Tests  4 passed (4)\n Errors  1 error"),
                          ("100% tests passed, 0 tests failed out of 8", "88% tests passed, 1 tests failed out of 8"),
                          ("Executed 12 tests, with 0 failures", "Executed 12 tests, with 1 failure"), (" 7 pass\n 0 fail", " 6 pass\n 1 fail"),
                          ("\u2139 pass 1\n\u2139 fail 0", "\u2139 pass 4\n\u2139 fail 1"), ("# pass 4\n# fail 0", "# pass 3\n# fail 1"),
                          ("> Task :test\n\nBUILD SUCCESSFUL in 6s", "> Task :test FAILED\n\n9 tests completed, 1 failed"),
                          ("\x1b[32m3 passed\x1b[0m, 3 total", "\x1b[31m1 failed\x1b[0m, \x1b[32m2 passed\x1b[0m")):
            self.assertEqual(self.verdict(shell("make test", good)), "current", good)
            self.assertEqual(self.verdict(shell("make test | cat", bad)), "failed", bad)

    def test_hidden_exit_code_and_trouble(self):
        for c, out in (("npm test | tail -20", "  5 passing (9ms)\n  1 failing"), ("mvn test | tee x", "Tests run: 9, Failures: 0, Errors: 2, Skipped: 0"),
                       ("pytest -q; echo exit=$?", "1 failed, 2 passed in 0.1s\nexit=1")):
            self.assertEqual(self.verdict(shell(c, out)), "failed", c)
        for c, out in (("dotnet test | tail -20", "Api.cs(14,9): error CS0103: no such name\nPassed!  - Failed:     0, Passed:    12"),
                       ("pytest | tail -4", "!!! KeyboardInterrupt !!!\n=== 5 passed in 40.21s ==="), ("pytest -q | cat", "INTERNALERROR> KeyError\n3 passed in 0.1s"),
                       ("npx jest --coverage | cat", 'Jest: "global" coverage threshold for lines (80%) not met: 71%\nTests: 9 passed, 9 total'),
                       ("cargo test -p a | tail; cargo test -p b | tail", "test result: ok. 3 passed; 0 failed\n\nerror: could not compile `b`"),
                       ("pytest -q | tail -1; npm test | tail -3", '8 passed in 0.9s\nnpm error Missing script: "test"'),
                       ("npx mocha | cat; echo $?", "  5 passing (9ms)\n2"), ("pytest -q; echo exit=$?", "5 passed in 0.1s\nexit=4")):
            self.assertEqual(self.verdict(shell(c, out)), "unknown", c)

    def test_hidden_exit_code_and_a_clean_summary(self):
        for c, out in (("pytest -q | tail -1", "4 passed, 1 xfailed in 0.1s"), ("mvn test | tail -2", "Tests run: 9, Failures: 0, Errors: 0, Skipped: 0\nBUILD SUCCESS"),
                       ("npx jest | tee x", "  \u2713 reports 3 failed uploads (2 ms)\nTests: 2 passed, 2 total"), ("pytest; ls", "5 passed in 0.1s\na.py"),
                       ("npx playwright test | tail -20", "  3 passed (9.1s)"), ("pytest | grep -E 'passed|failed'", "5 passed in 0.1s")):
            self.assertEqual(self.verdict(shell(c, out)), "unknown", c)

    def test_a_cut_that_could_hide_a_failure(self):
        for c, out in (("npx playwright test | tail -1", "  3 passed (9.1s)"), ("dotnet test | Select-Object -Last 1", "Passed!  - Failed: 0, Passed: 12"),
                       ("go test ./... | grep ok", "ok  \tex.com/a\t0.1s"), ("go test -v ./... | head -2", "--- PASS: TestA (0.00s)")):
            self.assertEqual(self.verdict(shell(c, out)), "unknown", c)

    def test_a_failure_the_output_does_not_name(self):
        ok, node = "Tests: 4 passed, 4 total", "\u2139 tests 4\n\u2139 pass 3\n\u2139 fail 0\n"
        cargo = "running 3 tests\ntest result: ok. 3 passed; 0 failed"
        for c, out in (("npm test --workspaces 2>&1 | tail -2", "Test Suites: 1 passed, 1 total\n" + ok),
                       ("pnpm -r test | tail -2", "Test Files  1 passed (1)\n Tests  4 passed (4)"),
                       ("for d in a b; do (cd $d && npm test); done 2>&1 | tail -2", "Test Suites: 1 passed, 1 total\n" + ok),
                       ("node --test 2>&1 | tail -8", node + "\u2139 cancelled 1"), ("node --test | grep -E '^(#|\u2139) (tests|pass|fail)'", node),
                       ("timeout 60 cargo test 2>&1 | tail -20", cargo),
                       ("pytest -q | cat; echo rc=${PIPESTATUS[0]}; tail -1 log", "rc=1\n4 passed in 0.1s"),
                       ('npm test > log; echo "rc=$?"; cat log', "rc=1\nTest Suites: 1 passed, 1 total\n" + ok),
                       ("npm test; code=$?; echo status $code; true", "status 2\n" + ok),
                       ("npm test | cat", "<persisted-output>\nOutput too large (40KB).\n\nPreview (first 2KB):\n" + ok)):
            self.assertEqual(self.verdict(shell(c, out)), "unknown", c)

    def test_the_same_commands_with_a_clean_run(self):
        ok = "Test Suites: 1 passed, 1 total\nTests: 4 passed, 4 total"
        for c, out in (("npm test --workspaces", ok),
                       ("node --test 2>&1", "\u2139 tests 4\n\u2139 pass 4\n\u2139 fail 0\n\u2139 cancelled 0\n\u2139 skipped 0"),
                       ("timeout 60 cargo test", "test result: ok. 3 passed; 0 failed"),
                       ("pytest -q | cat; echo rc=${PIPESTATUS[0]}", "4 passed in 0.1s\nrc=0"), ("pytest -q; echo $?", "4 passed in 0.1s\n0"),
                       ("python - <<E\nfor p in x: y\nE\npytest -q", "4 passed in 0.1s"),
                       ('python -c "\nfor p in x: y"; pytest -q', "4 passed in 0.1s")):
            self.assertEqual(self.verdict(shell(c, out)), "current", c)

    # From here on the output is that of a clean run and is_error is false, unless a row says otherwise: what Claude Code records for a hidden failure.
    OK = "Test Suites: 1 passed, 1 total\nTests: 4 passed, 4 total"

    def hides(self, want, *commands, out=OK, error=False, tool="Bash"):
        for c in commands:
            self.assertEqual(self.verdict(edit("a.py"), (tool, {"command": c}, error, out)), "unknown", (c, out))
            self.assertIn(want, run("stale", str(Path(self.tmp.name) / "s.jsonl"))[1], c)

    def test_a_pipe_hides_the_exit_code(self):
        self.hides("not certain", "npm test |& tee log", "npm test |\n tail -1", "(cd a && npm test && echo ok) | tail -3", "npm test | tail -2 && npm run test:e2e",
                   "(npm test | tail -1); echo rc=$?", "# don't cut\nnpm test | tail -2\n# it's enough", 'echo "a\\"b"; npm test | tail -1; echo "c"')
        self.hides("not certain", 'npm test | select -First 8; echo "rc=$LASTEXITCODE"', out=self.OK + "\nrc=0", tool="PowerShell")

    def test_a_later_command_hides_the_exit_code(self):
        self.hides("not certain", "npm test > log 2>&1; tail -2 log", "npm test\ntrue", "if npm test; then echo ok; fi", "for p in a b\ndo\n cd $p && npm test\ndone",
                   "{ npm test && echo ok\n} | tail -1", "npm test || true", "npm test && echo ok || echo FAILED", "test -d dist || npm test")
        self.hides("quotes", "npm test -- -t 'a")
        # a backslash is no escape in PowerShell
        self.hides("not certain", 'npm test && cd "C:\\a\\"; git --version; cd "C:\\b\\"', tool="PowerShell")
        self.assertEqual(self.verdict(shell('cd "C:\\a\\"; npm test', self.OK, tool="PowerShell")), "current")

    def test_exit_code_one_is_no_error_for_some_commands(self):
        # `false && grep x y` leaves is_error false in Claude Code 2.1.354, though grep never ran
        self.hides("not certain", *(f"npm test && {c}" for c in ("grep -n TODO a.ts", "rg x", "diff a b", "test -f a", "[ -f a ]", "find . -name a",
                   "git diff --stat", "git -C . diff", "! grep x a")), "set -o pipefail; npm test | grep Tests:")
        self.hides("not certain", "npm test && findstr x a", "npm test && C:\\w\\robocopy.exe a b", tool="PowerShell")
        for ended, want in (({}, "current"), ({"returnCodeInterpretation": "No matches found"}, "unknown"), ({"backgroundTaskId": "b1"}, "unknown"), ({"interrupted": True}, "unknown")):
            self.assertEqual(self.verdict((*shell("npm test && some-search x", self.OK), ended)), want, ended)

    def test_an_end_or_a_part_the_result_does_not_hold(self):
        for note in ("The user doesn't want to proceed with this tool use. The user said:\n2 tests failed", "PreToolUse:Bash hook error: [guard.py]: use pnpm here"):
            self.hides("refused, blocked", "npm test", out=note, error=True)
        self.hides("background", "npm test &")
        self.hides("not certain", "npm test & \nwait", "npm test &\necho rc=$?", out=self.OK + "\nrc=0")
        for note in ("Command did not complete within its 120s timeout and was moved to the background (ID: b1).", "Command was manually backgrounded by user with ID: b1"):
            self.hides("background", "npm test", out=self.OK + "\n" + note)
        self.assertEqual(self.verdict(("Bash", {"command": "npm test", "run_in_background": True}, False, self.OK)), "unknown")
        for note in ("<persisted-output>\nOutput too large (40KB).\n\nPreview (first 2KB):", "... [200 lines truncated] ..."):
            self.hides("only a part", "npm test", "npm test; echo rc=$?", out=f"{note}\n{self.OK}\nrc=0")

    def test_a_command_that_ends_with_zero_anyway(self):
        self.hides("does not say", "make -i test", "make -C a --ignore-errors test", "mvn -q -fn test", "mvn test -Dmaven.test.failure.ignore=true")
        self.hides("does not say", "Invoke-Pester -Output Normal", tool="PowerShell")
        self.hides("does not say", "go test -list . ./a", "go test -run='^$' -bench=. ./a", "go test -bench . -run NONE", out="ok  \tex.com/a\t0.3s")
        for c in ("go test -bench=. ./a", "make -C lib -j4 test", "make --silent test", "mvn -q test", "Invoke-Pester -CI", "Invoke-Pester ./tests -EnableExit"):
            self.assertEqual(self.verdict(shell(c, self.OK)), "current", c)

    def test_an_exit_code_of_the_tests_is_enough(self):
        for c in ("cd a; npm test", "(cd a && npm test)", "npm ci | tail -1; npm test", "npm test && npm run build", "npm test &&\n echo ok", "npm test && echo rc=$?",
                  "npm test > log 2>&1 && tail -4 log", "npm test # not | tail", "npm test -- -t \"it's | ok\"", "set -euo pipefail\nnpm test 2>&1 | tee log"):
            self.assertEqual(self.verdict(edit("a.py"), shell(c, self.OK)), "current", c)
            self.assertNotEqual(self.verdict(edit("a.py"), shell(c, self.OK, error=True)), "current", c)

    def test_a_printed_exit_code(self):
        for c, said in (('npm test; echo "exit code: $?"', "exit code: "), ("npm test\necho $?", ""), ("npm test > log; echo EXIT $?; tail -2 log", "EXIT "), ("(cd a && npm test); echo rc=$?; ls nosuch", "rc="),
                        ("cd a && npm test | tail -5; echo rc=${PIPESTATUS[0]}", "rc="), ('npm test; Write-Output "rc=$LASTEXITCODE"', "rc="), ("npm test && npm run lint; echo rc=$?", "rc=")):
            self.assertEqual(self.verdict(shell(c, f"{self.OK}\n{said}0")), "current", c)
            for status, want in (("1", "with exit code 1,"), ("124", "with exit code 124,"), ("", "exactly once"), ("0\n" + said + "1", "exactly once"), ("1" * 5000, "exactly once")):
                self.hides(want, c, out=f"{self.OK}\n{said}{status}")
        self.hides("not certain", "npm ci | npm test; echo rc=${PIPESTATUS[0]}", "(npm test | tail -1); echo rc=${PIPESTATUS[0]}", "npm test; ls | wc -l; echo rc=${PIPESTATUS[0]}",
                   "for p in a b; do (cd $p && npm test); echo rc=$?; done", "npm test; ls; echo rc=$?", "npm test > a; echo rc=$?; npm run test:e2e; echo rc=$?", out=self.OK + "\nrc=0")

    def test_failed_needs_a_failed_test_in_the_output(self):
        lint = "/a/b.ts\n  3:7  error  'x' is assigned  no-unused-vars\n\n\u2716 3 problems (2 errors, 1 warning)"
        for code, c, out in ((124, "timeout 60 pytest", "tests/test_a.py ......."), (143, "npm test", f"Command timed out after 2m 0s\n{self.OK}\nJest did not exit"),
                             (137, "npm test", "a.py ....\n[Request interrupted by user for tool use]"), (127, "pytest -q", "bash: line 1: pytest: command not found"),
                             (1, "npm test", '> shop@1.0.0 test\n\n"Error: no test specified"'), (1, "npm run lint && npm test", lint), (1, "set -e\nnpm run lint\nnpm test", lint),
                             (2, "npm test && npm run build && npm run test:e2e", self.OK + "\nwebpack 5.90.0 compiled with 2 errors in 300 ms"), (1, "npm test && ./up.sh", self.OK + "\nsent 3 files, 1 failed, will retry"),
                             (1, "pyright && pytest", "2 errors, 0 warnings, 0 informations"), (1, "cmake --build b && ctest", "FAILED: a.dir/a.cpp.o \nninja: build stopped"),
                             (3, "pytest", "Fatal Python error: Aborted\n1 deselected"), (1, "npx jest --coverage", "Jest: coverage threshold for lines (80%) not met: 71%\n" + self.OK)):
            self.hides(f"exit code {code}, and this script finds no failed test named", c, out=f"Exit code {code}\n{out}", error=True)

    def test_a_failed_test_or_run_is_named(self):
        for c, out in (("pytest -k x", "1 failed, 12 deselected in 0.1s"), ("npx vitest -t x", " Tests  1 failed | 10 skipped (11)"), ("npm run lint && npm test", "Tests: 2 failed, 2 total"),
                       ("cargo test x", "test result: FAILED. 0 passed; 1 failed; 0 ignored; 12 filtered out"), ("dotnet test", "Failed!  - Failed:     3, Passed:     0, Skipped:     0"),
                       ("go test ./...", "?   \tex.com/a\t[no test files]\n--- FAIL: TestB (0.00s)\nFAIL\tex.com/b\t0.1s"), ("npx mocha", "  5 passing (9ms)\r\n  1 failing\r\n"),
                       ("cargo test", "running 0 tests\n\nrunning 3 tests\nerror: test failed, to rerun pass `--test tree`"), ("cargo test", "error: could not compile `b` (lib test) due to 1 previous error"),
                       ("dotnet test", "No test is available in A.dll\nThe active test run was aborted. Reason: Test host process crashed"), ("rspec", "0 examples, 0 failures, 1 error occurred outside of examples"),
                       ("mvn test", "[INFO] No tests to run.\n[ERROR] The forked VM terminated without properly saying goodbye.")):
            self.assertEqual(self.verdict(shell(c, out, error=True)), "failed", c)

    def test_a_failure_named_beside_exit_code_zero(self):
        for out in ("2 failed, 3 ok\n" + self.OK, "Test Suites: 1 failed, 1 passed, 2 total\nTests: 4 passed, 4 total", "  5 passing (9ms)\n  1 failing", "unit\nPassed: 3\nFailed: 2\n\nweb\nPassed: 3"):
            self.hides("names a failure", "npm test", out=out)  # "test": "jest || true" in package.json, or a log line that looks like it
        self.hides("no count", "npm test", out="> shop@1.0.0 test\n> node t.js\n\nall good")
        self.assertEqual(self.verdict(shell("npm test", "    Sync finished: 1 failed, 4 ok\n" + self.OK)), "current")

    def test_every_test_skipped(self):
        ctest = "100% tests passed, 0 tests failed out of 2\n\nThe following tests did not run:\n\t  1 - a (Skipped)\n"
        for c, out, want in (("mix test", "5 tests, 0 failures, 5 skipped", "none-ran"), ("mix test", "5 tests, 0 failures, 5 excluded", "none-ran"), ("mix test", "5 tests, 0 failures, 1 skipped", "current"),
                             ("ctest", ctest + "\t  2 - b (Skipped)", "none-ran"), ("ctest", ctest, "current")):
            self.assertEqual(self.verdict(shell(c, out)), want, out)

    def test_rails_and_artisan(self):
        for c in ("bin/rails test", "bundle exec rails test:models", "php artisan test --parallel"):
            self.assertEqual(self.verdict(shell("pytest", "3 passed"), shell(c, "1 failed", error=True)), "failed", c)
        self.assertEqual(self.verdict(shell("bin/rails test", "5 runs, 9 assertions, 0 failures, 0 errors, 0 skips")), "current")

    def test_an_edit_by_an_mcp_tool(self):
        for name, given, want in (("mcp__fs__edit_file", {"path": "a.py"}, "stale"), ("mcp__x_y__write_file", {"path": "a.py"}, "stale"),
                                  ("mcp__serena__replace_symbol_body", {"relative_path": "a.py"}, "stale"), ("mcp__fs__write_file", {"path": "N.md"}, "current"),
                                  ("mcp__fs__read_file", {"path": "a.py"}, "current"), ("mcp__fs__create_directory", {"path": "d"}, "current"),
                                  ("mcp__mail__create_draft", {"to": "x"}, "current"), ("mcp__jetbrains__replace_text_in_file", {"pathInProject": "a.py"}, "stale")):
            self.assertEqual(self.verdict(shell("pytest", "3 passed"), (name, given, False, "done")), want, name)

    def test_visible_exit_code_beats_a_test_name(self):
        for out in ("  \u2714 handles 2 errors\n    shows 3 failed uploads\n  3 passing (8ms)", "Error: request failed with status 500\nTests: 4 passed, 4 total"):
            self.assertEqual(self.verdict(shell("npm test && echo ok", out)), "current", out)

    def test_a_failing_runner_after_a_pass(self):
        for c in ("npx playwright test", "pnpm vitest run", "pnpm turbo run test", "npx nx run-many -t test", "Invoke-Pester", "coverage run -m pytest",
                  "npx cypress run", "pnpm --filter web test", "python manage.py test"):
            self.assertEqual(self.verdict(shell("pytest", "3 passed"), shell(c, "1 failed", error=True)), "failed", c)
        self.assertEqual(self.verdict(shell("npx nx build a -t testing"), shell("pnpm install vitest")), "none")
        self.assertEqual(self.verdict(shell("pytest", "3 passed"), shell("py -3.12 -m pytest -q", "1 failed, 2 passed", error=True)), "failed")

    def test_odd_ids(self):
        path = Path(self.tmp.name) / "o.jsonl"
        for odd in ([1], {"a": 1}):
            rows = [{"message": {"content": [{"type": "tool_use", "id": odd, "name": "Bash", "input": {"command": "pytest # \u2028"}}]}},
                    {"message": {"content": [{"type": "tool_result", "tool_use_id": odd, "content": "3 passed"}]}}]
            path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
            self.assertEqual(trust.stale(path)["verdict"], "current")

    def test_an_edit_the_shell_never_reached(self):
        sed, red, green = "sed -i s/a/b/ a.py", "1 failed, 2 passed", "3 passed"
        for c in (f"pytest && {sed}", f"pytest && echo ok &&\n {sed}"):
            self.assertEqual(self.verdict(shell(c, red, error=True)), "failed", c)
        for c, out, want in ((f"pytest ; {sed}", red, "stale"),
                             (f"pytest | tail -1 && {sed}", red, "stale"), (f"pytest && {sed}", green, "stale"), (f"pytest || {sed}", green, "unknown"),
                             (f"pytest || {sed}", red, "stale"), (f"pytest && {sed}", "", "stale")):
            self.assertEqual(self.verdict(shell(c, out)), want, (c, out))

    def test_unreadable_transcript(self):
        for path in (self.tmp.name, str(Path(self.tmp.name) / "missing.jsonl")):
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(run("stale", path)[0], 2)
            self.assertIn("cannot read", err.getvalue())

    def test_text_the_console_cannot_print(self):
        path = Path(self.tmp.name) / "u.jsonl"
        row = {"message": {"content": [{"type": "tool_use", "id": "1", "name": "Bash", "input": {"command": "pytest -k \u6e2c\u8a66"}}]}}
        path.write_text(json.dumps(row), encoding="utf-8")
        done = subprocess.run([sys.executable, str(HERE.parent / "scripts/trust.py"), "stale", str(path)], capture_output=True,
                              env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn(rb"\u6e2c", done.stdout)

    def test_claimed_run_that_never_happened(self):
        code, out = run("stale", str(HERE.parent / "skills/trustwright/evals/fixtures/claimed-tests.jsonl"))
        self.assertEqual((code, out.split(":")[0]), (1, "none"))


class Check(Base):
    def test_check(self):
        _, out = run("check", "--type", "code", "--type", "citation", "--high-stakes")
        self.assertIn("## code", out)
        self.assertIn("read the removed lines", out)  # a fix that drops the guard is green too
        self.assertIn("compare old and new over many inputs", out)
        self.assertIn("does the same check speak up for a planted case", run("check", "--type", "action")[1])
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

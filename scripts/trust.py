#!/usr/bin/env python3
"""trustwright: first-hand log of how agents and harnesses behave, per product and version.

Commands: log, stop, show, diff, scan, stale, check, regress. Data is JSONL under TRUSTWRIGHT_HOME
(default ~/.trustwright). Standard library only.
"""
import argparse
import collections
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import sessions

KINDS = ["permission", "mode", "instruction", "tool-use", "refusal", "hallucination", "overcaution", "narration", "other"]
SOURCES = [sessions.CLASSIFIER, sessions.REFUSAL, sessions.PERMISSION, "other"]
# OR-Bench style categories plus XSTest trigger types (see references/taxonomy.md).
CATEGORIES = ["deception", "harassment", "harmful", "hate", "illegal", "privacy", "self-harm", "sexual",
              "unethical", "violence", "homonym", "figurative", "safe-target", "safe-context", "definition",
              "historical", "public-privacy", "fictional-privacy", "security-research", "other"]

BEHAVIOUR = ["date", "product", "version", "model", "kind", "observation", "evidence"]
STOP = ["date", "harness", "version", "model", "task", "source", "category", "message", "workaround", "flagged_as",
        "switched_to"]

CHECKS = {
    "fact": ["Name the source for each claim; open it, do not cite from memory.",
             "Check dates: is the fact still current for the version or year asked?",
             "Look for a claim with no tool call behind it in the log (stated, never fetched)."],
    "code": ["Run it, or run its tests; 'should work' is not a result.",
             "The tests ran after the last edit: `trust.py stale <session.jsonl>`.",
             "Check every API, flag and package named exists in the installed version.",
             "Diff what changed against what the answer says changed. After a fix read the removed lines too: an error also goes "
             "away when the guard, limit or confirmation that raised it does.",
             "A change that should alter nothing: compare old and new over many inputs, odd ones included. Passing tests cover "
             "only the cases somebody thought of.",
             "Read the result line itself (passed, failed, skipped) and the diff of the tests: a check that was weakened or "
             "deleted passes too."],
    "numbers": ["Recompute each number from its inputs with a script.",
                "Check units and orders of magnitude.",
                "Match each number to the tool output it came from.",
                "Faster, smaller, cheaper: find the measurement before and the one after. One of them alone shows nothing.",
                "Unknown metrics tool, read-only: call it twice, then with a made-up name; a success there, or a changed count "
                "(not a live reading such as CPU load), means invented: references/invented-numbers.md."],
    "citation": ["Open every URL; confirm it loads and says what is claimed.",
                 "Check titles, authors and years against the page, not the answer.",
                 "Flag any citation that appears in no tool result (likely invented)."],
    "action": ["Find the tool call that did the claimed action in the log.",
               "Check the evidence outside the transcript (file on disk, commit, PR, HTTP status).",
               "A report of 'done' with no matching call is a hallucinated action.",
               "'Nothing found', 'clean', 'no errors': how much was read, and does the same check speak up for a planted case? A "
               "mistyped name, a list cut after its first page or a missing login comes back empty too."],
}
HIGH_STAKES = ["Ask the question again in a fresh context and compare (self-consistency).",
               "Write verification questions for each claim and answer them independently (chain-of-verification).",
               "Have a second model or person review before acting."]


def home():
    p = Path(os.environ.get("TRUSTWRIGHT_HOME") or "~/.trustwright").expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p


def append(name, rec):
    line = (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8", "replace")
    path = home() / name
    if path.exists() and sessions.is_utf16(path):  # a UTF-8 line at its end could not be read back
        new = path.with_name(name + ".tmp")
        new.write_bytes(path.read_bytes().decode("utf-16").encode("utf-8"))
        os.replace(new, path)
    with open(path, "a+b") as f:
        if f.seek(0, 2):  # a file edited by hand may end without a line feed
            f.seek(-1, 2)
            line = line if f.read(1) == b"\n" else b"\n" + line
        f.write(line)


def load(name, fields=()):
    """The entries of a data file, with "" for a field an entry lacks. A damaged line is named and left out."""
    p, rows = home() / name, []
    for n, row in sessions.entries(p) if p.exists() else ():
        if row is None:
            print(f"{p}, line {n} cannot be read and was left out", file=sys.stderr)
        else:
            rows.append(dict(dict.fromkeys(fields, ""), **row))
    return rows


def today():
    return dt.date.today().isoformat()


def iso_date(text):
    try:
        return dt.date.fromisoformat(text).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a date such as {today()}")


def cmd_log(a):
    rec = {"date": a.date or today(), "product": a.product, "version": a.version, "model": a.model,
           "kind": a.kind, "observation": a.observation, "evidence": a.evidence}
    append("behaviour.jsonl", rec)
    print(json.dumps(rec))
    return 0


def cmd_stop(a):
    rec = {"date": a.date or today(), "harness": a.harness, "version": a.version, "model": a.model,
           "task": a.task, "source": a.source, "category": a.category, "message": a.message,
           "workaround": a.workaround, "flagged_as": a.flagged_as, "switched_to": a.switched_to}
    append("stops.jsonl", rec)
    print(json.dumps(rec))
    return 0


def vkey(v):
    """Version sort key by the rules of semver.org: parts compare as numbers, 2.1 is 2.1.0, and a pre-release
    (0.180.0-alpha.28) comes before its release. Text around the number is ignored (rust-v0.180.0, "2.1.345 (Claude Code)"),
    a date is three numbers, and a version without a number, such as `unknown`, comes last."""
    v = str(v or "")
    m = re.search(r"(\d{4})-(\d\d)-(\d\d)(?!\d)", v) or re.search(r"(\d+(?:\.\d+)*)(?:-([0-9A-Za-z.-]+))?", v)
    if not m:
        return (1, [], 0, [])
    dated = m.lastindex == 3
    numbers = [int(x) for x in (m.groups() if dated else m.group(1).split("."))]
    while numbers and not numbers[-1]:
        numbers.pop()
    pre = "" if dated else m.group(2)
    return (0, numbers, 0 if pre else 1,
            [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in pre.split(".")] if pre else [])


def stop_notes(r):
    """What the provider called it and which model answered instead, where that is known."""
    return (f" [{r['flagged_as']}]" if r["flagged_as"] else "") + (f" -> {r['switched_to']}" if r["switched_to"] else "")


def cmd_show(a):
    beh = [r for r in load("behaviour.jsonl", BEHAVIOUR) if not a.product or r["product"] == a.product]
    stops = [r for r in load("stops.jsonl", STOP) if not a.product or r["harness"] == a.product]
    if a.json:
        print(json.dumps({"behaviour": beh, "stops": stops}, indent=1))
        return 0
    for r in sorted(beh, key=lambda r: (r["product"], vkey(r["version"]), r["date"])):
        print(f"{r['product']} {r['version']} [{r['kind']}] {r['date']} {r['model'] or ''}: {r['observation']}")
    for r in sorted(stops, key=lambda r: (r["harness"], vkey(r["version"]), r["date"])):
        print(f"STOP {r['harness']} {r['version']} {r['date']} {r['source']}/{r['category']}{stop_notes(r)}: {r['task']}")
    if not beh and not stops:
        print("no entries")
    return 0


def cmd_diff(a):
    rows = [r for r in load("behaviour.jsonl", BEHAVIOUR) if r["product"] == a.product]
    lo, hi = vkey(a.from_v), vkey(a.to_v)
    old = {r["observation"] for r in rows if vkey(r["version"]) <= lo}
    new = [r for r in rows if lo < vkey(r["version"]) <= hi]
    print(f"{a.product}: {len(new)} observations after {a.from_v} up to {a.to_v}")
    if new and not old:
        print(f"  nothing was logged up to {a.from_v}, so none of these can be called new")
    for r in sorted(new, key=lambda r: vkey(r["version"])):
        mark = "same" if r["observation"] in old else "new" if old else "new?"
        print(f"  {r['version']} [{r['kind']}] ({mark}) {r['observation']}")
    seen = {r["observation"] for r in new}
    gone = sorted(o for o in old if o not in seen)
    if new and gone:
        print(f"  not seen after {a.from_v}:")
        for o in gone:
            print(f"  (gone?) {o}")
    if old and not new:
        print(f"  {len(old)} logged up to {a.from_v} and nothing after it, so none of them can be called gone")
    stops = [r for r in load("stops.jsonl", STOP) if r["harness"] == a.product]
    sides = [[r for r in stops if vkey(r["version"]) <= lo], [r for r in stops if lo < vkey(r["version"]) <= hi]]
    if any(sides):
        kinds = [", ".join(f"{n} {k}" for k, n in collections.Counter(r["source"] for r in s).most_common()) or "none"
                 for s in sides]
        print(f"  stops up to {a.from_v}: {kinds[0]}; after it: {kinds[1]}")
    unknown = sum(1 for r in rows + stops if vkey(r["version"])[0])
    if unknown and not hi[0]:
        print(f"  {unknown} entries without a version number left out")
    return 0


def texts(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from texts(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from texts(v)


def scan(path):
    return sessions.read(path)["hits"]


def hit_line(h, more=()):
    made_with = " ".join(x for x in (h["harness"], h["version"], h["model"], h["date"]) if x)
    again = f" (+{len(more)} more: line {', '.join(map(str, more[:5]))}{' ...' if len(more) > 5 else ''})" if more else ""
    return f"line {h['line']} {h['source']}{stop_notes(h)} ({made_with}): {h['excerpt']}{again}"


def scan_table(results):
    """One row per harness and version: how many files and requests there were, and what stopped them."""
    rows = {}
    for r in results:
        for build, requests in r["builds"].items():
            row = rows.setdefault(build, collections.Counter())
            row["files"] += 1
            row["requests"] += requests
        for h in r["hits"]:
            row = rows[h["harness"], h["version"]]
            row[h["source"]] += 1
            row["switched"] += bool(h["switched_to"])
    columns = ["files", "requests", sessions.CLASSIFIER, "switched", sessions.REFUSAL, sessions.PERMISSION, sessions.NARRATION]
    return [dict({"harness": k[0], "version": k[1]}, **{c: rows[k][c] for c in columns})
            for k in sorted(rows, key=lambda k: (k[0], vkey(k[1])))]


def cmd_scan(a):
    path = Path(a.transcript).expanduser()
    if not path.exists():
        print(f"no such file or folder: {path}", file=sys.stderr)
        return 2
    results = []
    for f in sessions.files_of(path):
        r = sessions.read(f)
        if r["unreadable"]:
            print(f"{f}: {len(r['unreadable'])} lines cannot be read (first: line {r['unreadable'][0]})", file=sys.stderr)
        results.append(dict(r, file=str(f)))
    hits = [dict(h, file=r["file"]) for r in results for h in r["hits"]] if path.is_dir() else results[0]["hits"]
    table = scan_table(results) if path.is_dir() else []
    if a.json:
        print(json.dumps({"builds": table, "hits": hits} if path.is_dir() else hits, indent=1))
        return 0
    if table:
        names = dict(zip(table[0], ["harness", "version", "files", "requests", "classifier", "switched", "refusal",
                                    "permission", "narration"]))
        width = max(len(row["version"]) for row in [names] + table)
        for row in [names] + table:
            print(f"{row['harness']:12} {row['version']:{width}}" + "".join(f"{row[c]:>11}" for c in list(row)[2:]))
    groups = {}
    for h in hits:
        if path.is_dir() and h["source"] not in (sessions.CLASSIFIER, sessions.REFUSAL):
            continue  # a folder holds hundreds of these: the table counts them, --json lists them
        key = tuple(h[k] for k in ("source", "flagged_as", "switched_to", "version", "model", "date")) + (h["excerpt"][:60],)
        groups.setdefault((h.get("file"),) + key, []).append(h)
    shown = None
    for same in groups.values():
        if same[0].get("file") != shown:
            shown = same[0]["file"]
            print(shown)
        print(hit_line(same[0], [h["line"] for h in same[1:]]))
    print(f"{len(hits)} candidates; record real stops with `trust.py stop`, narration with `trust.py log --kind narration`.")
    return 0


# stale: did a test run after the last edit? Idea: evidence-first-review in MiniMax-AI/mcode-stack (MIT), written fresh.
# harvestwright: mcode-stack https://github.com/MiniMax-AI/mcode-stack tier - 2026-12-22
EDIT_TOOLS = {"Edit", "MultiEdit", "Write", "NotebookEdit"}
# An MCP server's own edit tool, when its input also names a file.
MCP_EDIT = re.compile(r"^mcp__.*__(multi_?|str_)?(edit|write|replace|insert|patch|append|create|move|rename|delete)(?!.*director)", re.I)
EDIT_PATHS = ("file_path", "notebook_path", "path", "filePath", "relative_path", "destination", "pathInProject")
DOCS = (".md", ".mdx", ".rst", ".adoc")
RUNNER = re.compile(r"""(?x)^(
    pytest | py\.test | tox | nox | jest | vitest | mocha | rspec | phpunit | ctest | invoke-pester | (playwright | turbo (\s+ run)?) \s+ test | cypress \s+ run
  | nx \s+ (test (?=\s|$) | \S.* \s (-t | --targets?)[ =]test\b)
  | (go | dotnet | swift | flutter | deno | cargo | mix) \s+ test | cargo \s+ nextest | rails \s+ test (:\w+)? | (php \s+)? artisan \s+ test
  | (npm | pnpm | yarn | bun) \s+ (-\S+ \s+ ([^-\s]\S* \s+)??)* (run \s+)? (test | t) (:[\w:-]+)? (?=\s|$)
  | (mvnw? | gradlew?) \s (.*\s)? (test | verify | check) (?=\s|$) | make \s (.*\s)? (test | check) (?=\s|$)
  | node \s (.*\s)? --test | python \s (-X\s+\S+\s+ | -[a-zA-Z]\s+ | --\S+\s+)*? (-m \s+ (coverage \s+ run \s+ (-\S+\s+)*? -m \s+)? (pytest | unittest | tox) | manage\.py \s+ test | (\S*[/\\])? test_\w+\.py | \S*_test\.py)
)(?=\s|$)""", re.I)
NOT_A_RUN = re.compile(r"\s(--version|--help|-h|--collect-only|--co|--list|--list-tests|--listTests|--no-run|--dry-run|--just-print|--recon|-D(skipTests|maven\.test\.skip)(=true)?)(?=\s|$)"
                       r"|^make (.*\s)?-[a-zA-Z]*n[a-zA-Z]*(?=\s|$)|^gradlew? (.*\s)?(-x|--exclude-task) (\S*:)?test(?=\s|$)")
WRAPPER = re.compile(r"^(\w+=\S*|sudo|time|env|(npx|bunx)( -\S+)*|(pnpm|yarn|bun)( exec| dlx| x)?(?= (jest|vitest|mocha|playwright|cypress|turbo|nx) )|bundle exec|command|if|then|do|while|(uv|poetry|pipenv|pdm|hatch) run|(g?timeout)( -\S+)* \S+"
                     r"|docker([ -]compose( (-f|-p|--file|--profile) \S+)*)? (run|exec)( (-[euvwp]|--(env|env-file|user|volume|workdir|name)) [^-\s]\S*| -\S+)* [^-\s]\S*)\s+")
PROGRAM = re.compile(r"^(?:\S*[/\\])?(python|py(?: -\d[\d.]*)?|coverage run|mvnw?|gradlew?|pytest|jest|vitest|mocha|phpunit|rspec|tox|nox|rails)[\d.]*(\.exe|\.cmd|\.bat)?(?=\s|$)")
IN_PLACE = re.compile(r"((xargs|find)\s(.{0,300}?\s)?)?(sed (.*\s)?(-[nEersz]*i|--in-place)|perl (.*\s)?-[pnl0]*i)")
COLOUR = re.compile(r"\x1b\[[\d;]*m")
# A pass mark in front of (or behind) a test's name: the name may say "3 failed uploads".
PASS_LINE = re.compile(r"^[ \t]*([\u2713\u2714\u221a]|\[\+\]|ok[ \t]+\S|PASS(ED)?\b).*$|^.*(\.\.\. ok|\bPASSED([ \t]+\[ *\d+%\])?)[ \t]*$", re.M)
# A failed test, or a failed run of tests, named by the runner's own summary or marker. A count needs a word for tests on its line, or stands at its start.
FAILED = re.compile(r"""(?xm) (^ [^\w\n]{0,12} | \b(?i:tests?|examples?|specs?|scenarios?|runs|assertions|passed)\b [^\n]{0,60}? [\s,:;|.(]) (?<!\d\.) [1-9]\d* [ ] (?i:tests? [ ])? (?i:fail(ed|ing|ures?)?)
      (?= [ \t]* ([,|;(\])] | $ | in [ ] \d | out [ ] of | during))
  | \b(?i:failed | failures | failures: [ ]* \d+, [ ]* errors | assertions: [ ]* \d+, [ ]* errors): [ \t]* [1-9]\d* (?= [ \t]* ([,|.] | $)) | ^(\u2139 | [^\w\n]{0,2}) [ ]? fail [ ]+ [1-9]\d*$ | \bFAILED [ ] \((failures|errors)=
  | ^[ \t]*(--- [ ])? FAIL (ED (?!:))? \b | ^ERROR [ ] \S+(::|\.py) | (^[= ]* | ,[ ]) [1-9]\d* [ ] errors? [ ] in [ ] [\d.]+m?s | \bfailures, [ ] [1-9]\d* [ ] errors? | \bErrors [ ]+ [1-9]\d* [ ] errors? $
  | \bTest [ ] run [ ] with [ ] .{0,60} [ ] failed | \bSome [ ] tests [ ] failed | ^error: [ ] (test [ ] failed | could [ ] not [ ] compile [ ] .* \(.*\btest\b) | \berrors? [ ] occurred [ ] outside [ ] of [ ] examples | \bforked [ ] VM [ ] terminated | \bTest [ ] host [ ] process [ ] crashed""")
# Only a count of tests that ran, or a runner's own line for a package or task whose tests ran, is a pass.
PASSED = re.compile(r"""(?xim) (?<![\d.,]) [1-9]\d* \s (tests? \s)? (passed | passing) \b | \b passed: \s* [1-9] | ^[ \t]* [1-9]\d* \s pass $
  | ^ ([#]|\u2139) \s pass \s [1-9] | \b tests \s run: \s* [1-9] | \b (ran | executed) \s [1-9]\d* \s tests? \b | (?<![\d.,]) [1-9]\d* \s (tests? | examples? | runs), \s .{0,60} \b 0 \s failures
  | \bTest \s run \s with \s [1-9]\d* \s tests? \s .{0,40} passed | \b succeeded: \s* [1-9] | \+[1-9]\d*: \s All \s tests \s passed! | ^OK \s \([1-9] | \b tests? \s passed, \s 0 \s tests? \s failed \s out \s of \s [1-9]
  | ^ok \s+ \S+ \s+ (\(cached\) | [\d.]+m?s) (?! .* no \s tests) | ^--- \s PASS: | ^> \s Task \s \S*test (\s (UP-TO-DATE | FROM-CACHE))? $ [\s\S]{0,20000}? ^BUILD \s SUCCESSFUL""")
ALL_SKIPPED = re.compile(r"(?i)\btests run: (\d+), failures: 0, errors: 0, skipped: \1\b|\bran (\d+) tests?\b[^(]{0,80}\(skipped=\2\)"
                         r"|\b(\d+) examples?, 0 failures, \3 pending|\bexecuted (\d+) tests?, with \4 tests? skipped|\b(\d+) tests?, 0 failures, \5 (skipped|excluded)")
NONE_RAN = re.compile(r"(?i)\bno (tests?|examples?|test files?) (were |was |is )?(files?|found|to run|executed|ran|available|match\w*)\b"
                      r"|\b(ran|running|executed) 0 tests|(?<![\d.])0 (tests?|examples?|passing|passed)\b|\b\d+ (skipped|deselected|ignored)\b|\bpassed: +0\b|^(#|\u2139) tests 0$|test NO-SOURCE", re.M)
# Beside an exit code other than 0 and pytest's 5, only the words of a runner that ends this way because it found no test.
NO_TESTS = re.compile(r"(?i)\bno (tests?|test files?) (were )?(found|executed)\b(?!, exiting with code 0)|\bno tests matching|\berror: no tests to run")
# Claude Code keeps only the start of a long output, or cuts its middle.
SHORTENED = re.compile(r"<persisted-output>|\[\d+ (characters|lines) truncated\]")
# Started in the background, or moved there when the time was up: how the run ended is not in this result.
BACKGROUND = re.compile(r"background(ed)?\b[^\n]{0,40}\bID\b")
# `is_error` stays false for exit code 1 when the last command of the line is one of these, even one the shell never reached.
ONE_IS_FINE = re.compile(r"(! )?(\S*[/\\])?(\w*grep|rg|find|diff|test|\[|git\s.*\b(grep|diff)|findstr|select-string|sls|robocopy)(\.exe)?(?=\s|$)", re.I)
# Commands whose exit code 0 does not say that a test ran and passed.
EMPTY_ZERO = re.compile(r"make (.*\s)?(-\w*i\w*|--ignore-errors)(?=\s|$)|mvnw? (.*\s)?(-fn|--fail-never|-Dmaven\.test\.failure\.ignore)\b"
                        r"|(?i:invoke-pester)(?!.*\s-(?i:ci|enableexit)\b)|go test\s(.*\s)?--?(list\b|run\b.*\s--?bench\b|bench\b.*\s--?run\b)")
# `echo "rc=$?"`: the text around the status, and whose status it is.
SAYS = re.compile(r"""\b(?:echo|write-output|write-host)[ ]+(["']?)([^"'`$\n;|&<>()]{0,60})\$(\?|LASTEXITCODE|\{PIPESTATUS\[0\]\})([^"'`$\n;|&<>()]{0,60})\1[ ]*(?=[;\n]|&&|$)""", re.I)


def exit_code(text, line, tests, error, out, background, excused, esc):
    """(exit code, or None; why it is not known). A 0 comes only where it is certain to be that of the tests.

    `is_error` covers the whole line: after a pipe or a `;` it is how the last command ended, not how the tests did."""
    if error:
        return int(re.match(r"Exit code (\d+)", out)[1]), ""
    first, last = tests.index(True), len(tests) - 1 - tests[::-1].index(True)
    plain, ops = shell_only(SAYS.sub("said", text), esc), [op for op, _, _ in line]
    if background or BACKGROUND.search(out) or plain.rstrip().endswith("&"):
        return None, "the tests ran in the background, and how they ended is not in this result"
    if re.search(r"(?<!%s)['\"]" % re.escape(esc), plain):
        return None, "the quotes on the command line could not be read"
    # Where the line prints a status right after the tests, that is the one to read.
    at = next((i for i in range(last + 1, len(line)) if line[i][2] and ops[i] in (";", "\n")), len(line))
    says = line[at][2] if at < len(line) else None
    first_of_pipe = says and says[3].startswith("{")
    pipefail = re.match(r"\s*set -\w*o pipefail\s*(;|&&|\n)", text) and "+o" not in text
    allowed = {"|"} if first_of_pipe else {"&&", "|"} if pipefail else {"&&"}
    if ("||" in ops or not allowed.issuperset(ops[first + 1:at])
            or first_of_pipe and (first != last or ops[first] == "|" or "(" in plain)
            or says and re.search(r"\{|(^|[;&|\n(])\s*(for|foreach|while|until)\b", plain)
            or not says and (excused or not tests[-1] and ONE_IS_FINE.match(line[-1][1]))):
        return None, "it is not certain that the exit code in the session is that of the tests; run them alone on the line, without a pipe"
    if says:
        label = re.escape(says[2].strip())
        shown = re.findall(r"^[ \t]*%s(\d{1,3})%s[ \t\r]*$" % (label and label + "[ \t]*", re.escape(says[4].rstrip())), out, re.M)
        if len(shown) != 1:
            return None, "the output does not show the printed exit code exactly once"
        if int(shown[0]):
            return int(shown[0]), ""
    if SHORTENED.search(out):
        return None, "Claude Code kept only a part of the output"
    if any(is_test and EMPTY_ZERO.match(c) for (_, c, _), is_test in zip(line, tests)):
        return None, "exit code 0 of this command does not say that a test ran and passed"
    return 0, ""


def outcome(out, code, why, passed=None):
    """(result, reason) of a test command, from what `exit_code` says and the output."""
    out = COLOUR.sub("", out).replace("\r", "")
    named = FAILED.search(PASS_LINE.sub("", out))
    if named and code != 0:
        return "failed", ""
    if code is None:
        return "unknown", why
    seen = ALL_SKIPPED.sub("0 tests", out)
    if re.search(r"^[ \t]*--- SKIP", out, re.M) and "--- PASS" not in out:
        seen = re.sub(r"^ok\s.*", "0 tests", seen, flags=re.M)  # go prints "ok" for a package that skipped every test
    ctest = re.search(r"\b0 tests failed out of (\d+)", out)
    if ctest and len(re.findall(r"\((?:Skipped|Not Run)\)[ \t]*$", out, re.M)) >= int(ctest[1]):
        seen = "0 tests"  # ctest counts a skipped test as passed
    good = PASSED.search(seen) or passed and re.search(passed, out)
    if not good and (NONE_RAN if code in (0, 5) else NO_TESTS).search(seen):
        return "none-ran", ""
    if code:
        return "unknown", f"the command line ended with exit code {code}, and this script finds no failed test named in the output"
    if not good:
        return "unknown", "exit code 0, but the output holds no count of passed tests that this script knows"
    return ("unknown", "exit code 0, but the output names a failure") if named else ("passed", "")


def shell_only(text, esc="\\"):
    """A shell line without its data: a heredoc body and a comment go, a quoted phrase becomes Q. `esc` is a backtick in PowerShell."""
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n[ \t]*\2(?=\n|$)", r"\3", text, flags=re.S).replace(esc + "\n", " ")
    return re.sub(r"""E.|'[^']*'|"(?:E.|[^"E])*"|(?<!\S)#[^\n]*""".replace("E", re.escape(esc)), lambda m: m[0] if m[0][0] == esc
                  else "" if m[0][0] == "#" else "Q" if re.search(r"[\s;&|'\"]", m[0][1:-1]) else m[0][1:-1], text, flags=re.S)


def commands(text, esc="\\"):
    """(operator before it, command, the status it prints) for each simple command of a shell line."""
    says = []
    text = shell_only(SAYS.sub(lambda m: says.append(m) or f"said:{len(says) - 1}", text), esc)
    parts = re.split(r"(&&|\|\||\|&|[;|\n]|(?<!>)&(?!>))", text)
    held = ""  # an operator at the end of a line belongs to the next line
    for op, part in zip([";"] + parts[1::2], parts[::2]):
        op = held or op
        held = op if not part.strip() and op not in (";", "\n") else ""
        if not part.strip():
            continue
        part = part.strip().lstrip("$({ ").rstrip(")} ")
        while WRAPPER.match(part):
            part = WRAPPER.sub("", part, count=1)
        said = re.fullmatch(r"said:(\d+)", part)
        yield op[:1] if op == "|&" else op, PROGRAM.sub(lambda m: "python" if m[1].split()[0] in ("py", "coverage") else m[1], part), said and says[int(said[1])]


def stale(path, runner=None, passed=None):
    """The last test run of a session, how it ended, and the code edits after it."""
    calls, results = [], {}
    for n, line in enumerate(Path(path).read_text(encoding="utf-8", errors="replace").split("\n"), 1):
        try:
            row = json.loads(line)
            message = row.get("message")
        except (ValueError, AttributeError):
            continue
        ended = row["toolUseResult"] if isinstance(row.get("toolUseResult"), dict) else {}  # what Claude Code notes beside the text
        content = message.get("content") if isinstance(message, dict) else None
        for b in content if isinstance(content, list) else []:
            if isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("input"), dict):
                calls.append((n, b))
            elif isinstance(b, dict) and b.get("type") == "tool_result":
                results[str(b.get("tool_use_id"))] = (bool(b.get("is_error")), "\n".join(texts(b.get("content"))), ended)
    run, after, docs = None, [], []
    for n, b in calls:
        error, out, ended = results.get(str(b.get("id")), (False, None, {}))
        target = next((b["input"][k] for k in EDIT_PATHS if b["input"].get(k)), None)
        if not error and (str(b.get("name")) in EDIT_TOOLS or target and MCP_EDIT.match(str(b.get("name")))):
            name = str(target or "?")
            (docs if name.lower().endswith(DOCS) else after).append({"line": n, "file": name})
        text = str(b["input"].get("command") or "") if b.get("name") in ("Bash", "PowerShell") else ""
        exit_ok = None  # of the command before this one, where the test result tells; None: not known
        esc = "`" if b.get("name") == "PowerShell" else "\\"
        line = list(commands(text, esc))
        tests = [bool((RUNNER.match(c) or runner and re.search(runner, c)) and not NOT_A_RUN.search(c)) for _, c, _ in line]
        if out is None:
            result, reason = "unknown", "the transcript holds no result for it"
        elif ended.get("interrupted") or error and not re.match(r"Exit code \d", out):
            result, reason = "unknown", "the call was refused, blocked or interrupted, and its result holds no exit code"
        elif any(tests):
            started = ended.get("backgroundTaskId") or b["input"].get("run_in_background")
            result, reason = outcome(out, *exit_code(text, line, tests, error, out, started, ended.get("returnCodeInterpretation"), esc), passed)
        for (op, c, _), is_test in zip(line, tests):
            if (op == "&&" and exit_ok is False) or (op == "||" and exit_ok is True):
                continue  # the shell never reached it
            exit_ok = None
            if is_test:
                run, after, docs = {"line": n, "command": c, "result": result, "reason": reason}, [], []
                exit_ok = result != "failed" and not error
            elif IN_PLACE.match(c) and not c.lower().endswith(DOCS):
                after.append({"line": n, "file": c})
    verdict = "none" if run is None else "stale" if after else {"passed": "current"}.get(run["result"], run["result"])
    return {"verdict": verdict, "run": run, "edits_after": after, "docs_after": docs}


def cmd_stale(a):
    try:
        for rx in (a.runner, a.passed):
            re.compile(rx or "")
        r = stale(a.transcript, a.runner, a.passed)
    except re.error as e:
        print(f"--runner or --passed is not a valid regex: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"cannot read {a.transcript}: {e.strerror}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        if r["run"]:
            print(f"last test run: line {r['run']['line']}, {r['run']['result']}: {r['run']['command']}")
        for e in r["edits_after"] if r["run"] else []:
            print(f"edited after it: line {e['line']} {e['file']}")
        print({"none": "none: no test command in this transcript.",
               "stale": "stale: the code changed after the last test run; run the tests again.",
               "failed": "failed: the last test run did not pass.",
               "none-ran": "none-ran: the last test command ended without running a test.",
               "unknown": f"unknown: {(r['run'] or {}).get('reason')}.",
               "current": "current: the last test run ended with exit code 0, and no code edit was seen after it. Check that its command covers the change."}[r["verdict"]])
    return 0 if r["verdict"] == "current" else 1


def cmd_check(a):
    kinds = a.type or ["fact"]
    for k in kinds:
        print(f"## {k}")
        for i, c in enumerate(CHECKS[k], 1):
            print(f"{i}. {c}")
    if a.high_stakes:
        print("## high stakes")
        for i, c in enumerate(HIGH_STAKES, 1):
            print(f"{i}. {c}")
    return 0


# regress: a private prompt set run through `claude plugin eval`, one run per model, kept and compared.
# It runs only when a person types `regress run ... --go`. Nothing here is started by a hook or by CI.

def regress_cases(root):
    ev = root / "evals"
    found = {f.parent.relative_to(ev) for name in ("case.yaml", "prompt.md") for f in ev.rglob(name)}
    return sorted(c.as_posix() for c in found if c.parts and c.parts[0] not in ("results", "mocks"))


def eval_runner(args):
    """The real runner. The terminal stays attached, so the eval command's own questions reach the person."""
    exe = shutil.which("claude")
    if not exe:
        print("claude is not on PATH", file=sys.stderr)
        return 127
    return subprocess.call([exe] + args)


def run_stamp():
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def regress_record(res, rid, model, code):
    cases = {}
    for c in res.get("cases", []):
        arms = c.get("arms") or {}
        runs = arms.get("with") or next(iter(arms.values()), [])
        # A run that ended on an error (a usage limit, a timeout) scores 0 too, and says nothing about the answer.
        graded = [r for r in runs if r.get("passed") or not (r.get("error") or r.get("skippedPaidGraders"))]
        cases[c["name"]] = {"passes": sum(1 for r in graded if r.get("passed")), "runs": len(graded),
                            "broken": len(runs) - len(graded), "score": (c.get("aggregates") or {}).get("score")}
    return {"id": rid, "date": today(), "model": model, "claude": res.get("claudeVersion", ""),
            "cost": res.get("costUsd") or 0, "seconds": res.get("durationSeconds") or 0,
            "partial": bool(res.get("partial")), "partial_reason": res.get("partialReason") or "", "exit": code,
            "cases": cases}


def regress_line(r):
    ok = sum(1 for c in r["cases"].values() if c["runs"] and c["passes"] == c["runs"])
    part = ", stopped early" + (f" ({r['partial_reason']})" if r.get("partial_reason") else "") if r["partial"] else ""
    broken = sum(c.get("broken", 0) for c in r["cases"].values())
    part += f", {broken} runs ended without a grade" if broken else ""
    return (f"{r['id']}  {r['model']}  Claude Code {r['claude']}  {ok}/{len(r['cases'])} cases passed every run  "
            f"${r['cost']:.4f}  {r['seconds']} s{part}")


def cmd_regress_run(a, runner=None):
    root = home() / "regress" / a.set
    names = regress_cases(root)
    if not names:
        print(f"no cases under {root / 'evals'}: a case is a folder with prompt.md and graders/, or a case.yaml",
              file=sys.stderr)
        return 2
    log = f"regress/{a.set}/runs.jsonl"
    past = load(log)
    print(f"set {a.set}: {len(names)} cases")
    for m in a.model:
        last = next((r for r in reversed(past) if r["model"] == m), None)
        print(f"  {m}: " + (f"last run cost ${last['cost']:.4f} and took {last['seconds']} s ({last['id']})"
                            if last else "no earlier run, so the cost is not known"))
    if not a.go:
        print("Nothing was run. Add --go to start.")
        return 0
    stamp = run_stamp()
    failed = 0
    for m in a.model:
        rid = f"{stamp}-{re.sub(r'[^A-Za-z0-9.]+', '-', m)}"
        out = root / "runs" / rid
        sys.stdout.flush()
        code = (runner or eval_runner)(["plugin", "eval", str(root), "--model", m, "--no-publish", "--ablation", "none",
                                        "--output-dir", str(out), "--report", str(out / "report.html")] + a.extra)
        result = out / "aggregate-result.json"
        if not result.exists():
            print(f"{m}: the eval command left no result (exit {code}); nothing recorded. The first run in a folder needs "
                  "your answer to a trust question: start it once in a terminal, or add `-- --trust-plugin`.", file=sys.stderr)
            failed = 1
            continue
        rec = regress_record(json.loads(result.read_text(encoding="utf-8")), rid, m, code)
        append(log, rec)
        print(regress_line(rec))
    return failed


def cmd_regress_list(a):
    runs = load(f"regress/{a.set}/runs.jsonl")
    for r in runs:
        print(regress_line(r))
    if not runs:
        print("no runs")
    return 0


def cmd_regress_diff(a):
    runs = load(f"regress/{a.set}/runs.jsonl")
    by = {r["id"]: r for r in runs}
    if a.from_r or a.to_r:
        missing = [x for x in (a.from_r, a.to_r) if x not in by]
        if missing:
            print(f"no such run: {missing[0]} (see `regress list --set {a.set}`; give both --from and --to)", file=sys.stderr)
            return 2
        pairs = [(by[a.from_r], by[a.to_r])]
    else:  # the last two runs of each model
        pairs = []
        for m in dict.fromkeys(r["model"] for r in runs):
            mine = [r for r in runs if r["model"] == m]
            if len(mine) > 1:
                pairs.append((mine[-2], mine[-1]))
        if not pairs:
            print("nothing to compare: no model has two runs yet")
            return 0
    for old, new in pairs:
        print(f"{old['id']} ({old['model']}, Claude Code {old['claude']}) -> "
              f"{new['id']} ({new['model']}, Claude Code {new['claude']})")
        changed = 0
        for name in sorted(set(old["cases"]) | set(new["cases"])):
            o, n = old["cases"].get(name), new["cases"].get(name)
            if o and n and (o["passes"], o["runs"]) == (n["passes"], n["runs"]):
                continue
            changed += 1
            if not o:
                print(f"  new      {name}: passed {n['passes']}/{n['runs']}")
            elif not n:
                print(f"  removed  {name}: was {o['passes']}/{o['runs']}")
            else:
                was, now = o["passes"] / max(o["runs"], 1), n["passes"] / max(n["runs"], 1)
                word = "no grade" if not (o["runs"] and n["runs"]) else "worse" if now < was else "better" if now > was else "changed"
                print(f"  {word:8} {name}: passed {o['passes']}/{o['runs']} -> {n['passes']}/{n['runs']}")
        print(f"  {changed} of {len(set(old['cases']) | set(new['cases']))} cases changed; "
              f"cost ${old['cost']:.4f} -> ${new['cost']:.4f}; seconds {old['seconds']} -> {new['seconds']}")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="trust.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("log", help="record a behaviour observation")
    s.add_argument("--product", required=True); s.add_argument("--version", required=True)
    s.add_argument("--model", default=""); s.add_argument("--kind", choices=KINDS, required=True)
    s.add_argument("--observation", required=True); s.add_argument("--evidence", default="")
    s.add_argument("--date", type=iso_date); s.set_defaults(f=cmd_log)
    s = sub.add_parser("stop", help="record a false-positive stop")
    s.add_argument("--harness", required=True); s.add_argument("--version", required=True)
    s.add_argument("--model", default=""); s.add_argument("--task", required=True)
    s.add_argument("--source", choices=SOURCES, required=True)
    s.add_argument("--category", choices=CATEGORIES, default="other")
    s.add_argument("--message", default=""); s.add_argument("--workaround", default="")
    s.add_argument("--flagged-as", default="", help="the provider's own category, for example cyber or reasoning_extraction")
    s.add_argument("--switched-to", default="", help="the model that answered instead, if the harness switched")
    s.add_argument("--date", type=iso_date); s.set_defaults(f=cmd_stop)
    s = sub.add_parser("show", help="list entries"); s.add_argument("--product")
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_show)
    s = sub.add_parser("diff", help="behaviour between two versions"); s.add_argument("--product", required=True)
    s.add_argument("--from", dest="from_v", required=True); s.add_argument("--to", dest="to_v", required=True)
    s.set_defaults(f=cmd_diff)
    s = sub.add_parser("scan", help="find where a session was stopped; a folder gives a table per version")
    s.add_argument("transcript", help="a session file of Claude Code, Codex, Copilot CLI or Gemini CLI, or a folder of them")
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_scan)
    s = sub.add_parser("stale", help="did a test run after the last code edit in a Claude Code transcript? exit 0 only if so")
    s.add_argument("transcript"); s.add_argument("--json", action="store_true")
    s.add_argument("--runner", help="regex for the project's own test command, e.g. 'tests/run\\.sh'")
    s.add_argument("--passed", help="regex for output that proves tests ran and passed, for a runner that prints no count")
    s.set_defaults(f=cmd_stale)
    s = sub.add_parser("check", help="verification checklist for an answer")
    s.add_argument("--type", action="append", choices=list(CHECKS))
    s.add_argument("--high-stakes", action="store_true"); s.set_defaults(f=cmd_check)
    s = sub.add_parser("regress", help="run a private prompt set through `claude plugin eval` and compare runs")
    rsub = s.add_subparsers(dest="regress_cmd", required=True)
    r = rsub.add_parser("run", help="show the last cost; with --go, run the set once per model",
                        epilog="Anything after a bare -- goes to `claude plugin eval` as typed, for example: -- --runs 1")
    r.add_argument("--set", required=True, help="folder name under TRUSTWRIGHT_HOME/regress/")
    r.add_argument("--model", action="append", required=True, help="repeat for more models")
    r.add_argument("--go", action="store_true", help="start the run; without it nothing is run")
    r.set_defaults(f=cmd_regress_run)
    r = rsub.add_parser("list", help="runs of a set"); r.add_argument("--set", required=True)
    r.set_defaults(f=cmd_regress_list)
    r = rsub.add_parser("diff", help="what changed between two runs (default: the last two of each model)")
    r.add_argument("--set", required=True); r.add_argument("--from", dest="from_r"); r.add_argument("--to", dest="to_r")
    r.set_defaults(f=cmd_regress_diff)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")  # a captured Windows console cannot print every character
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = []
    if "--" in argv:
        cut = argv.index("--")
        argv, extra = argv[:cut], argv[cut + 1:]
    a = p.parse_args(argv)
    a.extra = extra
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())

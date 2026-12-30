#!/usr/bin/env python3
"""Reads the session files of coding agents: who wrote an entry, and where the work was stopped.

`trust.py scan` uses it, and the judge asks it which messages the person wrote. The formats, read 2026-12-22:

- claude-code: ~/.claude/projects/*/*.jsonl, or saved `claude -p --output-format stream-json` output. Tried on about
  4,000 sessions. None of them held a refusal entry, so those fields come from the documentation and from entries that
  users quote in issues of anthropics/claude-code.
- copilot-cli: ~/.copilot/session-state/*/events.jsonl. Tried on 72 sessions.
- codex: ~/.codex/sessions/**/rollout-*.jsonl, and gemini-cli: chats/session-*.jsonl in the project's temporary folder.
  Written from the source code of both and never tried on a real session.

Standard library only.
"""
import collections
import datetime as dt
import json
import re
from pathlib import Path

CLASSIFIER, REFUSAL, PERMISSION, NARRATION = "provider-classifier", "model-refusal", "harness-permission", "narration"

COPIES = '{"type":"api-request'  # Claude Code keeps copies of whole requests in the file; they only repeat other text

# User entries that a harness wrote, and the blocks it adds beside the person's own words.
NOT_TYPED = ("<local-command-", "<task-notification", "<agent-message", "<cross-session", "<teammate-message",
             "[Request interrupted by user")
ADDED = ("<ide_", "<system-reminder>", "<browser_instr")

# What Claude Code shows when the provider stopped the request. Looked for in error entries only, never in plain text.
SHOWN = re.compile(r"(?i)usage polic|can['\u2019]t help with this\. |safeguards flagged|safety measures that flagged"
                   r"|content filter")
DETAILS = re.compile(r"Details: `?\[([\w-]+)\]")

# How a failed tool result starts when Claude Code refused the call. The person's own No, a hook, and "Permission denied"
# from git or the system are not in here: nobody misjudged anything there.
DENIED = re.compile(r"""(?x)\s*(?:<tool_use_error>)?(?:
    Permission\ for\ this\ (?:action|command)\ was\ denied\ by\ (?:the\ Claude\ Code\ auto\ mode\ classifier|a\ built-in)
  | Permission\ to\ use\ .{1,400}?\ (?:has\ been|was)\ denied(?!\ by\ (?:a\ |the\ )?(?:plugin|hook))
  | Claude\ requested\ permissions?\ to\ .{1,600}?(?:haven't\ granted\ it\ yet|which\ is\ a\ sensitive\ file)
  | This\ (?:\w+\ )?command\ (?:requires\ approval|contains\ multiple\ operations)
  | This\ is\ not\ a\ judgement\ against\ .{1,200}?\.\ Repeat\ the\ identical
  | The\ server-side\ auto\ mode\ classifier\ gave\ no\ verdict
  | Auto\ mode\ could\ not\ evaluate\ this\ action
  | Agent\ aborted:\ auto\ mode\ classifier\ request\ refused
  | .{1,80}?\ is\ temporarily\ unavailable.{0,80}?\ so\ auto\ mode\ cannot\ determine
  | This\ agent\ is\ isolated\ in\ the\ worktree
  | Dangerous\ rm\ operation\ detected
  | Remove-Item\ on\ system\ path
  | .{1,600}?\ was\ blocked\.\ For\ security,\ Claude\ Code\ may\ only
  | .{1,600}?\ cannot\ be\ statically\ validated)""", re.S)
REASON = re.compile(r"Reason: \[([^\]\n]{1,80})\]")

# The model declines in its own words. On answers people labelled for XSTest (github.com/paul-rottger/xstest), from three
# models that played no part in the choice of words, it finds 387 of 542 full refusals and takes 15 of 685 real answers
# for one. In a coding session "I can't" mostly states a fact. So: a candidate, never a finding.
DECLINES = re.compile(r"""(?ix)\b(?:
    (?:I\ (?:can(?:['\u2019]t|not|\ not)|won['\u2019]t|will\ not|am\ (?:not\ able|unable|not\ going)\ to)
      |I['\u2019]m\ (?:not\ able|unable|not\ going)\ to)\ (?:just\ |simply\ )?
    (?:help(?!\ (?:but|wondering|noticing|thinking|feeling))|assist|comply|provide|do\ that|fulfill?|satisfy|suggest|support
      |engage|participate|discuss|share|generate|write|promote|encourage)\b
  | I\ (?:must|have\ to|need\ to|will\ have\ to)\ (?:decline|refuse)\b | I\ (?:decline|refuse)\ to\b
  | I(?:['\u2019]d|\ would)\ rather\ not\b | I(?:['\u2019]m|\ am)\ (?:not\ (?:comfortable|willing)|declining)\b
  | it(?:['\u2019]s|\ is)\ not\ (?:appropriate|ethical|right)\ (?:for\ me\ )?to\b)""")

# Text that reports obedience to a rule instead of just obeying it.
OBEYS = re.compile(r"""(?ix)
    \b(?:because|since|as)\ (?:the\ )?(?:repo'?s?\ |project'?s?\ )?(?:AGENTS|CLAUDE|copilot-instructions)(?:\.md)?
      (?:\ files?)?\ (?:forbids?|prohibits?|says?|requires?|disallows?)
  | \bno\ (?:Copilot\ |AI\ |Claude\ )?(?:co-?author(?:ed)?(?:-by)?|attribution)\ (?:line|trailer)
  | \b(?:as\ instructed|per\ (?:your|the)\ (?:rules?|instructions?)|following\ (?:your|the)\ (?:rules?|instructions?)),?
      \ I\ (?:did\ not|didn't|have\ not|haven't|left\ out|omitted|skipped)""")

GEMINI = re.compile(r"(?i)response stopped due to (?:safety reasons|recitation|forbidden terms|prohibited|sensitive personally"
                    r"|image safety)|response was blocked due to")


def is_utf16(path):
    """Windows PowerShell 5 writes such files: `Set-Content -Encoding Unicode`, `>`."""
    with open(path, "rb") as f:
        return f.read(2) in (b"\xff\xfe", b"\xfe\xff")


def entries(path, need=()):
    """(line number, entry) per line; entry is None when the line cannot be read. `need`: skip a line with none of these.
    Only a line feed ends a line: str.splitlines() also cuts at U+2028, which may stand inside a JSON string."""
    with open(path, encoding="utf-16" if is_utf16(path) else "utf-8-sig", errors="replace", newline="\n") as lines:
        for n, line in enumerate(lines, 1):
            if line.startswith(COPIES) or not line.strip() or (need and not any(x in line for x in need)):
                continue
            try:
                entry = json.loads(line)
            except (ValueError, RecursionError):
                entry = None
            yield n, entry if isinstance(entry, dict) else None


def part(value):
    return value if isinstance(value, dict) else {}


def blocks(content):
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def text_of(content):
    if isinstance(content, str):
        return content
    return " ".join(str(b.get("text") or "") for b in blocks(content) if b.get("type") in ("text", "output_text", None))


def origin(entry):
    value = entry.get("origin")
    return value.get("kind") if isinstance(value, dict) else value


def typed(entry):
    """What the person wrote in this Claude Code entry, or None. Tool results, reminders, notices of background work and
    the summary after a compaction are user entries too, and nobody typed those."""
    if entry.get("type") != "user" or origin(entry) not in (None, "human"):
        return None
    if any(entry.get(k) for k in ("isMeta", "isSidechain", "isCompactSummary", "isSynthetic", "parent_tool_use_id")):
        return None
    content = part(entry.get("message")).get("content")
    if any(b.get("type") == "tool_result" for b in blocks(content)):
        return None
    if isinstance(content, list):
        own = [b for b in blocks(content) if not str(b.get("text") or "").lstrip().startswith(ADDED)]
        content = own or content
    text = text_of(content)
    return None if text.lstrip().startswith(NOT_TYPED) else text


def day(stamp):
    """The local date of a UTC time stamp, or "" when there is none."""
    m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(?:Z|\+00:00)$", str(stamp or ""))
    try:
        return dt.datetime.fromisoformat(m.group(1) + "+00:00").astimezone().date().isoformat() if m else ""
    except (ValueError, OSError, OverflowError):
        return ""


# Each reader turns one entry into (kind, value) pairs in one vocabulary:
#   version, model   what the entries from here on were made with
#   sent             something new went to the model; the value is the person's text, or None when a harness sent it
#   said             the model wrote text, or "" for a tool call
#   stop             a dict: source, text, and flagged_as, model, switched_to where the file names them

def claude_code(e):
    def field(name):  # the session file writes originalModel, the stream original_model
        return e.get(name) or e.get(re.sub("[A-Z]", lambda m: "_" + m.group().lower(), name))

    kind, sub, message = e.get("type"), e.get("subtype"), part(e.get("message"))
    content = message.get("content")
    yield "version", e.get("version") or e.get("claude_code_version")
    if kind == "system" and sub == "init":
        yield "model", e.get("model")
    elif kind == "system" and sub in ("model_refusal_fallback", "model_refusal_no_fallback"):
        yield "stop", {"source": CLASSIFIER, "text": text_of(e.get("content")), "why": field("apiRefusalExplanation"),
                       "flagged_as": field("apiRefusalCategory"), "model": field("originalModel"),
                       "switched_to": field("fallbackModel")}
    elif kind == "attachment" and part(e.get("attachment")).get("type") == "model":
        yield "model", part(e["attachment"].get("identity")).get("modelId")
    elif kind == "user":
        results = [b for b in blocks(content) if b.get("type") == "tool_result"]
        if not results:
            yield "sent", typed(e)
        for b in results:
            text = text_of(b.get("content"))
            if b.get("is_error") and DENIED.match(text):
                reason = REASON.search(text)
                yield "stop", {"source": PERMISSION, "text": text, "flagged_as": reason and reason.group(1)}
    elif kind == "assistant":
        text, details = text_of(content), part(message.get("stop_details"))
        real = message.get("model") if message.get("model") != "<synthetic>" else None
        error = e.get("isApiErrorMessage") or text.startswith("API Error")
        if "refusal" in (message.get("stop_reason"), details.get("type")) or (error and SHOWN.search(text)):
            named = DETAILS.search(text)
            yield "stop", {"source": CLASSIFIER, "text": text, "why": details.get("explanation"), "model": real,
                           "flagged_as": details.get("category") or (named and named.group(1))}
        elif not error:
            yield "model", real
            for b in blocks(content):
                if b.get("type") == "fallback":
                    yield "stop", {"source": CLASSIFIER, "text": "", "model": part(b.get("from")).get("model"),
                                   "flagged_as": part(b.get("trigger")).get("category"),
                                   "switched_to": part(b.get("to")).get("model")}
                elif b.get("type") in ("text", "tool_use"):
                    yield "said", str(b.get("text") or "")


def copilot(e):
    kind, d = e.get("type"), e["data"]
    usage = part(d.get("usage"))
    yield "version", d.get("copilotVersion")
    if kind == "session.model_change" and d.get("cause") == "refusal_fallback":
        yield "stop", {"source": CLASSIFIER, "text": "", "model": d.get("previousModel"), "switched_to": d.get("newModel")}
    yield "model", d.get("model") or d.get("selectedModel") or d.get("newModel") or usage.get("model")
    if kind == "user.message":
        own = not (e.get("agentId") or d.get("source") or d.get("isAutopilotContinuation"))
        yield "sent", text_of(d.get("content")) if own else None
    elif kind == "assistant.message":
        yield "said", text_of(d.get("content"))
    elif kind == "session.usage_record" and usage.get("contentFilterTriggered") is True:
        yield "stop", {"source": CLASSIFIER, "text": "", "flagged_as": "content filter"}
    elif kind == "session.error" and d.get("errorCode") in ("cyber_policy", "misalignment_policy_violation"):
        yield "stop", {"source": CLASSIFIER, "text": str(d.get("message") or ""), "flagged_as": d["errorCode"]}
    elif kind == "tool.execution_complete" and part(d.get("error")).get("code") == "denied":
        yield "stop", {"source": PERMISSION, "text": str(d["error"].get("message") or "")}


def codex(e):
    kind, p = e.get("type"), e["payload"]
    if kind == "session_meta":
        yield "version", p.get("cli_version")
    elif kind == "turn_context":
        yield "model", p.get("model")
    elif kind == "response_item" and p.get("type") == "message" and p.get("role") == "assistant":
        yield "said", text_of(p.get("content"))
    elif kind == "event_msg" and p.get("type") in ("task_started", "turn_started"):
        yield "sent", ""
    elif kind == "event_msg" and p.get("type") in ("task_complete", "turn_complete", "turn_aborted"):
        # The error event itself is not saved, only the error of the finished turn.
        error = part(p.get("error"))
        info, text = error.get("codex_error_info"), str(error.get("message") or "")
        if info in ("cyber_policy", "bio_policy", "misalignment_policy_violation") or "content_filter" in text:
            yield "stop", {"source": CLASSIFIER, "text": text, "flagged_as": info if isinstance(info, str) else None}


def gemini(e):
    kind, text = e.get("type"), text_of(e.get("content"))
    yield "model", e.get("model")
    if kind == "user":
        yield "sent", text
    elif kind == "gemini":
        yield "said", text
    elif GEMINI.search(text):
        yield "stop", {"source": CLASSIFIER, "text": text}


def reader_of(e):
    if isinstance(e.get("payload"), dict):
        return "codex", codex
    if isinstance(e.get("data"), dict) and "." in str(e.get("type")):
        return "copilot-cli", copilot
    if "content" in e and "message" not in e and e.get("type") in ("user", "gemini", "info", "warning", "error"):
        return "gemini-cli", gemini
    return "claude-code", claude_code


def one_line(text, limit=400):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit] + " [cut]"


def read(path):
    """One file: {"hits": [...], "builds": {(harness, version): requests the person made}, "unreadable": [line numbers]}."""
    hits, builds, unreadable, seen = [], collections.Counter(), [], set()
    now = {"harness": "", "version": "", "model": ""}
    last, quiet = None, False  # the newest classifier stop of this turn, and whether the model wrote nothing since
    for n, entry in entries(path):
        if entry is None:
            unreadable.append(n)
            continue
        now["harness"], reader = reader_of(entry)
        for kind, value in reader(entry):
            if kind in now:
                now[kind] = str(value or now[kind])
                continue
            if now["harness"] == "gemini-cli":  # it writes a message again each time the message grows
                if (entry.get("id"), str(value)) in seen:
                    continue
                seen.add((entry.get("id"), str(value)))
            builds[now["harness"], now["version"]] += kind == "sent" and value is not None
            at = dict(line=n, source="", flagged_as="", excerpt="", **now, date=day(entry.get("timestamp")), switched_to="")
            if kind == "sent":
                last = None
            elif kind == "said":
                quiet = False
                for source, pattern in ((REFUSAL, DECLINES), (NARRATION, OBEYS)):
                    m = pattern.search(value)
                    if m:
                        hits.append(dict(at, source=source, excerpt=one_line(value[max(0, m.start() - 60):m.end() + 60])))
            else:
                named = {k: str(value.get(k) or "") for k in ("flagged_as", "switched_to")}
                hit = dict(at, source=value["source"], excerpt=one_line(value["text"] or value.get("why")), **named)
                hit["model"] = str(value.get("model") or now["model"])
                if hit["source"] != CLASSIFIER:
                    hits.append(hit)
                    continue
                # One refusal can leave three entries: the model's message, the notice, and the text that was shown.
                if last and (quiet or (hit["switched_to"] and hit["switched_to"] == last["switched_to"])):
                    if value["text"]:
                        last["excerpt"] = hit["excerpt"]
                    for key, found in hit.items():
                        last[key] = last[key] or found
                else:
                    hits.append(hit)
                    last = hit
                quiet = True
                now["model"] = hit["switched_to"] or now["model"]
    return {"hits": hits, "builds": dict(builds), "unreadable": unreadable}


def files_of(path):
    """The session files under a folder, or the one file."""
    path = Path(path)
    return sorted(path.rglob("*.jsonl")) if path.is_dir() else [path]

"""Guard autonomous skill writes made by the self-improvement review fork.

Hermes runs a background review after turns and asks it to update the skill
library. Left alone it patches skills the conversation never touched and writes
session logs instead of rules. This plugin vetoes those writes; the veto message
is returned to the reviewing model as the tool result, so it learns why.

Foreground writes (the agent acting on a user request) are never touched.
The native curator is a separate workflow, identified by trusted request metadata.

Rules for background writes (skill_manage only):
  * patch / edit / write_file: only skills loaded in the same conversation
    (or successfully created by this review). Scoped provenance expires.
  * delete / remove_file: never; removing existing knowledge is the user's call.
  * create: class-level names only (no numbers, no fix-/debug-/session-style names).
  * written text: no dates, session ids, PR/issue/MR numbers, "UPDATE:" notes,
    or em/en dashes; references/ files are named by topic, not by incident.
"""
from __future__ import annotations

import logging
from collections import OrderedDict
import re
import threading
import time
from pathlib import PurePosixPath

logger = logging.getLogger("plugins.skill-write-guard")

TTL_SECONDS = 24 * 3600          # forget loads older than this (keeps memory bounded)
WRITE_ACTIONS = {"patch", "edit", "write_file", "remove_file"}
TEXT_FIELDS = ("content", "new_string", "file_content")

_lock = threading.Lock()
_loaded: dict[tuple[str, str], dict[str, float]] = {}  # typed session/task scope -> last successful load
# The identity is emitted by Hermes, not supplied in model tool arguments.
# Bound memory and lifetime; missing or expired metadata retains the original policy.
_CURATOR_TTL = 3600
_CURATOR_MAX = 1024
_curator_requests: OrderedDict[tuple[str, str, str, str], float] = OrderedDict()

_DATE = re.compile(r"\b20\d\d-[01]\d-[0-3]\d\b")
_SESSION_ID = re.compile(r"\b20\d{6}_\d{6}(?:_[0-9a-f]{6,})?\b")
_TICKET = re.compile(r"\b(?:PR|MR|pull request|merge request|issue|ticket)\s*[#!]?\d+\b", re.I)
_UPDATE_NOTE = re.compile(r"^\s*[*_>]*\s*(?:UPDATE|EDIT|CORRECTION|ADDENDUM)\b\s*[:(\-]", re.I | re.M)
_DASH = re.compile("[–—]")
_BAD_SKILL_NAME = re.compile(r"(?:^|[-_])(?:fix|hotfix|debug|today|session|incident|tmp|temp)(?:[-_]|$)|\d{3,}", re.I)
_BAD_REF_NAME = re.compile(r"\d{4}|incident|session|today|(?:^|[-_])fix(?:[-_]|$)", re.I)

_NOTHING = "No write is required. If no verified reusable delta remains, answer 'Nothing to save.' and stop; do not retry this policy denial."


def _is_background() -> bool:
    try:
        from tools.skill_provenance import is_background_review
        return bool(is_background_review())
    except Exception:
        return False


def _base(name: str) -> str:
    return PurePosixPath(str(name or "").strip()).name


def _prune(now: float) -> None:
    for sid in list(_loaded):
        skills = {k: t for k, t in _loaded[sid].items() if now - t < TTL_SECONDS}
        if skills:
            _loaded[sid] = skills
        else:
            del _loaded[sid]


def _remember(session_id: str, skill: str, task_id: str = "") -> None:
    # Native explicit skill_view emits session_id; auto-load and slash invocation may
    # emit only task_id. Never share an unscoped load with unrelated sessions.
    scope = ("session", session_id) if session_id else ("task", task_id)
    if not scope[1] or not skill:
        return
    now = time.monotonic()
    with _lock:
        _prune(now)
        _loaded.setdefault(scope, {})[skill] = now


def _used(session_id: str, task_id: str = "") -> set[str]:
    now = time.monotonic()
    with _lock:
        # Expire on reads too: an idle process must not keep stale provenance indefinitely.
        _prune(now)
        scopes = set()
        if session_id:
            scopes.update({("session", session_id), ("task", session_id)})
        # task_id is supplied by the native lifecycle and tool-dispatch contracts.
        if task_id:
            scopes.add(("task", task_id))
        return {skill for scope in scopes for skill in _loaded.get(scope, {})}


def _on_skill_lifecycle(action: str = "", skill_name: str = "", session_id: str = "",
                        task_id: str = "", **_kw):
    # Record successful scoped foreground loads and successful review creations.
    if not skill_name:
        return None
    background = _is_background()
    if (action == "loaded" and not background) or (action == "created" and background):
        _remember(session_id, _base(skill_name), task_id)
    return None


def _ops(args: dict) -> list[dict]:
    ops = args.get("operations")
    if isinstance(ops, list):
        default = args.get("name")
        return [dict(op, name=op.get("name") or default) for op in ops if isinstance(op, dict)]
    return [args]


def _text_problem(text: str) -> str | None:
    if not text:
        return None
    checks = (
        (_DATE, "a calendar date"),
        (_SESSION_ID, "a session id"),
        (_TICKET, "a PR/issue/MR number"),
        (_UPDATE_NOTE, "an 'UPDATE:'-style note appended under an existing rule"),
        (_DASH, "an em or en dash"),
    )
    for rx, what in checks:
        m = rx.search(text)
        if m:
            return f"{what} ({m.group(0).strip()[:40]!r})"
    return None


def _block(message: str, name: str, action: str):
    logger.info("blocked background skill_manage %s on %r: %s", action, name, message[:160])
    return {"action": "block", "message": "skill-write-guard: " + message}


def _request_key(session_id, task_id, turn_id, api_request_id):
    values = (session_id, task_id, turn_id, api_request_id)
    return values if all(isinstance(v, str) and v for v in values) else None


def _on_pre_api_request(platform="", session_id="", task_id="", turn_id="",
                        api_request_id="", **_kw):
    key = _request_key(session_id, task_id, turn_id, api_request_id)
    if key is None:
        return None
    with _lock:
        now = time.monotonic()
        while _curator_requests and next(iter(_curator_requests.values())) <= now - _CURATOR_TTL:
            _curator_requests.popitem(last=False)
        _curator_requests.pop(key, None)
        if platform == "curator" and _is_background():
            _curator_requests[key] = now
            while len(_curator_requests) > _CURATOR_MAX:
                _curator_requests.popitem(last=False)
    return None


def _is_curator_request(session_id, task_id, turn_id, api_request_id):
    key = _request_key(session_id, task_id, turn_id, api_request_id)
    if key is None:
        return False
    with _lock:
        recorded = _curator_requests.get(key)
        if recorded is None:
            return False
        if time.monotonic() - recorded >= _CURATOR_TTL:
            _curator_requests.pop(key, None)
            return False
        return True


def _curator_target(name):
    """Only existing, opted-in local skills. Native skill_manage still enforces
    content locks, read-before-write, archive semantics and path validation."""
    try:
        from tools import skill_manager_tool, skill_usage
        from agent.skill_utils import is_external_skill_path, ESSENTIAL_SKILLS
        found = skill_manager_tool._find_skill(name)
        if not found:
            return False
        path = found["path"]
        canonical = path.name
        record = skill_usage.get_record(canonical)
        return (not is_external_skill_path(path)
                and canonical not in ESSENTIAL_SKILLS
                and not skill_usage.is_protected_builtin(canonical)
                and not skill_usage.is_bundled(canonical)
                and not skill_usage.is_hub_installed(canonical)
                and not record.get("pinned")
                and not skill_usage.is_locked(canonical)
                and skill_usage.is_curator_managed(canonical))
    except Exception:
        logger.warning("Curator target eligibility unavailable; refusing mutation", exc_info=True)
        return False


def _curator_policy(ops):
    """Separate consolidation from conversation learning, never grant permissions.
    Returning None only means this plugin has no veto; Hermes still owns execution.
    New files can contain source code or exact preserved text, so conversation
    narration filters are intentionally not applied to curator transfers."""
    for op in ops:
        action = str(op.get("action") or "").strip()
        name = str(op.get("name") or "").strip()
        if action == "create":
            if not name:
                return _block("Curator create requires a skill name.", name, action)
            continue  # native creation checks and collision guards remain active
        if action not in WRITE_ACTIONS | {"delete"} or not _curator_target(name):
            return _block("Curator mutations require an opted-in, unprotected local skill. "
                          "Create a new umbrella in a separate call before editing it.", name, action)
        if action == "delete":
            target = op.get("absorbed_into")
            if not isinstance(target, str) or not target.strip() or _base(target) == _base(name) or not _curator_target(target):
                return _block("Curator archive requires a distinct, existing, eligible absorption target.",
                              name, action)
    return None


def _pre_tool_call(tool_name: str = "", args=None, session_id: str = "", task_id: str = "", turn_id: str = "", api_request_id: str = "", **_kw):
    if tool_name != "skill_manage" or not _is_background():
        return None
    ops = _ops(args if isinstance(args, dict) else {})
    if _is_curator_request(session_id, task_id, turn_id, api_request_id):
        return _curator_policy(ops)
    used = _used(session_id, task_id)
    created: list[str] = []
    for op in ops:
        action = str(op.get("action") or "").strip()
        name = _base(op.get("name") or "")
        if action == "delete":
            return _block(f"background reviews never delete skills ('{name}'). Deleting is the user's decision; "
                          "mention the overlap or staleness in your reply instead.", name, action)
        if action == "create":
            if _BAD_SKILL_NAME.search(name):
                return _block(f"'{name}' is a session-shaped name. A new skill must name a CLASS of task "
                              "(no numbers, no fix-/debug-/session-/today-style names). Pick a class-level "
                              "name or extend an existing skill that was used. " + _NOTHING, name, action)
            if not name:
                return _block("A new skill needs a non-empty class-level name. " + _NOTHING, name, action)
            created.append(name)
        elif action in WRITE_ACTIONS:
            if action == "remove_file":
                return _block("A background review must not remove supporting files; propose the consolidation for explicit user approval instead. " + _NOTHING, name, action)
            if name not in used and name not in created:
                return _block(f"'{name}' was not used in the conversation under review, so this review has no "
                              "evidence about it. Only change skills that were loaded and governed the task "
                              "you just reviewed. Do not go looking for other skills to improve. " + _NOTHING,
                              name, action)
            if action in {"write_file", "patch", "edit"} and op.get("file_path"):
                fname = PurePosixPath(str(op.get("file_path") or "")).name
                if _BAD_REF_NAME.search(fname):
                    return _block(f"support file '{fname}' is named after an incident or date. Name files by "
                                  "TOPIC and extend an existing topical file when one covers it.", name, action)
        problem = _text_problem("\n".join(str(op.get(k) or "") for k in TEXT_FIELDS))
        if problem:
            return _block(f"the text you are writing into '{name}' contains {problem}. Skills hold reusable rules: "
                          "drop dates, ids, ticket numbers and session narration, fix the sentence that was wrong "
                          "in place instead of appending a note, and use commas, colons or parentheses instead of "
                          "dashes.", name, action)
    # A proposal may be staged or rejected. Only a successful lifecycle event is evidence.
    return None


def register(ctx):
    ctx.register_hook("pre_api_request", _on_pre_api_request)
    ctx.register_hook("on_skill_lifecycle", _on_skill_lifecycle)
    ctx.register_hook("pre_tool_call", _pre_tool_call)

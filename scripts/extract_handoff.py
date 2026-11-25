"""Bounded cross-conversation transcript extractor for Antigravity Desktop/IDE/CLI."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
STRIP_META_RE = re.compile(
    r"<(?:SYSTEM_MESSAGE|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>.*?"
    r"</(?:SYSTEM_MESSAGE|ADDITIONAL_METADATA|USER_SETTINGS_CHANGE)>",
    re.DOTALL,
)
NONZERO_EXIT_RE = re.compile(r"^Command exited with code ([1-9]\d*)\b", re.MULTILINE)
BOILERPLATE_TS_RE = re.compile(r"^(?:Created At|Completed At): .*$\n?", re.MULTILINE)
SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{12,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{16,}\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_ACCESS_KEY]"),
    (re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._~+/=-]{12,}"), r"\1[REDACTED_TOKEN]"),
    (
        re.compile(r"(?i)\b([A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|COOKIE)=)([^\s;\"']+)"),
        r"\1[REDACTED]",
    ),
)

AGY_FLAVOR_DIRS = ("antigravity", "antigravity-ide", "antigravity-cli")
WRITE_TOOL_NAMES = {"write_file", "edit_file", "write_to_file", "replace_file_content", "multi_edit"}


def _redact_secrets(text: str) -> str:
    out = text or ""
    for pattern, repl in SECRET_PATTERNS:
        out = pattern.sub(repl, out)
    return out


def _silent_subprocess_kwargs(cwd: Path | None = None) -> dict[str, Any]:
    kwargs: dict[str, Any] = {}
    if cwd is not None:
        kwargs["cwd"] = str(cwd)
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["startupinfo"] = si
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def _clean_user_prompt(raw: str) -> str:
    text = STRIP_META_RE.sub("", raw or "")
    m = USER_REQUEST_RE.search(text)
    if m:
        text = m.group(1)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _clip(text: str, limit: int) -> str:
    s = _redact_secrets(text or "").strip()
    if limit <= 0 or len(s) <= limit:
        return s
    if limit < 80:
        return s[:limit]
    marker = "\n...[truncated]...\n"
    head = int((limit - len(marker)) * 0.6)
    tail = limit - len(marker) - head
    return f"{s[:head]}{marker}{s[-tail:]}"


def resolve_antigravity_transcript(
    conversation_id: str,
    home_dir: Path | None = None,
) -> tuple[Path, str]:
    """Find transcript_full.jsonl or transcript.jsonl across Antigravity Desktop/IDE/CLI."""
    direct = Path(conversation_id)
    if direct.is_file():
        return direct.resolve(), "direct"

    home = (home_dir or Path.home()).resolve()
    gemini_dir = home / ".gemini"
    for flavor in AGY_FLAVOR_DIRS:
        logs_dir = gemini_dir / flavor / "brain" / conversation_id / ".system_generated" / "logs"
        for fname in ("transcript_full.jsonl", "transcript.jsonl"):
            candidate = logs_dir / fname
            if candidate.is_file():
                return candidate, flavor

    raise FileNotFoundError(
        f"No Antigravity transcript found for '{conversation_id}' under {gemini_dir}"
    )


def list_antigravity_conversations(
    home_dir: Path | None = None,
    limit: int = 15,
) -> list[dict[str, str]]:
    """List recent Antigravity conversations across Desktop, IDE, and CLI."""
    home = (home_dir or Path.home()).resolve()
    gemini_dir = home / ".gemini"
    found: list[tuple[float, dict[str, str]]] = []

    for flavor in AGY_FLAVOR_DIRS:
        brain_dir = gemini_dir / flavor / "brain"
        if not brain_dir.is_dir():
            continue
        for conv_dir in brain_dir.iterdir():
            if not conv_dir.is_dir():
                continue
            logs_dir = conv_dir / ".system_generated" / "logs"
            tpath = logs_dir / "transcript.jsonl"
            if not tpath.is_file():
                continue
            mtime = tpath.stat().st_mtime
            first_prompt = ""
            last_ts = ""
            try:
                with tpath.open("r", encoding="utf-8", errors="replace") as f:
                    for idx, line in enumerate(f):
                        if idx > 150:
                            break
                        line = line.strip()
                        if not line:
                            continue
                        obj = json.loads(line)
                        if not last_ts and obj.get("created_at"):
                            last_ts = str(obj["created_at"])
                        if obj.get("type") == "USER_INPUT" and not first_prompt:
                            first_prompt = _clip(_clean_user_prompt(obj.get("content", "")), 120)
                            last_ts = str(obj.get("created_at") or last_ts)
            except Exception:
                pass
            found.append(
                (
                    mtime,
                    {
                        "conversation_id": conv_dir.name,
                        "flavor": flavor,
                        "created_at": last_ts,
                        "first_prompt": first_prompt.replace("\n", " "),
                    },
                )
            )

    found.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in found[:limit]]


def _extract_path_from_args(args: Any) -> str | None:
    if not isinstance(args, dict):
        return None
    for key in ("Path", "path", "file_path", "target_file"):
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _format_tool_call(tc: dict[str, Any]) -> str:
    tname = str(tc.get("name") or "tool")
    targs = tc.get("arguments")
    if isinstance(targs, dict):
        if tname == "run_command":
            detail = str(targs.get("toolSummary") or targs.get("CommandLine") or "").strip()
            return f"run_command({_clip(detail, 100)})" if detail else "run_command"
        fpath = _extract_path_from_args(targs)
        if fpath:
            return f"{tname}({Path(fpath).name})"
    return tname


def _summarize_planner_action(prose: str, tool_calls: list[Any]) -> str:
    parts: list[str] = []
    if prose:
        parts.append(_clip(prose.replace("\n", " "), 140))
    calls = [_format_tool_call(tc) for tc in tool_calls if isinstance(tc, dict)]
    if calls:
        parts.append("calls: " + ", ".join(calls[:3]))
    return " | ".join(parts)


def _extract_failure_detail(stype: str, status: str, obj: dict[str, Any], content: str) -> str | None:
    if stype == "ERROR_MESSAGE" or status == "ERROR":
        raw = str(obj.get("error") or content or "Unknown error").strip()
        return _clip(raw, 260) if raw else "Unknown error"
    if stype == "GENERIC":
        header = content.split("\nCommand output:", 1)[0]
        if NONZERO_EXIT_RE.search(header):
            cleaned = BOILERPLATE_TS_RE.sub("", content).strip()
            cleaned = re.sub(r"\n{2,}", "\n", cleaned)
            return _clip(cleaned, 260)
    return None


def summarize_transcript(
    transcript_path: Path,
    *,
    flavor: str = "antigravity",
    last_responses: int = 3,
    max_chars: int = 8000,
) -> dict[str, Any]:
    """Stream-parse transcript JSONL into a compact anti-drift handoff digest."""
    user_prompts: list[dict[str, str]] = []
    model_prose: list[dict[str, str]] = []
    modified_files: list[str] = []
    recent_commands: list[str] = []
    errors: list[str] = []
    recovery_trail: list[dict[str, str]] = []
    checkpoints: list[str] = []
    last_ts = ""
    total_steps = 0
    last_planner_action = ""
    pending_trail_indices: list[int] = []

    with transcript_path.open("r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            try:
                obj = json.loads(raw_line)
            except ValueError:
                continue
            total_steps += 1
            step_idx = obj.get("step_index")
            ts = str(obj.get("created_at") or "")
            if ts:
                last_ts = ts
            stype = str(obj.get("type") or "")
            status = str(obj.get("status") or "")
            content = str(obj.get("content") or "")

            if stype == "USER_INPUT":
                cleaned = _clean_user_prompt(content)
                if cleaned:
                    user_prompts.append(
                        {"step": str(step_idx), "at": ts, "text": _clip(cleaned, 1500)}
                    )
                    if pending_trail_indices:
                        next_txt = f"user step {step_idx}: {_clip(cleaned.replace(chr(10), ' '), 160)}"
                        for tidx in pending_trail_indices:
                            recovery_trail[tidx]["next_action"] = next_txt
                        pending_trail_indices.clear()
            elif stype == "PLANNER_RESPONSE":
                prose = content.strip()
                tcalls = obj.get("tool_calls") or []
                action_summary = _summarize_planner_action(prose, tcalls)
                if action_summary:
                    last_planner_action = action_summary
                    if pending_trail_indices:
                        next_txt = f"step {step_idx}: {action_summary}"
                        for tidx in pending_trail_indices:
                            recovery_trail[tidx]["next_action"] = next_txt
                        pending_trail_indices.clear()
                if prose:
                    model_prose.append(
                        {"step": str(step_idx), "at": ts, "text": _clip(prose, 1500)}
                    )
                for tc in tcalls:
                    if not isinstance(tc, dict):
                        continue
                    tname = str(tc.get("name") or "")
                    targs = tc.get("arguments")
                    if tname in WRITE_TOOL_NAMES:
                        fpath = _extract_path_from_args(targs)
                        if fpath and fpath not in modified_files:
                            modified_files.append(fpath)
                    elif tname == "run_command" and isinstance(targs, dict):
                        summary = str(targs.get("toolSummary") or targs.get("CommandLine") or "").strip()
                        if summary:
                            recent_commands.append(_clip(summary, 140))
            elif stype == "CHECKPOINT" and content.strip():
                checkpoints.append(_clip(content.strip(), 800))

            failure_detail = _extract_failure_detail(stype, status, obj, content)
            if failure_detail:
                errors.append(f"step {step_idx}: {failure_detail}")
                recovery_trail.append(
                    {
                        "error_step": str(step_idx),
                        "attempted": last_planner_action or "n/a",
                        "failure": failure_detail,
                        "next_action": "interrupted / pending",
                    }
                )
                pending_trail_indices.append(len(recovery_trail) - 1)

    conv_id = transcript_path.parent.parent.parent.name
    digest = {
        "conversation_id": conv_id,
        "flavor": flavor,
        "transcript_path": str(transcript_path),
        "total_steps": total_steps,
        "last_timestamp": last_ts,
        "user_prompts": user_prompts,
        "latest_checkpoint": checkpoints[-1] if checkpoints else None,
        "modified_files": modified_files[-30:],
        "recent_commands": recent_commands[-12:],
        "recovery_trail": recovery_trail[-6:],
        "tail_model_responses": model_prose[-last_responses:] if last_responses > 0 else [],
        "errors": errors[-5:],
    }

    lines = [
        f"# Handoff Digest: `{conv_id}` ({flavor})",
        f"- Steps: {total_steps} | Last activity: `{last_ts}`",
        f"- Source: `{transcript_path}`",
        "",
        "## Original & Follow-up User Goals",
    ]
    for idx, up in enumerate(user_prompts):
        role_tag = "initial" if idx == 0 else "follow-up/correction"
        lines.append(f"- [step {up['step']} | {role_tag}] {up['text']}")

    if digest["latest_checkpoint"]:
        lines.extend(["", "## Latest Compaction Checkpoint", digest["latest_checkpoint"]])

    if modified_files:
        lines.extend(["", "## Files Modified in Session"])
        for fp in digest["modified_files"]:
            lines.append(f"- `{fp}`")

    if recent_commands:
        lines.extend(["", "## Recent Commands (Tail)"])
        for cmd in digest["recent_commands"]:
            lines.append(f"- {cmd}")

    if digest["recovery_trail"]:
        lines.extend(["", "## Failure & Recovery Trail"])
        for item in digest["recovery_trail"]:
            lines.append(
                f"- [step {item['error_step']}] tried `{item['attempted']}` -> "
                f"failed `{item['failure'].replace(chr(10), ' ')}` -> next `{item['next_action']}`"
            )

    if digest["errors"]:
        lines.extend(["", "## Errors / Interruption Cause"])
        for er in digest["errors"]:
            lines.append(f"- {er}")

    if digest["tail_model_responses"]:
        lines.extend(["", "## Last Model Conclusions / Responses"])
        for mr in digest["tail_model_responses"]:
            lines.append(f"### Step {mr['step']} ({mr['at']})")
            lines.append(_clip(mr["text"], 1000))

    markdown = _clip("\n".join(lines), max_chars)
    digest["markdown"] = markdown
    return digest


def _git_snapshot(cwd: Path | None) -> str:
    if not cwd or not cwd.is_dir():
        return ""
    try:
        res = subprocess.run(
            ["git", "-C", str(cwd), "status", "--short"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            **_silent_subprocess_kwargs(),
        )
        if res.returncode == 0 and res.stdout.strip():
            return "\n## Live Git Status\n```text\n" + _clip(res.stdout.strip(), 1500) + "\n```"
    except Exception:
        pass
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract bounded handoff digest for Antigravity sessions")
    parser.add_argument("conversation_id", nargs="?", help="Antigravity conversation UUID or transcript path")
    parser.add_argument("--list", action="store_true", help="List recent Antigravity conversations")
    parser.add_argument("--limit", type=int, default=15, help="Max items when listing")
    parser.add_argument("--last-responses", type=int, default=3, help="Trailing model responses to include")
    parser.add_argument("--max-chars", type=int, default=8000, help="Max output characters")
    parser.add_argument("--cwd", help="Optional project directory to include live git status")
    parser.add_argument("--json", action="store_true", help="Output structured JSON instead of Markdown")
    args = parser.parse_args(argv)

    if args.list:
        items = list_antigravity_conversations(limit=args.limit)
        if args.json:
            sys.stdout.buffer.write((json.dumps(items, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        else:
            for it in items:
                line = f"{it['conversation_id']} | {it['flavor']} | {it['created_at']} | {it['first_prompt']}\n"
                sys.stdout.buffer.write(line.encode("utf-8"))
        return 0

    if not args.conversation_id:
        parser.error("Provide <conversation_id> or pass --list")

    tpath, flavor = resolve_antigravity_transcript(args.conversation_id)
    digest = summarize_transcript(
        tpath,
        flavor=flavor,
        last_responses=args.last_responses,
        max_chars=args.max_chars,
    )
    git_block = _git_snapshot(Path(args.cwd)) if args.cwd else ""

    if args.json:
        if git_block:
            digest["git_status"] = git_block
        sys.stdout.buffer.write((json.dumps(digest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    else:
        out = digest["markdown"] + ("\n" + git_block if git_block else "") + "\n"
        sys.stdout.buffer.write(out.encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

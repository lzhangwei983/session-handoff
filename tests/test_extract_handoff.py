"""Unit tests for Antigravity Desktop/IDE/CLI bounded handoff extractor."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from extract_handoff import (  # noqa: E402
    list_antigravity_conversations,
    resolve_antigravity_transcript,
    summarize_transcript,
)


class TestExtractHandoff(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_home = Path(tempfile.mkdtemp(prefix="test_session_handoff_"))
        self.conv_id = "11111111-2222-3333-4444-555555555555"
        logs_dir = (
            self.tmp_home
            / ".gemini"
            / "antigravity"
            / "brain"
            / self.conv_id
            / ".system_generated"
            / "logs"
        )
        logs_dir.mkdir(parents=True, exist_ok=True)
        self.tpath = logs_dir / "transcript.jsonl"
        rows = [
            {
                "step_index": 0,
                "type": "USER_INPUT",
                "status": "DONE",
                "created_at": "2026-11-19T10:00:00Z",
                "content": "<USER_REQUEST>\nBuild module X\n</USER_REQUEST>\n<ADDITIONAL_METADATA>\nignore\n</ADDITIONAL_METADATA>",
            },
            {
                "step_index": 1,
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "created_at": "2026-11-19T10:01:00Z",
                "content": "Implemented core parser.",
                "tool_calls": [
                    {"name": "write_file", "arguments": {"Path": "src/app.py"}},
                    {"name": "run_command", "arguments": {"toolSummary": "Run unit tests"}},
                ],
            },
            {
                "step_index": 2,
                "type": "ERROR_MESSAGE",
                "status": "DONE",
                "created_at": "2026-11-19T10:02:00Z",
                "error": "UNAVAILABLE (code 503): No capacity",
            },
        ]
        self.tpath.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    def tearDown(self) -> None:
        if self.tmp_home.exists():
            shutil.rmtree(self.tmp_home, ignore_errors=True)

    def test_resolve_desktop_flavor_and_summarize(self) -> None:
        resolved, flavor = resolve_antigravity_transcript(self.conv_id, home_dir=self.tmp_home)
        self.assertEqual(flavor, "antigravity")
        self.assertEqual(resolved, self.tpath)

        digest = summarize_transcript(resolved, flavor=flavor)
        self.assertEqual(digest["user_prompts"][0]["text"], "Build module X")
        self.assertEqual(digest["modified_files"], ["src/app.py"])
        self.assertEqual(digest["recent_commands"], ["Run unit tests"])
        self.assertIn("503", digest["errors"][0])
        self.assertIn("Build module X", digest["markdown"])

    def test_list_antigravity_conversations(self) -> None:
        items = list_antigravity_conversations(home_dir=self.tmp_home)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["conversation_id"], self.conv_id)
        self.assertEqual(items[0]["flavor"], "antigravity")
        self.assertEqual(items[0]["first_prompt"], "Build module X")

    def test_recovery_trail_and_user_followup(self) -> None:
        conv2 = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        logs_dir = (
            self.tmp_home / ".gemini" / "antigravity" / "brain" / conv2 / ".system_generated" / "logs"
        )
        logs_dir.mkdir(parents=True, exist_ok=True)
        tp = logs_dir / "transcript.jsonl"
        rows = [
            {
                "step_index": 0,
                "type": "USER_INPUT",
                "status": "DONE",
                "created_at": "2026-11-22T01:00:00Z",
                "content": "<USER_REQUEST>\nFix build script\n</USER_REQUEST>",
            },
            {
                "step_index": 1,
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "created_at": "2026-11-22T01:01:00Z",
                "content": "",
                "tool_calls": [{"name": "run_command", "arguments": {"toolSummary": "Run old pytest"}}],
            },
            {
                "step_index": 2,
                "type": "GENERIC",
                "status": "DONE",
                "created_at": "2026-11-22T01:01:05Z",
                "content": "Created At: x\nCompleted At: y\nCommand exited with code 1.\n\nModuleNotFoundError: pytest",
            },
            {
                "step_index": 3,
                "type": "PLANNER_RESPONSE",
                "status": "DONE",
                "created_at": "2026-11-22T01:02:00Z",
                "content": "Switched to stdlib unittest.",
                "tool_calls": [{"name": "run_command", "arguments": {"toolSummary": "Run unittest"}}],
            },
            {
                "step_index": 4,
                "type": "GENERIC",
                "status": "DONE",
                "created_at": "2026-11-22T01:02:05Z",
                "content": (
                    "Created At: x\nCompleted At: y\nCommand exited with code 0.\n\n"
                    "Command output:\nCommand exited with code 1. (quoted log line)"
                ),
            },
            {
                "step_index": 5,
                "type": "USER_INPUT",
                "status": "DONE",
                "created_at": "2026-11-22T01:03:00Z",
                "content": "<USER_REQUEST>\nDo not touch config.json\n</USER_REQUEST>",
            },
        ]
        tp.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

        digest = summarize_transcript(tp, flavor="antigravity", max_chars=8000)
        self.assertEqual(len(digest["recovery_trail"]), 1)
        trail = digest["recovery_trail"][0]
        self.assertEqual(trail["error_step"], "2")
        self.assertIn("Run old pytest", trail["attempted"])
        self.assertIn("ModuleNotFoundError: pytest", trail["failure"])
        self.assertIn("Switched to stdlib unittest", trail["next_action"])
        self.assertIn("follow-up/correction", digest["markdown"])
        self.assertIn("Failure & Recovery Trail", digest["markdown"])
        self.assertLessEqual(len(digest["markdown"]), 8000)

    def test_redacts_common_secret_tokens(self) -> None:
        conv3 = "99999999-8888-7777-6666-555555555555"
        logs_dir = (
            self.tmp_home / ".gemini" / "antigravity" / "brain" / conv3 / ".system_generated" / "logs"
        )
        logs_dir.mkdir(parents=True, exist_ok=True)
        tp = logs_dir / "transcript.jsonl"
        rows = [
            {
                "step_index": 0,
                "type": "USER_INPUT",
                "status": "DONE",
                "created_at": "2026-11-22T01:00:00Z",
                "content": "<USER_REQUEST>\nUse Authorization: Bearer abcdef1234567890 and sk-proj-secret1234567890\n</USER_REQUEST>",
            },
            {
                "step_index": 1,
                "type": "ERROR_MESSAGE",
                "status": "ERROR",
                "created_at": "2026-11-22T01:00:10Z",
                "error": "Auth failed for ghp_1234567890abcdef1234567890 and MY_API_KEY=supersecretvalue",
            },
        ]
        tp.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

        digest = summarize_transcript(tp, flavor="antigravity")
        joined = digest["markdown"]
        self.assertNotIn("abcdef1234567890", joined)
        self.assertNotIn("sk-proj-secret1234567890", joined)
        self.assertNotIn("ghp_1234567890abcdef1234567890", joined)
        self.assertNotIn("supersecretvalue", joined)
        self.assertIn("[REDACTED_TOKEN]", joined)
        self.assertIn("[REDACTED_API_KEY]", joined)
        self.assertIn("[REDACTED]", joined)

    def test_scripts_are_pure_ascii(self) -> None:
        for fp in (ROOT / "scripts").glob("*.py"):
            raw = fp.read_bytes()
            self.assertFalse(any(b >= 128 for b in raw), f"Non-ASCII in {fp}")


if __name__ == "__main__":
    unittest.main()

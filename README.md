# session-handoff

Lightweight, zero-intrusion skill and transcript extractor for **cross-conversation & cross-agent task continuation** — designed to hand off interrupted, quota-limited, or multi-model coding sessions without dumping multi-megabyte conversation logs or losing error-recovery trails.

面向跨对话、跨模型、跨客户端（Antigravity / Codex / Claude Code / OpenCode / Cursor / Gemini CLI 等）的轻量级防偏离任务接力技能：不让新 Agent 硬啃几 MB 历史全文，只提纯关键推进现场与排坑轨迹，同时通过低打扰确认机制避免日常杂事污染长期记忆。

---

## Why This Exists

When switching windows or agents mid-task (e.g., quota exhausted, context full, or handing off from one model to another):
- **Reading raw transcripts blows up context** and burns tokens.
- **Reading only the last 1–3 messages causes goal drift**, because the next model misses earlier user corrections and failed attempts (what was already tried and ruled out).
- **Heavy background memory daemons pollute long-term memory** with one-off troubleshooting noise.

`session-handoff` solves this with three minimal, composable layers:

1. **Bounded Context Recovery (`scripts/extract_handoff.py` + `catchup`)**
   - Stream-parses local Antigravity (`Desktop / IDE / CLI`) `transcript.jsonl` logs into a bounded `<= 8000` char digest.
   - Preserves **all user goals & mid-session follow-up corrections**.
   - Builds a **Failure & Recovery Trail** (pairing non-zero command/tool failures with the immediate next recovery action — without false-triggering on quoted log text).
   - **Privacy-first redaction**: automatically scrubs common API keys, Bearer tokens, and `*_KEY`/`*_TOKEN` patterns from extracted snippets.
   - Zero external Python dependencies (pure Python 3 standard library).
2. **Anti-Drift Task Graph (`beads` / `bd`)**
   - Uses `.beads/` stealth tracking only inside long-term multi-session projects (`bd ready` + `bd memories` for low-token resume).
3. **Low-Noise Workflow Gate & Clean SOP Retirement**
   - **One-off / casual tasks**: zero tracking, zero memory writes.
   - **No mid-task distraction**: agents never pause mid-task to audit workflow docs.
   - **End-of-reply confirmation**: only after a genuinely reusable procedure or major pitfall is verified in a long-term project, ask once at the end of the reply before saving.
   - **Clean retirement**: rejecting an SOP updates/removes the local rule and retires any synced external long-term memory simultaneously.

---

## Repository Structure

```text
session-handoff/
├── SKILL.md                     # Cross-agent skill specification
├── scripts/
│   └── extract_handoff.py       # Pure-stdlib bounded transcript extractor (with secret redaction)
├── tests/
│   └── test_extract_handoff.py  # Offline unit tests
├── LICENSE                      # MIT License
└── README.md
```

---

## Quick Start

### 1. Install as an Agent Skill
Clone the repository and link/copy it into your agent's skills directory (for example via symlink or Windows Junction):

```powershell
# Example on Windows (PowerShell)
git clone https://github.com/lzhangwei983/session-handoff.git D:\Tools\session-handoff
New-Item -ItemType Junction -Path "$env:USERPROFILE\.codex\skills\session-handoff" -Target "D:\Tools\session-handoff"
```

```bash
# Example on macOS / Linux
git clone https://github.com/lzhangwei983/session-handoff.git ~/Tools/session-handoff
ln -s ~/Tools/session-handoff ~/.codex/skills/session-handoff
```

Optional companion CLI tools (expected on `PATH` when used):
- [`wilbeibi/catchup`](https://github.com/wilbeibi/catchup) — transcript recovery across Codex, Claude Code, Cursor, OpenCode, DeepSeek, etc.
- [`gastownhall/beads`](https://github.com/gastownhall/beads) — lightweight dependency task graph (`bd`) for long-term projects.

### 2. Run the Extractor Directly

```bash
# List recent Antigravity sessions
python scripts/extract_handoff.py --list

# Extract a bounded handoff digest (<= 8000 chars) with live git status
python scripts/extract_handoff.py <conversation-id> --cwd /path/to/project

# Output structured JSON
python scripts/extract_handoff.py <conversation-id> --json
```

### 3. Run Unit Tests

```bash
python -m unittest discover -s tests -v
```

---

## Privacy & Safety Design

- **100% local & offline**: `extract_handoff.py` reads local transcripts on disk and makes zero network requests.
- **Built-in secret redaction**: scrubs `sk-...`, `ghp_/gho_/ghu_/ghs_/ghr_...`, `AIza...`, `AKIA...`, `Bearer ...`, and `*_API_KEY`/`*_TOKEN`/`*_SECRET`/`*_PASSWORD`/`*_COOKIE` assignments before output.
- **Pure ASCII source**: `scripts/extract_handoff.py` contains pure ASCII characters only for predictable cross-platform terminal behavior.
- **Silent Windows execution**: uses `CREATE_NO_WINDOW` / `STARTF_USESHOWWINDOW` when checking `git status`.

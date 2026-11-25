---
name: session-handoff
description: Cross-conversation and cross-model task continuation workflow combining bounded transcript extraction (with failure-and-recovery trails), catchup, and beads (bd dependency task graph). Use when resuming an interrupted, crashed, or quota-limited conversation, handing off work between models or coding agents (Antigravity, Codex, Claude Code, OpenCode, Cursor, Gemini CLI, DeepSeek), or preventing goal drift across sessions.
---

# Session Handoff & Anti-Drift Continuation (`beads` + `catchup`)

Use this lightweight workflow whenever continuing an unfinished task across conversations, models, or coding agents without re-reading entire raw transcripts.

## Layer 1: Recover What the Previous Session Did (Context Recovery)

### A. Resuming an Antigravity Session by Conversation ID
Do **NOT** call `read_file` on raw multi-megabyte `transcript.jsonl` files. Run the bounded extractor bundled in this skill directory (`<skill-dir>/scripts/extract_handoff.py`):

```powershell
python <skill-dir>/scripts/extract_handoff.py <conversation-id> --cwd <project-dir>
```

What it searches automatically under `~/.gemini/`:
1. `~/.gemini/antigravity/brain/<id>/.system_generated/logs/transcript.jsonl` (Antigravity Desktop)
2. `~/.gemini/antigravity-ide/brain/<id>/.system_generated/logs/transcript.jsonl` (Antigravity IDE)
3. `~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/transcript.jsonl` (Antigravity CLI)

Optional flags:
- `--list`: List recent Antigravity Desktop/IDE/CLI conversations with first prompt & timestamp.
- `--last-responses 3`: Number of trailing model prose responses to include (default `3`).
- `--max-chars 8000`: Hard cap on output length so context never blows up.

Note: `extract_handoff.py` preserves follow-up user corrections, builds a compact `Failure & Recovery Trail` (pairing failed commands/tools with the immediate next recovery action), and redacts common secret/token patterns before emitting the digest.

### B. Resuming Codex / Claude / Cursor / OpenCode / DeepSeek / CLI Sessions
Use `catchup` (must be available on `PATH`, e.g., `wilbeibi/catchup`):

```powershell
# List recent sessions across supported agents in current dir (or --all-dirs)
catchup --list
catchup --all-dirs -q "<keyword>"

# Read clean handoff digest including failed tool calls (--agent)
catchup codex --agent --last 10
catchup claude --agent --since-compact
catchup <agent> --id <session-id> --agent

# Hand off directly into another agent
catchup fork codex --into claude
```

Save large outputs (>128 KiB) to a scratch file in your temp directory rather than dumping them raw into chat.

## Layer 2: Lock the Task Goal & Prevent Model Drift (`beads` / `bd`)

Inside any project directory that uses `beads` (`.beads/` present), **always run before coding** (`bd ready` + `bd memories` for low-token resume once familiar with `bd`, or `bd prime` on initial setup):

```powershell
bd ready
bd memories
# Or full workflow guide when needed: bd prime
```

### Standard Continuation Loop
1. **Claim / Inspect**: `bd show <id>` then `bd update <id> --claim`.
2. **Preserve Decisions & Guardrails**: Read `bd memories` and respect settled design choices and constraints recorded there.
3. **Update / Close at Verified Milestones**:
   - Close finished items: `bd close <id> --reason "Verified ..."`
   - Add unfinished handoff notes: `bd update <id> --notes "Next: ...; Blocker: ..."`
   - Persist durable repo rules: `bd remember "rule or constraint"`
4. **New Multi-Session Project Setup** (stealth mode keeps `.git` clean):
   ```powershell
   bd init --stealth --skip-agents --skip-hooks --non-interactive
   ```

## Clean Handover Checklist (When Wrapping Up a Session)
1. Verify current workspace state (`git status --short` and test suite results — never claim unrun checks).
2. Update `bd` issues (`bd close` / `bd update --notes` / `bd remember`).
3. Give the user a crisp summary of: **What was verified**, **What remains open**, and **Exact next command/id** to resume in the next window.

## Layer 3: Low-Noise Workflow Confirmation & Clean SOP Retirement
1. **Ignore One-Off / Miscellaneous Tasks**: Never write checkpoints, `beads`, or long-term workflow memories for casual Q&A, one-off system troubleshooting, or unrelated scratch tasks.
2. **No Mid-Task Workflow Audits**: While actively solving a task, do NOT spend extra turns inspecting existing workflows or external memory stores just to compare rules (prevents token waste and goal drift).
3. **End-of-Reply Confirmation (Long-Term Projects Only)**: Only inside an ongoing/long-term project (e.g., `.beads/` or persistent repo) and ONLY after a reusable procedure, major pitfall, or durable rule is genuinely verified passing, append one short line at the very end of your final reply asking the user whether to save it into the project workflow or long-term memory. Persist only after explicit confirmation.
4. **Synchronized SOP Retirement**: When the user rejects or abolishes an SOP, update/remove the local rule (`bd forget`, `SKILL.md`, `AGENTS.md`, or `git checkout`) **and** retire/supersede any corresponding entry in your external long-term memory store simultaneously so stale rules never conflict.

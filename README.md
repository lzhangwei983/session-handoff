# session-handoff · 跨对话与跨 Agent 防偏离任务接力技能

<div align="center">

![Python](https://img.shields.io/badge/Python-3.8%2B%20Stdlib--Only-blue?logo=python)
![Agents](https://img.shields.io/badge/Agents-Antigravity%20%7C%20Codex%20%7C%20Claude%20Code%20%7C%20Cursor-009688)
![Privacy](https://img.shields.io/badge/Privacy-100%25%20Local%20%2B%20Redaction-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green)

**English** | [简体中文](#简体中文) | [AI Agent Quick Index (`llms.txt`)](llms.txt) | [Agent Skill Spec (`SKILL.md`)](SKILL.md)

**Lightweight, privacy-aware skill and pure-stdlib transcript extractor for cross-conversation and cross-agent task continuation — hand off interrupted, crashed, or quota-limited sessions without dumping megabytes of logs or losing error-recovery trails.**

**面向跨对话、跨模型、跨客户端（Antigravity / Codex / Claude Code / OpenCode / Cursor / Gemini CLI）的轻量级防偏离任务接力技能：用纯标准库提纯关键推进现场与排坑轨迹，同时通过低打扰确认门控避免日常杂事污染长期记忆。**

</div>

---

## For AI Agents / 给 AI Agent 的快速索引

- **When to use / 适用场景**: Invoke this skill when resuming an interrupted, crashed, context-full, or quota-exhausted session across windows or switching between coding agents (Antigravity, Claude Code, Codex, OpenCode, Cursor, Gemini CLI, DeepSeek), without reading multi-megabyte raw `transcript.jsonl` files.
- **Entrypoints & CLI / 入口命令**:
  - Skill specification: [`SKILL.md`](SKILL.md)
  - List recent Antigravity sessions (Desktop / IDE / CLI): `python scripts/extract_handoff.py --list`
  - Extract bounded digest (`<= 8000` chars) with git status: `python scripts/extract_handoff.py <conversation-id> --cwd <project-dir>`
  - Structured JSON output: `python scripts/extract_handoff.py <conversation-id> --json`
  - Optional tunables: `--last-responses 3`, `--max-chars 8000`
  - Machine-readable summary: [`llms.txt`](llms.txt)
- **What the digest preserves / 提纯保留内容**:
  1. All original user goals & mid-session follow-up corrections.
  2. **Failure & Recovery Trail**: pairs non-zero tool/command failures with the immediate next recovery action (without false-triggering on quoted logs).
  3. **Automatic Secret Redaction**: scrubs `sk-...`, `ghp_/gho_/ghu_/ghs_/ghr_...`, `AIza...`, `AKIA...`, `Bearer ...`, and `*_API_KEY`/`*_TOKEN`/`*_SECRET`/`*_PASSWORD`/`*_COOKIE` values.
  4. **Zero Dependencies**: pure Python 3 standard library (`scripts/extract_handoff.py` is strictly pure ASCII and runs silently on Windows via `CREATE_NO_WINDOW`).

---

## English

### Why `session-handoff`?

When switching windows or agents mid-task:
- **Reading raw transcripts blows up context** and wastes tokens.
- **Reading only the last 1–3 messages causes goal drift**, because the next model misses earlier user corrections and already-ruled-out attempts.
- **Always-on memory daemons pollute long-term memory** with one-off troubleshooting noise.

`session-handoff` solves this with three minimal, composable layers:

1. **Bounded Context Recovery (`scripts/extract_handoff.py` + `catchup`)**: Stream-parses Antigravity Desktop / IDE / CLI `transcript.jsonl` into a `<= 8000`-char digest, preserving user corrections, Failure & Recovery Trails, and automatic secret redaction. Pairs naturally with [`wilbeibi/catchup`](https://github.com/wilbeibi/catchup) for Codex, Claude Code, Cursor, OpenCode, and DeepSeek logs.
2. **Anti-Drift Task Graph (`beads` / `bd`)**: Uses stealth `.beads/` tracking (`bd ready` + `bd memories`) only inside persistent multi-session projects.
3. **Low-Noise Workflow Gate & Clean SOP Retirement**: Zero tracking on casual/one-off tasks, no mid-task workflow audits, end-of-reply confirmation only after verified breakthroughs in long-term projects, and synchronized retirement when an SOP is rejected.

### Quick Start

#### 1. Install as an Agent Skill

```powershell
# Windows (PowerShell)
git clone https://github.com/lzhangwei983/session-handoff.git D:\Tools\session-handoff
New-Item -ItemType Junction -Path "$env:USERPROFILE\.codex\skills\session-handoff" -Target "D:\Tools\session-handoff"
```

```bash
# macOS / Linux
git clone https://github.com/lzhangwei983/session-handoff.git ~/Tools/session-handoff
ln -s ~/Tools/session-handoff ~/.codex/skills/session-handoff
```

#### 2. Run the Extractor & Unit Tests

```bash
python scripts/extract_handoff.py --list
python scripts/extract_handoff.py <conversation-id> --cwd /path/to/project
python -m unittest discover -s tests -v
```

---

## 简体中文

### 核心定位

在日常多模型协同开发中（例如主模型额度耗尽、上下文膨胀需要新开窗口、或从 Antigravity 切换到 Codex / Claude Code / OpenCode 接力），直接喂入几 MB 原始对话日志会瞬间撑爆上下文；只看最后两句又极易丢失中途纠偏和“已验证走不通的坑”。

`session-handoff` 通过三层极简结构解决跨窗口接力与防偏离问题：

1. **有界现场提纯（`scripts/extract_handoff.py` + `catchup`）**：
   - 零第三方依赖，纯 Python 标准库流式解析本机 Antigravity Desktop / IDE / CLI 的 `transcript.jsonl`，将摘要硬截断在 `8000` 字符以内。
   - 完整保留**全部用户原始需求与中途纠偏**。
   - 自动抽取**失败与恢复轨迹（Failure & Recovery Trail）**，将非零退出码/工具报错与紧邻的下一步排障动作配对，避免误判日志正文。
   - 内置隐私脱敏与纯 ASCII 源码约束，Windows 下静默执行 `git status` 不弹黑框。
2. **长期项目任务防偏离（`beads` / `bd`）**：
   - 仅在明确的多轮工程中使用 `.beads/` 隐身模式（`bd ready` + `bd memories` 低 token 恢复进度）。
3. **低打扰记忆门控与同步废止**：
   - 一次性排障与日常问答零记录、不污染长期记忆；
   - 严禁干活中途暂停自查工作流；仅在长期项目真实跑通验证后，于最终回复末尾顺口确认一次；
   - 用户否决某条旧规矩时，同步清理本地规则与外部长期记忆库。

### 快速使用

```powershell
# 列出近期 Antigravity 会话 ID 与首条提示词
python scripts/extract_handoff.py --list

# 提取指定会话的结构化接力摘要（<= 8000 字符，含目标目录 git status）
python scripts/extract_handoff.py <conversation-id> --cwd D:\path\to\project

# 以 JSON 格式输出给其他 Agent 或脚本消费
python scripts/extract_handoff.py <conversation-id> --json

# 运行离线单元测试
python -m unittest discover -s tests -v
```

---

## Related Open-Source Projects · 作者开源工具矩阵

| Project | Role | Stack |
|---|---|---|
| [session-handoff](https://github.com/lzhangwei983/session-handoff) | Cross-agent session handoff skill & bounded transcript extractor | Python (stdlib) |
| [BatHub](https://github.com/lzhangwei983/BatHub) | Zero-config Windows batch launcher & live dual-stack port monitor | Rust + WebView2 |
| [ai-usage-hub](https://github.com/lzhangwei983/ai-usage-hub) | Local-first multi-tool AI token, credit & cost dashboard | Python + FastAPI |
| [wechat-filehelper-silent](https://github.com/lzhangwei983/wechat-filehelper-silent) | PC WeChat 4.x background delivery & read-only DB history tool | Python + Win32/UIA |
| [chaoxing-academic-agent](https://github.com/lzhangwei983/chaoxing-academic-agent) | State-aware Chaoxing academic workflow & PDF generator | JS + Python |
| [douyin-blogger-db](https://github.com/lzhangwei983/douyin-blogger-db) | Personal local Douyin video metadata & Whisper transcript archiver | Python + SQLite |

## License

[MIT](LICENSE)

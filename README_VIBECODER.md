# ✨ VibeCoder • Autonomous Self-Improving Coding System

An autonomous, multi-engine AI coding architecture running inside GitHub Codespaces with a **Telegram Control Center UI**, **Self-Improvement & Meta-Learning Engine**, **Claude Code-Inspired Surgical Patcher**, **Context Compactor**, and automated **Zero-Loss Transport Migration**.

---

## 🧠 What Makes VibeCoder Self-Improving?

Inspired by modern frontier agent research, Claude Code architecture, and SWE-agent self-repair loops, VibeCoder does not just execute prompts—**it learns from its mistakes and gets smarter with every single task**:

```
 ┌──────────────────────────────────────────────────────────────┐
 │                     USER VIBE PROMPT                         │
 └──────────────────────────────┬───────────────────────────────┘
                                │
                                ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 🧠 EXPERIENCE MEMORY RECALL (Dynamic Guidelines Injection)    │
 │ - Queries persistent learned rules for relevant gotchas      │
 │ - Injects project patterns & error-avoidance rules into LLM  │
 └──────────────────────────────┬───────────────────────────────┘
                                │
                                ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 🤖 MULTI-ENGINE REASONING & DIFF SURGERY                     │
 │ - Gemini 3.8 Flash High (1M Context) / Copilot / Aider       │
 │ - Minimal Invasiveness Principle (surgical line patching)    │
 └──────────────────────────────┬───────────────────────────────┘
                                │
                                ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 🛡️ AST SYNTAX GUARD (Pre-Commit Verification)                │
 │ - Validates Python AST / JSON syntax before disk persistence │
 │ - Immediately flags broken syntax without wasting test time  │
 └──────────────────────────────┬───────────────────────────────┘
                                │
                                ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 🧪 AUTOMATED TEST & VERIFICATION                             │
 │ - Runs pytest / npm test / test runner                       │
 └──────────────────────────────┬───────────────────────────────┘
                                │
           ┌────────────────────┴────────────────────┐
           ▼                                         ▼
      [Tests Pass]                             [Tests Fail]
           │                                         │
           │                                         ▼
           │                    ┌─────────────────────────────────────────┐
           │                    │ ⚡ CONTEXT COMPACTOR (Sub-frame Pruner)  │
           │                    │ - Prunes external site-packages frames  │
           │                    │ - Isolates root cause (saves ~70% token)│
           │                    └────────────────────┬────────────────────┘
           │                                         │
           │                                         ▼
           │                    ┌─────────────────────────────────────────┐
           │                    │ 🩹 AUTONOMOUS SELF-HEALING REPAIR LOOP  │
           │                    │ - Formulates surgical patch prompt      │
           │                    │ - Loops up to max_iterations            │
           │                    └────────────────────┬────────────────────┘
           │                                         │ (Self-Healed)
           └────────────────────┬────────────────────┘
                                │
                                ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 🔍 SELF-REFLECTOR & RULE SYNTHESIZER                         │
 │ - Analyzes error ➔ fix trajectory                            │
 │ - Distills root causes into persistent Lesson rules          │
 │ - Updates Confidence score and stores in Experience Memory   │
 └──────────────────────────────┬───────────────────────────────┘
                                │
                                ▼
 ┌──────────────────────────────────────────────────────────────┐
 │ 🧬 SELF-EVOLVER (Autonomous Benchmark Suite)                 │
 │ - Benchmarks patch accuracy, syntax resilience & compaction  │
 │ - Auto-tunes prompt directives and evolutive checkpoints     │
 └──────────────────────────────────────────────────────────────┘
```

---

## 🚀 Key Highlights & Architectural Pillars

### 1. 🧠 Dynamic Experience Memory (`ExperienceMemory`)
- Maintains persistent lessons in `.vibecoder/memory/lessons.json` (per project) and `~/.vibecoder/memory/global_lessons.json`.
- Keyword & category relevance scoring: matches prompt keywords against learned triggers.
- Injects high-priority guardrails directly into the prompt context (`🧠 VIBECODER DYNAMIC EXPERIENCE GUARDRAILS`).
- Reinforces confidence (+0.05) on successful task runs and recalibrates down (-0.08) on regressions.

### 2. 🩹 Claude Code-Grade Surgical Patcher (`SurgicalPatcher`)
- **Minimal Invasiveness Principle**: Never rewrites entire files from scratch unless creating brand-new files.
- **Multi-Mode Block Matching**:
  1. *Exact match*
  2. *Normalized whitespace / line-ending match* (CRLF/LF tolerance)
  3. *Fuzzy sequence alignment* (Levenshtein ratio > 0.85)
- **Pre-Commit AST Guard**: Checks Python AST syntax (`ast.parse`) before persisting code.

### 3. ⚡ Sub-Frame Context Compactor (`ContextCompactor`)
- Strips noisy terminal ANSI codes and irrelevant test runner frames (`_pytest/runner.py`, standard library frames).
- Keeps the exact failing file, line, and terminating assertion.
- Saves up to **70% of prompt tokens**, keeping conversations lean and fast.

### 4. 🧬 Autonomous Self-Evolver (`SelfEvolver`)
- Built-in synthetic benchmark suite:
  - Surgical fuzzy patching accuracy
  - AST syntax pre-commit guard
  - Traceback compaction efficiency
  - Dynamic memory recall precision
  - Root cause rule synthesis
- Run on demand via Telegram (`🧬 Run Self-Evolver`) or CLI (`/evolve`).

---

## 📱 Telegram Control Center UI

```text
✨ 𝗩𝗜𝗕𝗘 𝗖𝗢𝗗𝗘𝗥 • 𝗔𝘂𝘁𝗼𝗻𝗼𝗺𝗼𝘂𝘀 𝗦𝘁𝘂𝗱𝗶𝗼
─────────────────────────────
📂 Active Project: demo_app
🌿 Git Branch: main 🟢
📊 Worktree: Branch 'main' is clean.
📁 Files: 6 files in project
🤖 AI Engine: Auto Vibe (Gemini 3.8 Flash High)
🛰 Codespace: Online 🟢
─────────────────────────────
💡 Send any message or prompt to vibe code autonomously!
Tap buttons below to switch projects, engines, or git actions.
```

### Dashboard Menu:
- `[ 🚀 Vibe Coding ]` `[ 🤖 Switch Engine ]`
- `[ 📂 Projects ]` `[ ➕ New Project ]`
- `[ 🌐 Host & Tunnels ]` `[ 🤖 Run & Supervise Bots ]`
- `[ 📊 Git & Diff ]` `[ 🧪 Run Tests ]`
- `[ 💻 Shell Runner ]` `[ 📦 Backup & Migrate ]`
- `[ 🧠 Self-Improvement ]` `[ 📊 Credits & Usage ]`
- `[ 🔐 Auth & Accounts ]` `[ ⏹ Stop Controls ]`

### Self-Improvement Menu:
- `[ 📜 View Learned Rules ]`: Browse all stored guidelines and confidence levels.
- `[ 🧬 Run Self-Evolver ]`: Execute autonomous benchmarks to score reasoning.
- `[ ➕ Add Custom Rule ]`: Add custom team or repo rules.
- `[ 🧹 Optimize Memory ]`: Prune stale or low-confidence lessons.

---

## 💻 Terminal CLI Mode

Run VibeCoder directly in your terminal:
```bash
python3 -m vibecoder.cli
# or
./run_vibecoder.sh --cli
```

### CLI Commands:
- `/memory` - Inspect learned memory rules, confidence, and success rate
- `/evolve` - Run autonomous synthetic self-evolution benchmark
- `/engine <name>` - Switch AI engine (`antigravity`, `copilot`, `aider`, `ensemble`)
- `/project <name>` - Switch active project
- `/new <name> [tmpl]` - Scaffold new project (FastAPI, CLI, Node, Web)
- `/diff` - View current Git diff
- `/test` - Run automated test runner
- `<any prompt>` - Autonomous vibe coding with self-healing!

---

## ⚡ Quick Start

### 1. Configure Bot Token
```bash
./set_vibe_token.sh <YOUR_TELEGRAM_BOT_TOKEN> [YOUR_OWNER_ID]
```

### 2. Launch VibeCoder
```bash
# Foreground
./run_vibecoder.sh

# Background Daemon
./run_vibecoder.sh --daemon

# Stream Logs
./run_vibecoder.sh --logs

# Stop Daemon
./run_vibecoder.sh --stop
```

### 3. Run Automated Tests
```bash
python3 -m pytest -v vibecoder/tests/test_all.py
```
*(30 automated unit & integration tests covering self-improvement, patcher, compactor, evolver, tunnels, supervisor, and UI).*

---

## 📦 Codespace Transport & Zero-Loss Migration

When your Codespace credits run out:
1. In Telegram, tap `📦 Backup & Migrate` ➔ `📤 Send Backup File to Chat`, or run:
   ```bash
   ./transport.sh backup
   ```
2. In your **NEW CODESPACE**, restore in one step:
   ```bash
   bash transport.sh restore /path/to/vibecoder_backup_latest.tar.gz
   ```
   Or restore from URL / GitHub. All projects, memory rules, and tokens are preserved!

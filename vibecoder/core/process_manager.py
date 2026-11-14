"""
Continuous Background Bot & Process Supervisor for VibeCoder.
Supervises Python bots and background services 24/7 with crash self-healing,
interactive configuration collection, and log streaming.
"""

import asyncio
import json
import logging
import os
import re
import signal
import subprocess
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Callable

from vibecoder.config import WORKSPACE_ROOT

logger = logging.getLogger("ProcessManager")

MANAGED_BOTS_FILE = WORKSPACE_ROOT / "storage" / "vibecoder" / "managed_bots.json"
LOGS_DIR = WORKSPACE_ROOT / "storage" / "vibecoder" / "logs"

KNOWN_IGNORABLE_VARS = {
    "PATH", "PYTHONPATH", "HOME", "USER", "SHELL", "PWD", "LANG", "LC_ALL",
    "TERM", "HOSTNAME", "SHLVL", "EDITOR", "VIRTUAL_ENV", "DEBIAN_FRONTEND"
}

@dataclass
class BotProcessInfo:
    id: str
    name: str
    project_path: str
    entrypoint: str
    pid: Optional[int] = None
    status: str = "STOPPED"  # RUNNING, RESTARTING, STOPPED, CRASHED
    restarts: int = 0
    started_at: Optional[float] = None
    stopped_by_user: bool = False
    log_file: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.started_at and self.status == "RUNNING":
            d["uptime_seconds"] = int(time.time() - self.started_at)
        else:
            d["uptime_seconds"] = 0
        return d

class ProcessManager:
    """Supervises long-running bots and processes continuously until stopped by user."""

    def __init__(self):
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        self._bots: Dict[str, BotProcessInfo] = {}
        self._running_procs: Dict[str, subprocess.Popen] = {}
        self._supervisor_task: Optional[asyncio.Task] = None
        self._on_crash_callback: Optional[Callable] = None
        self._load_state()

    def set_crash_callback(self, cb: Callable):
        """Register async callback to notify owner on crash/restart."""
        self._on_crash_callback = cb

    def _load_state(self):
        if MANAGED_BOTS_FILE.exists():
            try:
                import dataclasses
                valid_fields = {f.name for f in dataclasses.fields(BotProcessInfo)}
                data = json.loads(MANAGED_BOTS_FILE.read_text(encoding="utf-8"))
                for b_id, b_dict in data.get("bots", {}).items():
                    filtered = {k: v for k, v in b_dict.items() if k in valid_fields}
                    info = BotProcessInfo(**filtered)
                    # Verify if still running
                    if info.pid and self._is_pid_alive(info.pid):
                        info.status = "RUNNING"
                    else:
                        if not info.stopped_by_user:
                            info.status = "STOPPED"
                    self._bots[b_id] = info
            except Exception as e:
                logger.warning(f"Failed to load managed bots state: {e}")

    def _save_state(self):
        MANAGED_BOTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        try:
            payload = {
                "updated_at": time.time(),
                "bots": {b_id: b.to_dict() for b_id, b in self._bots.items()}
            }
            MANAGED_BOTS_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Failed to save managed bots state: {e}")

    @staticmethod
    def _is_pid_alive(pid: int) -> bool:
        try:
            os.kill(pid, 0)
            return True
        except (ProcessLookupError, PermissionError):
            return False

    def list_bots(self) -> List[Dict[str, Any]]:
        """Return list of all registered managed bots."""
        res = []
        for b_id, info in self._bots.items():
            if info.pid and self._is_pid_alive(info.pid):
                info.status = "RUNNING"
            elif info.status == "RUNNING":
                info.status = "CRASHED" if not info.stopped_by_user else "STOPPED"
            res.append(info.to_dict())
        self._save_state()
        return res

    def get_bot(self, bot_id: str) -> Optional[BotProcessInfo]:
        return self._bots.get(bot_id)

    def detect_entrypoints(self, project_path: str) -> List[str]:
        """Detect candidate bot scripts or runnable Python files in project."""
        p = Path(project_path).resolve()
        candidates = []
        priority_names = ["bot.py", "main.py", "run.py", "app.py", "server.py", "worker.py"]
        for name in priority_names:
            if (p / name).exists():
                candidates.append(name)

        # Check top-level .py files
        for f in p.glob("*.py"):
            if f.name not in candidates and not f.name.startswith("test_"):
                candidates.append(f.name)

        return candidates

    def read_env_vars(self, project_path: str) -> Dict[str, str]:
        """Read variables currently configured in project's .env file."""
        p = Path(project_path).resolve()
        env_file = p / ".env"
        env_dict = {}
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("'\"")
                    env_dict[k] = v
        return env_dict

    def detect_required_configs(self, project_path: str, entrypoint: str) -> List[str]:
        """Scan project scripts and sample files to find required missing config variables."""
        p = Path(project_path).resolve()
        found_vars = set()

        # 1. Check .env.example / sample.env
        sample_files = [p / ".env.example", p / "sample.env", p / "config.sample.env", p / ".env.sample"]
        for sf in sample_files:
            if sf.exists():
                for line in sf.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k = line.split("=", 1)[0].strip()
                        if k and k not in KNOWN_IGNORABLE_VARS:
                            found_vars.add(k)

        # 2. Scan Python files for os.getenv / os.environ
        py_files = [p / entrypoint] if (p / entrypoint).exists() else list(p.glob("*.py"))
        patterns = [
            r'os\.(?:getenv|environ\.get)\(\s*["\']([A-Z0-9_]{3,})["\']',
            r'os\.environ\[\s*["\']([A-Z0-9_]{3,})["\']',
            r'config\(\s*["\']([A-Z0-9_]{3,})["\']',
            r'getenv\(\s*["\']([A-Z0-9_]{3,})["\']'
        ]

        for py_file in py_files:
            if py_file.exists() and py_file.is_file():
                try:
                    content = py_file.read_text(encoding="utf-8", errors="ignore")
                    for pat in patterns:
                        for match in re.finditer(pat, content):
                            var_name = match.group(1)
                            if var_name not in KNOWN_IGNORABLE_VARS:
                                found_vars.add(var_name)
                except Exception:
                    pass

        # Check what is already provided in .env or OS environment
        existing = self.read_env_vars(str(p))
        missing = []
        for var in sorted(found_vars):
            val = existing.get(var) or os.environ.get(var)
            if not val or val.startswith("your_") or val == "xxx":
                missing.append(var)

        return missing

    def save_config_var(self, project_path: str, key: str, value: str) -> bool:
        """Save or update environment variable into project's .env file."""
        p = Path(project_path).resolve()
        env_file = p / ".env"
        lines = []
        found = False

        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.strip().startswith(f"{key}=") or line.strip().startswith(f"{key} ="):
                    lines.append(f"{key}={value}")
                    found = True
                else:
                    lines.append(line)

        if not found:
            lines.append(f"{key}={value}")

        env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return True

    def start_bot(
        self,
        project_path: str,
        entrypoint: Optional[str] = None,
        custom_env: Optional[Dict[str, str]] = None
    ) -> Tuple[bool, str, Optional[BotProcessInfo]]:
        """Start a managed background bot. Returns (success, message, bot_info)."""
        p = Path(project_path).resolve()
        if not p.exists() or not p.is_dir():
            return False, f"Project path does not exist: {project_path}", None

        # Determine entrypoint
        target_entry = entrypoint
        if not target_entry:
            candidates = self.detect_entrypoints(str(p))
            if not candidates:
                return False, f"No runnable Python script found in {p.name}.", None
            target_entry = candidates[0]

        script_file = p / target_entry
        if not script_file.exists():
            return False, f"Script '{target_entry}' not found in {p.name}.", None

        bot_id = f"{p.name}_{target_entry.replace('.', '_')}"

        # If already running, return existing
        if bot_id in self._bots and self._bots[bot_id].status == "RUNNING":
            b = self._bots[bot_id]
            if b.pid and self._is_pid_alive(b.pid):
                return True, f"Bot '{b.name}' is already running (PID: {b.pid})", b

        # Prepare log file
        log_path = LOGS_DIR / f"{bot_id}.log"
        log_path.touch(exist_ok=True)

        # Prepare environment
        run_env = os.environ.copy()
        file_env = self.read_env_vars(str(p))
        run_env.update(file_env)
        if custom_env:
            run_env.update(custom_env)
        run_env["PYTHONUNBUFFERED"] = "1"
        run_env["PYTHONPATH"] = f"{str(p)}:{run_env.get('PYTHONPATH', '')}"

        cmd = ["python3", "-u", target_entry]

        try:
            log_handle = open(log_path, "a", encoding="utf-8")
            log_handle.write(f"\n--- [VIBECODER SUPERVISOR START] {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
            log_handle.flush()

            proc = subprocess.Popen(
                cmd,
                cwd=str(p),
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                env=run_env,
                preexec_fn=os.setsid
            )

            # Wait briefly to ensure it doesn't instantly crash
            time.sleep(1.0)
            if proc.poll() is not None:
                # Read error from log
                err_content = log_path.read_text(encoding="utf-8", errors="ignore")[-800:]
                return False, f"Process crashed on startup (Exit code: {proc.returncode}):\n{err_content}", None

            info = BotProcessInfo(
                id=bot_id,
                name=f"{p.name} ({target_entry})",
                project_path=str(p),
                entrypoint=target_entry,
                pid=proc.pid,
                status="RUNNING",
                restarts=self._bots.get(bot_id, BotProcessInfo(bot_id, "", "", "")).restarts,
                started_at=time.time(),
                stopped_by_user=False,
                log_file=str(log_path)
            )

            self._bots[bot_id] = info
            self._running_procs[bot_id] = proc
            self._save_state()

            # Ensure background supervisor is active
            self.ensure_supervisor_running()

            logger.info(f"Bot '{info.name}' started successfully with PID {proc.pid}")
            return True, f"Bot '{info.name}' is running continuously (PID: {proc.pid})!", info

        except Exception as e:
            logger.error(f"Failed to start bot {bot_id}: {e}", exc_info=True)
            return False, f"Execution failed: {str(e)}", None

    def stop_bot(self, bot_id: str) -> Tuple[bool, str]:
        """Stop a running bot permanently until user restarts it."""
        if bot_id not in self._bots:
            # Try fuzzy match
            matched = [b for b in self._bots if bot_id.lower() in b.lower()]
            if matched:
                bot_id = matched[0]
            else:
                return False, f"Bot '{bot_id}' not found."

        info = self._bots[bot_id]
        info.stopped_by_user = True
        info.status = "STOPPED"

        pid = info.pid
        if pid and self._is_pid_alive(pid):
            try:
                # Kill process group
                os.killpg(os.getpgid(pid), signal.SIGTERM)
                time.sleep(0.5)
                if self._is_pid_alive(pid):
                    os.killpg(os.getpgid(pid), signal.SIGKILL)
            except Exception as e:
                logger.warning(f"Error terminating bot PID {pid}: {e}")

        info.pid = None
        self._running_procs.pop(bot_id, None)
        self._save_state()
        return True, f"Bot '{info.name}' has been stopped."

    def restart_bot(self, bot_id: str) -> Tuple[bool, str, Optional[BotProcessInfo]]:
        """Restart a bot process."""
        self.stop_bot(bot_id)
        time.sleep(0.5)
        if bot_id in self._bots:
            info = self._bots[bot_id]
            return self.start_bot(info.project_path, info.entrypoint)
        return False, f"Bot '{bot_id}' not found.", None

    def get_logs(self, bot_id: str, lines: int = 30) -> str:
        """Fetch latest log lines for bot."""
        info = self._bots.get(bot_id)
        if not info or not Path(info.log_file).exists():
            return "No log file found."
        try:
            content = Path(info.log_file).read_text(encoding="utf-8", errors="ignore")
            line_list = content.splitlines()
            return "\n".join(line_list[-lines:]) if line_list else "Log file is currently empty."
        except Exception as e:
            return f"Error reading logs: {e}"

    def ensure_supervisor_running(self):
        """Ensure asyncio background loop is monitoring processes."""
        try:
            loop = asyncio.get_running_loop()
            if self._supervisor_task is None or self._supervisor_task.done():
                self._supervisor_task = loop.create_task(self._supervisor_loop())
        except RuntimeError:
            pass

    async def _supervisor_loop(self):
        """Continuous watchdog: restarts crashed bots unless stopped by user."""
        logger.info("ProcessManager continuous watchdog supervisor loop active.")
        while True:
            try:
                await asyncio.sleep(4.0)
                for bot_id, info in list(self._bots.items()):
                    if info.stopped_by_user:
                        continue

                    # Check process state
                    is_alive = False
                    if info.pid:
                        is_alive = self._is_pid_alive(info.pid)

                    if not is_alive and info.status == "RUNNING":
                        # Process died unexpectedly!
                        info.status = "RESTARTING"
                        info.restarts += 1
                        logger.warning(f"Watchdog detected death of bot '{info.name}'. Restarting (#{info.restarts})...")

                        # Append to log
                        if info.log_file and Path(info.log_file).exists():
                            with open(info.log_file, "a", encoding="utf-8") as lf:
                                lf.write(f"\n[WATCHDOG CRASH RECOVERY] Restart #{info.restarts} at {time.strftime('%Y-%m-%d %H:%M:%S')}\n")

                        # Relaunch
                        ok, msg, new_info = self.start_bot(info.project_path, info.entrypoint)
                        if ok:
                            logger.info(f"Bot '{info.name}' recovered and running with new PID {new_info.pid}")
                            if self._on_crash_callback:
                                try:
                                    await self._on_crash_callback(info, f"Auto-restarted after unexpected exit (#{info.restarts})")
                                except Exception:
                                    pass
                        else:
                            info.status = "CRASHED"
                            self._save_state()
                            if self._on_crash_callback:
                                try:
                                    await self._on_crash_callback(info, f"Restart failed: {msg}")
                                except Exception:
                                    pass
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in process supervisor loop: {e}", exc_info=True)
                await asyncio.sleep(5.0)

    def stop_all(self):
        """Stop all managed bots."""
        for bot_id in list(self._bots.keys()):
            self.stop_bot(bot_id)

process_manager = ProcessManager()

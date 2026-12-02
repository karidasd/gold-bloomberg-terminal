import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import psutil


class BotManager:
    """Monitors and controls user-registered trading bots (.py, .bat, .cmd, .exe)."""

    def __init__(self, config: Dict[str, Any], workspace_root: Path, registry_path: Path):
        self.workspace_root = workspace_root
        self.registry_path = registry_path
        self.cloud_demo = os.environ.get("CLOUD_DEMO", "0") == "1"
        self._own_pid = os.getpid()
        self.bots_cfg: List[Dict[str, Any]] = self._load_bots(config)

    def _load_bots(self, config: Dict[str, Any]) -> List[Dict[str, Any]]:
        if self.registry_path.exists():
            try:
                with self.registry_path.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    return data
            except Exception:
                pass
        # Fallback to config.json bots if no user registry exists yet
        return list(config.get("bots", []))

    def _save_bots(self) -> None:
        try:
            with self.registry_path.open("w", encoding="utf-8") as f:
                json.dump(self.bots_cfg, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def _resolve_path(self, raw_path: str) -> Path:
        p = Path(raw_path.strip().strip('"'))
        if p.is_absolute():
            return p
        return (self.workspace_root / p).resolve()

    def register_bot(
        self,
        name: str,
        start_path: str,
        strategy: str = "",
        match_keyword: str = "",
    ) -> Dict[str, Any]:
        clean_name = name.strip()
        clean_path = start_path.strip().strip('"')
        if not clean_name:
            return {"ok": False, "error": "Bot name is required."}
        if not clean_path:
            return {"ok": False, "error": "Path to .py / .bat / .exe is required."}

        resolved = self._resolve_path(clean_path)
        slug = re.sub(r"[^a-z0-9]+", "_", clean_name.lower()).strip("_") or "bot"
        bot_id = slug
        existing_ids = {b["id"] for b in self.bots_cfg}
        idx = 2
        while bot_id in existing_ids:
            bot_id = f"{slug}_{idx}"
            idx += 1

        kw = match_keyword.strip()
        if not kw:
            # Auto-derive match keyword from script filename
            kw = resolved.stem if resolved.stem else clean_name

        entry = {
            "id": bot_id,
            "name": clean_name[:28],
            "strategy": (strategy.strip() or "Custom Bot")[:36],
            "cwd": str(resolved.parent),
            "start_path": str(resolved),
            "match_keywords": [kw],
        }
        self.bots_cfg.append(entry)
        self._save_bots()
        return {"ok": True, "bot": entry, "message": f"Added bot '{entry['name']}'"}

    def delete_bot(self, bot_id: str) -> Dict[str, Any]:
        before = len(self.bots_cfg)
        self.bots_cfg = [b for b in self.bots_cfg if b["id"] != bot_id]
        if len(self.bots_cfg) < before:
            self._save_bots()
            return {"ok": True, "message": f"Removed bot '{bot_id}'"}
        return {"ok": False, "error": f"Bot '{bot_id}' not found"}

    def _scan_processes(self) -> List[Dict[str, Any]]:
        procs = []
        for proc in psutil.process_iter(["pid", "name", "cmdline", "create_time", "memory_info"]):
            try:
                pid = proc.info["pid"]
                if pid == self._own_pid:
                    continue
                cmdline = " ".join(proc.info.get("cmdline") or [])
                if not cmdline:
                    continue
                cl_low = cmdline.lower()
                if "gold_bloomberg_terminal" in cl_low or "backend.app:app" in cl_low:
                    continue
                procs.append(
                    {
                        "pid": pid,
                        "cmdline": cmdline,
                        "create_time": proc.info.get("create_time") or time.time(),
                        "ram_mb": round((proc.info["memory_info"].rss / (1024 * 1024)), 1)
                        if proc.info.get("memory_info")
                        else 0.0,
                    }
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return procs

    def _find_latest_log_line(self, bot_dir: Path) -> str:
        if not bot_dir.exists() or not bot_dir.is_dir():
            return ""
        log_files = sorted(bot_dir.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not log_files:
            return ""
        try:
            with log_files[0].open("rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(0, size - 600), os.SEEK_SET)
                tail = f.read().decode("utf-8", errors="ignore").strip().splitlines()
                return tail[-1][:110] if tail else ""
        except Exception:
            return ""

    def get_bots_status(self) -> Dict[str, Any]:
        procs = self._scan_processes()
        now = time.time()
        results = []
        running_count = 0

        for b in self.bots_cfg:
            keywords = [k.lower() for k in b.get("match_keywords", []) if k]
            matched = []
            for p in procs:
                cl = p["cmdline"].lower()
                if keywords and any(kw in cl for kw in keywords):
                    matched.append(p)

            is_running = len(matched) > 0
            if is_running:
                running_count += 1

            raw_start = b.get("start_path") or b.get("start_bat") or ""
            start_file = self._resolve_path(raw_start) if raw_start else None
            bot_dir = self._resolve_path(b["cwd"]) if b.get("cwd") else (start_file.parent if start_file else Path("."))
            can_start = bool(start_file and start_file.exists())

            uptime_sec = int(now - matched[0]["create_time"]) if matched else 0
            results.append(
                {
                    "id": b["id"],
                    "name": b["name"],
                    "strategy": b.get("strategy", ""),
                    "status": "RUNNING" if is_running else "STOPPED",
                    "pids": [m["pid"] for m in matched],
                    "ram_mb": round(sum(m["ram_mb"] for m in matched), 1),
                    "uptime_sec": uptime_sec,
                    "can_start": can_start,
                    "start_path": str(start_file) if start_file else "",
                    "last_log": self._find_latest_log_line(bot_dir),
                }
            )

        return {
            "running_count": running_count,
            "total_count": len(results),
            "bots": results,
            "timestamp": int(now),
        }

    def start_bot(self, bot_id: str) -> Dict[str, Any]:
        if self.cloud_demo:
            return {"ok": False, "error": "Process execution is disabled in public Cloud Demo mode. Clone locally to run your bots."}
        cfg = next((b for b in self.bots_cfg if b["id"] == bot_id), None)
        if not cfg:
            return {"ok": False, "error": f"Unknown bot id: {bot_id}"}
        raw_start = cfg.get("start_path") or cfg.get("start_bat") or ""
        if not raw_start:
            return {"ok": False, "error": f"No start file configured for {cfg['name']}"}
        target = self._resolve_path(raw_start)
        if not target.exists():
            return {"ok": False, "error": f"File not found: {target}"}

        try:
            ext = target.suffix.lower()
            if ext in (".bat", ".cmd"):
                subprocess.Popen(
                    ["cmd.exe", "/c", "start", "", str(target)],
                    cwd=str(target.parent),
                    shell=False,
                )
            elif ext == ".py":
                subprocess.Popen(
                    ["cmd.exe", "/c", "start", cfg["name"], sys.executable, str(target)],
                    cwd=str(target.parent),
                    shell=False,
                )
            else:
                subprocess.Popen([str(target)], cwd=str(target.parent), shell=False)
            return {"ok": True, "message": f"Launched {cfg['name']}"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def stop_bot(self, bot_id: str) -> Dict[str, Any]:
        status = self.get_bots_status()
        target = next((b for b in status["bots"] if b["id"] == bot_id), None)
        if not target:
            return {"ok": False, "error": f"Unknown bot id: {bot_id}"}
        killed = 0
        for pid in target["pids"]:
            try:
                p = psutil.Process(pid)
                p.terminate()
                killed += 1
            except Exception:
                pass
        return {"ok": True, "killed": killed, "message": f"Stopped {target['name']} ({killed} proc)"}

    def kill_all_bots(self) -> Dict[str, Any]:
        if self.cloud_demo:
            return {"ok": True, "killed": 0, "message": "Cloud Demo mode: local OS processes protected."}
        status = self.get_bots_status()
        killed = 0
        for b in status["bots"]:
            for pid in b["pids"]:
                try:
                    p = psutil.Process(pid)
                    p.kill()
                    killed += 1
                except Exception:
                    pass
        return {"ok": True, "killed": killed, "message": f"Emergency Kill executed ({killed} bot processes terminated)"}

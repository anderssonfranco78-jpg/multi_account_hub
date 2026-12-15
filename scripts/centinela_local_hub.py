#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Centinela Local del Multi-Account Hub (127.0.0.1:8766)
======================================================
Servidor HTTP local silencioso (cero ventanas emergentes) que sirve index.html
y expone endpoints reales para el panel Multi-Account Hub:
  GET  /api/status       -> estado del motor y última sincronización con GitHub
  POST /api/refresh      -> ejecuta `hub_engine.py refresh --all` y sube data/negocios.json
  POST /api/save         -> guarda cambios de negocios/métricas en data/negocios.json
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "negocios.json"
HOST = "127.0.0.1"
PORT = int(os.environ.get("HUB_PORT", "8766"))

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class HubRunner:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.running = False
        self.started_at: float | None = None
        self.finished_at: float | None = None
        self.exit_code: int | None = None
        self.log: List[str] = []
        self.sync: Dict[str, Any] = {"ok": None, "at": None, "message": "Sin sincronizar aún"}

    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "available": True,
                "can_edit": True,
                "running": self.running,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "exit_code": self.exit_code,
                "log": list(self.log[-80:]),
                "sync": dict(self.sync),
            }

    def trigger_refresh(self) -> bool:
        with self._lock:
            if self.running:
                return False
            self.running = True
            self.started_at = time.time()
            self.finished_at = None
            self.exit_code = None
            self.log = ["Iniciando sonda Centinela (hub_engine.py refresh --all)..."]
        threading.Thread(target=self._worker, daemon=True).start()
        return True

    def _git(self, *args: str, timeout: int = 30) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=NO_WINDOW,
        )

    def _worker(self) -> None:
        code = 1
        try:
            proc = subprocess.Popen(
                [sys.executable, "-u", str(ROOT / "hub_engine.py"), "refresh", "--all", "--probe-live"],
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=NO_WINDOW,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                with self._lock:
                    self.log.append(line.rstrip())
            code = proc.wait()
            if code == 0:
                self._sync_github("chore(centinela-pc): sincro metricas vivas [skip ci]")
        except Exception as exc:
            with self._lock:
                self.log.append(f"Error: {exc}")
        finally:
            with self._lock:
                self.running = False
                self.finished_at = time.time()
                self.exit_code = code

    def _sync_github(self, commit_msg: str) -> None:
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        try:
            self._git("add", "data/negocios.json")
            if self._git("diff", "--staged", "--quiet").returncode == 0:
                with self._lock:
                    self.sync = {"ok": True, "at": now_str, "message": "Al día en GitHub"}
                return
            self._git("commit", "-m", commit_msg)
            self._git("pull", "--rebase", "--autostash", "-X", "theirs", "origin", "master", timeout=45)
            push = self._git("push", "origin", "master", timeout=45)
            with self._lock:
                if push.returncode == 0:
                    self.sync = {"ok": True, "at": now_str, "message": "Subido a GitHub Pages"}
                else:
                    self.sync = {"ok": False, "at": now_str, "message": (push.stderr or "Error en git push").strip()[:140]}
        except Exception as exc:
            with self._lock:
                self.sync = {"ok": False, "at": now_str, "message": str(exc)[:140]}


RUNNER = HubRunner()


class HubHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, status_code: int, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Hub")
        self.end_headers()

    def do_GET(self) -> None:
        if self.path.split("?")[0] == "/api/status":
            self._send_json(200, RUNNER.status())
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = self.path.split("?")[0]
        if path == "/api/refresh":
            started = RUNNER.trigger_refresh()
            self._send_json(202 if started else 409, RUNNER.status())
            return
        if path == "/api/save":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict) or not isinstance(body.get("businesses"), list):
                    self._send_json(400, {"ok": False, "error": "Formato inválido: se requiere 'businesses'"})
                    return
                body["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                body["total_businesses"] = len(body["businesses"])
                DATA_FILE.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                threading.Thread(
                    target=RUNNER._sync_github,
                    args=("chore(hub-ui): actualizacion operativa de negocios [skip ci]",),
                    daemon=True,
                ).start()
                self._send_json(200, {"ok": True, "updated_at": body["updated_at"]})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return
        self._send_json(404, {"ok": False, "error": "Ruta no encontrada"})


def serve() -> int:
    server = ThreadingHTTPServer((HOST, PORT), HubHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(serve())

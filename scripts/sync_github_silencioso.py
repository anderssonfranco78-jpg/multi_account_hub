#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sincronizador silencioso PC <-> GitHub del Multi-Account Hub.

Se ejecuta con pythonw.exe (lanzado por wscript //B desde la Tarea Programada
"MultiAccountHub_SyncGitHub"): cero ventanas negras. Deja la carpeta local
identica a lo que el Centinela de GitHub Actions publica (data/negocios.json),
sin borrar nunca nada: si hay un choque, guarda una copia local en logs/.

Uso manual:  pythonw scripts/sync_github_silencioso.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
LOG_FILE = LOG_DIR / "sync_github.log"
BRANCH = "master"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def log(msg: str) -> None:
    LOG_DIR.mkdir(exist_ok=True)
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n"
    with LOG_FILE.open("a", encoding="utf-8") as fh:
        fh.write(line)
    # keep the log small (last ~400 lines)
    lines = LOG_FILE.read_text(encoding="utf-8").splitlines(True)
    if len(lines) > 400:
        LOG_FILE.write_text("".join(lines[-400:]), encoding="utf-8")


def git(*args: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=timeout, creationflags=NO_WINDOW,
    )


GAP_HOURS = 6


def _has_meta_token() -> bool:
    env = ROOT / ".env"
    if not env.exists():
        return False
    return any(l.strip().startswith(("META_GRAPH_ACCESS_TOKEN=", "META_TOKEN_")) and l.split("=", 1)[1].strip()
               for l in env.read_text(encoding="utf-8-sig").splitlines() if "=" in l)


def gap_fill() -> None:
    """
    Mismo programa en PC y GitHub: si el Centinela de GitHub lleva > 6 h sin actualizar
    (GitHub a veces salta corridas) y esta PC tiene el token en .env, la PC corre la misma
    sonda (YouTube + Meta Graph API) y sube data/negocios.json. Si choca, gana GitHub.
    """
    import json
    from datetime import timezone
    try:
        data = json.loads((ROOT / "data" / "negocios.json").read_text(encoding="utf-8"))
        ts = datetime.fromisoformat(str(data.get("updated_at", "")).replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        age_h = (datetime.now(timezone.utc) - ts).total_seconds() / 3600
    except Exception as exc:
        log(f"gap_fill: no pude leer updated_at ({exc!r})")
        return
    if age_h < GAP_HOURS:
        return
    if not _has_meta_token():
        log(f"gap_fill: datos con {age_h:.1f} h pero falta .env con META_GRAPH_ACCESS_TOKEN; solo espejo")
        return
    py = Path(sys.executable)
    if py.name.lower() == "pythonw.exe":
        py = py.with_name("python.exe")  # captures output; still hidden via CREATE_NO_WINDOW
    run = subprocess.run([str(py), str(ROOT / "hub_engine.py"), "refresh", "--all", "--probe-live"], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", errors="replace",
                         timeout=600, creationflags=NO_WINDOW)
    if run.returncode != 0:
        log(f"gap_fill: la sonda fallo rc={run.returncode}: {run.stdout[-200:]}")
        return
    git("add", "data/negocios.json")
    if git("diff", "--staged", "--quiet").returncode == 0:
        return
    git("commit", "-m", "chore(centinela-pc): sonda PC cubre hueco de GitHub [skip ci]")
    pull = git("pull", "--rebase", "--autostash", "origin", BRANCH)
    if pull.returncode != 0:
        # Solo se deshace el commit de la sonda y solo negocios.json: nada más de la carpeta se toca.
        git("rebase", "--abort")
        git("reset", "--mixed", "HEAD~1")
        git("checkout", "--", "data/negocios.json")
        git("pull", "--rebase", "--autostash", "origin", BRANCH)
        log("gap_fill: GitHub actualizo al mismo tiempo; se queda la version de GitHub")
        return
    push = git("push", "origin", BRANCH)
    log(f"gap_fill: datos tenian {age_h:.1f} h; PC corrio la sonda y subio (push rc={push.returncode})")


def main() -> int:
    try:
        if git("rev-parse", "--is-inside-work-tree").returncode != 0:
            log("ERROR: la carpeta no es un repositorio git")
            return 1
        fetch = git("fetch", "origin", BRANCH)
        if fetch.returncode != 0:
            log(f"Sin internet o GitHub no responde: {fetch.stderr.strip()[:200]}")
            return 1

        pull = git("pull", "--rebase", "--autostash", "origin", BRANCH)
        if pull.returncode != 0:
            # Conflicto: GitHub (Centinela) manda. Respaldo local y alineo, sin borrar nada.
            git("rebase", "--abort")
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            data = ROOT / "data" / "negocios.json"
            if data.exists():
                backup = LOG_DIR / f"negocios_local_{stamp}.json"
                LOG_DIR.mkdir(exist_ok=True)
                shutil.copy2(data, backup)
                log(f"Choque con GitHub: copia local guardada en {backup.name}")
            git("checkout", "--", "data/negocios.json")
            pull = git("pull", "--rebase", "--autostash", "origin", BRANCH)

        gap_fill()

        behind = git("rev-list", "--count", f"HEAD..origin/{BRANCH}").stdout.strip()
        ahead = git("rev-list", "--count", f"origin/{BRANCH}..HEAD").stdout.strip()
        if ahead not in ("", "0"):
            push = git("push", "origin", BRANCH)
            log(f"Commits locales subidos a GitHub: {ahead} (rc={push.returncode})")
        head = git("log", "-1", "--format=%h %ci %s").stdout.strip()
        log(f"OK pull rc={pull.returncode} | atras={behind} adelante={ahead} | HEAD {head}")
        return 0 if pull.returncode == 0 else 1
    except Exception as exc:  # never crash silently without a trace
        log(f"ERROR inesperado: {exc!r}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

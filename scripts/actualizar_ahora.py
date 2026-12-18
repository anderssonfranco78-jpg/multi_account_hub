#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Métricas EN VIVO al minuto, bajo demanda, para cualquier agente (Antigravity o Claude) sin /browser.

  python scripts/actualizar_ahora.py              # dispara el Centinela en GitHub, espera, baja y resume
  python scripts/actualizar_ahora.py --solo-resumen  # solo imprime el resumen del negocios.json local
  python scripts/actualizar_ahora.py --producto babyhalo-pro   # en vivo + último video de YT/IG/FB de ese producto
  python scripts/actualizar_ahora.py --producto babyhalo --solo-resumen   # lo mismo sin disparar GitHub

Pasos:
  1. Toma el token de GitHub ya guardado en la PC (git credential fill, sin contraseñas ni nada hardcodeado).
  2. Dispara workflow_dispatch de centinela_metricas.yml (rama master) en anderssonfranco78-jpg/multi_account_hub.
  3. Espera a que esa corrida termine en GitHub Actions.
  4. git pull --ff-only (sin ventanas en Windows) para bajar data/negocios.json.
  5. Imprime el resumen de los productos: salud, videos/vistas de hoy y acumulado por red.
El token nunca se imprime ni se guarda.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
REPO = "anderssonfranco78-jpg/multi_account_hub"
WORKFLOW = "centinela_metricas.yml"
BRANCH = "master"
API = f"https://api.github.com/repos/{REPO}"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CHANNELS = (("youtube_shorts", "YT"), ("instagram_reels", "IG"), ("facebook_reels", "FB"))
SOURCE_LABEL = {
    "youtube_rss_publico": "público", "youtube_web_publico": "público", "youtube_data_api_v3": "API YT", "meta_graph_api": "API Meta",
    "meta_og_publico": "público", "bloqueado_por_meta_sin_login": "sin token",
}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def run(cmd: List[str], **kw: Any) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=NO_WINDOW, **kw)


def github_token() -> str:
    res = run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n", timeout=30)
    for line in res.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    return ""


def api(method: str, path: str, token: str, body: Optional[dict] = None) -> tuple:
    req = urllib.request.Request(
        f"{API}/{path}", method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            return exc.code, json.loads(raw) if raw else {}
        except ValueError:
            return exc.code, {}


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def find_dispatched_run(runs: List[Dict[str, Any]], since: datetime) -> Optional[Dict[str, Any]]:
    """Newest workflow_dispatch run created at/after `since` (5 s clock tolerance)."""
    cands = [r for r in runs if r.get("event") == "workflow_dispatch"
             and parse_ts(r.get("created_at", "1970-01-01T00:00:00Z")) >= since - timedelta(seconds=5)]
    return max(cands, key=lambda r: r.get("created_at", ""), default=None)


def summarize(data: Dict[str, Any]) -> str:
    lines = [f"Multi-Account Hub · datos del {data.get('updated_at', '—')}", ""]
    head = f"{'Producto':<20}{'Salud':>7}  {'Hoy (vid/vistas)':<17}" + "".join(f"{lbl + ' vid/vistas':<24}" for _, lbl in CHANNELS)
    lines += [head, "-" * len(head)]
    tot_v = tot_w = 0
    errors = []
    for b in data.get("businesses", []):
        if b.get("status") == "archivado":
            continue
        m = b.get("metricas_resumen") or {}
        ch = b.get("cluster_canales") or {}
        cells = []
        for key, lbl in CHANNELS:
            c = ch.get(key) or {}
            src = SOURCE_LABEL.get(c.get("fuente_metricas", ""), c.get("fuente_metricas") or "—")
            if c.get("fuente_metricas") == "bloqueado_por_meta_sin_login":
                cells.append(f"{'— (' + src + ')':<24}")
            else:
                v, w = int(c.get("videos_publicados") or 0), int(c.get("reproducciones_totales") or 0)
                tot_v += v
                tot_w += w
                cells.append(f"{f'{v} / {w:,} ({src})':<24}")
            for k in ("meta_error", "meta_aviso"):
                if c.get(k):
                    errors.append(f"{b.get('nombre')} {lbl}: {c[k]}")
        name = str(b.get("nombre", b.get("id", ""))).replace("™", "")[:19]
        salud = f"{m.get('account_health_score', '—')}"
        hoy = f"{m.get('videos_hoy', 0)} / {int(m.get('vistas_hoy') or 0):,}"
        lines.append(f"{name:<20}{salud:>7}  {hoy:<17}" + "".join(cells))
    lines += ["-" * len(head), f"Acumulado total (redes con datos): {tot_v} videos · {tot_w:,} vistas"]
    if errors:
        lines += ["", "Avisos de Meta:"] + [f"  - {e}" for e in errors]
    return "\n".join(lines)


def _n(value: Any) -> str:
    return f"{int(value):,}" if isinstance(value, (int, float)) else "—"


def find_business(data: Dict[str, Any], slug: str) -> Optional[Dict[str, Any]]:
    """Exact id first, then partial id/name match (babyhalo -> babyhalo-pro)."""
    q = slug.strip().lower()
    items = data.get("businesses", [])
    for b in items:
        if str(b.get("id", "")).lower() == q:
            return b
    for b in items:
        if q and (q in str(b.get("id", "")).lower() or q in str(b.get("nombre", "")).lower()):
            return b
    return None


def product_report(b: Dict[str, Any]) -> str:
    """Last uploaded video per network (views, likes, comments) + the recent list."""
    names = {"youtube_shorts": "YouTube Shorts", "instagram_reels": "Instagram Reels", "facebook_reels": "Facebook Reels"}
    lines = [f"{b.get('nombre', b.get('id'))} · salud {(b.get('metricas_resumen') or {}).get('account_health_score', '—')}", ""]
    for key, _ in CHANNELS:
        c = (b.get("cluster_canales") or {}).get(key) or {}
        vids = c.get("videos_recientes") or []
        lines.append(f"■ {names[key]} ({c.get('handle', '')}) · seguidores {_n(c.get('seguidores'))} · "
                     f"{_n(c.get('videos_publicados'))} videos · {_n(c.get('reproducciones_totales'))} vistas")
        if c.get("fuente_metricas") == "bloqueado_por_meta_sin_login":
            lines.append("   Sin datos: falta el token de Meta en esta corrida.")
        elif not vids:
            lines.append("   Todavía no hay videos publicados en esta red.")
        else:
            u = vids[0]
            lines.append(f"   Último video ({str(u.get('fecha', ''))[:10]}): {u.get('titulo') or '(sin texto)'}")
            lines.append(f"   Vistas {_n(u.get('vistas'))} · Likes {_n(u.get('likes'))} · Comentarios {_n(u.get('comentarios'))}")
            lines.append(f"   {u.get('url', '')}")
            for com in (u.get("comentarios_texto") or [])[:3]:
                lines.append(f"     💬 {com.get('autor', '')}: {str(com.get('texto', ''))[:90]}")
            for v in vids[1:]:
                lines.append(f"   · {str(v.get('fecha', ''))[:10]}  {_n(v.get('vistas')):>7} vistas  "
                             f"{_n(v.get('likes')):>5} likes  {_n(v.get('comentarios')):>4} com.  {str(v.get('titulo') or '')[:50]}")
        for k in ("meta_error", "meta_aviso"):
            if c.get(k):
                lines.append(f"   Aviso de Meta: {c[k]}")
        lines.append("")
    return "\n".join(lines).rstrip()


def print_summary(producto: Optional[str] = None) -> int:
    data = json.loads((ROOT / "data" / "negocios.json").read_text(encoding="utf-8"))
    if producto:
        b = find_business(data, producto)
        if not b:
            ids = ", ".join(str(x.get("id")) for x in data.get("businesses", []))
            print(f"No encontré el producto '{producto}'. Opciones: {ids}")
            return 8
        print(f"Datos del {data.get('updated_at', '—')}\n")
        print(product_report(b))
        return 0
    print(summarize(data))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Dispara el Centinela en GitHub y baja las métricas en vivo.")
    ap.add_argument("--solo-resumen", action="store_true", help="No dispara nada; solo resume el negocios.json local")
    ap.add_argument("--producto", metavar="SLUG", help="Muestra el último video de YT/IG/FB de un producto (ej. babyhalo-pro)")
    ap.add_argument("--timeout", type=int, default=600, help="Segundos máximos de espera (por defecto 600)")
    args = ap.parse_args(argv)
    if args.solo_resumen:
        return print_summary(args.producto)

    token = github_token()
    if not token:
        print("ERROR: no hay token de GitHub guardado en esta PC (git credential fill vacío).")
        return 2

    since = datetime.now(timezone.utc)
    status, body = api("POST", f"actions/workflows/{WORKFLOW}/dispatches", token, {"ref": BRANCH})
    if status != 204:
        print(f"ERROR: GitHub no aceptó el disparo (HTTP {status}): {body.get('message', '')}")
        return 3
    print(f"[1/4] Centinela disparado en GitHub ({datetime.now():%H:%M:%S}). Buscando la corrida…")

    run_info = None
    deadline = time.time() + args.timeout
    while time.time() < deadline:
        _, data = api("GET", f"actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=10", token)
        run_info = find_dispatched_run(data.get("workflow_runs", []), since)
        if run_info and run_info.get("status") == "completed":
            break
        time.sleep(5)
    if not run_info:
        print("ERROR: no apareció la corrida en GitHub Actions a tiempo.")
        return 4
    if run_info.get("status") != "completed":
        print(f"AVISO: la corrida sigue en curso tras {args.timeout} s: {run_info.get('html_url')}")
        return 5
    secs = int((parse_ts(run_info["updated_at"]) - parse_ts(run_info["created_at"])).total_seconds())
    print(f"[2/4] Corrida terminada: {run_info.get('conclusion')} en {secs} s · {run_info.get('html_url')}")
    if run_info.get("conclusion") != "success":
        print("ERROR: la corrida no terminó bien; revisa el enlace de arriba.")
        return 6

    pull = run(["git", "pull", "--ff-only", "--autostash", "origin", BRANCH], timeout=120)
    if pull.returncode != 0:
        print(f"ERROR en git pull: {(pull.stderr or pull.stdout).strip()[:300]}")
        return 7
    head = run(["git", "log", "-1", "--format=%h %s"]).stdout.strip()
    print(f"[3/4] PC actualizada · {head}")
    print("[4/4] Resumen:\n")
    return print_summary(args.producto)


if __name__ == "__main__":
    sys.exit(main())

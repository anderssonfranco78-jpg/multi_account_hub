#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Publica en el repo PÚBLICO dropshipping_hunter una copia LIMPIA de las métricas del Hub
(data/cuentas_metricas.json) para que el panel del teléfono (cuentas.html en GitHub Pages)
muestre siempre los números reales, sin correos, proxies ni credenciales.

Requiere el secret HUNTER_REPO_TOKEN (token fine-grained con "Contents: Read and write"
solo sobre anderssonfranco78-jpg/dropshipping_hunter). Sin token: no hace nada y sale con 0.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = os.environ.get("HUNTER_REPO", "anderssonfranco78-jpg/dropshipping_hunter")
TARGET = "data/cuentas_metricas.json"
PUBLIC_BUSINESS_KEYS = ("id", "nombre", "status", "warmup_day", "enlace_tienda",
                        "cluster_canales", "metricas_resumen", "historial_metricas")
PUBLIC_CHANNEL_KEYS = ("handle", "canal_url", "estado", "seguidores", "reproducciones_totales",
                       "videos_publicados", "alcance_total", "ultimo_post", "ultimo_sondeo",
                       "fuente_metricas", "ig_user_id", "fb_page_id")


def build_snapshot(data: dict) -> dict:
    businesses = []
    for b in data.get("businesses", []):
        if b.get("status") == "archivado":
            continue
        pub = {k: b[k] for k in PUBLIC_BUSINESS_KEYS if k in b}
        pub["cluster_canales"] = {
            ch_key: {k: ch[k] for k in PUBLIC_CHANNEL_KEYS if k in ch}
            for ch_key, ch in (b.get("cluster_canales") or {}).items() if isinstance(ch, dict)
        }
        businesses.append(pub)
    return {
        "version": "3.0.0",
        "fuente": "multi_account_hub",
        "updated_at": data.get("updated_at"),
        "schedule_info": "Centinela multi_account_hub (GitHub Actions) 4 veces al día",
        "total_businesses": len(businesses),
        "active_businesses": sum(1 for b in businesses if b.get("status") == "activo"),
        "total_channels": len(businesses) * 3,
        "active_channels": len(businesses) * 3,
        "businesses": businesses,
    }


def _api(method: str, url: str, token: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8") or "{}")


def main() -> int:
    token = os.environ.get("HUNTER_REPO_TOKEN", "").strip()
    if not token:
        print("HUNTER_REPO_TOKEN no configurado: se omite la publicación al Hunter (sin error).")
        return 0
    data = json.loads((ROOT / "data" / "negocios.json").read_text(encoding="utf-8"))
    snap = build_snapshot(data)
    content = (json.dumps(snap, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    url = f"https://api.github.com/repos/{REPO}/contents/{TARGET}"
    sha = None
    try:
        sha = _api("GET", url, token).get("sha")
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            print(f"No se pudo leer {TARGET} en {REPO}: HTTP {exc.code}")
            return 0
    body = {"message": "chore(hub): métricas reales del Multi-Account Hub [skip ci]",
            "content": base64.b64encode(content).decode(), "branch": "main"}
    if sha:
        body["sha"] = sha
    try:
        _api("PUT", url, token, body)
        print(f"Publicado {TARGET} en {REPO} ({len(snap['businesses'])} negocios, {snap['updated_at']}).")
    except urllib.error.HTTPError as exc:
        # Never fail the Centinela because of the mirror.
        print(f"Publicación al Hunter falló: HTTP {exc.code}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

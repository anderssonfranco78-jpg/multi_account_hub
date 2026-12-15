#!/usr/bin/env python3
"""
Bandeja Unificada de Comentarios — Ralf & Co. (Multi-Account Hub)
Lee comentarios reales de Instagram y Facebook para todos los productos en data/negocios.json
usando META_GRAPH_ACCESS_TOKEN (sin dependencias externas, 0 /browser) y los clasifica por:
  - producto
  - plataforma (Instagram / Facebook)
  - tipo: 'pregunta_real' | 'queja_hate' | 'bot_link'
Guarda el resultado en data/comentarios_pendientes.json.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GRAPH_VERSION = "v21.0"
ROOT = Path(__file__).resolve().parent.parent
NEGOCIOS_PATH = ROOT / "data" / "negocios.json"
OUT_PATH = ROOT / "data" / "comentarios_pendientes.json"

TRIGGER_RE = re.compile(
    r"\b(link|price|how much|where|buy|info|dm|precio|enlace|donde|dónde|cuanto|cuánto|send me)\b",
    re.IGNORECASE,
)
BLOCK_RE = re.compile(
    r"\b(scam|fake|refund|stop|estafa|fraud|never arrived|broken|trash|spam)\b",
    re.IGNORECASE,
)


def classify_comment(text: str) -> str:
    if not text or not isinstance(text, str):
        return "pregunta_real"
    if BLOCK_RE.search(text):
        return "queja_hate"
    if TRIGGER_RE.search(text):
        return "bot_link"
    return "pregunta_real"


def graph_get(path: str, params: dict[str, str], token: str) -> dict | None:
    qs = urllib.parse.urlencode(params)
    url = f"https://graph.facebook.com/{GRAPH_VERSION}/{path}?{qs}"
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        return None


def fetch_instagram_comments(biz: dict, ig_id: str, handle: str, token: str) -> list[dict]:
    items: list[dict] = []
    data = graph_get(
        f"{ig_id}/media",
        {
            "fields": "id,permalink,timestamp,comments.limit(20){id,text,username,timestamp}",
            "limit": "10",
        },
        token,
    )
    if not data or "data" not in data:
        return items

    own_user = handle.lstrip("@").lower()
    for media in data.get("data", []):
        permalink = media.get("permalink", "")
        comments = (media.get("comments") or {}).get("data", [])
        for c in comments:
            author = c.get("username", "")
            if author.lower() == own_user:
                continue
            text = (c.get("text") or "").strip()
            if not text:
                continue
            items.append(
                {
                    "producto": biz.get("nombre", biz.get("id", "")),
                    "producto_id": biz.get("id", ""),
                    "plataforma": "Instagram",
                    "cuenta": handle,
                    "comment_id": c.get("id", ""),
                    "autor": f"@{author}" if author else "desconocido",
                    "texto": text,
                    "fecha": c.get("timestamp", ""),
                    "tipo": classify_comment(text),
                    "permalink": permalink,
                }
            )
    return items


def fetch_facebook_comments(biz: dict, page_id: str, page_name: str, token: str) -> list[dict]:
    items: list[dict] = []
    data = graph_get(
        f"{page_id}/posts",
        {
            "fields": "id,permalink_url,created_time,comments.limit(20){id,message,from,created_time}",
            "limit": "10",
        },
        token,
    )
    if not data or "data" not in data:
        return items

    for post in data.get("data", []):
        permalink = post.get("permalink_url", "")
        comments = (post.get("comments") or {}).get("data", [])
        for c in comments:
            from_obj = c.get("from") or {}
            if str(from_obj.get("id", "")) == str(page_id):
                continue
            text = (c.get("message") or "").strip()
            if not text:
                continue
            items.append(
                {
                    "producto": biz.get("nombre", biz.get("id", "")),
                    "producto_id": biz.get("id", ""),
                    "plataforma": "Facebook",
                    "cuenta": page_name,
                    "comment_id": c.get("id", ""),
                    "autor": from_obj.get("name", "desconocido"),
                    "texto": text,
                    "fecha": c.get("created_time", ""),
                    "tipo": classify_comment(text),
                    "permalink": permalink,
                }
            )
    return items


def main() -> int:
    if not NEGOCIOS_PATH.exists():
        print("[WARN] No existe data/negocios.json")
        return 0

    token = os.environ.get("META_GRAPH_ACCESS_TOKEN", "").strip()
    negocios = json.loads(NEGOCIOS_PATH.read_text(encoding="utf-8"))
    businesses = negocios.get("businesses", [])

    all_comments: list[dict] = []
    if token:
        for biz in businesses:
            meta = biz.get("meta_ids") or {}
            ig_id = str(meta.get("ig_user_id") or "").strip()
            ig_handle = str(meta.get("ig_handle") or "").strip()
            fb_id = str(meta.get("fb_page_id") or "").strip()
            fb_name = biz.get("nombre", "")

            if ig_id:
                all_comments.extend(fetch_instagram_comments(biz, ig_id, ig_handle, token))
            if fb_id:
                all_comments.extend(fetch_facebook_comments(biz, fb_id, fb_name, token))

    # Ordenar más recientes primero
    all_comments.sort(key=lambda x: x.get("fecha", ""), reverse=True)

    preguntas_reales = [c for c in all_comments if c["tipo"] == "pregunta_real"]
    quejas_hate = [c for c in all_comments if c["tipo"] == "queja_hate"]
    bot_links = [c for c in all_comments if c["tipo"] == "bot_link"]

    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "has_meta_token": bool(token),
        "resumen": {
            "total": len(all_comments),
            "preguntas_reales": len(preguntas_reales),
            "quejas_hate": len(quejas_hate),
            "bot_link": len(bot_links),
        },
        "preguntas_reales": preguntas_reales,
        "quejas_hate": quejas_hate,
        "bot_link": bot_links,
    }

    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[OK] Bandeja de comentarios actualizada: "
        f"{len(preguntas_reales)} preguntas reales | "
        f"{len(quejas_hate)} quejas/hate | "
        f"{len(bot_links)} LINK (bot)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

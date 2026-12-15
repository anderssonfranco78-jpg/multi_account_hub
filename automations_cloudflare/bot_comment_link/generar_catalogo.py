#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genera src/catalog.js del bot a partir de data/negocios.json (fuente única).
Incluye TODO producto activo que tenga meta_ids (fb_page_id + ig_user_id).
Uso:  python automations_cloudflare/bot_comment_link/generar_catalogo.py   (y luego: npx wrangler deploy)
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
HUB = HERE.parent.parent
data = json.loads((HUB / "data" / "negocios.json").read_text(encoding="utf-8"))

# Datos de producto para respuestas IA (reutiliza los textos ya escritos en el flujo n8n v2).
facts_by_url = {}
flow = HUB / "automations_n8n" / "flujo_bot_dm_ralf_and_co_v2_antibaneo.json"
if flow.exists():
    code = next(n for n in json.loads(flow.read_text(encoding="utf-8"))["nodes"]
                if n["name"].startswith("Parser"))["parameters"]["jsCode"]
    for m in re.finditer(r"url: '([^']+)',.*?facts: '((?:[^'\\]|\\.)*)'", code, re.S):
        facts_by_url[m.group(1)] = m.group(2).replace("\\'", "'")

catalog = []
for b in data.get("businesses", []):
    ids = b.get("meta_ids") or {}
    if b.get("status") != "activo" or not ids.get("fb_page_id"):
        continue
    p = b.get("producto_asociado") or {}
    price = p.get("precio_sugerido_usd")
    catalog.append({
        "id": b["id"],
        "name": b["nombre"],
        "url": b["enlace_tienda"],
        "price": f"${price:.2f}" if isinstance(price, (int, float)) else "",
        "fb_page_id": str(ids["fb_page_id"]),
        "ig_user_id": str(ids.get("ig_user_id") or ""),
        "ig_handle": ids.get("ig_handle", ""),
        "facts": facts_by_url.get(b["enlace_tienda"], p.get("nombre_completo", b["nombre"])),
    })

out = HERE / "src" / "catalog.js"
out.write_text(
    "// GENERADO por generar_catalogo.py desde data/negocios.json — no editar a mano.\n"
    f"export const CATALOG = {json.dumps(catalog, ensure_ascii=False, indent=2)};\n",
    encoding="utf-8",
)
print(f"{out} -> {len(catalog)} productos")

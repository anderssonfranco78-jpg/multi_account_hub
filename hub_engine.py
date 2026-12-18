#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Multi-Account Hub Engine (Centro de Mando de Cuentas y Negocios Independientes)
================================================================================
Core backend engine governing independent dropshipping businesses and their
channel clusters (YouTube Shorts, Instagram Reels, Facebook Reels)
under strict anti-ban isolation principles.

Features:
- Thread-safe, atomic file persistence (tempfile write + os.replace pattern)
- Robust 0-100 Account Health Score algorithm with consistency, momentum,
  recency, conversion signals, dormancy penalties, and warm-up grace curves
- Full lifecycle CRUD & metrics logging for independent businesses
- Modular CLI interface for terminal and automation workflows
"""

import argparse
import concurrent.futures
import contextlib
import copy
from datetime import datetime, timezone
import json
import math
import os
import sys
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple, Union

# Canonical Schema Version
SCHEMA_VERSION = "1.0.0"


def parse_iso_datetime(dt_str: Optional[str]) -> Optional[datetime]:
    """
    Robust ISO-8601 datetime parser supporting UTC 'Z' suffixes, timezone offsets,
    and simple YYYY-MM-DD date strings. Returns timezone-aware datetime in UTC,
    or None if input is invalid, empty, or None.
    """
    if not dt_str or not isinstance(dt_str, str):
        return None
    cleaned = dt_str.strip()
    if not cleaned:
        return None
    try:
        if cleaned.endswith("Z"):
            cleaned = cleaned[:-1] + "+00:00"
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        try:
            return datetime.strptime(cleaned, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            return None


# Default seed data for the 4 initial validated winning products from Dropshipping Hunter
INITIAL_BUSINESSES: List[Dict[str, Any]] = [
    {
        "id": "steamfur-pro",
        "nombre": "SteamFur Pro™",
        "nicho": "Mascotas & Cuidado del Hogar",
        "producto_asociado": {
            "nombre_completo": "SteamFur Pro™ — Cepillo de Vapor Iónico 3 en 1 para Mascotas",
            "categoria": "Pet Supplies & Home Care",
            "descripcion": "Conical silicone pet brush with integrated cold ion ultrasonic mist that neutralizes static and allows peeling off shed pet hair in a single solid sheet in 2 seconds.",
            "precio_sugerido_usd": 29.99,
            "costo_proveedor_usd": 3.45,
            "costo_envio_usd": 1.99,
            "costo_puesto_usd": 5.44,
            "beneficio_neto_usd": 21.47,
            "margen_neto_pct": 71.59,
            "markup_multiplier": 5.51,
            "proveedor_url": "https://www.aliexpress.com/item/1005007791672610.html",
            "sourcing_cj_url": "https://cjdropshipping.com/list-detail.html?search=steamy%20pet%20brush",
            "linea_logistica": "AliExpress Selection Standard (10–16 días a EE. UU. · 7,124 uds en DSers · Tracking activo)",
            "paises_objetivo": [
                "US",
                "CA",
                "UK",
                "AU"
            ]
        },
        "score_hunter": 100.0,
        "enlace_tienda": "https://ralfandco.myshopify.com/products/steamfur-pro",
        "cluster_canales": {
            "youtube_shorts": {
                "handle": "@SteamFurPro",
                "canal_url": "https://www.youtube.com/channel/UCpJo7z99cTA1DFC36nK0Zng",
                "estado": "activo",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "instagram_reels": {
                "handle": "@steamfurpro",
                "canal_url": "https://www.instagram.com/steamfurpro",
                "estado": "activo",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "facebook_reels": {
                "handle": "SteamFur Pro Official",
                "canal_url": "https://www.facebook.com/profile.php?id=61594892791830",
                "estado": "activo",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            }
        },
        "credenciales_aisladas": {
            "correo_gestion": "ops.steamfur@gmail.com",
            "perfil_antidetect": "Profile-Dolphin-SteamFur-01",
            "proxy_asignado": "us-ny-res-01.proxy-pool.net:8080",
            "sim_mcc": "310 (T-Mobile USA inactiva)",
            "burner_device": "Burner-Phone-Pixel4a-SIM-MintUS-01",
            "n8n_credential_ref": "n8n_cred_steamfur_meta_v3",
            "api_keys_refs": {
                "youtube_api_env": "YT_API_KEY_STEAMFUR",
                "meta_graph_env": "META_TOKEN_STEAMFUR"
            }
        },
        "metricas_resumen": {
            "videos_hoy": 0,
            "vistas_hoy": 0,
            "clics_tienda_hoy": 0,
            "vistas_ultimos_7_dias": 0,
            "tasa_conversion_bio_pct": 0.0,
            "dias_sin_publicar": 0,
            "account_health_score": 95.0,
            "health_status": "optimo"
        },
        "historial_metricas": [],
        "ganchos_conversion": {
            "gancho_1_curiosidad": {
                "nombre": "Curiosidad Disruptiva: La Manta de Pelo Extraída en 3 Segundos",
                "voz_cliente": "¿Por qué los veterinarios aconsejan no cepillar a tu gato en seco nunca más?",
                "voz_creador": "Porque el vapor frío ionizado neutraliza la estática y retira el pelo muerto en una manta sólida.",
                "sfx": "STEAM_HISS",
                "texto_3d": "¿NO EN SECO?"
            },
            "gancho_2_agitacion": {
                "nombre": "Agitación de Dolor Real: La Pesadilla de los Pelos en Toda la Casa",
                "voz_cliente": "¿Cansado de encontrar pelos de gato en tu ropa, en el sofá y hasta en tu comida?",
                "voz_creador": "El cepillado común solo esparce los pelos por el aire; esto los atrapa al 100%.",
                "sfx": "RECORD_SCRATCH",
                "texto_3d": "¿PELOS EN TU COMIDA?"
            },
            "gancho_3_contrariano": {
                "nombre": "Contrariano: La Trampa de los Rodillos de Pegamento Adhesivo",
                "voz_cliente": "Por qué los rodillos adhesivos de papel son el peor gasto para dueños de mascotas...",
                "voz_creador": "Gastas una fortuna en rollos que no quitan la raíz del pelaje suelto.",
                "sfx": "TRASH_SLAM",
                "texto_3d": "DINERO PERDIDO"
            },
            "gancho_4_transformacion": {
                "nombre": "Transformación Inmediata: De la Lucha del Baño al Placer del Vapor",
                "voz_cliente": "De pasar 40 minutos persiguiendo a tu mascota con un cepillo que la estresa...",
                "voz_creador": "A retirarle toda la capa muerta en 3 minutos mientras disfruta de un masaje de vapor.",
                "sfx": "PURR_SOFT",
                "texto_3d": "SPA EN CASA"
            }
        },
        "horarios_publicacion_est": [
            "11:00 AM",
            "07:00 PM"
        ],
        "status": "activo",
        "created_at": "2026-09-20T12:00:00Z",
        "updated_at": "2026-09-23T23:00:00Z"
    },
    {
        "id": "prosmile-ultrasonic",
        "nombre": "ProSmile Ultrasonic™",
        "nicho": "Salud Dental & Cuidado Personal",
        "producto_asociado": {
            "nombre_completo": "ProSmile Ultrasonic™ — Limpiador Dental Ultrasónico de Sarro y Placa",
            "categoria": "Dental Health & Personal Care",
            "descripcion": "Home dental hygiene scaler with 40 kHz acoustic micro-vibrations and bioelectric sensor that shatters solid calculus instantly while stopping automatically on gums.",
            "precio_sugerido_usd": 34.99,
            "costo_proveedor_usd": 4.5,
            "costo_envio_usd": 3.7,
            "costo_puesto_usd": 8.2,
            "beneficio_neto_usd": 25.13,
            "margen_neto_pct": 71.82,
            "markup_multiplier": 4.27,
            "proveedor_url": "https://www.aliexpress.com/w/wholesale-ultrasonic-dental-calculus-remover.html",
            "sourcing_cj_url": "https://cjdropshipping.com/list-detail.html?search=ultrasonic%20tooth%20cleaner",
            "linea_logistica": "CJPacket Fast Line / YunExpress Ordinary (7 - 10 días laborables)",
            "paises_objetivo": [
                "US",
                "UK",
                "DE",
                "AU"
            ]
        },
        "score_hunter": 100.0,
        "enlace_tienda": "https://getprosmile.com/products/ultrasonic-scaler",
        "cluster_canales": {
            "youtube_shorts": {
                "handle": "@ProSmileDental",
                "canal_url": "https://youtube.com/@ProSmileDental",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "instagram_reels": {
                "handle": "@prosmile_smile",
                "canal_url": "https://instagram.com/prosmile_smile",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "facebook_reels": {
                "handle": "ProSmile Oral Care",
                "canal_url": "https://facebook.com/prosmile_oralcare",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            }
        },
        "credenciales_aisladas": {
            "correo_gestion": "ops.prosmile@gmail.com",
            "perfil_antidetect": "Profile-Dolphin-ProSmile-02",
            "proxy_asignado": "us-fl-res-02.proxy-pool.net:8080",
            "sim_mcc": "310 (AT&T USA inactiva)",
            "burner_device": "Burner-Phone-Pixel5-SIM-UltraMobileUS-02",
            "n8n_credential_ref": "n8n_cred_prosmile_meta_v3",
            "api_keys_refs": {
                "youtube_api_env": "YT_API_KEY_PROSMILE",
                "meta_graph_env": "META_TOKEN_PROSMILE"
            }
        },
        "metricas_resumen": {
            "videos_hoy": 0,
            "vistas_hoy": 0,
            "clics_tienda_hoy": 0,
            "vistas_ultimos_7_dias": 0,
            "tasa_conversion_bio_pct": 0.0,
            "dias_sin_publicar": 0,
            "account_health_score": 75.0,
            "health_status": "en_espera"
        },
        "historial_metricas": [],
        "ganchos_conversion": {
            "gancho_1_curiosidad": {
                "nombre": "Curiosidad Disruptiva: El Metal que No Rompe Huevos",
                "voz_cliente": "¿Cómo es posible que esto rompa piedra pero no pueda reventar un globo?",
                "voz_creador": "Porque tiene un sensor acústico que solo se activa al tocar sarro duro.",
                "sfx": "RECORD_SCRATCH_QUICK",
                "texto_3d": "¿ROMPE PIEDRA?"
            },
            "gancho_2_agitacion": {
                "nombre": "Agitación de Dolor Real: La Vergüenza de Sonreír en Fotos",
                "voz_cliente": "Si dejas de sonreír en las fotos porque te da vergüenza el sarro amarillo acumulado...",
                "voz_creador": "Y no tienes $300 de sobra para pagarle al dentista cada 6 meses...",
                "sfx": "HEARTBEAT_DULL",
                "texto_3d": "¿VERGÜENZA AL SONREÍR?"
            },
            "gancho_3_contrariano": {
                "nombre": "Contrariano: Por qué tu Cepillo de $120 No Sirve para el Sarro",
                "voz_cliente": "Por qué cepillarte 3 veces al día jamás quitará el sarro duro de tus dientes...",
                "voz_creador": "El sarro es piedra caliza sólida; el cepillo de cerdas solo le hace cosquillas.",
                "sfx": "BRUSH_SCRUB_FAST",
                "texto_3d": "NO LO QUITA"
            },
            "gancho_4_transformacion": {
                "nombre": "Transformación Inmediata: De 5 Años de Sarro a Dientes de Seda",
                "voz_cliente": "De tener 5 años de sarro y manchas de tabaco pegadas a los dientes...",
                "voz_creador": "A dejarlos con textura de seda y completamente limpios en 10 minutos.",
                "sfx": "SAD_SCRATCH",
                "texto_3d": "TEXTURA DE SEDA"
            }
        },
        "horarios_publicacion_est": [
            "11:00 AM",
            "07:00 PM"
        ],
        "status": "en_preparacion",
        "created_at": "2026-09-19T10:00:00Z",
        "updated_at": "2026-09-23T23:00:00Z"
    },
    {
        "id": "spinerelief-pro",
        "nombre": "SpineRelief Pro™",
        "nicho": "Ergonomía & Salud Lumbar",
        "producto_asociado": {
            "nombre_completo": "SpineRelief Pro™ — Cinturón Neumático de Descompresión Lumbar L1-L5",
            "categoria": "Health & Ergonomics",
            "descripcion": "Clinical-grade inflatable lumbar traction belt with 24 pneumatic columns providing 2.5 bar decompression for L1-L5 vertebrae and acute sciatica nerve relief.",
            "precio_sugerido_usd": 54.99,
            "costo_proveedor_usd": 10.0,
            "costo_envio_usd": 4.8,
            "costo_puesto_usd": 14.8,
            "beneficio_neto_usd": 37.75,
            "margen_neto_pct": 68.65,
            "markup_multiplier": 3.72,
            "proveedor_url": "https://www.aliexpress.com/w/wholesale-lumbar-traction-belt.html",
            "sourcing_cj_url": "https://cjdropshipping.com/list-detail.html?search=lumbar%20traction%20belt",
            "linea_logistica": "YunExpress Specialty Line (7 - 10 días laborables)",
            "paises_objetivo": [
                "US",
                "UK",
                "CA",
                "AU"
            ]
        },
        "score_hunter": 97.0,
        "enlace_tienda": "https://spinerelief.store/products/traction-belt",
        "cluster_canales": {
            "youtube_shorts": {
                "handle": "@SpineReliefTech",
                "canal_url": "https://youtube.com/@SpineReliefTech",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "instagram_reels": {
                "handle": "@spinerelief_us",
                "canal_url": "https://instagram.com/spinerelief_us",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "facebook_reels": {
                "handle": "SpineRelief Official",
                "canal_url": "https://facebook.com/spinerelief_official",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            }
        },
        "credenciales_aisladas": {
            "correo_gestion": "ops.spinerelief@gmail.com",
            "perfil_antidetect": "Profile-Dolphin-SpineRelief-03",
            "proxy_asignado": "us-tx-res-03.proxy-pool.net:8080",
            "sim_mcc": "311 (Verizon USA inactiva)",
            "burner_device": "Burner-Phone-GalaxyS10-SIM-MintUS-03",
            "n8n_credential_ref": "n8n_cred_spinerelief_meta_v3",
            "api_keys_refs": {
                "youtube_api_env": "YT_API_KEY_SPINERELIEF",
                "meta_graph_env": "META_TOKEN_SPINERELIEF"
            }
        },
        "metricas_resumen": {
            "videos_hoy": 0,
            "vistas_hoy": 0,
            "clics_tienda_hoy": 0,
            "vistas_ultimos_7_dias": 0,
            "tasa_conversion_bio_pct": 0.0,
            "dias_sin_publicar": 0,
            "account_health_score": 75.0,
            "health_status": "en_espera"
        },
        "historial_metricas": [],
        "ganchos_conversion": {
            "gancho_1_curiosidad": {
                "nombre": "Curiosidad Disruptiva: El Secreto Médico Prohibido",
                "voz_cliente": "¿Por qué los camioneros tienen prohibido manejar sin inflarse esto?",
                "voz_creador": "Porque en 30 segundos separa tus vértebras 7 milímetros.",
                "sfx": "WHOOSH_FAST",
                "texto_3d": "¿PROHIBIDO?"
            },
            "gancho_2_agitacion": {
                "nombre": "Agitación de Dolor Real: El Ardor Lumbar al Levantarte",
                "voz_cliente": "Si levantarte de la cama o del auto te toma 5 minutos por ese ardor lumbar...",
                "voz_creador": "Tus vértebras están aplastando este nervio ahora mismo.",
                "sfx": "HEARTBEAT_LOW",
                "texto_3d": "¿ARDOR LUMBAR?"
            },
            "gancho_3_contrariano": {
                "nombre": "Contrariano: La Farsa de las Fajas de Farmacia",
                "voz_cliente": "Por qué gastar $150 en fajas de farmacia empeora tu dolor de espalda...",
                "voz_creador": "Porque apretar tu abdomen no separa tus huesos.",
                "sfx": "TRASH_SLAM",
                "texto_3d": "NO SIRVEN"
            },
            "gancho_4_transformacion": {
                "nombre": "Transformación Inmediata: De la Incapacidad a la Plenitud",
                "voz_cliente": "De no poder atarte las zapatillas por el dolor de ciática...",
                "voz_creador": "A pasar 6 horas de pie sin un solo tirón lumbar.",
                "sfx": "RECORD_SCRATCH",
                "texto_3d": "ANTES / DESPUÉS"
            }
        },
        "horarios_publicacion_est": [
            "11:00 AM",
            "07:00 PM"
        ],
        "status": "en_preparacion",
        "created_at": "2026-09-20T14:00:00Z",
        "updated_at": "2026-09-23T23:00:00Z"
    },
    {
        "id": "aeroforce-x3",
        "nombre": "AeroForce X3™",
        "nicho": "Automotriz & Herramientas Tácticas",
        "producto_asociado": {
            "nombre_completo": "AeroForce X3™ — Micro-Turbina Violenta de 130,000 RPM para Secado y Detailing",
            "categoria": "Automotive & Tactical Tools",
            "descripcion": "Handheld micro-turbine jet fan with 130,000 RPM brushless motor delivering 52 m/s wind speed for contact-free car drying, detailing, and keyboard cleaning without swirl marks.",
            "precio_sugerido_usd": 59.99,
            "costo_proveedor_usd": 12.0,
            "costo_envio_usd": 4.8,
            "costo_puesto_usd": 16.8,
            "beneficio_neto_usd": 40.55,
            "margen_neto_pct": 67.59,
            "markup_multiplier": 3.57,
            "proveedor_url": "https://www.aliexpress.com/w/wholesale-turbo-jet-fan.html",
            "sourcing_cj_url": "https://cjdropshipping.com/list-detail.html?search=turbo%20jet%20fan",
            "linea_logistica": "YunExpress Special Battery Line / CJPacket Sensitive (UN38.3) (8 - 11 días hábiles)",
            "paises_objetivo": [
                "US",
                "CA",
                "AU",
                "UK"
            ]
        },
        "score_hunter": 97.0,
        "enlace_tienda": "https://aeroforcejet.com/products/x3-turbo-fan",
        "cluster_canales": {
            "youtube_shorts": {
                "handle": "@AeroForceTurbine",
                "canal_url": "https://youtube.com/@AeroForceTurbine",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "instagram_reels": {
                "handle": "@aeroforce_x3",
                "canal_url": "https://instagram.com/aeroforce_x3",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            },
            "facebook_reels": {
                "handle": "AeroForce Jet Fan",
                "canal_url": "https://facebook.com/aeroforce_fan",
                "estado": "pausado",
                "seguidores": 0,
                "reproducciones_totales": 0,
                "videos_publicados": 0,
                "ultimo_post": None
            }
        },
        "credenciales_aisladas": {
            "correo_gestion": "ops.aeroforce@gmail.com",
            "perfil_antidetect": "Profile-Dolphin-AeroForce-04",
            "proxy_asignado": "us-ca-res-04.proxy-pool.net:8080",
            "sim_mcc": "310 (T-Mobile USA inactiva)",
            "burner_device": "Burner-Phone-Pixel4-SIM-TelloUS-04",
            "n8n_credential_ref": "n8n_cred_aeroforce_meta_v3",
            "api_keys_refs": {
                "youtube_api_env": "YT_API_KEY_AEROFORCE",
                "meta_graph_env": "META_TOKEN_AEROFORCE"
            }
        },
        "metricas_resumen": {
            "videos_hoy": 0,
            "vistas_hoy": 0,
            "clics_tienda_hoy": 0,
            "vistas_ultimos_7_dias": 0,
            "tasa_conversion_bio_pct": 0.0,
            "dias_sin_publicar": 0,
            "account_health_score": 75.0,
            "health_status": "en_espera"
        },
        "historial_metricas": [],
        "ganchos_conversion": {
            "gancho_1_curiosidad": {
                "nombre": "Curiosidad Disruptiva: Un Motor de Caza en el Bolsillo",
                "voz_cliente": "¿Cómo es legal tener un motor de avión en el bolsillo?",
                "voz_creador": "130,000 revoluciones por minuto. Esto no es un juguete.",
                "sfx": "AIR_BLAST_WHOOSH",
                "texto_3d": "¿CÓMO ES LEGAL?"
            },
            "gancho_2_agitacion": {
                "nombre": "Agitación de Dolor Real: Los Swirl Marks que Destruyen tu Auto",
                "voz_cliente": "Si secas tu auto con toallas de microfibra, estás arruinando tu pintura...",
                "voz_creador": "Una sola mota de polvo atrapada en el trapo y tu coche pierde el 30% de su valor.",
                "sfx": "GLASS_SCRATCH",
                "texto_3d": "ESTÁS RAYANDO TU AUTO"
            },
            "gancho_3_contrariano": {
                "nombre": "Contrariano: La Estafa de las Latas Desechables de Aire",
                "voz_cliente": "Deja de tirar tu dinero en latas de aire comprimido que se congelan en 20 segundos...",
                "voz_creador": "Pagas $10 por lata para que escupan líquido y se queden sin fuerza a la mitad.",
                "sfx": "GAS_FART_FAIL",
                "texto_3d": "ESTAFA TOTAL"
            },
            "gancho_4_transformacion": {
                "nombre": "Transformación Inmediata: De Espejos Goteando a Acabado Profesional",
                "voz_cliente": "De terminar de lavar tu coche y ver cómo el agua estancada te arruina la pintura otra vez...",
                "voz_creador": "A dejar cada rincón sellado y seco al 100% en menos de 2 minutos.",
                "sfx": "SAD_TROMBONE_SHORT",
                "texto_3d": "SECO EN 2 MIN"
            }
        },
        "horarios_publicacion_est": [
            "11:00 AM",
            "07:00 PM"
        ],
        "status": "en_preparacion",
        "created_at": "2026-09-20T16:00:00Z",
        "updated_at": "2026-09-23T23:00:00Z"
    }
]

class BusinessStorage:
    """
    Thread-safe atomic storage engine for businesses JSON data.
    Implements a safe write-sync-swap pattern using tempfile and os.replace.
    """

    def __init__(self, file_path: str):
        self.file_path = os.path.abspath(file_path)
        self._lock = threading.RLock()
        self._ensure_storage_ready()

    @property
    def lock(self) -> threading.RLock:
        """Expose the re-entrant storage lock for transaction synchronization."""
        return self._lock

    @contextlib.contextmanager
    def transaction(self):
        """
        Context manager providing atomic transaction semantics across the entire
        read-modify-write cycle.
        """
        with self._lock:
            data = self.load()
            yield data
            self.save(data)

    def _ensure_storage_ready(self) -> None:
        """Create parent directory and initial file if not existing."""
        parent_dir = os.path.dirname(self.file_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)
        if not os.path.exists(self.file_path):
            initial_envelope = {
                "version": SCHEMA_VERSION,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "total_businesses": 0,
                "businesses": [],
            }
            self.save(initial_envelope)

    def load(self) -> Dict[str, Any]:
        """
        Loads and validates JSON data envelope from file.
        Raises ValueError if file content is corrupted or non-compliant.
        """
        with self._lock:
            if not os.path.exists(self.file_path):
                self._ensure_storage_ready()

            content = None
            max_retries = 10
            delay = 0.005
            for attempt in range(max_retries):
                try:
                    with open(self.file_path, "r", encoding="utf-8") as f:
                        content = f.read().strip()
                    break
                except (PermissionError, OSError) as read_err:
                    if attempt == max_retries - 1:
                        raise ValueError(f"Failed to read {self.file_path}: {read_err}") from read_err
                    time.sleep(delay)
                    delay = min(delay * 2, 0.1)

            if not content:
                raise ValueError(f"Empty JSON file at {self.file_path}")

            try:
                data = json.loads(content)
            except json.JSONDecodeError as err:
                raise ValueError(f"Corrupted or invalid JSON in {self.file_path}: {err}") from err
            except Exception as err:
                raise ValueError(f"Failed to read {self.file_path}: {err}") from err

            if not isinstance(data, dict):
                raise ValueError(f"Root JSON element must be an object envelope, got {type(data)}")

            if "businesses" not in data or not isinstance(data["businesses"], list):
                raise ValueError("JSON envelope missing required 'businesses' array")

            return data

    def save(self, data: Dict[str, Any]) -> None:
        """
        Atomically saves JSON envelope to file using tempfile + os.replace.
        Guarantees that a write interruption never leaves a corrupted file.
        Includes exponential backoff retry loop for Windows NTFS file contention.
        """
        if not isinstance(data, dict) or "businesses" not in data:
            raise ValueError("Data to persist must be a dictionary envelope containing 'businesses'")

        # Keep counters and timestamps updated
        data["total_businesses"] = len(data["businesses"])
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
        if "version" not in data:
            data["version"] = SCHEMA_VERSION

        parent_dir = os.path.dirname(self.file_path) or "."
        with self._lock:
            temp_file = tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=parent_dir,
                delete=False,
                suffix=".tmp",
            )
            temp_path = temp_file.name
            try:
                json.dump(data, temp_file, indent=2, ensure_ascii=False)
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_file.close()

                # Robust retry loop with exponential backoff for Windows file contention ([WinError 5] / [WinError 32])
                max_retries = 10
                delay = 0.005
                for attempt in range(max_retries):
                    try:
                        os.replace(temp_path, self.file_path)
                        break
                    except (PermissionError, OSError) as replace_err:
                        if attempt == max_retries - 1:
                            raise replace_err
                        time.sleep(delay)
                        delay = min(delay * 2, 0.1)
            except Exception as err:
                if os.path.exists(temp_path):
                    try:
                        os.remove(temp_path)
                    except OSError:
                        pass
                raise IOError(f"Atomic persistence failure writing {self.file_path}: {err}") from err

    def reload(self) -> Dict[str, Any]:
        """Forces an in-lock disk reload."""
        with self._lock:
            return self.load()


class HealthScorer:
    """
    Mathematical evaluator of the 0-100 Account Health Score.
    
    Formula components:
    - Consistency S_cons (Max 35 pts): 2 posts/day target = 14 posts / 7 days
    - Momentum S_mom (Max 30 pts): 3-day view velocity against baseline
    - Recency S_rec (Max 25 pts): Days elapsed since last published video
    - Conversion S_conv (Max 10 pts): Bio CTR and store click signals
    - Penalties P_pen: Prolonged dormancy, shadowban warning, paused triad channels
    """

    @classmethod
    def _evaluate_penalties(
        cls,
        status: str,
        effective_d_last: int,
        metrics_summary: Dict[str, Any],
        channels: Dict[str, Any],
    ) -> Tuple[float, List[str], List[str]]:
        """
        Evaluates dormancy penalties, shadowban risk, and paused triad channels.
        """
        p_penalties = 0.0
        penalty_reasons: List[str] = []
        flags: List[str] = []

        # Dormancy penalty (if > 3 days inactive, not warming up)
        if status != "calentamiento" and effective_d_last > 3:
            dormancy_deduction = min(20.0, 5.0 * (effective_d_last - 3))
            p_penalties += dormancy_deduction
            penalty_reasons.append(
                f"Inactividad prolongada: {effective_d_last} días sin publicar (-{dormancy_deduction:.1f} pts)"
            )

        # Shadowban risk detection: active posts in last 2 days but < 50 views (including 0 views)
        views_today = metrics_summary.get("vistas_hoy")
        if views_today is None:
            views_today = 0
        posts_today = metrics_summary.get("videos_hoy")
        if posts_today is None:
            posts_today = 0

        if status == "activo" and effective_d_last <= 2 and posts_today > 0:
            if views_today < 50:
                p_penalties += 20.0
                reason = "Riesgo de Shadowban detectado: publicaciones activas con menos de 50 vistas (-20.0 pts)"
                penalty_reasons.append(reason)
                flags.append("RIESGO_SHADOWBAN")

        # Triad channel paused penalty: 8 pts deduction per paused channel in active business
        triad_channels = ["youtube_shorts", "instagram_reels", "facebook_reels"]
        if status == "activo":
            for ch_key in triad_channels:
                ch_info = channels.get(ch_key, {})
                if isinstance(ch_info, dict) and ch_info.get("estado") in ["pausado", "error"]:
                    p_penalties += 8.0
                    penalty_reasons.append(
                        f"Canal de Tríada de Oro '{ch_key}' en estado inactivo/pausado (-8.0 pts)"
                    )

        return p_penalties, penalty_reasons, flags

    @classmethod
    def calculate_score(
        cls,
        business_data: Optional[Dict[str, Any]],
        as_of_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Pure, deterministic calculation of Account Health Score.
        Zero-division safe, None-safe, and supports timestamp injection for unit testing.
        """
        if as_of_date is None:
            as_of_date = datetime.now(timezone.utc)
        elif as_of_date.tzinfo is None:
            as_of_date = as_of_date.replace(tzinfo=timezone.utc)

        if not isinstance(business_data, dict):
            business_data = {}

        raw_status = business_data.get("status")
        status = (raw_status if raw_status is not None else "activo").lower()

        channels = business_data.get("cluster_canales")
        if not isinstance(channels, dict):
            channels = {}

        metrics_summary = business_data.get("metricas_resumen")
        if not isinstance(metrics_summary, dict):
            metrics_summary = {}

        metrics_history = business_data.get("historial_metricas")
        if not isinstance(metrics_history, list):
            metrics_history = []

        total_channel_posts = sum(
            (ch.get("videos_publicados") or 0)
            for ch in channels.values()
            if isinstance(ch, dict)
        )
        is_day_zero = (
            status == "activo"
            and not metrics_history
            and (metrics_summary.get("videos_hoy") or 0) == 0
            and (metrics_summary.get("vistas_hoy") or 0) == 0
            and metrics_summary.get("dias_sin_publicar") == 0
            and total_channel_posts == 0
        )

        # -------------------------------------------------------------
        # 1. Posting Consistency (Max: 35.0 pts)
        # Target: 14 posts over 7 days (2 posts/day)
        # -------------------------------------------------------------
        if status == "calentamiento" or is_day_zero:
            # Warm-up and Day-0 freshly launched accounts receive grace consistency marks.
            s_consistency = 35.0
        else:
            recent_posts_count = 0
            if metrics_history:
                # Sum last 7 entries
                recent_entries = metrics_history[-7:]
                raw_sum = sum(
                    (e.get("videos_publicados") or 0)
                    for e in recent_entries
                    if isinstance(e, dict)
                )
                # If history has fewer than 7 entries, extrapolate daily cadence to 7 days
                if 0 < len(recent_entries) < 7:
                    daily_avg = raw_sum / len(recent_entries)
                    recent_posts_count = max(raw_sum, daily_avg * 7.0)
                else:
                    recent_posts_count = raw_sum
            else:
                # Fallback to summary or channel sums
                recent_posts_count = metrics_summary.get("videos_hoy") or 0
                if recent_posts_count == 0:
                    recent_posts_count = total_channel_posts

            ratio = min(1.0, max(0.0, recent_posts_count / 14.0))
            s_consistency = round(ratio * 35.0, 2)

        # -------------------------------------------------------------
        # 2. View Momentum (Max: 30.0 pts)
        # Velocity of 3-day average vs 7-day baseline
        # -------------------------------------------------------------
        if status == "calentamiento" or is_day_zero:
            s_momentum = 25.0
        elif len(metrics_history) >= 3:
            last_3 = metrics_history[-3:]
            v_3d = sum((e.get("vistas") or 0) for e in last_3 if isinstance(e, dict)) / 3.0

            prior_entries = metrics_history[:-3]
            if prior_entries:
                v_7d = sum(
                    (e.get("vistas") or 0) for e in prior_entries[-7:] if isinstance(e, dict)
                ) / max(len(prior_entries[-7:]), 1)
                delta_v = (v_3d - v_7d) / max(v_7d, 100.0)
            else:
                # If exactly 3 entries in history, compare first day to last day within window
                first_e = metrics_history[0] if isinstance(metrics_history[0], dict) else {}
                last_e = metrics_history[-1] if isinstance(metrics_history[-1], dict) else {}
                v_start = first_e.get("vistas") or 0
                v_end = last_e.get("vistas") or 0
                if v_start > 0:
                    delta_v = (v_end - v_start) / max(v_start, 100.0)
                else:
                    delta_v = 0.0

            if delta_v >= 0.20:
                s_momentum = 30.0
            elif delta_v >= 0.0:
                s_momentum = 22.0 + 8.0 * (delta_v / 0.20)
            elif delta_v >= -0.20:
                s_momentum = 15.0 + 7.0 * ((delta_v + 0.20) / 0.20)
            else:
                s_momentum = max(5.0, 15.0 * (1.0 + delta_v))
            s_momentum = round(min(30.0, max(0.0, s_momentum)), 2)
        else:
            # Fallback by absolute views volume
            total_views = metrics_summary.get("vistas_hoy") or 0
            if total_views == 0 and channels:
                total_views = sum(
                    (ch.get("reproducciones_totales") or 0)
                    for ch in channels.values()
                    if isinstance(ch, dict)
                )

            if total_views >= 5000:
                s_momentum = 28.0
            elif total_views >= 1000:
                s_momentum = 22.0
            elif total_views >= 200:
                s_momentum = 16.0
            else:
                s_momentum = 10.0

        # -------------------------------------------------------------
        # 3. Recency / Days Since Last Video (Max: 25.0 pts)
        # -------------------------------------------------------------
        d_last: Optional[int] = None

        # Check explicit summary field first if provided
        if "dias_sin_publicar" in metrics_summary and metrics_summary["dias_sin_publicar"] is not None:
            try:
                d_last = int(metrics_summary["dias_sin_publicar"])
            except (ValueError, TypeError):
                d_last = None

        if d_last is None:
            # Inspect latest post timestamp across all channels
            latest_dt: Optional[datetime] = None
            for ch in channels.values():
                if isinstance(ch, dict) and ch.get("ultimo_post"):
                    ch_dt = parse_iso_datetime(ch["ultimo_post"])
                    if ch_dt and (latest_dt is None or ch_dt > latest_dt):
                        latest_dt = ch_dt

            if latest_dt:
                d_last = max(0, (as_of_date - latest_dt).days)

        if status == "calentamiento" and (d_last is None or d_last == 0):
            s_recency = 25.0
            effective_d_last = 0
        elif d_last is None:
            s_recency = 10.0
            effective_d_last = 3
        else:
            effective_d_last = max(0, d_last)
            if effective_d_last == 0:
                s_recency = 25.0
            elif effective_d_last == 1:
                s_recency = 22.0
            elif effective_d_last == 2:
                s_recency = 16.0
            elif effective_d_last == 3:
                s_recency = 10.0
            elif effective_d_last == 4:
                s_recency = 4.0
            else:
                s_recency = 0.0

        # -------------------------------------------------------------
        # 4. Conversion & Store Clicks Signal (Max: 10.0 pts)
        # Bio CTR = clics_checkout / max(vistas, 1)
        # -------------------------------------------------------------
        views_sample = metrics_summary.get("vistas_hoy") or 0
        clicks_sample = metrics_summary.get("clics_tienda_hoy") or 0
        bio_rate = metrics_summary.get("tasa_conversion_bio_pct")

        if bio_rate is not None:
            try:
                ctr = float(bio_rate) / 100.0
            except (ValueError, TypeError):
                ctr = clicks_sample / max(views_sample, 1)
        else:
            ctr = clicks_sample / max(views_sample, 1)

        if status == "calentamiento" or is_day_zero:
            s_conversion = 10.0
        elif ctr >= 0.008:
            s_conversion = 10.0
        elif ctr >= 0.004:
            s_conversion = 7.5
        elif ctr >= 0.001:
            s_conversion = 5.0
        else:
            if views_sample > 2000 and clicks_sample == 0:
                s_conversion = 0.0
            else:
                s_conversion = 2.5

        # -------------------------------------------------------------
        # 5. Penalties Deduction
        # -------------------------------------------------------------
        p_penalties, penalty_reasons, flags = cls._evaluate_penalties(
            status, effective_d_last, metrics_summary, channels
        )

        # Compute final clamped score
        raw_total = s_consistency + s_momentum + s_recency + s_conversion - p_penalties
        total_score = round(max(0.0, min(100.0, raw_total)), 1)

        # Assign status category
        if total_score >= 85.0:
            health_status = "optimo"
        elif total_score >= 70.0:
            health_status = "estable"
        elif total_score >= 50.0:
            health_status = "alerta"
        else:
            health_status = "critico"

        return {
            "total_score": total_score,
            "health_status": health_status,
            "breakdown": {
                "consistency_score": round(s_consistency, 2),
                "momentum_score": round(s_momentum, 2),
                "recency_score": round(s_recency, 2),
                "conversion_score": round(s_conversion, 2),
                "penalties_deducted": round(p_penalties, 2),
                "penalty_reasons": penalty_reasons,
                "flags": flags,
            },
        }

    # Public API alias
    calculate = calculate_score


class HubEngine:
    """
    Main Multi-Account Hub Engine.
    Coordinates storage, validation, health scoring, and all 8 lifecycle operations.
    """

    def __init__(self, data_path: Optional[str] = None):
        if data_path is None:
            # Default to data/negocios.json located next to this file
            base_dir = os.path.dirname(os.path.abspath(__file__))
            data_path = os.path.join(base_dir, "data", "negocios.json")

        self.storage = BusinessStorage(data_path)
        self.scorer = HealthScorer()

    # -------------------------------------------------------------
    # 1. Operation: add_business
    # -------------------------------------------------------------
    def add_business(self, business_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validates schema, checks unique ID, initializes defaults,
        calculates health score, and atomically persists new business.
        Raises ValueError if ID exists or required fields are missing.
        """
        if not isinstance(business_data, dict):
            raise ValueError(f"Business data must be a dict, got {type(business_data)}")

        req_fields = ["id", "nombre", "nicho"]
        for field in req_fields:
            if not business_data.get(field):
                raise ValueError(f"Missing required field '{field}' for new business")

        business_id = str(business_data["id"]).strip().lower()

        with self.storage.lock:
            data = self.storage.load()

            # Check unique ID
            for b in data["businesses"]:
                if b.get("id") == business_id:
                    raise ValueError(f"Business with ID '{business_id}' already exists")

            new_b = copy.deepcopy(business_data)
            new_b["id"] = business_id
            new_b["nombre"] = str(new_b["nombre"]).strip()
            new_b["nicho"] = str(new_b["nicho"]).strip()
            new_b.setdefault("status", "activo")

            # Initialize channel clusters if missing
            if "cluster_canales" not in new_b or not isinstance(new_b["cluster_canales"], dict):
                new_b["cluster_canales"] = {
                    "youtube_shorts": {
                        "handle": f"@{business_id}_yt",
                        "canal_url": f"https://youtube.com/@{business_id}",
                        "estado": "activo",
                        "seguidores": 0,
                        "reproducciones_totales": 0,
                        "videos_publicados": 0,
                        "ultimo_post": None,
                    },
                    "instagram_reels": {
                        "handle": f"@{business_id}_ig",
                        "canal_url": f"https://instagram.com/{business_id}",
                        "estado": "activo",
                        "seguidores": 0,
                        "reproducciones_totales": 0,
                        "videos_publicados": 0,
                        "ultimo_post": None,
                    },
                    "facebook_reels": {
                        "handle": f"{new_b['nombre']} Official",
                        "canal_url": f"https://facebook.com/{business_id}",
                        "estado": "activo",
                        "seguidores": 0,
                        "reproducciones_totales": 0,
                        "videos_publicados": 0,
                        "ultimo_post": None,
                    },
                }

            # Initialize summary metrics if missing
            new_b.setdefault("historial_metricas", [])
            if "metricas_resumen" not in new_b:
                new_b["metricas_resumen"] = {
                    "videos_hoy": 0,
                    "vistas_hoy": 0,
                    "clics_tienda_hoy": 0,
                    "vistas_ultimos_7_dias": 0,
                    "tasa_conversion_bio_pct": 0.0,
                    "dias_sin_publicar": 0,
                    "account_health_score": 0.0,
                    "health_status": "critico",
                }

            # Compute initial health score
            score_res = self.scorer.calculate_score(new_b)
            new_b["metricas_resumen"]["account_health_score"] = score_res["total_score"]
            new_b["metricas_resumen"]["health_status"] = score_res["health_status"]

            # Timestamps
            now_iso = datetime.now(timezone.utc).isoformat()
            new_b.setdefault("created_at", now_iso)
            new_b["updated_at"] = now_iso

            # Append and persist
            data["businesses"].append(new_b)
            self.storage.save(data)
            return copy.deepcopy(new_b)

    # -------------------------------------------------------------
    # 2. Operation: update_business
    # -------------------------------------------------------------
    def update_business(self, business_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Applies partial updates to an existing business, recalculates health score,
        updates timestamp, and atomically persists.
        Raises KeyError if business_id does not exist.
        """
        business_id = str(business_id).strip().lower()
        with self.storage.lock:
            data = self.storage.load()

            target_idx = -1
            for idx, b in enumerate(data["businesses"]):
                if b.get("id") == business_id:
                    target_idx = idx
                    break

            if target_idx == -1:
                raise KeyError(f"Business '{business_id}' not found")

            current = data["businesses"][target_idx]

            # Apply updates while protecting immutable fields
            for k, v in updates.items():
                if k in ["id", "created_at"]:
                    continue
                if isinstance(v, dict) and isinstance(current.get(k), dict):
                    current[k].update(v)
                else:
                    current[k] = v

            current["updated_at"] = datetime.now(timezone.utc).isoformat()

            # Recalculate health score
            score_res = self.scorer.calculate_score(current)
            if "metricas_resumen" not in current:
                current["metricas_resumen"] = {}
            current["metricas_resumen"]["account_health_score"] = score_res["total_score"]
            current["metricas_resumen"]["health_status"] = score_res["health_status"]

            data["businesses"][target_idx] = current
            self.storage.save(data)
            return copy.deepcopy(current)

    # -------------------------------------------------------------
    # 3. Operation: archive_business
    # -------------------------------------------------------------
    def archive_business(self, business_id: str) -> Dict[str, Any]:
        """
        Non-destructive soft-delete: sets status='archivado', pauses channels,
        records archived_at, and atomically persists.
        Raises KeyError if business_id does not exist.
        """
        business_id = str(business_id).strip().lower()
        with self.storage.lock:
            data = self.storage.load()

            target = None
            for b in data["businesses"]:
                if b.get("id") == business_id:
                    target = b
                    break

            if target is None:
                raise KeyError(f"Business '{business_id}' not found")

            target["status"] = "archivado"
            target["archived_at"] = datetime.now(timezone.utc).isoformat()
            target["updated_at"] = target["archived_at"]

            # Pause active channels
            for ch in target.get("cluster_canales", {}).values():
                if isinstance(ch, dict):
                    ch["estado_previo"] = ch.get("estado", "activo")
                    ch["estado"] = "pausado"

            self.storage.save(data)
            return copy.deepcopy(target)

    # -------------------------------------------------------------
    # 4. Operation: unarchive_business
    # -------------------------------------------------------------
    def unarchive_business(self, business_id: str) -> Dict[str, Any]:
        """
        Restores an archived business to status='activo', restores channels,
        recalculates health score, and atomically persists.
        Raises KeyError if business_id does not exist.
        """
        business_id = str(business_id).strip().lower()
        with self.storage.lock:
            data = self.storage.load()

            target = None
            for b in data["businesses"]:
                if b.get("id") == business_id:
                    target = b
                    break

            if target is None:
                raise KeyError(f"Business '{business_id}' not found")

            target["status"] = "activo"
            if "archived_at" in target:
                del target["archived_at"]
            target["updated_at"] = datetime.now(timezone.utc).isoformat()

            # Restore channel states
            for ch in target.get("cluster_canales", {}).values():
                if isinstance(ch, dict):
                    prev = ch.pop("estado_previo", "activo")
                    ch["estado"] = prev

            # Recalculate health
            score_res = self.scorer.calculate_score(target)
            if "metricas_resumen" in target:
                target["metricas_resumen"]["account_health_score"] = score_res["total_score"]
                target["metricas_resumen"]["health_status"] = score_res["health_status"]

            self.storage.save(data)
            return copy.deepcopy(target)

    # -------------------------------------------------------------
    # 5. Operation: log_metrics
    # -------------------------------------------------------------
    def log_metrics(
        self,
        business_id: str,
        metrics_entry: Dict[str, Any],
        channel: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Appends daily metric snapshot to historial_metricas, updates current
        summary counters, optionally updates channel-specific counters,
        recalculates account_health_score, and atomically persists.
        Raises KeyError if business_id does not exist.
        """
        business_id = str(business_id).strip().lower()
        if not isinstance(metrics_entry, dict):
            raise ValueError("metrics_entry must be a dict")

        with self.storage.lock:
            data = self.storage.load()
            target = None
            for b in data["businesses"]:
                if b.get("id") == business_id:
                    target = b
                    break

            if target is None:
                raise KeyError(f"Business '{business_id}' not found")

            # Standardize entry
            entry = copy.deepcopy(metrics_entry)
            if "fecha" not in entry:
                entry["fecha"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")

            vistas = int(entry.get("vistas", 0))
            videos = int(entry.get("videos_publicados", 0))
            clics = int(entry.get("clics_checkout", entry.get("clics_tienda", 0)))
            pedidos = int(entry.get("pedidos", 0))

            # Append to history
            target.setdefault("historial_metricas", []).append(entry)

            # Update summary
            resumen = target.setdefault("metricas_resumen", {})
            resumen["videos_hoy"] = videos
            resumen["vistas_hoy"] = vistas
            resumen["clics_tienda_hoy"] = clics

            if videos > 0:
                resumen["dias_sin_publicar"] = 0
            elif "dias_sin_publicar" in resumen:
                resumen["dias_sin_publicar"] += 1
            else:
                resumen["dias_sin_publicar"] = 0

            # Calculate 7-day rolling views sum
            recent_7 = target["historial_metricas"][-7:]
            resumen["vistas_ultimos_7_dias"] = sum(e.get("vistas", 0) for e in recent_7)

            # Update conversion bio rate
            if vistas > 0:
                resumen["tasa_conversion_bio_pct"] = round((clics / vistas) * 100.0, 2)

            # Update specific channel if requested
            if channel:
                ch_cluster = target.get("cluster_canales", {})
                if channel in ch_cluster and isinstance(ch_cluster[channel], dict):
                    ch_obj = ch_cluster[channel]
                    ch_obj["reproducciones_totales"] = ch_obj.get("reproducciones_totales", 0) + vistas
                    ch_obj["videos_publicados"] = ch_obj.get("videos_publicados", 0) + videos
                    if videos > 0:
                        ch_obj["ultimo_post"] = datetime.now(timezone.utc).isoformat()

            # Recalculate health score
            score_res = self.scorer.calculate_score(target)
            resumen["account_health_score"] = score_res["total_score"]
            resumen["health_status"] = score_res["health_status"]
            entry["health_score"] = score_res["total_score"]

            target["updated_at"] = datetime.now(timezone.utc).isoformat()
            self.storage.save(data)
            return copy.deepcopy(target)

    # -------------------------------------------------------------
    # 6. Operation: get_business
    # -------------------------------------------------------------
    def get_business(self, business_id: str) -> Dict[str, Any]:
        """Returns business dict by ID. Raises KeyError if not found."""
        business_id = str(business_id).strip().lower()
        data = self.storage.load()
        for b in data["businesses"]:
            if b.get("id") == business_id:
                return copy.deepcopy(b)
        raise KeyError(f"Business '{business_id}' not found")

    # -------------------------------------------------------------
    # 7. Operation: list_businesses
    # -------------------------------------------------------------
    def list_businesses(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        """Lists registered businesses, filtering out archived by default."""
        data = self.storage.load()
        results = []
        for b in data["businesses"]:
            if not include_archived and b.get("status") == "archivado":
                continue
            results.append(copy.deepcopy(b))
        return results

    # -------------------------------------------------------------
    # 8. Operation: filter_businesses
    # -------------------------------------------------------------
    def filter_businesses(
        self,
        niche: Optional[str] = None,
        status: Optional[str] = None,
        platform: Optional[str] = None,
        min_health_score: Optional[float] = None,
        include_archived: bool = True,
    ) -> List[Dict[str, Any]]:
        """Filters businesses across multiple optional criteria."""
        all_b = self.list_businesses(include_archived=include_archived)
        filtered = []

        platform_aliases = {
            "youtube": "youtube_shorts",
            "yt": "youtube_shorts",
            "shorts": "youtube_shorts",
            "instagram": "instagram_reels",
            "ig": "instagram_reels",
            "reels": "instagram_reels",
            "facebook": "facebook_reels",
            "fb": "facebook_reels",
        }

        for b in all_b:
            # Filter by niche
            if niche:
                b_niche = b.get("nicho", "").lower()
                if niche.lower() not in b_niche:
                    continue

            # Filter by status
            if status:
                if b.get("status", "").lower() != status.lower():
                    continue

            # Filter by platform
            if platform:
                target_platform = platform_aliases.get(platform.lower(), platform.lower())
                channels = b.get("cluster_canales", {})
                ch = channels.get(target_platform)
                if not ch or not isinstance(ch, dict) or ch.get("estado") in ["pausado", "inactivo"]:
                    continue

            # Filter by minimum health score
            if min_health_score is not None:
                score = b.get("metricas_resumen", {}).get("account_health_score", 0.0)
                if score < min_health_score:
                    continue

            filtered.append(b)

        return filtered

    # -------------------------------------------------------------
    # Helper: calculate_health_score
    # -------------------------------------------------------------
    def calculate_health_score(
        self,
        business_id_or_data: Union[str, Dict[str, Any]],
        as_of_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Calculates detailed health score breakdown for ID or dict."""
        if isinstance(business_id_or_data, str):
            b_data = self.get_business(business_id_or_data)
        else:
            b_data = business_id_or_data

        return self.scorer.calculate_score(b_data, as_of_date=as_of_date)

    # -------------------------------------------------------------
    # Helper: seed_initial_businesses
    # -------------------------------------------------------------
    def seed_initial_businesses(self, overwrite: bool = False) -> List[Dict[str, Any]]:
        """
        Seeds canonical 4 initial businesses from Dropshipping Hunter
        into data/negocios.json.
        """
        with self.storage.lock:
            data = self.storage.load()
            if data["businesses"] and not overwrite:
                return copy.deepcopy(data["businesses"])

            data["businesses"] = copy.deepcopy(INITIAL_BUSINESSES)
            self.storage.save(data)
            return copy.deepcopy(data["businesses"])

    # -------------------------------------------------------------
    # Helper: _probe_public_channel & refresh_metrics
    # -------------------------------------------------------------
    # -------------------------------------------------------------
    # YouTube Shorts: RSS + public web pages (no key) + optional Data API v3
    # -------------------------------------------------------------
    MAX_VIDEOS_RECIENTES = 10

    @staticmethod
    def _http_text(url: str, headers: Dict[str, str], timeout: float, limit: int = 3_000_000) -> str:
        import urllib.request
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read(limit).decode("utf-8", errors="ignore")

    @staticmethod
    def _parse_count(text: str) -> Optional[int]:
        """'539 views' / '1.2 thousand views' / '1.2K' / '3 million' / 'No views' -> int."""
        import re
        t = str(text or "").strip().lower().replace(",", "")
        if t.startswith("no "):
            return 0
        m = re.search(r"([\d.]+)\s*(k|m|b|thousand|million|billion)?", t)
        if not m:
            return None
        mult = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "billion": 1e9}.get(m.group(2) or "", 1)
        with contextlib.suppress(ValueError):
            return int(round(float(m.group(1)) * mult))
        return None

    @staticmethod
    def _yt_short_page(video_id: str, headers: Dict[str, str], timeout: float) -> Dict[str, Any]:
        """Exact views, likes and publish date from the public /shorts/<id> page."""
        import re
        html = HubEngine._http_text(f"https://www.youtube.com/shorts/{video_id}", headers, timeout)
        out: Dict[str, Any] = {}
        m = re.search(r'"viewCount":"(\d+)"', html)
        if m:
            out["vistas"] = int(m.group(1))
        m = re.search(r'"likeCount":"(\d+)"', html) or re.search(r"along with ([\d,]+) other", html)
        if m:
            out["likes"] = int(m.group(1).replace(",", ""))
        m = re.search(r'"publishDate":"([^"]+)"', html) or re.search(r'"uploadDate":"([^"]+)"', html)
        if m:
            out["fecha"] = m.group(1)
        return out

    @staticmethod
    def _probe_youtube(url: str, headers: Dict[str, str], timeout: float) -> Dict[str, Any]:
        """
        Channel totals + last 10 videos one by one. Sources, all keyless:
        RSS feed (15 newest, views + likes), channel /shorts page (subscribers, ids, titles)
        and each /shorts/<id> page (exact views, likes, date). YT_API_KEY adds comment counts.
        Every source is optional: if one fails (YouTube answers 503 at times) the others still fill in.
        """
        import re
        import xml.etree.ElementTree as ET
        out: Dict[str, Any] = {}
        channel_id = None
        m = re.search(r"/channel/(UC[a-zA-Z0-9_-]{16,30})", url)
        if m:
            channel_id = m.group(1)
        else:
            with contextlib.suppress(Exception):
                cm = re.search(r'"externalId"\s*:\s*"(UC[a-zA-Z0-9_-]{16,30})"', HubEngine._http_text(url, headers, timeout, 2_000_000))
                if cm:
                    channel_id = cm.group(1)
        if not channel_id:
            return out

        videos: Dict[str, Dict[str, Any]] = {}
        order: List[str] = []
        rss_ok = False
        try:
            xml_text = HubEngine._http_text(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}", headers, timeout, 400_000)
            if "<feed" in xml_text:
                ns = {"atom": "http://www.w3.org/2005/Atom", "media": "http://search.yahoo.com/mrss/",
                      "yt": "http://www.youtube.com/xml/schemas/2015"}
                for entry in ET.fromstring(xml_text).findall("atom:entry", ns):
                    vid = (entry.findtext("yt:videoId", "", ns) or "").strip()
                    if not vid:
                        continue
                    st = entry.find(".//media:statistics", ns)
                    rating = entry.find(".//media:starRating", ns)
                    thumb = entry.find(".//media:thumbnail", ns)
                    v: Dict[str, Any] = {"id": vid, "titulo": (entry.findtext("atom:title", "", ns) or "").strip(),
                                         "fecha": (entry.findtext("atom:published", "", ns) or "").strip()}
                    with contextlib.suppress(Exception):
                        v["vistas"] = int(st.attrib["views"])  # type: ignore[union-attr]
                    with contextlib.suppress(Exception):
                        v["likes"] = int(rating.attrib["count"])  # type: ignore[union-attr]
                    if thumb is not None and thumb.attrib.get("url"):
                        v["miniatura"] = thumb.attrib["url"]
                    videos[vid] = v
                    order.append(vid)
                rss_ok = True
        except Exception:
            pass

        shorts_order: List[str] = []
        with contextlib.suppress(Exception):
            html = HubEngine._http_text(f"https://www.youtube.com/channel/{channel_id}/shorts", headers, timeout)
            sm = re.search(r'"accessibilityLabel":"([\d.,]+\s*[KMB]?)\s+subscribers?', html) or \
                re.search(r'"([\d.,]+\s*[KMB]?) subscribers?"', html)
            if sm:
                subs = HubEngine._parse_count(sm.group(1))
                if subs is not None:
                    out["seguidores"] = subs
            for vid, acc in re.findall(r'"entityId":"shorts-shelf-item-([\w-]{11})","accessibilityText":"((?:[^"\\]|\\.)*)"', html):
                v = videos.setdefault(vid, {"id": vid})
                tm = re.match(r"(.*), ([^,]+ views?) - play Short$", acc)
                if tm:
                    v.setdefault("titulo", tm.group(1).encode().decode("unicode_escape", errors="ignore") if "\\u" in tm.group(1) else tm.group(1))
                    approx = HubEngine._parse_count(tm.group(2))
                    if approx is not None and "vistas" not in v:
                        v["vistas"] = approx
                if vid not in shorts_order:
                    shorts_order.append(vid)

        if not videos:
            return out

        # Exact views/likes/date for the newest ones (shorts page lists newest first; RSS too).
        order = shorts_order + [vid for vid in order if vid not in shorts_order]
        candidates = order[:HubEngine.MAX_VIDEOS_RECIENTES + 5]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futs = {pool.submit(HubEngine._yt_short_page, vid, headers, timeout): vid for vid in candidates}
            for fut in concurrent.futures.as_completed(futs):
                with contextlib.suppress(Exception):
                    page = fut.result()
                    v = videos[futs[fut]]
                    for k in ("vistas", "likes"):
                        if isinstance(page.get(k), int):
                            v[k] = max(page[k], int(v.get(k) or 0))
                    if page.get("fecha"):
                        v["fecha"] = page["fecha"]

        api_key = os.environ.get("YT_API_KEY", "").strip()
        if api_key and candidates:
            with contextlib.suppress(Exception):
                api_url = ("https://www.googleapis.com/youtube/v3/videos?part=statistics&id="
                           + ",".join(candidates[:50]) + f"&key={api_key}")
                for item in json.loads(HubEngine._http_text(api_url, {}, timeout)).get("items", []):
                    stv = item.get("statistics", {})
                    v = videos.get(item.get("id"))
                    if v is not None:
                        for src, dst in (("viewCount", "vistas"), ("likeCount", "likes"), ("commentCount", "comentarios")):
                            if str(stv.get(src, "")).isdigit():
                                v[dst] = int(stv[src])

        ordered = sorted(videos.values(), key=lambda v: str(v.get("fecha") or ""), reverse=True)
        total_views = sum(int(v.get("vistas") or 0) for v in ordered)
        out["videos_publicados"] = len(ordered)
        out["reproducciones_totales"] = total_views
        out["fuente_metricas"] = "youtube_rss_publico" if rss_ok else "youtube_web_publico"
        out["_videos_detalle"] = [{"publicado": v["fecha"], "vistas": int(v.get("vistas") or 0)} for v in ordered if v.get("fecha")]
        dates = [v["fecha"] for v in ordered if v.get("fecha")]
        if dates:
            out["ultimo_post"] = dates[0][:10]
        out["videos_recientes"] = [{
            "id": v["id"],
            "titulo": str(v.get("titulo") or "")[:120],
            "fecha": v.get("fecha", ""),
            "vistas": int(v.get("vistas") or 0),
            "likes": v.get("likes"),
            "comentarios": v.get("comentarios"),
            "url": f"https://www.youtube.com/shorts/{v['id']}",
            **({"miniatura": v["miniatura"]} if v.get("miniatura") else {"miniatura": f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg"}),
        } for v in ordered[:HubEngine.MAX_VIDEOS_RECIENTES]]

        # Optional official API: exact channel totals beyond the visible window.
        if api_key:
            with contextlib.suppress(Exception):
                api_url = f"https://www.googleapis.com/youtube/v3/channels?part=statistics&id={channel_id}&key={api_key}"
                stats = (json.loads(HubEngine._http_text(api_url, {}, timeout)).get("items") or [{}])[0].get("statistics", {})
                if stats:
                    if not stats.get("hiddenSubscriberCount"):
                        out["seguidores"] = int(stats.get("subscriberCount", 0))
                    out["reproducciones_totales"] = max(total_views, int(stats.get("viewCount", 0)))
                    out["videos_publicados"] = max(len(ordered), int(stats.get("videoCount", 0)))
                    out["fuente_metricas"] = "youtube_data_api_v3"
        return out

    @staticmethod
    def _probe_public_channel(platform: str, ch_info: Dict[str, Any], timeout: float = 10.0) -> Dict[str, Any]:
        """
        Resiliently probes a public channel URL (YouTube RSS/HTML, Instagram/Facebook meta tags)
        with a short timeout and non-blocking fallback.
        """
        import re
        import urllib.request
        import xml.etree.ElementTree as ET

        url = str(ch_info.get("canal_url") or "")
        if not url.startswith("http") or "example.com" in url:
            return {}
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        }
        out: Dict[str, Any] = {}
        try:
            if platform == "youtube_shorts":
                out = HubEngine._probe_youtube(url, headers, timeout)
            elif platform in ("instagram_reels", "facebook_reels"):
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    html = resp.read(200_000).decode("utf-8", errors="ignore")
                m_desc = re.search(
                    r'<meta\s+(?:property|name)=["\'](?:og:description|description)["\']\s+content=["\']([^"\']+)["\']',
                    html,
                    re.IGNORECASE,
                )
                if m_desc:
                    desc = m_desc.group(1)
                    f_m = re.search(r"([\d,]+)\s+Followers", desc, re.IGNORECASE)
                    if f_m:
                        with contextlib.suppress(ValueError):
                            out["seguidores"] = int(f_m.group(1).replace(",", ""))
                            out["fuente_metricas"] = "meta_og_publico"
        except Exception:
            pass
        if platform in ("instagram_reels", "facebook_reels") and "fuente_metricas" not in out:
            # Meta hides public counters behind login for anonymous visitors: never invent numbers.
            out["fuente_metricas"] = "bloqueado_por_meta_sin_login"
        return out

    # -------------------------------------------------------------
    # Official Meta Graph API (Instagram Reels + Facebook Reels)
    # -------------------------------------------------------------
    META_GRAPH_VERSION = "v21.0"
    META_MAX_REELS = 25

    @staticmethod
    def _meta_token_for(business: Dict[str, Any]) -> str:
        """Per-product token (env named in credenciales_aisladas.api_keys_refs.meta_graph_env),
        else the shared META_GRAPH_ACCESS_TOKEN. Empty string = no token (clean fallback)."""
        refs = ((business.get("credenciales_aisladas") or {}).get("api_keys_refs") or {})
        env_name = str(refs.get("meta_graph_env") or "").strip()
        if env_name and os.environ.get(env_name, "").strip():
            return os.environ[env_name].strip()
        return os.environ.get("META_GRAPH_ACCESS_TOKEN", "").strip()

    @classmethod
    def _graph_get(cls, path: str, params: Dict[str, Any], token: str, timeout: float = 15.0) -> Dict[str, Any]:
        """GET to graph.facebook.com. Token travels in the Authorization header, never in the URL."""
        import urllib.parse
        import urllib.request
        url = f"https://graph.facebook.com/{cls.META_GRAPH_VERSION}/{path.lstrip('/')}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore"))

    @classmethod
    def _graph_rich(cls, path: str, rich_fields: str, basic_fields: str, token: str) -> Dict[str, Any]:
        """Asks for the detailed fields; if Meta rejects one of them, falls back to the basic list."""
        try:
            return cls._graph_get(path, {"fields": rich_fields, "limit": cls.META_MAX_REELS}, token)
        except Exception:
            return cls._graph_get(path, {"fields": basic_fields, "limit": cls.META_MAX_REELS}, token)

    @staticmethod
    def _caption_title(text: Any, limit: int = 80) -> str:
        t = " ".join(str(text or "").split())
        return t if len(t) <= limit else t[:limit - 1].rstrip() + "…"

    @staticmethod
    def _graph_error_text(exc: Exception) -> str:
        msg = ""
        with contextlib.suppress(Exception):
            body = json.loads(exc.read().decode("utf-8", errors="ignore"))  # type: ignore[attr-defined]
            msg = str(body.get("error", {}).get("message", ""))[:160]
        return msg or type(exc).__name__

    @staticmethod
    def _insight_values(payload: Dict[str, Any]) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for item in (payload or {}).get("data", []) or []:
            name = item.get("name")
            vals = item.get("values") or []
            val = item.get("total_value", {}).get("value") if isinstance(item.get("total_value"), dict) else None
            if val is None and vals:
                val = vals[-1].get("value")
            if name and isinstance(val, (int, float)):
                out[name] = int(val)
        return out

    @classmethod
    def _probe_meta_graph(cls, platform: str, ch_info: Dict[str, Any], token: str) -> Dict[str, Any]:
        """
        Real views/reach for Instagram Reels (ig_user_id) and Facebook Reels (fb_page_id)
        through the official Graph API. Returns {} when there is no token or no id;
        on API errors returns {"meta_error": "..."} so the caller keeps the public fallback.
        """
        if not token:
            return {}
        out: Dict[str, Any] = {}
        detalle: List[Dict[str, Any]] = []
        recientes: List[Dict[str, Any]] = []
        try:
            if platform == "instagram_reels":
                ig_id = str(ch_info.get("ig_user_id") or "").strip()
                if not ig_id:
                    return {}
                prof = cls._graph_get(ig_id, {"fields": "followers_count,media_count,username"}, token)
                out["seguidores"] = int(prof.get("followers_count") or 0)
                media = cls._graph_rich(f"{ig_id}/media",
                                        "id,media_type,media_product_type,timestamp,caption,permalink,like_count,comments_count,thumbnail_url",
                                        "id,media_type,media_product_type,timestamp", token)
                views = reach = 0
                reels = [m for m in media.get("data", []) or []
                         if m.get("media_product_type") == "REELS" or m.get("media_type") == "VIDEO"]
                for m in reels:
                    vals: Dict[str, int] = {}
                    for metrics in ("views,reach", "reach"):  # 'views' replaced 'plays' in 2025
                        try:
                            vals = cls._insight_values(cls._graph_get(f"{m['id']}/insights", {"metric": metrics}, token))
                            break
                        except Exception:
                            continue
                    views += vals.get("views", 0)
                    reach += vals.get("reach", 0)
                    detalle.append({"publicado": m.get("timestamp", ""), "vistas": vals.get("views", vals.get("reach", 0))})
                    recientes.append({
                        "id": m.get("id", ""),
                        "titulo": cls._caption_title(m.get("caption")),
                        "fecha": m.get("timestamp", ""),
                        "vistas": vals.get("views", vals.get("reach", 0)),
                        "alcance": vals.get("reach"),
                        "likes": m.get("like_count"),
                        "comentarios": m.get("comments_count"),
                        "url": m.get("permalink") or f"https://www.instagram.com/{prof.get('username', '')}/",
                        **({"miniatura": m["thumbnail_url"]} if m.get("thumbnail_url") else {}),
                    })
                out["videos_publicados"] = len(reels)
                out["reproducciones_totales"] = views or reach
                out["alcance_total"] = reach
            elif platform == "facebook_reels":
                page_id = str(ch_info.get("fb_page_id") or "").strip()
                if not page_id:
                    return {}
                page = cls._graph_get(page_id, {"fields": "followers_count,fan_count,access_token"}, token)
                page_token = page.get("access_token") or token  # system-user token -> page token
                out["seguidores"] = int(page.get("followers_count") or page.get("fan_count") or 0)
                reels_resp = cls._graph_rich(f"{page_id}/video_reels",
                                             "id,created_time,description,permalink_url,picture,"
                                             "likes.summary(true).limit(0),comments.summary(true).limit(0)",
                                             "id,created_time", page_token)
                reels = reels_resp.get("data", []) or []
                views = reach = 0
                avisos: List[str] = []

                def _one_metric(video_id: str, names: Tuple[str, ...]) -> Optional[int]:
                    # One metric per call: if Meta rejects one name, the others still work.
                    fails: List[str] = []
                    for name in names:
                        try:
                            vals = cls._insight_values(cls._graph_get(f"{video_id}/video_insights", {"metric": name}, page_token))
                            if name in vals:
                                return vals[name]
                            fails.append(f"{name}: sin dato")
                        except Exception as exc:  # keep the reason visible instead of a silent 0
                            fails.append(f"{name}: {cls._graph_error_text(exc)}")
                    avisos.extend(fails)  # only when every alternative failed
                    return None

                for r in reels:
                    plays = _one_metric(r["id"], ("blue_reels_play_count", "fb_reels_total_plays", "total_video_views"))
                    # Reels reach: Meta rejects post_impressions_unique / total_video_impressions_unique
                    # for Reels (#100, verified 2026-12-15), so FB only reports plays.
                    views += plays or 0
                    detalle.append({"publicado": r.get("created_time", ""), "vistas": plays or 0})
                    link = str(r.get("permalink_url") or "")
                    if link.startswith("/"):
                        link = "https://www.facebook.com" + link
                    recientes.append({
                        "id": r.get("id", ""),
                        "titulo": cls._caption_title(r.get("description")),
                        "fecha": r.get("created_time", ""),
                        "vistas": plays or 0,
                        "likes": ((r.get("likes") or {}).get("summary") or {}).get("total_count"),
                        "comentarios": ((r.get("comments") or {}).get("summary") or {}).get("total_count"),
                        "url": link or f"https://www.facebook.com/reel/{r.get('id', '')}",
                        **({"miniatura": r["picture"]} if r.get("picture") else {}),
                    })
                if avisos:
                    out["meta_aviso"] = "; ".join(dict.fromkeys(avisos))[:300]
                out["videos_publicados"] = len(reels)
                out["reproducciones_totales"] = views
            else:
                return {}
        except Exception as exc:
            return {"meta_error": cls._graph_error_text(exc)}
        dates = sorted((d["publicado"] for d in detalle if d.get("publicado")), reverse=True)
        if dates:
            out["ultimo_post"] = dates[0][:10]
        out["_videos_detalle"] = detalle
        recientes.sort(key=lambda v: str(v.get("fecha") or ""), reverse=True)
        out["videos_recientes"] = recientes[:cls.MAX_VIDEOS_RECIENTES]
        out["fuente_metricas"] = "meta_graph_api"
        return out

    @classmethod
    def _probe_channel(cls, platform: str, ch_info: Dict[str, Any], meta_token: str = "") -> Dict[str, Any]:
        """Meta Graph API first (when token + id exist), public probe as clean fallback."""
        if platform in ("instagram_reels", "facebook_reels") and meta_token:
            res = cls._probe_meta_graph(platform, ch_info, meta_token)
            if res and "meta_error" not in res:
                return res
            fallback = cls._probe_public_channel(platform, ch_info)
            if res.get("meta_error"):
                fallback["meta_error"] = res["meta_error"]
            return fallback
        return cls._probe_public_channel(platform, ch_info)

    def _load_comments_index(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        data/comentarios_pendientes.json (written by scripts/bandeja_comentarios.py) indexed by the
        video link, so each video shows the real comment texts the inbox already collected.
        """
        path = os.path.join(os.path.dirname(os.path.abspath(self.storage.file_path)), "comentarios_pendientes.json")
        index: Dict[str, List[Dict[str, Any]]] = {}
        with contextlib.suppress(Exception):
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            for bucket in ("preguntas_reales", "quejas_hate", "bot_link"):
                for c in data.get(bucket, []) or []:
                    link = self._norm_link(c.get("permalink"))
                    if link and str(c.get("texto") or "").strip():
                        index.setdefault(link, []).append({
                            "autor": c.get("autor", ""), "texto": str(c.get("texto"))[:300],
                            "fecha": c.get("fecha", ""), "tipo": c.get("tipo", ""),
                        })
        return index

    @staticmethod
    def _norm_link(url: Any) -> str:
        u = str(url or "").strip().lower().split("?")[0].rstrip("/")
        return u.replace("://facebook.com", "://www.facebook.com").replace("://instagram.com", "://www.instagram.com")

    @classmethod
    def _attach_comment_texts(cls, videos: List[Dict[str, Any]], index: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        out = []
        for v in videos:
            v = dict(v)
            link = cls._norm_link(v.get("url"))
            vid = str(v.get("id") or "")
            texts = index.get(link) or []
            if not texts and vid:
                texts = [c for k, lst in index.items() if vid in k for c in lst]
            if texts:
                texts = sorted(texts, key=lambda c: str(c.get("fecha") or ""), reverse=True)[:10]
                v["comentarios_texto"] = texts
                if not isinstance(v.get("comentarios"), int) or v["comentarios"] < len(texts):
                    v["comentarios"] = len(texts)
            out.append(v)
        return out

    @staticmethod
    def _today_sv() -> str:
        """Current calendar date in El Salvador (UTC-6, no DST)."""
        from datetime import timedelta
        return (datetime.now(timezone.utc) - timedelta(hours=6)).strftime("%Y-%m-%d")

    @staticmethod
    def _to_sv_date(iso_str: str) -> Optional[str]:
        from datetime import timedelta
        dt = parse_iso_datetime(iso_str)
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (dt.astimezone(timezone.utc) - timedelta(hours=6)).strftime("%Y-%m-%d")

    def _apply_live_summary(self, target: Dict[str, Any], detalle_videos: List[Dict[str, Any]]) -> None:
        """
        Turns probed public channel totals into the real daily summary:
        vistas_hoy / videos_hoy (delta vs. yesterday's snapshot), 7-day views and
        days without posting. Upserts ONE snapshot per El Salvador date in historial_metricas.
        """
        from datetime import date as _date
        today = self._today_sv()
        channels = target.get("cluster_canales", {}) or {}
        triad = [channels.get(k) for k in ("youtube_shorts", "instagram_reels", "facebook_reels")]
        triad = [c for c in triad if isinstance(c, dict)]
        total_views = sum(int(c.get("reproducciones_totales") or 0) for c in triad)
        total_videos = sum(int(c.get("videos_publicados") or 0) for c in triad)

        history = target.setdefault("historial_metricas", [])
        baseline = None
        for e in reversed(history):
            if isinstance(e, dict) and e.get("fecha", "") < today and "vistas_totales_acum" in e:
                baseline = e
                break

        today_videos = [v for v in detalle_videos if self._to_sv_date(v.get("publicado", "")) == today]
        if baseline is not None:
            vistas_hoy = max(0, total_views - int(baseline.get("vistas_totales_acum") or 0))
            videos_hoy = max(len(today_videos), total_videos - int(baseline.get("videos_totales_acum") or 0))
        else:
            vistas_hoy = sum(int(v.get("vistas") or 0) for v in today_videos)
            videos_hoy = len(today_videos)

        entry = None
        for e in history:
            if isinstance(e, dict) and e.get("fecha") == today and e.get("fuente") == "centinela_sonda":
                entry = e
                break
        if entry is None:
            entry = {"fecha": today, "fuente": "centinela_sonda"}
            history.append(entry)
        entry.update({
            "vistas": vistas_hoy,
            "videos_publicados": videos_hoy,
            "vistas_totales_acum": total_views,
            "videos_totales_acum": total_videos,
        })
        # Keep the file light: last 60 daily snapshots.
        if len(history) > 60:
            del history[:-60]

        resumen = target.setdefault("metricas_resumen", {})
        resumen["vistas_hoy"] = vistas_hoy
        resumen["videos_hoy"] = videos_hoy
        resumen["vistas_ultimos_7_dias"] = sum(
            int(e.get("vistas") or 0) for e in history[-7:] if isinstance(e, dict)
        )
        resumen["vistas_totales"] = total_views
        resumen["videos_totales"] = total_videos
        posts = [c.get("ultimo_post") for c in triad if c.get("ultimo_post")]
        last_dates = [d for d in (self._to_sv_date(str(p)) if "T" in str(p) else str(p)[:10] for p in posts) if d]
        if last_dates:
            with contextlib.suppress(ValueError):
                resumen["dias_sin_publicar"] = max(
                    0, (_date.fromisoformat(today) - _date.fromisoformat(max(last_dates))).days
                )

    def refresh_metrics(
        self,
        target_id: Optional[str] = None,
        business_id: Optional[str] = None,
        probe_live: bool = False,
    ) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        """
        Refreshes follower, view, and post metrics for a specific business or all active businesses.
        When refreshing all (target_id=None), ONLY queries/refreshes businesses with status == "activo",
        keeping businesses in status == "en_preparacion" completely untouched with their default
        scores (75.0) and semaphores intact.
        If a store is later activated to status == "activo", it will automatically be refreshed.
        Probes canonical accounts (YouTube Shorts, Instagram Reels, Facebook Reels)
        with resilient non-blocking fallback if public networks are offline or rate-limited.
        Updates last check timestamps ('ultimo_sondeo', 'refreshed_at'), recomputes
        Account Health Score, and persists atomically to storage.
        """
        import concurrent.futures

        eff_id = target_id if target_id is not None else business_id
        with self.storage.lock:
            data = self.storage.load()
            targets: List[Dict[str, Any]] = []

            if eff_id is not None:
                b_slug = str(eff_id).strip().lower()
                for b in data.get("businesses", []):
                    if b.get("id") == b_slug:
                        targets.append(b)
                        break
                if not targets:
                    raise KeyError(f"Business '{eff_id}' not found in storage")
            else:
                # Active Store Dynamic Refresh: ONLY query/refresh businesses with status == "activo".
                # Keep businesses in status == "en_preparacion" completely untouched with their
                # default scores (75.0) and semaphores intact!
                # If a store is later activated to status: "activo", it will automatically be refreshed.
                targets = [b for b in data.get("businesses", []) if b.get("status") == "activo"]

            now_iso = datetime.now(timezone.utc).isoformat()
            canonical_keys = ["youtube_shorts", "instagram_reels", "facebook_reels"]

            probe_jobs: List[Tuple[Dict[str, Any], str, str]] = []
            for target in targets:
                meta_token = self._meta_token_for(target) if probe_live else ""
                meta_ids = target.get("meta_ids") or {}
                channels = target.setdefault("cluster_canales", {})
                for ch_key in canonical_keys:
                    ch_info = channels.setdefault(ch_key, {
                        "handle": f"@{target.get('id', 'business')}_{ch_key}",
                        "canal_url": f"https://social.example.com/{target.get('id')}",
                        "estado": "activo" if target.get("status") == "activo" else "pausado",
                        "seguidores": 0,
                        "reproducciones_totales": 0,
                        "videos_publicados": 0,
                        "ultimo_post": None,
                    })
                    if isinstance(ch_info, dict):
                        ch_info.setdefault("seguidores", 0)
                        ch_info.setdefault("reproducciones_totales", 0)
                        ch_info.setdefault("videos_publicados", 0)
                        ch_info["ultimo_sondeo"] = now_iso
                        if ch_key == "instagram_reels" and meta_ids.get("ig_user_id"):
                            ch_info.setdefault("ig_user_id", meta_ids["ig_user_id"])
                        if ch_key == "facebook_reels" and meta_ids.get("fb_page_id"):
                            ch_info.setdefault("fb_page_id", meta_ids["fb_page_id"])
                        if probe_live:
                            probe_jobs.append((ch_info, ch_key, meta_token))

            comments_index = self._load_comments_index() if probe_live else {}
            if probe_live and probe_jobs:
                with concurrent.futures.ThreadPoolExecutor(max_workers=9) as pool:
                    fut_map = {
                        pool.submit(self._probe_channel, ch_key, ch_info, tok): ch_info
                        for (ch_info, ch_key, tok) in probe_jobs
                    }
                    for fut in concurrent.futures.as_completed(fut_map):
                        ch_info = fut_map[fut]
                        with contextlib.suppress(Exception):
                            live_res = fut.result()
                            ch_info["_detalle_tmp"] = live_res.get("_videos_detalle", [])
                            if live_res.get("fuente_metricas"):
                                ch_info["fuente_metricas"] = live_res["fuente_metricas"]
                            if live_res.get("meta_error"):
                                ch_info["meta_error"] = live_res["meta_error"]
                            else:
                                ch_info.pop("meta_error", None)
                            if live_res.get("meta_aviso"):
                                ch_info["meta_aviso"] = live_res["meta_aviso"]
                            else:
                                ch_info.pop("meta_aviso", None)
                            if isinstance(live_res.get("alcance_total"), int):
                                ch_info["alcance_total"] = live_res["alcance_total"]
                            for k in ("reproducciones_totales", "videos_publicados"):
                                if isinstance(live_res.get(k), int):
                                    ch_info[k] = max(int(ch_info.get(k) or 0), live_res[k])
                            # Followers can go down: a real reading (> 0) replaces the old one.
                            if isinstance(live_res.get("seguidores"), int) and live_res["seguidores"] > 0:
                                ch_info["seguidores"] = live_res["seguidores"]
                            if isinstance(live_res.get("videos_recientes"), list) and live_res["videos_recientes"]:
                                ch_info["videos_recientes"] = self._attach_comment_texts(
                                    live_res["videos_recientes"], comments_index)
                            if live_res.get("ultimo_post"):
                                ch_info["ultimo_post"] = live_res["ultimo_post"]

            if probe_live:
                for target in targets:
                    detalle: List[Dict[str, Any]] = []
                    for ch in (target.get("cluster_canales") or {}).values():
                        if isinstance(ch, dict):
                            detalle.extend(ch.pop("_detalle_tmp", []) or [])
                    with contextlib.suppress(Exception):
                        self._apply_live_summary(target, detalle)

            for target in targets:
                # Recompute health score
                score_res = self.scorer.calculate_score(target)
                summary = target.setdefault("metricas_resumen", {})
                summary["account_health_score"] = score_res["total_score"]
                summary["health_status"] = score_res["health_status"]

                target["updated_at"] = now_iso
                target["refreshed_at"] = now_iso

            self.storage.save(data)

            if eff_id is not None:
                return copy.deepcopy(targets[0])
            return copy.deepcopy(targets)



# ==============================================================================
# CLI Interface
# ==============================================================================
def build_cli_parser() -> argparse.ArgumentParser:
    """Builds argument parser for Hub Engine command-line interface."""
    parser = argparse.ArgumentParser(
        prog="hub_engine",
        description="Multi-Account Hub Engine — Centro de Mando de Dropshipping Orgánico",
    )
    parser.add_argument(
        "--data-path",
        help="Path to negocios.json storage file (default: data/negocios.json)",
        default=None,
    )
    parser.add_argument(
        "command",
        nargs="?",
        default=None,
        choices=["refresh", "log-metrics", "set-status", "warmup"],
        help="Operational command (e.g. refresh, log-metrics, set-status, warmup)",
    )
    parser.add_argument(
        "--id",
        "--business-id",
        dest="target_id",
        default=None,
        help="Target business ID for commands (e.g. steamfur-pro)",
    )
    parser.add_argument(
        "--all",
        dest="refresh_all",
        action="store_true",
        default=False,
        help="Target all active businesses (used with refresh command)",
    )
    parser.add_argument(
        "--probe-live",
        dest="probe_live",
        action="store_true",
        default=False,
        help="Probe live public URLs of all active channels (YouTube RSS, Instagram, Facebook)",
    )

    action_group = parser.add_mutually_exclusive_group()
    action_group.add_argument(
        "--list",
        action="store_true",
        help="List all active businesses in a formatted terminal table",
    )
    action_group.add_argument(
        "--info",
        metavar="ID",
        help="Display complete details for a specific business ID",
    )
    action_group.add_argument(
        "--health",
        metavar="ID",
        help="Display detailed Account Health Score calculation and breakdown",
    )
    action_group.add_argument(
        "--refresh",
        metavar="ID",
        nargs="?",
        const="DEFAULT",
        help="Refresh metrics for a business ID (or omit ID with --id)",
    )
    action_group.add_argument(
        "--seed",
        action="store_true",
        help="Seed or reset storage with the 4 canonical winner businesses",
    )
    action_group.add_argument(
        "--add",
        metavar="JSON_FILE",
        help="Register a new business from a JSON payload file",
    )
    action_group.add_argument(
        "--archive",
        metavar="ID",
        help="Archive a business (non-destructive soft delete)",
    )
    action_group.add_argument(
        "--unarchive",
        metavar="ID",
        help="Restore an archived business to active status",
    )
    action_group.add_argument(
        "--log-metric",
        metavar="ID",
        help="Log daily metrics for a business (use with --views, --clicks, --posts)",
    )

    # Optional modifier flags
    parser.add_argument("--include-archived", action="store_true", help="Include archived businesses in list")
    parser.add_argument("--views", type=int, default=0, help="Views count for --log-metric")
    parser.add_argument("--clicks", type=int, default=0, help="Store clicks for --log-metric")
    parser.add_argument("--posts", "--videos", dest="posts", type=int, default=0, help="Published posts count for --log-metric")
    parser.add_argument("--day", type=int, default=1, help="Warmup day (1-5) for warmup command")
    parser.add_argument("--channel", help="Optional specific channel key (e.g. youtube_shorts) for --log-metric")

    # Filter arguments
    parser.add_argument("--filter", action="store_true", help="Apply filters to business list")
    parser.add_argument("--niche", help="Filter by niche substring")
    parser.add_argument("--status", help="Filter by status (activo, calentamiento, archivado)")
    parser.add_argument("--platform", help="Filter by platform presence (youtube, instagram, facebook)")
    parser.add_argument("--min-score", type=float, help="Filter by minimum health score")

    return parser


def load_local_env(path: Optional[str] = None) -> int:
    """
    Loads KEY=VALUE lines from multi_account_hub/.env (git-ignored, PC only) into os.environ
    without overriding variables that already exist (GitHub Actions secrets win).
    Same token names as the GitHub secrets: META_GRAPH_ACCESS_TOKEN, META_TOKEN_<PRODUCTO>, YT_API_KEY.
    """
    env_path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    loaded = 0
    if not os.path.exists(env_path):
        return 0
    with open(env_path, "r", encoding="utf-8-sig") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if key and val and not os.environ.get(key):
                os.environ[key] = val
                loaded += 1
    return loaded


def cli_main(argv: Optional[List[str]] = None) -> int:
    """CLI entrypoint."""
    load_local_env()
    parser = build_cli_parser()
    args = parser.parse_args(argv)

    try:
        engine = HubEngine(data_path=args.data_path)
    except Exception as err:
        print(f"[ERROR] Failed to initialize HubEngine: {err}", file=sys.stderr)
        return 1

    target_id = args.target_id or (args.refresh if (args.refresh and args.refresh != "DEFAULT") else None)
    if getattr(args, "refresh_all", False):
        target_id = None

    if args.command == "log-metrics" and target_id:
        args.log_metric = target_id
    elif args.command == "set-status" and target_id and args.status:
        try:
            updated = engine.update_business(target_id, {"status": args.status})
            print(f"[OK] Updated status for '{target_id}' to '{updated.get('status')}'.")
            return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1
    elif args.command == "warmup" and target_id:
        try:
            day_clamped = max(1, min(5, int(args.day)))
            new_status = "activo" if day_clamped >= 5 else "calentamiento"
            updated = engine.update_business(target_id, {"status": new_status, "warmup_day": day_clamped})
            print(f"[OK] Warmup day for '{target_id}' set to {day_clamped}/5 (status={updated.get('status')}).")
            return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    if args.command == "refresh" or args.refresh:
        probe_flag = bool(getattr(args, "probe_live", False))
        try:
            if target_id and not getattr(args, "refresh_all", False):
                refreshed = engine.refresh_metrics(target_id, probe_live=probe_flag)
                chans = refreshed.get("cluster_canales", {})
                yt_subs = chans.get("youtube_shorts", {}).get("seguidores", 0)
                ig_foll = chans.get("instagram_reels", {}).get("seguidores", 0)
                fb_foll = chans.get("facebook_reels", {}).get("seguidores", 0)
                summary = refreshed.get("metricas_resumen", {})
                score = summary.get("account_health_score", 0.0)
                status_health = summary.get("health_status", "desconocido").upper()
                print(f"[OK] Refreshed metrics for '{target_id}' at {refreshed.get('refreshed_at')}.")
                print(f"     YouTube Shorts  : {yt_subs} subs")
                print(f"     Instagram Reels : {ig_foll} followers")
                print(f"     Facebook Reels  : {fb_foll} followers")
                print(f"     Health Score    : {score:.1f}/100 [{status_health}]")
                return 0
            else:
                refreshed_list = engine.refresh_metrics(None, probe_live=probe_flag)
                print(f"[OK] Refreshed metrics for {len(refreshed_list)} active business(es).")
                for b in refreshed_list:
                    score = b.get("metricas_resumen", {}).get("account_health_score", 0.0)
                    print(f"     - {b['id']:<20}: Health {score:>5.1f}p [{b.get('metricas_resumen', {}).get('health_status', '').upper()}]")
                return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    if args.seed:
        seeded = engine.seed_initial_businesses(overwrite=True)
        print(f"[OK] Seeded {len(seeded)} initial winning businesses into storage.")
        return 0

    if args.info:
        try:
            b = engine.get_business(args.info)
            print(json.dumps(b, indent=2, ensure_ascii=False))
            return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    if args.health:
        try:
            breakdown = engine.calculate_health_score(args.health)
            print(f"\n=======================================================")
            print(f" ACCOUNT HEALTH SCORE BREAKDOWN: {args.health}")
            print(f"=======================================================")
            print(f" Total Score   : {breakdown['total_score']} / 100.0 [{breakdown['health_status'].upper()}]")
            bd = breakdown["breakdown"]
            print(f" - Consistency : {bd['consistency_score']} / 35.0 pts")
            print(f" - Momentum    : {bd['momentum_score']} / 30.0 pts")
            print(f" - Recency     : {bd['recency_score']} / 25.0 pts")
            print(f" - Conversion  : {bd['conversion_score']} / 10.0 pts")
            print(f" - Deductions  : -{bd['penalties_deducted']} pts")
            if bd["penalty_reasons"]:
                print(" Deductions breakdown:")
                for r in bd["penalty_reasons"]:
                    print(f"   * {r}")
            if bd["flags"]:
                print(" Alert Flags:")
                for f in bd["flags"]:
                    print(f"   ! {f}")
            print(f"=======================================================\n")
            return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    if args.archive:
        try:
            b = engine.archive_business(args.archive)
            print(f"[OK] Business '{b['id']}' archived successfully.")
            return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    if args.unarchive:
        try:
            b = engine.unarchive_business(args.unarchive)
            print(f"[OK] Business '{b['id']}' restored to active status.")
            return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    if args.log_metric:
        try:
            entry = {
                "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "videos_publicados": args.posts,
                "vistas": args.views,
                "clics_checkout": args.clicks,
            }
            updated = engine.log_metrics(args.log_metric, entry, channel=args.channel)
            score = updated["metricas_resumen"]["account_health_score"]
            print(
                f"[OK] Logged metrics for '{args.log_metric}'. "
                f"Views: {args.views}, Clicks: {args.clicks}, Posts: {args.posts}. "
                f"New Health Score: {score}."
            )
            return 0
        except KeyError as err:
            print(f"[ERROR] {err}", file=sys.stderr)
            return 1

    if args.add:
        try:
            with open(args.add, "r", encoding="utf-8") as f:
                payload = json.load(f)
            added = engine.add_business(payload)
            print(f"[OK] Added business '{added['id']}' ({added['nombre']}).")
            return 0
        except Exception as err:
            print(f"[ERROR] Failed to add business: {err}", file=sys.stderr)
            return 1

    if args.filter:
        businesses = engine.filter_businesses(
            niche=args.niche,
            status=args.status,
            platform=args.platform,
            min_health_score=args.min_score,
            include_archived=args.include_archived,
        )
    else:
        # Default action: list businesses
        businesses = engine.list_businesses(include_archived=args.include_archived)

    # Render terminal table
    print("\n" + "=" * 94)
    print(f" MULTI-ACCOUNT HUB — NEGOCIOS REGISTRADOS ({len(businesses)})")
    print("=" * 94)
    header = f"{'ID':<20} | {'NOMBRE':<22} | {'NICHO':<24} | {'ESTADO':<10} | {'HEALTH':<7}"
    print(header)
    print("-" * 94)
    if not businesses:
        print("  (No hay negocios que coincidan con el criterio seleccionado)")
    else:
        for b in businesses:
            score = b.get("metricas_resumen", {}).get("account_health_score", 0.0)
            status_str = b.get("status", "activo")
            row = (
                f"{b['id'][:19]:<20} | "
                f"{b['nombre'][:21]:<22} | "
                f"{b['nicho'][:23]:<24} | "
                f"{status_str[:9]:<10} | "
                f"{score:>5.1f}p"
            )
            print(row)
    print("=" * 94 + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(cli_main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ecobici_gbfs.py

Cliente oficial GBFS en tiempo real para el sistema ECOBICI CDMX.
Consume `station_information` (caché 24 h) y `station_status` (caché 60 s)
con tolerancia a fallos para nunca interrumpir el cálculo de rutas.
"""

import json
import math
import time
import urllib.request

from src.core.datos_red_transporte import WALK_DETOUR_FACTOR, WALK_SPEED_KMH

GBFS_DISCOVERY_URL = "https://gbfs.mex.lyftbikes.com/gbfs/gbfs.json"
TTL_INFO_SEG = 24 * 3600
TTL_STATUS_SEG = 60
HTTP_TIMEOUT_SEG = 4.0

VELOCIDAD_BICI_KMH = 13.0
BICI_DETOUR_FACTOR = 1.22
TIEMPO_RETIRO_DEVOLUCION_MIN = 1.5

_cache = {
    "feeds_urls": None,
    "info_ts": 0.0,
    "info_por_id": {},
    "status_ts": 0.0,
    "status_por_id": {},
    "en_vivo": False,
}


def _fetch_json(url: str, timeout: float = HTTP_TIMEOUT_SEG):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "MI-Router-CDMX/4.0 (+https://mi-router-cdmx.onrender.com)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _haversine_km(c1, c2) -> float:
    r = 6371.0
    p1, p2 = math.radians(c1[0]), math.radians(c2[0])
    dp = math.radians(c2[0] - c1[0])
    dl = math.radians(c2[1] - c1[1])
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(min(1.0, x)))


def _resolver_urls_feeds():
    if _cache["feeds_urls"] is not None:
        return _cache["feeds_urls"]
    gbfs = _fetch_json(GBFS_DISCOVERY_URL)
    data = gbfs.get("data", {})
    lang_block = data.get("es") or data.get("en") or next(iter(data.values()), {})
    feeds = {f["name"]: f["url"] for f in lang_block.get("feeds", []) if "name" in f and "url" in f}
    if "station_information" in feeds and "station_status" in feeds:
        _cache["feeds_urls"] = {
            "station_information": feeds["station_information"],
            "station_status": feeds["station_status"],
        }
    return _cache["feeds_urls"]


def obtener_cicloestaciones(forzar_actualizacion: bool = False):
    """
    Devuelve el estado consolidado de las cicloestaciones de ECOBICI CDMX:
      {
        "en_vivo": bool,
        "actualizado_en": float | None,
        "total": int,
        "estaciones": [
          {
            "id": str,
            "nombre": str,
            "lat": float,
            "lon": float,
            "capacidad": int,
            "bicis_disponibles": int,
            "puertos_libres": int,
            "activa": bool,
          },
          ...
        ]
      }
    Si la API externa falla, devuelve el último caché válido (o lista vacía) sin lanzar error.
    """
    ahora = time.time()
    necesita_info = forzar_actualizacion or not _cache["info_por_id"] or (ahora - _cache["info_ts"] > TTL_INFO_SEG)
    necesita_status = forzar_actualizacion or not _cache["status_por_id"] or (ahora - _cache["status_ts"] > TTL_STATUS_SEG)

    if necesita_info or necesita_status:
        try:
            urls = _resolver_urls_feeds()
            if urls:
                if necesita_info:
                    raw_info = _fetch_json(urls["station_information"])
                    info_map = {}
                    for st in raw_info.get("data", {}).get("stations", []):
                        sid = str(st.get("station_id", ""))
                        if not sid:
                            continue
                        info_map[sid] = {
                            "id": sid,
                            "nombre": (st.get("name") or f"Cicloestación {sid}").strip(),
                            "lat": round(float(st["lat"]), 6),
                            "lon": round(float(st["lon"]), 6),
                            "capacidad": int(st.get("capacity") or 0),
                        }
                    if info_map:
                        _cache["info_por_id"] = info_map
                        _cache["info_ts"] = ahora

                if necesita_status:
                    raw_st = _fetch_json(urls["station_status"])
                    st_map = {}
                    for st in raw_st.get("data", {}).get("stations", []):
                        sid = str(st.get("station_id", ""))
                        if not sid:
                            continue
                        activa = bool(st.get("is_installed", 1)) and bool(st.get("is_renting", 1)) and bool(st.get("is_returning", 1))
                        st_map[sid] = {
                            "bicis_disponibles": int(st.get("num_bikes_available") or 0),
                            "puertos_libres": int(st.get("num_docks_available") or 0),
                            "activa": activa,
                        }
                    if st_map:
                        _cache["status_por_id"] = st_map
                        _cache["status_ts"] = ahora
                        _cache["en_vivo"] = True
        except Exception:
            # Tolerancia a fallos: conservar último caché disponible o responder degradado
            if not _cache["status_por_id"]:
                _cache["en_vivo"] = False

    estaciones = []
    for sid, info in _cache["info_por_id"].items():
        st = _cache["status_por_id"].get(sid)
        if not st:
            continue
        estaciones.append(
            {
                **info,
                "bicis_disponibles": st["bicis_disponibles"],
                "puertos_libres": st["puertos_libres"],
                "activa": st["activa"],
            }
        )

    return {
        "en_vivo": bool(_cache["en_vivo"] and estaciones),
        "actualizado_en": _cache["status_ts"] or None,
        "total": len(estaciones),
        "estaciones": estaciones,
    }


def buscar_cicloestaciones_cercanas(
    estaciones,
    lat: float,
    lon: float,
    radio_max_m: int = 550,
    requiere_bici: bool = False,
    requiere_puerto: bool = False,
    limit: int = 4,
):
    """
    Busca cicloestaciones activas cercanas a (lat, lon) que cumplan con disponibilidad real
    de bicicletas o puertos libres. Devuelve [(estacion_dict, tiempo_caminata_min, distancia_m)].
    """
    vel_walk = WALK_SPEED_KMH if WALK_SPEED_KMH > 0 else 4.5
    punto = (float(lat), float(lon))
    hits = []

    for est in estaciones or ():
        if not est.get("activa", True):
            continue
        if requiere_bici and int(est.get("bicis_disponibles", 0)) < 1:
            continue
        if requiere_puerto and int(est.get("puertos_libres", 0)) < 1:
            continue
        # Filtro rápido por caja (~600 m)
        if abs(est["lat"] - punto[0]) > 0.007 or abs(est["lon"] - punto[1]) > 0.007:
            continue
        dist_m = int(round(_haversine_km(punto, (est["lat"], est["lon"])) * 1000.0 * WALK_DETOUR_FACTOR))
        if dist_m > radio_max_m:
            continue
        t_walk = (dist_m / 1000.0) / vel_walk * 60.0
        hits.append((dist_m, t_walk, est))

    hits.sort(key=lambda x: (x[0], -x[2].get("bicis_disponibles", 0)))
    return [(est, t_walk, dist_m) for dist_m, t_walk, est in hits[:limit]]


def calcular_tramo_bici(coord_a, coord_b):
    """Estima (tiempo_min, distancia_km) pedaleando en Ecobici entre dos cicloestaciones."""
    dist_km = _haversine_km(coord_a, coord_b) * BICI_DETOUR_FACTOR
    tiempo_min = (dist_km / VELOCIDAD_BICI_KMH) * 60.0 + TIEMPO_RETIRO_DEVOLUCION_MIN
    return round(tiempo_min, 1), round(dist_km, 2)

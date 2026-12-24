"""
Enrutamiento peatonal y ciclista sobre calles reales mediante OpenStreetMap (OSRM).
Sin API keys, con caché en memoria, ejecución en paralelo y respaldo silencioso
a línea recta si el servicio externo no responde.
"""

from concurrent.futures import ThreadPoolExecutor
import json
import math
import threading
import time
import urllib.error
import urllib.request


_OSRM_ENDPOINTS = {
    "foot": "https://routing.openstreetmap.de/routed-foot/route/v1/foot/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson",
    "bike": "https://routing.openstreetmap.de/routed-bike/route/v1/bike/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson",
}

_USER_AGENT = "MI-Router-CDMX/4.0 (https://github.com/Fernandohj/Mexico-City-Transit-Optimizer)"
_CACHE_TTL_S = 24 * 3600
_CACHE_MAX_ITEMS = 500
_VELOCIDAD_PIE_M_MIN = 75.0

_CACHE_LOCK = threading.Lock()
_CACHE = {}


def _haversine_m(c1, c2) -> float:
    lat1, lon1 = c1[0], c1[1]
    lat2, lon2 = c2[0], c2[1]
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2.0) ** 2
    )
    return 6371000.0 * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def obtener_ruta_calle(coord_desde, coord_hacia, perfil="foot", timeout_s=3.0):
    """
    Consulta el trazado real sobre banquetas/calles (perfil='foot') o ciclovías/calles
    (perfil='bike'). Devuelve {'coords': [[lat, lon], ...], 'distancia_m': int, 'tiempo_min': float}
    o None si falla o no aplica.
    """
    if not coord_desde or not coord_hacia:
        return None
    plantilla = _OSRM_ENDPOINTS.get(perfil)
    if not plantilla:
        return None

    dist_recta_m = _haversine_m(coord_desde, coord_hacia)
    if dist_recta_m < 15.0:
        return None

    lat1, lon1 = round(float(coord_desde[0]), 5), round(float(coord_desde[1]), 5)
    lat2, lon2 = round(float(coord_hacia[0]), 5), round(float(coord_hacia[1]), 5)
    clave = (perfil, lat1, lon1, lat2, lon2)
    ahora = time.time()

    with _CACHE_LOCK:
        hit = _CACHE.get(clave)
        if hit and (ahora - hit[0]) < _CACHE_TTL_S:
            return hit[1]

    url = plantilla.format(lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        rutas = data.get("routes") or []
        if not rutas:
            return None
        rt = rutas[0]
        dist_m = float(rt.get("distance", 0.0))
        dur_s = float(rt.get("duration", 0.0))
        raw_coords = (rt.get("geometry") or {}).get("coordinates") or []
        if len(raw_coords) < 2 or dist_m <= 0:
            return None

        # Descartar rodeos anómalos de red desconectada (>6x la recta y >4 km)
        if dist_m > max(4000.0, dist_recta_m * 6.0):
            return None

        coords_latlon = [[round(float(c[1]), 6), round(float(c[0]), 6)] for c in raw_coords]
        # Anclar exactamente al punto de origen y destino del mapa
        if _haversine_m(coord_desde, coords_latlon[0]) > 5.0:
            coords_latlon.insert(0, [round(float(coord_desde[0]), 6), round(float(coord_desde[1]), 6)])
        if _haversine_m(coord_hacia, coords_latlon[-1]) > 5.0:
            coords_latlon.append([round(float(coord_hacia[0]), 6), round(float(coord_hacia[1]), 6)])

        if perfil == "foot":
            tiempo_min = round(max(0.5, dist_m / _VELOCIDAD_PIE_M_MIN), 1)
        else:
            tiempo_min = round(max(1.0, dur_s / 60.0), 1)

        resultado = {
            "coords": coords_latlon,
            "distancia_m": int(round(dist_m)),
            "tiempo_min": tiempo_min,
        }
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None

    with _CACHE_LOCK:
        if len(_CACHE) >= _CACHE_MAX_ITEMS:
            # Eliminar la entrada más antigua
            vieja = min(_CACHE.items(), key=lambda kv: kv[1][0])[0]
            _CACHE.pop(vieja, None)
        _CACHE[clave] = (ahora, resultado)

    return resultado


def enriquecer_ruta_con_calles(info, obtener_coord_fn=None, timeout_s=3.0):
    """
    Enriquece in-place una ruta calculada con geometría real sobre calles para:
    - caminata_directa, acceso_pie y egreso_pie (perfil peatonal)
    - transbordos exteriores >= 50 m (excluyendo túneles internos Metro-Metro)
    - segmentos ECOBICI (perfil ciclista)
    Actualiza distancias y tiempos reales manteniendo consistencia con tiempo_min total.
    """
    if not info:
        return info

    tareas = []

    directa = info.get("caminata_directa")
    if directa and directa.get("coord_desde") and directa.get("coord_hacia"):
        tareas.append(("directa", directa, directa["coord_desde"], directa["coord_hacia"], "foot"))

    acceso = info.get("acceso_pie")
    if acceso and acceso.get("coord_desde") and acceso.get("coord_hacia"):
        tareas.append(("acceso", acceso, acceso["coord_desde"], acceso["coord_hacia"], "foot"))

    egreso = info.get("egreso_pie")
    if egreso and egreso.get("coord_desde") and egreso.get("coord_hacia"):
        tareas.append(("egreso", egreso, egreso["coord_desde"], egreso["coord_hacia"], "foot"))

    # Transbordos exteriores de >= 50 m (evita consultar túneles subterráneos Metro <-> Metro)
    lineas_metro = {"L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8", "L9", "LA", "LB", "L12"}
    for tb in info.get("transbordos", []):
        dist_tb = tb.get("distancia_m") or 0
        if dist_tb < 50:
            continue
        if tb.get("desde_linea") in lineas_metro and tb.get("hacia_linea") in lineas_metro:
            continue
        c1 = tb.get("desde_coord")
        c2 = tb.get("hacia_coord")
        if (not c1 or not c2) and obtener_coord_fn:
            c1 = c1 or obtener_coord_fn(tb["desde_linea"], tb["desde"])
            c2 = c2 or obtener_coord_fn(tb["hacia_linea"], tb["hacia"])
        if c1 and c2:
            tareas.append(("transbordo", tb, c1, c2, "foot"))

    # Segmentos ECOBICI (perfil ciclista)
    for seg in info.get("segmentos", []):
        if seg.get("sistema") == "ECOBICI":
            coords_exp = seg.get("coords_explicitas")
            if coords_exp and len(coords_exp) >= 2:
                tareas.append(("ecobici", seg, coords_exp[0], coords_exp[-1], "bike"))

    if not tareas:
        return info

    resultados = []
    if len(tareas) == 1:
        _, _, c1, c2, perf = tareas[0]
        resultados.append(obtener_ruta_calle(c1, c2, perfil=perf, timeout_s=timeout_s))
    else:
        with ThreadPoolExecutor(max_workers=min(4, len(tareas))) as pool:
            futs = [
                pool.submit(obtener_ruta_calle, c1, c2, perf, timeout_s)
                for _, _, c1, c2, perf in tareas
            ]
            for fut in futs:
                try:
                    resultados.append(fut.result(timeout=timeout_s + 0.5))
                except Exception:
                    resultados.append(None)

    delta_tiempo_min = 0.0
    delta_dist_km = 0.0

    for (tipo, obj, _, _, _), res in zip(tareas, resultados):
        if not res:
            continue
        obj["geometria"] = res["coords"]

        if tipo in ("directa", "acceso", "egreso"):
            prev_t = float(obj.get("tiempo_min") or 0.0)
            prev_m = float(obj.get("distancia_m") or 0.0)
            obj["distancia_m"] = res["distancia_m"]
            obj["tiempo_min"] = res["tiempo_min"]
            delta_tiempo_min += res["tiempo_min"] - prev_t
            delta_dist_km += (res["distancia_m"] - prev_m) / 1000.0
        elif tipo == "ecobici":
            prev_t = float(obj.get("tiempo_min") or 0.0)
            prev_km = float(obj.get("distancia_km") or 0.0)
            nuevo_km = round(res["distancia_m"] / 1000.0, 2)
            # Mantener +2 min de desanclaje/anclaje en cicloestación
            nuevo_t = round(res["tiempo_min"] + 2.0, 1)
            obj["distancia_km"] = nuevo_km
            obj["tiempo_min"] = nuevo_t
            delta_tiempo_min += nuevo_t - prev_t
            delta_dist_km += nuevo_km - prev_km
        elif tipo == "transbordo":
            # Actualizar solo distancia peatonal real + diferencia de caminata preservando espera de vehículo
            prev_m = float(obj.get("distancia_m") or 0.0)
            diff_walk_min = (res["distancia_m"] - prev_m) / _VELOCIDAD_PIE_M_MIN
            if abs(diff_walk_min) >= 0.2:
                prev_t = float(obj.get("tiempo_min") or 0.0)
                nuevo_t = round(max(0.5, prev_t + diff_walk_min), 1)
                obj["tiempo_min"] = nuevo_t
                delta_tiempo_min += nuevo_t - prev_t
            obj["distancia_m"] = res["distancia_m"]

    if delta_tiempo_min != 0.0:
        info["tiempo_min"] = round(max(0.0, float(info.get("tiempo_min") or 0.0) + delta_tiempo_min), 1)
    if delta_dist_km != 0.0:
        info["distancia_total_km"] = round(
            max(0.0, float(info.get("distancia_total_km") or 0.0) + delta_dist_km), 2
        )

    return info

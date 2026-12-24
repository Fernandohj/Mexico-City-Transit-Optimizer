#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
buscador_rutas.py

Lógica principal para encontrar la ruta óptima en la red de
transporte público de la CDMX (Metro, Metrobús, Trolebús), con:
- Cálculo dinámico de tiempos de viaje y caminata en transbordos usando coordenadas GPS.
- Bloqueo de estaciones individuales, tramos y rangos completos por línea.
- Optimización multiobjetivo (rápida, barata, equilibrada).
"""

import heapq
import math
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone, timedelta

from src.core.datos_red_transporte import (
    metro_lines,
    metrobus_lines,
    trolebus_lines,
    cablebus_lines,
    tren_ligero_lines,
    suburbano_lines,
    interurbano_lines,
    pumabus_lines,
    rtp_lines,
    rutas_dirigidas_rtp,
    TIME_METRO,
    TIME_METROBUS,
    TIME_TROLEBUS,
    TIME_CABLEBUS,
    TIME_TREN_LIGERO,
    TIME_SUBURBANO,
    TIME_INTERURBANO,
    TIME_PUMABUS,
    TIME_RTP,
    TRANSFER_PENALTY,
    FARE_METRO,
    FARE_METROBUS,
    FARE_TROLEBUS,
    FARE_CABLEBUS,
    FARE_TREN_LIGERO,
    FARE_SUBURBANO,
    SUBURBANO_TARIFAS_KM,
    FARE_INTERURBANO,
    FARE_PUMABUS,
    FARE_RTP,
    WALK_SPEED_KMH,
    WALK_DETOUR_FACTOR,
    TRANSFER_BASE_SAME_SYSTEM,
    TRANSFER_BASE_DIFF_SYSTEM,
    SPEED_METRO_KMH,
    SPEED_METROBUS_KMH,
    SPEED_TROLEBUS_KMH,
    SPEED_CABLEBUS_KMH,
    SPEED_TREN_LIGERO_KMH,
    SPEED_SUBURBANO_KMH,
    SPEED_INTERURBANO_KMH,
    SPEED_PUMABUS_KMH,
    SPEED_RTP_KMH,
    DWELL_METRO_MIN,
    DWELL_METROBUS_MIN,
    DWELL_TROLEBUS_MIN,
    DWELL_CABLEBUS_MIN,
    DWELL_TREN_LIGERO_MIN,
    DWELL_SUBURBANO_MIN,
    DWELL_INTERURBANO_MIN,
    DWELL_PUMABUS_MIN,
    DWELL_RTP_MIN,
    SISTEMAS_TRANSBORDO_GRATUITO,
    TARIFAS_LINEA,
    homonimos_por_zona,
    transbordos_alias,
    obtener_coordenada,
)

SISTEMAS_LINEAS = {
    "METRO": metro_lines,
    "METROBUS": metrobus_lines,
    "TROLEBUS": trolebus_lines,
    "CABLEBUS": cablebus_lines,
    "TREN_LIGERO": tren_ligero_lines,
    "SUBURBANO": suburbano_lines,
    "INTERURBANO": interurbano_lines,
    "PUMABUS": pumabus_lines,
    "RTP": rtp_lines,
}

# Caché en memoria del grafo completo y tabla de Landmarks (ALT) para A*
_CACHE_GRAFO_BASE = None
_CACHE_ALT_LANDMARKS = None

# Estaciones ancla estratégicas en los extremos de la CDMX para A* con Landmarks (ALT)
LANDMARKS_CDMX = [
    ("Indios Verdes", "METRO", "L3"),
    ("Cuatro Caminos", "METRO", "L2"),
    ("Pantitlán", "METRO", "L1"),
    ("Xochimilco", "TREN_LIGERO", "TL1"),
    ("Santa Fe", "INTERURBANO", "INS1"),
    ("Universidad", "METRO", "L3"),
    ("Constitución de 1917", "METRO", "L8"),
    ("Buenavista", "SUBURBANO", "SUB1"),
]

# Tamaño de celda del Spatial Grid (~275 m en latitud/longitud de CDMX)
SPATIAL_GRID_DEG = 0.0025
RTP_TRANSFER_MAX_WALK_M = 250
# Esperas realistas en calle al abordar camiones RTP en transbordo
RTP_TRANSFER_WAIT_MIN = 8.0
RTP_TO_RTP_WAIT_MIN = 12.0
NOCHEBUS_WAIT_MIN = 25.0


def _es_horario_nochebus_cdmx() -> bool:
    """Devuelve True solo entre 00:00 y 05:00 hora oficial de la CDMX (UTC-6)."""
    hora_cdmx = datetime.now(timezone(timedelta(hours=-6))).hour
    return 0 <= hora_cdmx < 5


def _es_linea_nochebus(linea: str) -> bool:
    return "nocheb" in normalizar(linea)

# Velocidad comercial máxima de la red (respaldo Haversine admisible para pines)
VELOCIDAD_MAXIMA_RED_KMH = max(
    SPEED_METRO_KMH,
    SPEED_METROBUS_KMH,
    SPEED_TROLEBUS_KMH,
    SPEED_CABLEBUS_KMH,
    SPEED_TREN_LIGERO_KMH,
    SPEED_SUBURBANO_KMH,
    SPEED_INTERURBANO_KMH,
    SPEED_PUMABUS_KMH,
    SPEED_RTP_KMH,
    90.0,
)


# Utilidades geográficas y de texto
def normalizar(texto: str) -> str:
    """Normaliza un nombre de estación: minúsculas, sin acentos ni signos separadores."""
    if texto is None:
        return ""
    t = texto.strip().lower()
    t = unicodedata.normalize("NFD", t)
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    for ch in ["(", ")", "/", "-", "—", "–", "."]:
        t = t.replace(ch, " ")
    return " ".join(t.split())


def distancia_haversine_km(coord_a, coord_b) -> float:
    """Calcula la distancia geodésica en kilómetros entre dos puntos [lat, lon]."""
    if not coord_a or not coord_b:
        return 0.0
    lat1, lon1 = coord_a
    lat2, lon2 = coord_b
    if lat1 == lat2 and lon1 == lon2:
        return 0.0
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(min(1.0, x)))


def calcular_tiempo_transbordo(nodo_a, nodo_b):
    """
    Estima tiempo de transbordo (min) y distancia real de caminata (m) entre dos nodos.
    Considera distancia Haversine * factor de rodeo urbano / velocidad de caminata,
    más el tiempo base de espera/acceso al andén.
    """
    coord_a = obtener_coordenada(nodo_a[2], nodo_a[0])
    coord_b = obtener_coordenada(nodo_b[2], nodo_b[0])
    if not coord_a or not coord_b:
        return float(TRANSFER_PENALTY), None

    dist_linea_recta_km = distancia_haversine_km(coord_a, coord_b)
    dist_caminata_km = dist_linea_recta_km * WALK_DETOUR_FACTOR
    velocidad = WALK_SPEED_KMH if WALK_SPEED_KMH > 0 else 4.5
    tiempo_caminata_min = (dist_caminata_km / velocidad) * 60.0

    if nodo_b[1] == "RTP":
        if _es_linea_nochebus(nodo_b[2]):
            base_espera = NOCHEBUS_WAIT_MIN
        elif nodo_a[1] == "RTP":
            base_espera = RTP_TO_RTP_WAIT_MIN
        else:
            base_espera = RTP_TRANSFER_WAIT_MIN
    else:
        base_espera = (
            TRANSFER_BASE_SAME_SYSTEM
            if nodo_a[1] == nodo_b[1]
            else TRANSFER_BASE_DIFF_SYSTEM
        )
    tiempo_total = round(base_espera + tiempo_caminata_min, 2)
    metros_caminata = int(round(dist_caminata_km * 1000))
    return tiempo_total, metros_caminata


def calcular_tiempo_tramo(nodo_a, nodo_b, sistema: str, tiempo_respaldo: float):
    """
    Estima tiempo de viaje (min) y distancia (km) entre dos estaciones consecutivas
    usando coordenadas GPS, velocidad comercial del sistema y tiempo de parada.
    """
    coord_a = obtener_coordenada(nodo_a[2], nodo_a[0])
    coord_b = obtener_coordenada(nodo_b[2], nodo_b[0])
    if not coord_a or not coord_b:
        return float(tiempo_respaldo), 0.0

    dist_km = distancia_haversine_km(coord_a, coord_b)
    velocidades = {
        "METRO": (SPEED_METRO_KMH, DWELL_METRO_MIN),
        "METROBUS": (SPEED_METROBUS_KMH, DWELL_METROBUS_MIN),
        "TROLEBUS": (SPEED_TROLEBUS_KMH, DWELL_TROLEBUS_MIN),
        "CABLEBUS": (SPEED_CABLEBUS_KMH, DWELL_CABLEBUS_MIN),
        "TREN_LIGERO": (SPEED_TREN_LIGERO_KMH, DWELL_TREN_LIGERO_MIN),
        "SUBURBANO": (SPEED_SUBURBANO_KMH, DWELL_SUBURBANO_MIN),
        "INTERURBANO": (SPEED_INTERURBANO_KMH, DWELL_INTERURBANO_MIN),
        "PUMABUS": (SPEED_PUMABUS_KMH, DWELL_PUMABUS_MIN),
        "RTP": (SPEED_RTP_KMH, DWELL_RTP_MIN),
    }
    vel_kmh, dwell_min = velocidades.get(sistema, (20.0, 0.5))
    vel_kmh = vel_kmh if vel_kmh > 0 else 20.0
    tiempo = round(max(0.75, (dist_km / vel_kmh) * 60.0 + dwell_min), 2)
    return tiempo, dist_km


def calcular_tarifa_suburbano_por_km(dist_km: float):
    """
    Devuelve (tarifa_mxn, etiqueta) oficial del Tren Suburbano según distancia recorrida:
    - Viaje corto (0 - 12.89 km): $11.50
    - Viaje medio (12.90 - 25.59 km): $26.50
    - Viaje largo (> 25.59 km): $40.00
    """
    if not SUBURBANO_TARIFAS_KM:
        return float(FARE_SUBURBANO), "Tarifa base"
    for tramo in SUBURBANO_TARIFAS_KM:
        if dist_km <= tramo["max_km"]:
            return float(tramo["tarifa"]), tramo.get("etiqueta", "")
    ultimo = SUBURBANO_TARIFAS_KM[-1]
    return float(ultimo["tarifa"]), ultimo.get("etiqueta", "")


def _distancia_suburbano_entre(linea: str, est_a: str, est_b: str) -> float:
    """Distancia acumulada sobre la vía del Tren Suburbano entre dos estaciones."""
    if est_a == est_b:
        return 0.0
    estaciones = suburbano_lines.get(linea, [])
    if est_a not in estaciones or est_b not in estaciones:
        return distancia_haversine_km(
            obtener_coordenada(linea, est_a),
            obtener_coordenada(linea, est_b),
        )
    i, j = estaciones.index(est_a), estaciones.index(est_b)
    if i > j:
        i, j = j, i
    total = 0.0
    for k in range(i, j):
        total += distancia_haversine_km(
            obtener_coordenada(linea, estaciones[k]),
            obtener_coordenada(linea, estaciones[k + 1]),
        )
    return total


def obtener_tarifa_nodo(nodo) -> float:
    """Devuelve la tarifa de entrada en MXN para un nodo (estacion, sistema, linea)."""
    _, sistema, linea = nodo
    if linea in TARIFAS_LINEA:
        return TARIFAS_LINEA[linea]
    if sistema == "SUBURBANO":
        return calcular_tarifa_suburbano_por_km(0.0)[0]
    tarifas_sistema = {
        "METRO": FARE_METRO,
        "METROBUS": FARE_METROBUS,
        "TROLEBUS": FARE_TROLEBUS,
        "CABLEBUS": FARE_CABLEBUS,
        "TREN_LIGERO": FARE_TREN_LIGERO,
        "SUBURBANO": FARE_SUBURBANO,
        "INTERURBANO": FARE_INTERURBANO,
        "PUMABUS": FARE_PUMABUS,
        "RTP": FARE_RTP,
    }
    return tarifas_sistema.get(sistema, 0)


# Bloqueo por rangos de estaciones
def _resolver_indices_rango(sistema: str, linea: str, estacion_inicio: str, estacion_fin: str):
    sis = sistema.strip().upper()
    lineas_dict = SISTEMAS_LINEAS.get(sis)
    if lineas_dict is None or linea not in lineas_dict:
        raise ValueError(f"Línea no encontrada: {sistema} / {linea}")

    estaciones = lineas_dict[linea]
    n_ini = normalizar(estacion_inicio)
    n_fin = normalizar(estacion_fin)

    indices_ini = [i for i, e in enumerate(estaciones) if normalizar(e) == n_ini]
    indices_fin = [i for i, e in enumerate(estaciones) if normalizar(e) == n_fin]
    if not indices_ini:
        raise ValueError(f"Estación '{estacion_inicio}' no pertenece a {linea}")
    if not indices_fin:
        raise ValueError(f"Estación '{estacion_fin}' no pertenece a {linea}")

    # Si una estación aparece repetida en un circuito (ej. T8), elegimos el tramo más corto
    mejor_par = min(
        ((i, j) for i in indices_ini for j in indices_fin),
        key=lambda par: abs(par[0] - par[1]),
    )
    i, j = min(mejor_par), max(mejor_par)
    return sis, estaciones, i, j


def obtener_estaciones_en_rango(
    sistema: str,
    linea: str,
    estacion_inicio: str,
    estacion_fin: str,
    incluir_extremos: bool = True,
):
    """
    Devuelve la lista ordenada de estaciones comprendidas entre `estacion_inicio` y
    `estacion_fin` en la línea indicada.
    Si `incluir_extremos=False`, devuelve solo las estaciones estrictamente intermedias.
    """
    _, estaciones, i, j = _resolver_indices_rango(sistema, linea, estacion_inicio, estacion_fin)
    if incluir_extremos:
        sublista = estaciones[i : j + 1]
    else:
        sublista = estaciones[i + 1 : j]
    return list(dict.fromkeys(sublista))


def obtener_tramos_en_rango(sistema: str, linea: str, estacion_inicio: str, estacion_fin: str):
    """Devuelve la lista de pares consecutivos (a, b) comprendidos en el rango."""
    _, estaciones, i, j = _resolver_indices_rango(sistema, linea, estacion_inicio, estacion_fin)
    return [(estaciones[k], estaciones[k + 1]) for k in range(i, j)]


# Construcción del grafo multimodal
def construir_grafo(
    estaciones_cerradas=None,
    tramos_cerrados=None,
    rangos_cerrados=None,
    sistemas_excluidos=None,
    max_caminata_transbordo_m=None,
):
    """
    Construye el grafo multimodal de transporte con tiempos dinámicos basados en GPS.
    Incluye aristas dirigidas (ida/vuelta) para las 114 rutas de RTP e índice espacial
    (Spatial Grid O(N)) para transbordos por cercanía geográfica.
    """
    global _CACHE_GRAFO_BASE, _CACHE_ALT_LANDMARKS
    es_noche = _es_horario_nochebus_cdmx()
    sin_restricciones = (
        not estaciones_cerradas
        and not tramos_cerrados
        and not rangos_cerrados
        and not sistemas_excluidos
        and max_caminata_transbordo_m is None
    )
    if sin_restricciones and _CACHE_GRAFO_BASE is not None and _CACHE_GRAFO_BASE[0] == es_noche:
        return _CACHE_GRAFO_BASE[1], _CACHE_GRAFO_BASE[2]

    excluidos = {s.strip().upper() for s in (sistemas_excluidos or []) if s and str(s).strip()}
    nombres_cerrados = set()
    nodos_cerrados = set()

    for item in estaciones_cerradas or []:
        if isinstance(item, (tuple, list)) and len(item) == 3:
            est, sis, lin = item
            nodos_cerrados.add((normalizar(est), sis.upper(), str(lin)))
        elif isinstance(item, str) and item.strip():
            nombres_cerrados.add(normalizar(item))

    closed_segments_norm = set()
    closed_line_segments = set()

    for seg in tramos_cerrados or []:
        if isinstance(seg, (tuple, list)) and len(seg) == 4:
            a, b, sys_name, lin = seg
            na, nb, s_up, l_str = normalizar(a), normalizar(b), sys_name.upper(), str(lin)
            closed_line_segments.add((na, nb, s_up, l_str))
            closed_line_segments.add((nb, na, s_up, l_str))
        elif isinstance(seg, (tuple, list)) and len(seg) == 3:
            a, b, sys_name = seg
            closed_segments_norm.add((normalizar(a), normalizar(b), sys_name.upper()))
            closed_segments_norm.add((normalizar(b), normalizar(a), sys_name.upper()))
        elif isinstance(seg, (tuple, list)) and len(seg) == 2:
            a, b = seg
            closed_segments_norm.add((normalizar(a), normalizar(b), "ANY"))
            closed_segments_norm.add((normalizar(b), normalizar(a), "ANY"))
        elif isinstance(seg, str) and "-" in seg:
            a, b = seg.split("-", 1)
            closed_segments_norm.add((normalizar(a), normalizar(b), "ANY"))
            closed_segments_norm.add((normalizar(b), normalizar(a), "ANY"))

    # Expandir rangos cerrados por línea
    for rango in rangos_cerrados or []:
        if isinstance(rango, dict):
            sis = rango["sistema"]
            lin = rango["linea"]
            ini = rango["inicio"]
            fin = rango["fin"]
            incluir_extremos = rango.get("incluir_extremos", True)
        elif isinstance(rango, (tuple, list)) and len(rango) in (4, 5):
            sis, lin, ini, fin = rango[:4]
            incluir_extremos = rango[4] if len(rango) == 5 else True
        else:
            continue

        sis_up = sis.strip().upper()
        lin_str = str(lin)
        for est in obtener_estaciones_en_rango(sis_up, lin_str, ini, fin, incluir_extremos=incluir_extremos):
            nodos_cerrados.add((normalizar(est), sis_up, lin_str))
        for a, b in obtener_tramos_en_rango(sis_up, lin_str, ini, fin):
            na, nb = normalizar(a), normalizar(b)
            closed_line_segments.add((na, nb, sis_up, lin_str))
            closed_line_segments.add((nb, na, sis_up, lin_str))

    def esta_cerrada(estacion, sistema, linea) -> bool:
        norm = normalizar(estacion)
        return (norm in nombres_cerrados) or ((norm, sistema, linea) in nodos_cerrados)

    grafo = defaultdict(list)
    nodos = set()
    aristas_existentes = set()

    def anadir_arista(nodo_a, nodo_b, tiempo, etiqueta):
        if nodo_a == nodo_b:
            return
        clave = (nodo_a, nodo_b, etiqueta)
        if clave in aristas_existentes:
            return
        aristas_existentes.add(clave)
        grafo[nodo_a].append((nodo_b, tiempo, etiqueta))

    def agregar_sistema(lineas_dict, nombre_sistema, tiempo_respaldo):
        if nombre_sistema in excluidos:
            return
        for id_linea, estaciones in lineas_dict.items():
            for est in estaciones:
                if not esta_cerrada(est, nombre_sistema, id_linea):
                    nodo = (est, nombre_sistema, id_linea)
                    nodos.add(nodo)
                    _ = grafo[nodo]

            for i in range(len(estaciones) - 1):
                a = estaciones[i]
                b = estaciones[i + 1]
                if esta_cerrada(a, nombre_sistema, id_linea) or esta_cerrada(b, nombre_sistema, id_linea):
                    continue

                na, nb = normalizar(a), normalizar(b)
                if (
                    (na, nb, nombre_sistema, id_linea) in closed_line_segments
                    or (na, nb, nombre_sistema) in closed_segments_norm
                    or (na, nb, "ANY") in closed_segments_norm
                ):
                    continue

                nodo_a = (a, nombre_sistema, id_linea)
                nodo_b = (b, nombre_sistema, id_linea)
                tiempo_tramo, _ = calcular_tiempo_tramo(nodo_a, nodo_b, nombre_sistema, tiempo_respaldo)
                anadir_arista(nodo_a, nodo_b, tiempo_tramo, nombre_sistema)
                anadir_arista(nodo_b, nodo_a, tiempo_tramo, nombre_sistema)

    def agregar_rtp_dirigido():
        if "RTP" in excluidos:
            return
        for id_linea, estaciones_union in rtp_lines.items():
            for est in estaciones_union:
                if not esta_cerrada(est, "RTP", id_linea):
                    nodo = (est, "RTP", id_linea)
                    nodos.add(nodo)
                    _ = grafo[nodo]

            sentidos = rutas_dirigidas_rtp.get(id_linea)
            secuencias = (
                [sentidos.get("ida", []), sentidos.get("vuelta", [])]
                if sentidos
                else [estaciones_union]
            )
            for seq in secuencias:
                for i in range(len(seq) - 1):
                    a = seq[i]
                    b = seq[i + 1]
                    if esta_cerrada(a, "RTP", id_linea) or esta_cerrada(b, "RTP", id_linea):
                        continue
                    na, nb = normalizar(a), normalizar(b)
                    if (
                        (na, nb, "RTP", id_linea) in closed_line_segments
                        or (na, nb, "RTP") in closed_segments_norm
                        or (na, nb, "ANY") in closed_segments_norm
                    ):
                        continue
                    nodo_a = (a, "RTP", id_linea)
                    nodo_b = (b, "RTP", id_linea)
                    tiempo_tramo, _ = calcular_tiempo_tramo(nodo_a, nodo_b, "RTP", TIME_RTP)
                    # Arista estrictamente dirigida según el sentido real de circulación
                    anadir_arista(nodo_a, nodo_b, tiempo_tramo, "RTP")

    agregar_sistema(metro_lines, "METRO", TIME_METRO)
    agregar_sistema(metrobus_lines, "METROBUS", TIME_METROBUS)
    agregar_sistema(trolebus_lines, "TROLEBUS", TIME_TROLEBUS)
    agregar_sistema(cablebus_lines, "CABLEBUS", TIME_CABLEBUS)
    agregar_sistema(tren_ligero_lines, "TREN_LIGERO", TIME_TREN_LIGERO)
    agregar_sistema(suburbano_lines, "SUBURBANO", TIME_SUBURBANO)
    agregar_sistema(interurbano_lines, "INTERURBANO", TIME_INTERURBANO)
    agregar_sistema(pumabus_lines, "PUMABUS", TIME_PUMABUS)
    agregar_rtp_dirigido()

    # Índices de búsqueda
    indice_por_nombre = defaultdict(list)
    indice_exacto = {}
    for nodo in nodos:
        norm = normalizar(nodo[0])
        indice_por_nombre[norm].append(nodo)
        indice_exacto[(norm, nodo[1], nodo[2])] = nodo

    homonimos_norm = {
        normalizar(nombre): [set(grupo) for grupo in grupos]
        for nombre, grupos in homonimos_por_zona.items()
    }

    def conectar_grupo_transbordo(lista_nodos):
        for i in range(len(lista_nodos)):
            for j in range(i + 1, len(lista_nodos)):
                a = lista_nodos[i]
                b = lista_nodos[j]
                tiempo_transbordo, metros_cam = calcular_tiempo_transbordo(a, b)
                if (
                    max_caminata_transbordo_m is not None
                    and metros_cam is not None
                    and metros_cam > max_caminata_transbordo_m
                ):
                    continue
                anadir_arista(a, b, tiempo_transbordo, "TRANSFER")
                anadir_arista(b, a, tiempo_transbordo, "TRANSFER")

    # 1) Transbordos por mismo nombre en sistemas troncales (respetando zonas de homónimos)
    # RTP se conecta únicamente por proximidad geográfica en el Spatial Grid (paso 3)
    for nombre_norm, lista_nodos in indice_por_nombre.items():
        nodos_troncales = [n for n in lista_nodos if n[1] != "RTP"]
        if len(nodos_troncales) <= 1:
            continue

        if nombre_norm in homonimos_norm:
            grupos_zona = homonimos_norm[nombre_norm]
            for grupo_permitido in grupos_zona:
                nodos_en_zona = [
                    n for n in nodos_troncales if f"{n[1]}:{n[2]}" in grupo_permitido
                ]
                if len(nodos_en_zona) > 1:
                    conectar_grupo_transbordo(nodos_en_zona)
        else:
            conectar_grupo_transbordo(nodos_troncales)

    # 2) Transbordos explícitos por alias (nombres distintos en el mismo hub físico)
    for grupo_alias in transbordos_alias:
        nodos_activos = []
        for entrada in grupo_alias:
            if len(entrada) != 3:
                continue
            sistema, linea, est = entrada
            nodo = indice_exacto.get((normalizar(est), sistema.upper(), str(linea)))
            if nodo is not None and nodo not in nodos_activos:
                nodos_activos.append(nodo)
        if len(nodos_activos) > 1:
            conectar_grupo_transbordo(nodos_activos)

    # 3) Índice Espacial (Spatial Grid O(N)): transbordos por cercanía GPS para RTP
    if "RTP" not in excluidos and rtp_lines:
        limite_walk_m = (
            min(RTP_TRANSFER_MAX_WALK_M, max_caminata_transbordo_m)
            if max_caminata_transbordo_m is not None
            else RTP_TRANSFER_MAX_WALK_M
        )
        grid = defaultdict(list)
        coords_cache = {}
        for nodo in nodos:
            c = obtener_coordenada(nodo[2], nodo[0])
            if not c:
                continue
            coords_cache[nodo] = c
            cx = int(math.floor(c[0] / SPATIAL_GRID_DEG))
            cy = int(math.floor(c[1] / SPATIAL_GRID_DEG))
            grid[(cx, cy)].append(nodo)

        velocidad_walk = WALK_SPEED_KMH if WALK_SPEED_KMH > 0 else 4.5
        for nodo_rtp, coord_a in coords_cache.items():
            if nodo_rtp[1] != "RTP":
                continue
            # Los Nochebús solo enlazan por transbordo en horario nocturno (00:00–05:00 CDMX)
            if _es_linea_nochebus(nodo_rtp[2]) and not es_noche:
                continue
            cx = int(math.floor(coord_a[0] / SPATIAL_GRID_DEG))
            cy = int(math.floor(coord_a[1] / SPATIAL_GRID_DEG))

            # Conservar solo la parada más cercana por cada (sistema, linea) vecina
            mejor_por_linea = {}
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for vecino in grid.get((cx + dx, cy + dy), ()):
                        if vecino[2] == nodo_rtp[2] and vecino[1] == "RTP":
                            continue
                        if vecino[1] == "RTP" and _es_linea_nochebus(vecino[2]) and not es_noche:
                            continue
                        coord_b = coords_cache[vecino]
                        # Filtro rápido por caja antes de trigonometría Haversine
                        if abs(coord_a[0] - coord_b[0]) > 0.0028 or abs(coord_a[1] - coord_b[1]) > 0.0028:
                            continue
                        dist_km = distancia_haversine_km(coord_a, coord_b)
                        metros_cam = int(round(dist_km * 1000.0 * WALK_DETOUR_FACTOR))
                        if metros_cam > limite_walk_m:
                            continue
                        clave_lin = (vecino[1], vecino[2])
                        prev_mejor = mejor_por_linea.get(clave_lin)
                        if prev_mejor is None or metros_cam < prev_mejor[0]:
                            mejor_por_linea[clave_lin] = (metros_cam, vecino)

            for metros_cam, vecino in mejor_por_linea.values():
                cam_min = ((metros_cam / 1000.0) / velocidad_walk) * 60.0
                if vecino[1] == "RTP":
                    espera_hacia_vecino = NOCHEBUS_WAIT_MIN if _es_linea_nochebus(vecino[2]) else RTP_TO_RTP_WAIT_MIN
                    espera_hacia_rtp = NOCHEBUS_WAIT_MIN if _es_linea_nochebus(nodo_rtp[2]) else RTP_TO_RTP_WAIT_MIN
                else:
                    espera_hacia_vecino = TRANSFER_BASE_DIFF_SYSTEM
                    espera_hacia_rtp = NOCHEBUS_WAIT_MIN if _es_linea_nochebus(nodo_rtp[2]) else RTP_TRANSFER_WAIT_MIN
                anadir_arista(nodo_rtp, vecino, round(espera_hacia_vecino + cam_min, 2), "TRANSFER")
                anadir_arista(vecino, nodo_rtp, round(espera_hacia_rtp + cam_min, 2), "TRANSFER")

    if sin_restricciones:
        if _CACHE_GRAFO_BASE is not None and _CACHE_GRAFO_BASE[0] != es_noche:
            _CACHE_ALT_LANDMARKS = None
        _CACHE_GRAFO_BASE = (es_noche, grafo, indice_por_nombre)

    return grafo, indice_por_nombre


def _expandir_hub_fisico(grafo, nodo_especifico):
    """Devuelve el nodo y sus vecinos directos de transbordo físico troncal (sin RTP espacial)."""
    hub = {nodo_especifico}
    if nodo_especifico[1] == "RTP":
        return hub
    for vecino, _, etiqueta in grafo.get(nodo_especifico, []):
        if etiqueta == "TRANSFER" and vecino[1] != "RTP":
            hub.add(vecino)
    return hub


def _calcular_costo_transbordo(nodo_a, nodo_b) -> float:
    transbordo_gratis = (
        nodo_b[1] == nodo_a[1] and nodo_b[1] in SISTEMAS_TRANSBORDO_GRATUITO
    )
    return 0 if transbordo_gratis else obtener_tarifa_nodo(nodo_b)


# Algoritmo de búsqueda multiobjetivo (A* con heurística Haversine / Dijkstra)
def _clave_prioridad(prioridad: str, tiempo: float, costo: float):
    """
    Devuelve una tupla comparable y monótona para ordenar estados en Dijkstra/A*.
    - 'barata': minimiza estrictamente el costo y desempata por menor tiempo.
    - 'equilibrada': balancea tiempo y costo ($1 MXN = 2.5 min).
    - 'rapida': minimiza estrictamente el tiempo y desempata por menor costo.
    """
    if prioridad == "barata":
        return (costo, tiempo)
    if prioridad == "equilibrada":
        return (tiempo + costo * 2.5, tiempo, costo)
    return (tiempo, costo)


def _dijkstra_tiempos_puros(adyacencia, inicio):
    """Dijkstra ligero en tiempo puro desde un nodo ancla (usado una sola vez para tabla ALT)."""
    dist = {inicio: 0.0}
    heap = [(0.0, inicio)]
    while heap:
        t_act, u = heapq.heappop(heap)
        if t_act > dist.get(u, float("inf")):
            continue
        for v, w in adyacencia.get(u, ()):
            nt = t_act + w
            if nt < dist.get(v, float("inf")):
                dist[v] = nt
                heapq.heappush(heap, (nt, v))
    return dist


def _obtener_tabla_landmarks():
    """
    Precalcula distancias en tiempo mínimo desde y hacia los 8 landmarks estratégicos de CDMX
    sobre el grafo base (ALT: A*, Landmarks and Triangle Inequality).
    Cualquier cierre de estaciones o exclusión solo puede aumentar distancias reales,
    por lo que las cotas inferiores ALT permanecen 100% admisibles y óptimas.
    """
    global _CACHE_ALT_LANDMARKS
    if _CACHE_ALT_LANDMARKS is not None:
        return _CACHE_ALT_LANDMARKS

    grafo_base, _ = construir_grafo()
    # Construir listas de adyacencia ligeras (solo menor peso entre u y v) directa e inversa
    fwd = defaultdict(list)
    rev = defaultdict(list)
    for u, aristas in grafo_base.items():
        mejor_vec = {}
        for v, t, _ in aristas:
            prev_t = mejor_vec.get(v)
            if prev_t is None or t < prev_t:
                mejor_vec[v] = t
        for v, t in mejor_vec.items():
            fwd[u].append((v, t))
            rev[v].append((u, t))

    tabla = []
    for lm in LANDMARKS_CDMX:
        if lm in grafo_base:
            d_from = _dijkstra_tiempos_puros(fwd, lm)
            d_to = _dijkstra_tiempos_puros(rev, lm)
            tabla.append((d_from, d_to))

    _CACHE_ALT_LANDMARKS = tabla
    return tabla


def _crear_heuristica_astar(prioridad: str, nodos_meta, meta_coords, usar_astar: bool):
    """
    Construye una función h(nodo) -> tiempo_min_estimado 100% admisible y consistente:
    - Cuando el destino son estaciones conocidas, usa A* con Landmarks (ALT) por desigualdad
      triangular (mucho más ajustada que línea recta en redes multimodales con 90 km/h).
    - Si el destino es un pin geográfico libre, usa una cota geodésica rápida equirectangular.
    - En prioridad 'barata' devuelve 0.0 (Dijkstra exacto).
    """
    if not usar_astar or prioridad == "barata":
        return lambda _nodo: 0.0

    # 1) Heurística ALT (Landmarks) cuando los nodos destino están en el grafo
    if nodos_meta:
        tabla = _obtener_tabla_landmarks()
        # Para múltiples nodos destino en el mismo hub, la cota admisible es el mínimo entre todos
        metas_lista = list(nodos_meta)
        pares_lm = []
        for d_from, d_to in tabla:
            # min_{t in metas} d(L, t)  y  max_{t in metas} d(t, L) garantizan admisibilidad exacta
            ts_from = [d_from[t] for t in metas_lista if t in d_from]
            ts_to = [d_to[t] for t in metas_lista if t in d_to]
            min_d_lt = min(ts_from) if len(ts_from) == len(metas_lista) else None
            max_d_tl = max(ts_to) if len(ts_to) == len(metas_lista) else None
            if min_d_lt is not None or max_d_tl is not None:
                pares_lm.append((d_from, d_to, min_d_lt, max_d_tl))

        if pares_lm:
            def heuristica_alt(nodo) -> float:
                h_max = 0.0
                for d_from, d_to, min_d_lt, max_d_tl in pares_lm:
                    if min_d_lt is not None:
                        d_lu = d_from.get(nodo)
                        if d_lu is not None:
                            diff = min_d_lt - d_lu
                            if diff > h_max:
                                h_max = diff
                    if max_d_tl is not None:
                        d_ul = d_to.get(nodo)
                        if d_ul is not None:
                            diff = d_ul - max_d_tl
                            if diff > h_max:
                                h_max = diff
                return h_max

            return heuristica_alt

    # 2) Respaldo geodésico rápido (pines libres): aproximación equirectangular admisible
    metas_unicas = list({(round(c[0], 5), round(c[1], 5)) for c in (meta_coords or ()) if c})
    if not metas_unicas:
        return lambda _nodo: 0.0

    factor_min_por_km = 60.0 / VELOCIDAD_MAXIMA_RED_KMH
    g0_lat, g0_lon = metas_unicas[0]

    def heuristica_geo(nodo) -> float:
        coord = obtener_coordenada(nodo[2], nodo[0])
        if not coord:
            return 0.0
        d_km = math.hypot((coord[0] - g0_lat) * 110.5, (coord[1] - g0_lon) * 104.8)
        return d_km * factor_min_por_km

    return heuristica_geo


def _limpiar_tramos_fantasma(
    segmentos,
    transbordos,
    ruta_simple,
    mejor_tiempo,
    mejor_costo,
    acceso_pie=None,
    egreso_pie=None,
):
    """
    Elimina cualquier segmento fantasma de 0 estaciones (len(estaciones) == 1) al inicio,
    en medio (doble transbordo en un mismo hub) o al final de la ruta, evitando cobrar
    boletos de vehículos en los que el usuario nunca viajó y manteniendo tiempos consistentes.
    """
    # 1) Tramos fantasma en medio (A -> B [0 est] -> C): colapsar en un único transbordo A -> C
    i = 1
    while i < len(segmentos) - 1:
        if len(segmentos[i]["estaciones"]) == 1 and i - 1 < len(transbordos) and i < len(transbordos):
            seg_mid = segmentos.pop(i)
            tb_prev = transbordos[i - 1]
            tb_next = transbordos.pop(i)
            nodo_mid = (seg_mid["estaciones"][0], seg_mid["sistema"], seg_mid["linea"])
            # Quitar la ocurrencia del nodo intermedio en ruta_simple
            for r_idx in range(1, len(ruta_simple) - 1):
                if ruta_simple[r_idx] == nodo_mid:
                    ruta_simple.pop(r_idx)
                    break
            seg_ant = segmentos[i - 1]
            seg_sig = segmentos[i]
            n_ant = (seg_ant["estaciones"][-1], seg_ant["sistema"], seg_ant["linea"])
            n_sig = (seg_sig["estaciones"][0], seg_sig["sistema"], seg_sig["linea"])
            costo_cobrado_antes = tb_prev.get("costo_mxn", 0) + tb_next.get("costo_mxn", 0)
            costo_real = _calcular_costo_transbordo(n_ant, n_sig)
            mejor_costo = max(0.0, mejor_costo - costo_cobrado_antes + costo_real)
            dist_sum = (tb_prev.get("distancia_m") or 0) + (tb_next.get("distancia_m") or 0)
            transbordos[i - 1] = {
                "desde": tb_prev["desde"],
                "hacia": tb_next["hacia"],
                "desde_linea": tb_prev["desde_linea"],
                "hacia_linea": tb_next["hacia_linea"],
                "tiempo_min": round(tb_prev.get("tiempo_min", 0) + tb_next.get("tiempo_min", 0), 1),
                "distancia_m": dist_sum,
                "costo_mxn": costo_real,
            }
            continue
        i += 1

    # 2) Tramo fantasma al inicio (0 estaciones en el primer vehículo)
    while len(segmentos) >= 2 and len(segmentos[0]["estaciones"]) == 1 and transbordos:
        seg_fant = segmentos.pop(0)
        tb_ini = transbordos.pop(0)
        nodo_fant = ruta_simple.pop(0)
        n_real = ruta_simple[0]
        mejor_costo = max(
            0.0,
            mejor_costo
            - obtener_tarifa_nodo(nodo_fant)
            - tb_ini.get("costo_mxn", 0)
            + obtener_tarifa_nodo(n_real),
        )
        c_real = obtener_coordenada(n_real[2], n_real[0])
        if acceso_pie is not None:
            t_nuevo = round(acceso_pie.get("tiempo_min", 0) + tb_ini.get("tiempo_min", 0), 1)
            m_nuevo = (acceso_pie.get("distancia_m") or 0) + (tb_ini.get("distancia_m") or 0)
            acceso_pie = {
                "desde": acceso_pie["desde"],
                "coord_desde": acceso_pie["coord_desde"],
                "hacia": n_real[0],
                "sistema": n_real[1],
                "linea": n_real[2],
                "coord_hacia": list(c_real) if c_real else None,
                "tiempo_min": t_nuevo,
                "distancia_m": m_nuevo,
            }
        else:
            c_fant = obtener_coordenada(seg_fant["linea"], seg_fant["estaciones"][0])
            acceso_pie = {
                "desde": seg_fant["estaciones"][0],
                "coord_desde": list(c_fant) if c_fant else None,
                "hacia": n_real[0],
                "sistema": n_real[1],
                "linea": n_real[2],
                "coord_hacia": list(c_real) if c_real else None,
                "tiempo_min": round(tb_ini.get("tiempo_min", 0), 1),
                "distancia_m": tb_ini.get("distancia_m") or 0,
            }

    # 3) Tramo fantasma al final (0 estaciones en el último vehículo)
    while len(segmentos) >= 2 and len(segmentos[-1]["estaciones"]) == 1 and transbordos:
        seg_fant = segmentos.pop()
        tb_fin = transbordos.pop()
        ruta_simple.pop()
        mejor_costo = max(0.0, mejor_costo - tb_fin.get("costo_mxn", 0))
        n_real = ruta_simple[-1]
        c_real = obtener_coordenada(n_real[2], n_real[0])
        if egreso_pie is not None:
            t_nuevo = round(egreso_pie.get("tiempo_min", 0) + tb_fin.get("tiempo_min", 0), 1)
            m_nuevo = (egreso_pie.get("distancia_m") or 0) + (tb_fin.get("distancia_m") or 0)
            egreso_pie = {
                "desde": n_real[0],
                "sistema": n_real[1],
                "linea": n_real[2],
                "coord_desde": list(c_real) if c_real else None,
                "hacia": egreso_pie["hacia"],
                "coord_hacia": egreso_pie["coord_hacia"],
                "tiempo_min": t_nuevo,
                "distancia_m": m_nuevo,
            }
        else:
            c_fant = obtener_coordenada(seg_fant["linea"], seg_fant["estaciones"][0])
            egreso_pie = {
                "desde": n_real[0],
                "sistema": n_real[1],
                "linea": n_real[2],
                "coord_desde": list(c_real) if c_real else None,
                "hacia": seg_fant["estaciones"][0],
                "coord_hacia": list(c_fant) if c_fant else None,
                "tiempo_min": round(tb_fin.get("tiempo_min", 0), 1),
                "distancia_m": tb_fin.get("distancia_m") or 0,
            }

    return segmentos, transbordos, ruta_simple, mejor_tiempo, mejor_costo, acceso_pie, egreso_pie


def encontrar_ruta_mas_rapida(
    grafo,
    indice_por_nombre,
    origen_nombre,
    destino_nombre,
    prioridad="rapida",
    nodo_origen_especifico=None,
    nodo_destino_especifico=None,
    algoritmo="astar",
):
    """
    Encuentra la ruta óptima entre origen y destino usando A* (heurística Haversine admisible)
    o Dijkstra exacto (por defecto A* en rápida/equilibrada y Dijkstra en barata).
    """
    prioridad = normalizar(prioridad) or "rapida"
    if prioridad not in ("rapida", "barata", "equilibrada"):
        prioridad = "rapida"
    alg = normalizar(algoritmo) or "astar"
    usar_astar = (alg != "dijkstra") and (prioridad != "barata")

    if nodo_origen_especifico is not None:
        if nodo_origen_especifico not in grafo:
            raise ValueError(f"Origen no disponible o cerrado: '{origen_nombre}'")
        nodos_origen = list(_expandir_hub_fisico(grafo, nodo_origen_especifico))
    else:
        nodos_origen = indice_por_nombre.get(normalizar(origen_nombre), [])
        if not nodos_origen:
            raise ValueError(f"Origen no encontrado: '{origen_nombre}'")

    if nodo_destino_especifico is not None:
        if nodo_destino_especifico not in grafo:
            raise ValueError(f"Destino no disponible o cerrado: '{destino_nombre}'")
        nodos_destino = _expandir_hub_fisico(grafo, nodo_destino_especifico)
    else:
        nodos_destino = set(indice_por_nombre.get(normalizar(destino_nombre), []))
        if not nodos_destino:
            raise ValueError(f"Destino no encontrado: '{destino_nombre}'")

    # Caso especial: origen y destino ya están en el mismo hub físico
    interseccion = [n for n in nodos_origen if n in nodos_destino]
    if interseccion:
        nodo_comun = nodo_origen_especifico if nodo_origen_especifico in nodos_destino else interseccion[0]
        return {
            "tiempo_min": 0.0,
            "distancia_total_km": 0.0,
            "segmentos": [
                {
                    "sistema": nodo_comun[1],
                    "linea": nodo_comun[2],
                    "estaciones": [nodo_comun[0]],
                    "tiempo_min": 0.0,
                    "distancia_km": 0.0,
                }
            ],
            "transbordos": [],
            "camino_completo": [nodo_comun],
            "costo_mxn": 0,
            "prioridad_usada": prioridad,
            "algoritmo_usado": "astar" if usar_astar else "dijkstra",
            "nodos_explorados": 1,
        }

    meta_coords = [obtener_coordenada(n[2], n[0]) for n in nodos_destino]
    heuristica = _crear_heuristica_astar(prioridad, nodos_destino, meta_coords, usar_astar)

    # Heap guarda: (f_clave, g_clave, tiempo_acumulado, costo_acumulado, estado)
    # donde estado = (nodo, sub_origen) para tarificar por distancia real el Tren Suburbano
    heap = []
    dist = {}
    prev = {}

    for nodo_inicio in nodos_origen:
        costo_inicial = obtener_tarifa_nodo(nodo_inicio)
        sub_origen_ini = nodo_inicio[0] if nodo_inicio[1] == "SUBURBANO" else None
        estado_inicial = (nodo_inicio, sub_origen_ini)
        g_inicial = _clave_prioridad(prioridad, 0.0, costo_inicial)
        h_ini = heuristica(nodo_inicio)
        f_inicial = _clave_prioridad(prioridad, h_ini, costo_inicial)

        if g_inicial < dist.get(estado_inicial, (float("inf"),)):
            dist[estado_inicial] = g_inicial
            prev[estado_inicial] = None
            heapq.heappush(heap, (f_inicial, g_inicial, 0.0, costo_inicial, estado_inicial))

    mejor_estado_final = None
    mejor_tiempo = float("inf")
    mejor_costo = float("inf")
    nodos_explorados = 0

    while heap:
        _f_actual, g_actual, tiempo_actual, costo_actual, estado_actual = heapq.heappop(heap)
        nodo_actual, sub_origen = estado_actual

        if g_actual > dist.get(estado_actual, (float("inf"),)):
            continue
        nodos_explorados += 1

        if nodo_actual in nodos_destino:
            mejor_estado_final = estado_actual
            mejor_tiempo = tiempo_actual
            mejor_costo = costo_actual
            break

        for vecino, tiempo_tramo, etiqueta in grafo[nodo_actual]:
            if etiqueta == "TRANSFER":
                costo_tramo = _calcular_costo_transbordo(nodo_actual, vecino)
                nuevo_sub_origen = vecino[0] if vecino[1] == "SUBURBANO" else None
            elif etiqueta == "SUBURBANO":
                origen_sub = sub_origen or nodo_actual[0]
                d_prev = _distancia_suburbano_entre(nodo_actual[2], origen_sub, nodo_actual[0])
                d_new = _distancia_suburbano_entre(vecino[2], origen_sub, vecino[0])
                t_prev, _ = calcular_tarifa_suburbano_por_km(d_prev)
                t_new, _ = calcular_tarifa_suburbano_por_km(d_new)
                costo_tramo = max(0.0, t_new - t_prev)
                nuevo_sub_origen = origen_sub
            else:
                costo_tramo = 0
                nuevo_sub_origen = None

            nuevo_tiempo = tiempo_actual + tiempo_tramo
            nuevo_costo = costo_actual + costo_tramo
            nueva_g = _clave_prioridad(prioridad, nuevo_tiempo, nuevo_costo)
            nuevo_estado = (vecino, nuevo_sub_origen)

            if nueva_g < dist.get(nuevo_estado, (float("inf"),)):
                dist[nuevo_estado] = nueva_g
                prev[nuevo_estado] = estado_actual
                h_vec = heuristica(vecino)
                nueva_f = _clave_prioridad(prioridad, nuevo_tiempo + h_vec, nuevo_costo)
                heapq.heappush(heap, (nueva_f, nueva_g, nuevo_tiempo, nuevo_costo, nuevo_estado))

    if mejor_estado_final is None:
        return None

    # --- Reconstruir la ruta ---
    ruta_reversa = []
    cur = mejor_estado_final
    while cur is not None:
        ruta_reversa.append(cur[0])
        cur = prev.get(cur)

    ruta_simple = list(reversed(ruta_reversa))

    # Consultar tiempos exactos de cada arista recorrida
    def _tiempo_arista(a, b, esperar_transbordo=False):
        for vecino, t, et in grafo.get(a, []):
            if vecino == b and ((et == "TRANSFER") == esperar_transbordo):
                return t
        for vecino, t, _ in grafo.get(a, []):
            if vecino == b:
                return t
        return 0.0

    segmentos = []
    transbordos = []
    distancia_total_km = 0.0

    if ruta_simple:
        cur_sys, cur_line = ruta_simple[0][1], ruta_simple[0][2]
        estaciones_segmento = [ruta_simple[0][0]]
        tiempo_seg = 0.0
        dist_seg_km = 0.0

        for idx in range(1, len(ruta_simple)):
            nodo_prev = ruta_simple[idx - 1]
            nodo_cur = ruta_simple[idx]
            estacion, sys_name, linea = nodo_cur

            if sys_name == cur_sys and linea == cur_line:
                estaciones_segmento.append(estacion)
                tiempo_seg += _tiempo_arista(nodo_prev, nodo_cur, esperar_transbordo=False)
                ca = obtener_coordenada(nodo_prev[2], nodo_prev[0])
                cb = obtener_coordenada(nodo_cur[2], nodo_cur[0])
                d_km = distancia_haversine_km(ca, cb)
                dist_seg_km += d_km
                distancia_total_km += d_km
            else:
                seg_dict = {
                    "sistema": cur_sys,
                    "linea": cur_line,
                    "estaciones": estaciones_segmento,
                    "tiempo_min": round(tiempo_seg, 1),
                    "distancia_km": round(dist_seg_km, 2),
                }
                if cur_sys == "SUBURBANO":
                    tar_sub, etiq_sub = calcular_tarifa_suburbano_por_km(dist_seg_km)
                    seg_dict["detalle_tarifa"] = f"{etiq_sub} (${tar_sub:.2f})"
                segmentos.append(seg_dict)
                t_transb = _tiempo_arista(nodo_prev, nodo_cur, esperar_transbordo=True)
                _, metros_cam = calcular_tiempo_transbordo(nodo_prev, nodo_cur)
                if metros_cam is not None:
                    distancia_total_km += metros_cam / 1000.0
                transbordos.append(
                    {
                        "desde": nodo_prev[0],
                        "hacia": nodo_cur[0],
                        "desde_linea": nodo_prev[2],
                        "hacia_linea": nodo_cur[2],
                        "tiempo_min": round(t_transb, 1),
                        "distancia_m": metros_cam,
                        "costo_mxn": _calcular_costo_transbordo(nodo_prev, nodo_cur),
                    }
                )
                cur_sys, cur_line = sys_name, linea
                estaciones_segmento = [estacion]
                tiempo_seg = 0.0
                dist_seg_km = 0.0

        seg_final = {
            "sistema": cur_sys,
            "linea": cur_line,
            "estaciones": estaciones_segmento,
            "tiempo_min": round(tiempo_seg, 1),
            "distancia_km": round(dist_seg_km, 2),
        }
        if cur_sys == "SUBURBANO":
            tar_sub, etiq_sub = calcular_tarifa_suburbano_por_km(dist_seg_km)
            seg_final["detalle_tarifa"] = f"{etiq_sub} (${tar_sub:.2f})"
        segmentos.append(seg_final)

    (
        segmentos,
        transbordos,
        ruta_simple,
        mejor_tiempo,
        mejor_costo,
        acceso_pie,
        egreso_pie,
    ) = _limpiar_tramos_fantasma(segmentos, transbordos, ruta_simple, mejor_tiempo, mejor_costo)

    return {
        "tiempo_min": round(mejor_tiempo, 1),
        "distancia_total_km": round(distancia_total_km, 2),
        "segmentos": segmentos,
        "transbordos": transbordos,
        "camino_completo": ruta_simple,
        "costo_mxn": round(mejor_costo, 2),
        "prioridad_usada": prioridad,
        "acceso_pie": acceso_pie,
        "egreso_pie": egreso_pie,
        "algoritmo_usado": "astar" if usar_astar else "dijkstra",
        "nodos_explorados": nodos_explorados,
    }


def calcular_caminata_entre_coords(coord_a, coord_b):
    """Calcula (tiempo_min, distancia_m) caminando entre dos coordenadas GPS con rodeo urbano."""
    dist_km_linea = distancia_haversine_km(coord_a, coord_b)
    dist_m = int(round(dist_km_linea * 1000.0 * WALK_DETOUR_FACTOR))
    tiempo_min = (dist_m / 1000.0) / WALK_SPEED_KMH * 60.0 if WALK_SPEED_KMH > 0 else 0.0
    return tiempo_min, dist_m


def encontrar_estaciones_cercanas(grafo, lat: float, lon: float, radio_max_m: int = 2200, max_candidatos: int = 60):
    """
    Encuentra la parada abierta más cercana de cada línea/sentido distinto a una coordenada GPS.
    Para RTP (grafo dirigido) conserva la mejor parada tanto de Ida como de Vuelta para que
    el pasajero pueda bajar del lado correcto de la avenida y caminar directo a su destino.
    """
    punto = (float(lat), float(lon))
    es_noche = _es_horario_nochebus_cdmx()
    mejor_por_clave = {}
    for nodo in grafo.keys():
        est, sis, lin = nodo
        if sis == "RTP" and _es_linea_nochebus(lin) and not es_noche:
            continue
        coord = obtener_coordenada(lin, est)
        if not coord:
            continue
        t_min, metros = calcular_caminata_entre_coords(punto, coord)
        if sis == "RTP":
            sent = rutas_dirigidas_rtp.get(lin)
            if sent:
                claves = []
                if est in sent.get("ida", ()):
                    claves.append((sis, lin, "ida"))
                if est in sent.get("vuelta", ()):
                    claves.append((sis, lin, "vuelta"))
                if not claves:
                    claves = [(sis, lin, "any")]
            else:
                claves = [(sis, lin, "any")]
        else:
            claves = [(sis, lin, "any")]

        for clave in claves:
            prev = mejor_por_clave.get(clave)
            if prev is None or metros < prev[0]:
                mejor_por_clave[clave] = (metros, t_min, nodo)

    # Deduplicar nodos (si una terminal pertenece a ida y vuelta) manteniendo menor distancia
    por_nodo = {}
    for metros, t_min, nodo in mejor_por_clave.values():
        prev = por_nodo.get(nodo)
        if prev is None or metros < prev[0]:
            por_nodo[nodo] = (metros, t_min, nodo)

    candidatos = sorted(por_nodo.values(), key=lambda item: (item[0], item[2]))
    dentro_radio = [(nodo, t_min, metros) for metros, t_min, nodo in candidatos if metros <= radio_max_m]
    if len(dentro_radio) >= 5:
        return dentro_radio[:max_candidatos]
    return [(nodo, t_min, metros) for metros, t_min, nodo in candidatos[: max(8, min(max_candidatos, len(candidatos)))]]


def _penalizacion_caminata_min(
    t_walk: float,
    prioridad: str,
    evitar_caminatas_largas: bool = False,
) -> float:
    """
    Minutos de penalización por incomodidad de caminar tramos largos (sin alterar el
    tiempo real reportado al usuario):
    - Con `evitar_caminatas_largas=True`: penaliza fuertemente caminar más de ~150 m (2 min)
      para priorizar bajarse lo más cerca posible del destino/origen.
    - En prioridad 'equilibrada': penalización suave al superar ~500 m (6.7 min) para preferir
      bajar más cerca en lugar de caminar 1.5+ km por ahorrar pocos minutos en transporte.
    - En 'rapida' y 'barata' normales: 0.0 (respeta estrictamente tiempo mínimo o costo mínimo).
    """
    if evitar_caminatas_largas:
        return max(0.0, t_walk - 2.0) * 2.2
    if prioridad == "equilibrada":
        return max(0.0, t_walk - 6.7) * 0.85
    return 0.0


def encontrar_ruta_con_pines(
    grafo,
    indice_por_nombre,
    origen_nombre=None,
    destino_nombre=None,
    prioridad="rapida",
    nodo_origen_especifico=None,
    nodo_destino_especifico=None,
    origen_pin=None,
    destino_pin=None,
    max_caminata_acceso_m: int = 2200,
    algoritmo="astar",
    evitar_caminatas_largas: bool = False,
):
    """
    Calcula la ruta óptima multimodal permitiendo que origen y/o destino sean
    estaciones o pines geográficos {lat, lon, nombre} con tramos a pie de primera/última milla.
    """
    if origen_pin is None and destino_pin is None:
        return encontrar_ruta_mas_rapida(
            grafo,
            indice_por_nombre,
            origen_nombre,
            destino_nombre,
            prioridad=prioridad,
            nodo_origen_especifico=nodo_origen_especifico,
            nodo_destino_especifico=nodo_destino_especifico,
            algoritmo=algoritmo,
        )

    prioridad = normalizar(prioridad) or "rapida"
    if prioridad not in ("rapida", "barata", "equilibrada"):
        prioridad = "rapida"
    alg = normalizar(algoritmo) or "astar"
    usar_astar = (alg != "dijkstra") and (prioridad != "barata")

    if not grafo:
        raise ValueError("No hay estaciones disponibles con las restricciones actuales.")

    coord_orig_pin = None
    nombre_orig_pin = None
    if origen_pin is not None:
        coord_orig_pin = (float(origen_pin["lat"]), float(origen_pin["lon"]))
        nombre_orig_pin = (origen_pin.get("nombre") or "Mi ubicación").strip() or "Mi ubicación"
        cands_orig = encontrar_estaciones_cercanas(
            grafo, coord_orig_pin[0], coord_orig_pin[1], radio_max_m=max_caminata_acceso_m, max_candidatos=60
        )
        if not cands_orig:
            raise ValueError("No se encontraron estaciones cercanas al pin de origen.")
    else:
        if nodo_origen_especifico is not None:
            if nodo_origen_especifico not in grafo:
                raise ValueError(f"Origen no disponible o cerrado: '{origen_nombre}'")
            nodos_o = list(_expandir_hub_fisico(grafo, nodo_origen_especifico))
        else:
            nodos_o = indice_por_nombre.get(normalizar(origen_nombre), [])
            if not nodos_o:
                raise ValueError(f"Origen no encontrado: '{origen_nombre}'")
        cands_orig = [(n, 0.0, 0) for n in nodos_o]

    coord_dest_pin = None
    nombre_dest_pin = None
    egreso_por_nodo = {}
    if destino_pin is not None:
        coord_dest_pin = (float(destino_pin["lat"]), float(destino_pin["lon"]))
        nombre_dest_pin = (destino_pin.get("nombre") or "Destino").strip() or "Destino"
        cands_dest = encontrar_estaciones_cercanas(
            grafo, coord_dest_pin[0], coord_dest_pin[1], radio_max_m=max_caminata_acceso_m, max_candidatos=60
        )
        if not cands_dest:
            raise ValueError("No se encontraron estaciones cercanas al pin de destino.")
        for nodo_fin, t_eg, m_eg in cands_dest:
            egreso_por_nodo[nodo_fin] = (t_eg, m_eg)
        nodos_destino_est = set()
    else:
        if nodo_destino_especifico is not None:
            if nodo_destino_especifico not in grafo:
                raise ValueError(f"Destino no disponible o cerrado: '{destino_nombre}'")
            nodos_destino_est = _expandir_hub_fisico(grafo, nodo_destino_especifico)
        else:
            nodos_destino_est = set(indice_por_nombre.get(normalizar(destino_nombre), []))
            if not nodos_destino_est:
                raise ValueError(f"Destino no encontrado: '{destino_nombre}'")

    nodo_meta_pin = ("__PIN_DESTINO__", "WALK", "PIN")
    nodo_directo = ("__DIRECT_WALK__", "WALK", "DIRECT")

    meta_coords = (
        [coord_dest_pin]
        if coord_dest_pin is not None
        else [obtener_coordenada(n[2], n[0]) for n in nodos_destino_est]
    )
    nodos_meta_alt = set(egreso_por_nodo.keys()) if destino_pin is not None else nodos_destino_est
    heuristica = _crear_heuristica_astar(prioridad, nodos_meta_alt, meta_coords, usar_astar)

    acceso_por_nodo = {}
    heap = []
    dist = {}
    prev = {}

    # Opción de caminata directa cuando ambos extremos son pines cercanos (<= 1.8 km o <= 500 m si evita caminatas)
    max_dir_m = 500 if evitar_caminatas_largas else 1800
    caminata_directa_info = None
    if coord_orig_pin is not None and coord_dest_pin is not None:
        t_dir, m_dir = calcular_caminata_entre_coords(coord_orig_pin, coord_dest_pin)
        if m_dir <= max_dir_m:
            caminata_directa_info = (t_dir, m_dir)
            estado_dir = (nodo_directo, None)
            pen_dir = _penalizacion_caminata_min(t_dir, prioridad, evitar_caminatas_largas)
            clave_dir = _clave_prioridad(prioridad, t_dir + pen_dir, 0.0)
            dist[estado_dir] = clave_dir
            prev[estado_dir] = None
            heapq.heappush(heap, (clave_dir, clave_dir, t_dir, pen_dir, 0.0, estado_dir))

    for nodo_inicio, t_acc, m_acc in cands_orig:
        acceso_por_nodo[nodo_inicio] = (t_acc, m_acc)
        # Si ya estamos caminando directo hacia la estación destino elegida, no se paga abordaje
        es_misma_meta = destino_pin is None and nodo_inicio in nodos_destino_est
        costo_inicial = 0.0 if es_misma_meta else obtener_tarifa_nodo(nodo_inicio)
        sub_origen_ini = nodo_inicio[0] if (nodo_inicio[1] == "SUBURBANO" and not es_misma_meta) else None
        estado_inicial = (nodo_inicio, sub_origen_ini)
        pen_ini = _penalizacion_caminata_min(t_acc, prioridad, evitar_caminatas_largas)
        g_inicial = _clave_prioridad(prioridad, t_acc + pen_ini, costo_inicial)
        h_ini = 0.0 if es_misma_meta else heuristica(nodo_inicio)
        f_inicial = _clave_prioridad(prioridad, t_acc + pen_ini + h_ini, costo_inicial)

        if g_inicial < dist.get(estado_inicial, (float("inf"),)):
            dist[estado_inicial] = g_inicial
            prev[estado_inicial] = None
            heapq.heappush(heap, (f_inicial, g_inicial, t_acc, pen_ini, costo_inicial, estado_inicial))

    mejor_estado_final = None
    mejor_tiempo = float("inf")
    mejor_costo = float("inf")
    nodos_explorados = 0

    while heap:
        _f_actual, g_actual, tiempo_actual, pen_actual, costo_actual, estado_actual = heapq.heappop(heap)
        nodo_actual, sub_origen = estado_actual

        if g_actual > dist.get(estado_actual, (float("inf"),)):
            continue
        nodos_explorados += 1

        if nodo_actual == nodo_directo or nodo_actual == nodo_meta_pin or (
            destino_pin is None and nodo_actual in nodos_destino_est
        ):
            mejor_estado_final = estado_actual
            mejor_tiempo = tiempo_actual
            mejor_costo = costo_actual
            break

        # Arista virtual de salida caminando hacia el pin destino
        if destino_pin is not None and nodo_actual in egreso_por_nodo:
            t_eg, _m_eg = egreso_por_nodo[nodo_actual]
            nuevo_tiempo = tiempo_actual + t_eg
            nueva_pen = pen_actual + _penalizacion_caminata_min(t_eg, prioridad, evitar_caminatas_largas)
            nueva_g = _clave_prioridad(prioridad, nuevo_tiempo + nueva_pen, costo_actual)
            estado_fin = (nodo_meta_pin, None)
            if nueva_g < dist.get(estado_fin, (float("inf"),)):
                dist[estado_fin] = nueva_g
                prev[estado_fin] = estado_actual
                heapq.heappush(heap, (nueva_g, nueva_g, nuevo_tiempo, nueva_pen, costo_actual, estado_fin))

        for vecino, tiempo_tramo, etiqueta in grafo[nodo_actual]:
            if etiqueta == "TRANSFER":
                costo_tramo = _calcular_costo_transbordo(nodo_actual, vecino)
                nuevo_sub_origen = vecino[0] if vecino[1] == "SUBURBANO" else None
            elif etiqueta == "SUBURBANO":
                origen_sub = sub_origen or nodo_actual[0]
                d_prev = _distancia_suburbano_entre(nodo_actual[2], origen_sub, nodo_actual[0])
                d_new = _distancia_suburbano_entre(vecino[2], origen_sub, vecino[0])
                t_prev, _ = calcular_tarifa_suburbano_por_km(d_prev)
                t_new, _ = calcular_tarifa_suburbano_por_km(d_new)
                costo_tramo = max(0.0, t_new - t_prev)
                nuevo_sub_origen = origen_sub
            else:
                costo_tramo = 0
                nuevo_sub_origen = None

            nuevo_tiempo = tiempo_actual + tiempo_tramo
            nuevo_costo = costo_actual + costo_tramo
            nueva_g = _clave_prioridad(prioridad, nuevo_tiempo + pen_actual, nuevo_costo)
            nuevo_estado = (vecino, nuevo_sub_origen)

            if nueva_g < dist.get(nuevo_estado, (float("inf"),)):
                dist[nuevo_estado] = nueva_g
                prev[nuevo_estado] = estado_actual
                h_vec = heuristica(vecino)
                nueva_f = _clave_prioridad(prioridad, nuevo_tiempo + pen_actual + h_vec, nuevo_costo)
                heapq.heappush(heap, (nueva_f, nueva_g, nuevo_tiempo, pen_actual, nuevo_costo, nuevo_estado))

    if mejor_estado_final is None:
        return None

    # Caso 1: Caminata directa entre dos pines cercanos
    if mejor_estado_final[0] == nodo_directo and caminata_directa_info is not None:
        t_dir, m_dir = caminata_directa_info
        return {
            "tiempo_min": round(t_dir, 1),
            "distancia_total_km": round(m_dir / 1000.0, 2),
            "segmentos": [],
            "transbordos": [],
            "camino_completo": [],
            "costo_mxn": 0,
            "prioridad_usada": prioridad,
            "es_caminata_directa": True,
            "caminata_directa": {
                "desde": nombre_orig_pin,
                "hacia": nombre_dest_pin,
                "coord_desde": list(coord_orig_pin),
                "coord_hacia": list(coord_dest_pin),
                "tiempo_min": round(t_dir, 1),
                "distancia_m": m_dir,
            },
            "acceso_pie": None,
            "egreso_pie": None,
        }

    # Caso 2: Reconstruir ruta de transporte quitando el nodo virtual de destino
    ruta_reversa = []
    cur = mejor_estado_final
    while cur is not None:
        if cur[0] != nodo_meta_pin:
            ruta_reversa.append(cur[0])
        cur = prev.get(cur)
    ruta_simple = list(reversed(ruta_reversa))

    def _tiempo_arista(a, b, esperar_transbordo=False):
        for vecino, t, et in grafo.get(a, []):
            if vecino == b and ((et == "TRANSFER") == esperar_transbordo):
                return t
        for vecino, t, _ in grafo.get(a, []):
            if vecino == b:
                return t
        return 0.0

    segmentos = []
    transbordos = []
    distancia_total_km = 0.0

    if ruta_simple:
        cur_sys, cur_line = ruta_simple[0][1], ruta_simple[0][2]
        estaciones_segmento = [ruta_simple[0][0]]
        tiempo_seg = 0.0
        dist_seg_km = 0.0

        for idx in range(1, len(ruta_simple)):
            nodo_prev = ruta_simple[idx - 1]
            nodo_cur = ruta_simple[idx]
            estacion, sys_name, linea = nodo_cur

            if sys_name == cur_sys and linea == cur_line:
                estaciones_segmento.append(estacion)
                tiempo_seg += _tiempo_arista(nodo_prev, nodo_cur, esperar_transbordo=False)
                ca = obtener_coordenada(nodo_prev[2], nodo_prev[0])
                cb = obtener_coordenada(nodo_cur[2], nodo_cur[0])
                d_km = distancia_haversine_km(ca, cb)
                dist_seg_km += d_km
                distancia_total_km += d_km
            else:
                seg_dict = {
                    "sistema": cur_sys,
                    "linea": cur_line,
                    "estaciones": estaciones_segmento,
                    "tiempo_min": round(tiempo_seg, 1),
                    "distancia_km": round(dist_seg_km, 2),
                }
                if cur_sys == "SUBURBANO":
                    tar_sub, etiq_sub = calcular_tarifa_suburbano_por_km(dist_seg_km)
                    seg_dict["detalle_tarifa"] = f"{etiq_sub} (${tar_sub:.2f})"
                segmentos.append(seg_dict)
                t_transb = _tiempo_arista(nodo_prev, nodo_cur, esperar_transbordo=True)
                _, metros_cam = calcular_tiempo_transbordo(nodo_prev, nodo_cur)
                if metros_cam is not None:
                    distancia_total_km += metros_cam / 1000.0
                transbordos.append(
                    {
                        "desde": nodo_prev[0],
                        "hacia": nodo_cur[0],
                        "desde_linea": nodo_prev[2],
                        "hacia_linea": nodo_cur[2],
                        "tiempo_min": round(t_transb, 1),
                        "distancia_m": metros_cam,
                        "costo_mxn": _calcular_costo_transbordo(nodo_prev, nodo_cur),
                    }
                )
                cur_sys, cur_line = sys_name, linea
                estaciones_segmento = [estacion]
                tiempo_seg = 0.0
                dist_seg_km = 0.0

        seg_final = {
            "sistema": cur_sys,
            "linea": cur_line,
            "estaciones": estaciones_segmento,
            "tiempo_min": round(tiempo_seg, 1),
            "distancia_km": round(dist_seg_km, 2),
        }
        if cur_sys == "SUBURBANO":
            tar_sub, etiq_sub = calcular_tarifa_suburbano_por_km(dist_seg_km)
            seg_final["detalle_tarifa"] = f"{etiq_sub} (${tar_sub:.2f})"
        segmentos.append(seg_final)

    acceso_pie = None
    if origen_pin is not None and ruta_simple:
        n_ini = ruta_simple[0]
        t_acc, m_acc = acceso_por_nodo.get(n_ini, (0.0, 0))
        distancia_total_km += m_acc / 1000.0
        coord_ini = obtener_coordenada(n_ini[2], n_ini[0])
        acceso_pie = {
            "desde": nombre_orig_pin,
            "coord_desde": list(coord_orig_pin),
            "hacia": n_ini[0],
            "sistema": n_ini[1],
            "linea": n_ini[2],
            "coord_hacia": list(coord_ini) if coord_ini else None,
            "tiempo_min": round(t_acc, 1),
            "distancia_m": m_acc,
        }

    egreso_pie = None
    if destino_pin is not None and ruta_simple:
        n_fin = ruta_simple[-1]
        t_eg, m_eg = egreso_por_nodo.get(n_fin, (0.0, 0))
        distancia_total_km += m_eg / 1000.0
        coord_fin = obtener_coordenada(n_fin[2], n_fin[0])
        egreso_pie = {
            "desde": n_fin[0],
            "sistema": n_fin[1],
            "linea": n_fin[2],
            "coord_desde": list(coord_fin) if coord_fin else None,
            "hacia": nombre_dest_pin,
            "coord_hacia": list(coord_dest_pin),
            "tiempo_min": round(t_eg, 1),
            "distancia_m": m_eg,
        }

    # Si solo se camina del pin de origen a la estación destino sin viajar en tren
    if len(ruta_simple) == 1 and origen_pin is not None and destino_pin is None:
        segmentos = []

    (
        segmentos,
        transbordos,
        ruta_simple,
        mejor_tiempo,
        mejor_costo,
        acceso_pie,
        egreso_pie,
    ) = _limpiar_tramos_fantasma(
        segmentos, transbordos, ruta_simple, mejor_tiempo, mejor_costo, acceso_pie, egreso_pie
    )

    return {
        "tiempo_min": round(mejor_tiempo, 1),
        "distancia_total_km": round(distancia_total_km, 2),
        "segmentos": segmentos,
        "transbordos": transbordos,
        "camino_completo": ruta_simple,
        "costo_mxn": round(mejor_costo, 2),
        "prioridad_usada": prioridad,
        "es_caminata_directa": False,
        "caminata_directa": None,
        "acceso_pie": acceso_pie,
        "egreso_pie": egreso_pie,
        "algoritmo_usado": "astar" if usar_astar else "dijkstra",
        "nodos_explorados": nodos_explorados,
    }


def evaluar_alternativa_ecobici(
    ruta_base,
    origen_coord,
    destino_coord,
    origen_lbl: str,
    destino_lbl: str,
    cicloestaciones,
    prioridad: str = "rapida",
    max_bici_km: float = 5.5,
):
    """
    Evalúa si el sistema ECOBICI (con disponibilidad real de bicis y puertos) ofrece una
    opción mejor que `ruta_base`:
      1) Viaje directo en Ecobici (hasta max_bici_km, $0 MXN con membresía).
      2) Reemplazo de primera o última milla a pie larga (>= 450 m) por un tramo en Ecobici.
    Devuelve la ruta ganadora (enriquecida con `usa_ecobici: True` si se eligió Ecobici).
    """
    if not cicloestaciones or not origen_coord or not destino_coord:
        return ruta_base

    from src.core.ecobici_gbfs import buscar_cicloestaciones_cercanas, calcular_tramo_bici

    prio = normalizar(prioridad) or "rapida"
    if prio not in ("rapida", "barata", "equilibrada"):
        prio = "rapida"

    mejor_ruta = ruta_base
    mejor_clave = (
        _clave_prioridad(prio, ruta_base["tiempo_min"], ruta_base["costo_mxn"])
        if ruta_base is not None
        else (float("inf"), float("inf"))
    )

    # 1) Viaje directo en Ecobici (ideal para viajes urbanos <= 5.5 km)
    dist_od_km = distancia_haversine_km(origen_coord, destino_coord)
    if 0.35 <= dist_od_km <= max_bici_km:
        docks_ini = buscar_cicloestaciones_cercanas(
            cicloestaciones, origen_coord[0], origen_coord[1], radio_max_m=550, requiere_bici=True, limit=3
        )
        docks_fin = buscar_cicloestaciones_cercanas(
            cicloestaciones, destino_coord[0], destino_coord[1], radio_max_m=550, requiere_puerto=True, limit=3
        )
        mejor_combo = None
        for d_ini, t_w1, m_w1 in docks_ini:
            for d_fin, t_w2, m_w2 in docks_fin:
                if d_ini["id"] == d_fin["id"]:
                    continue
                t_bici, km_bici = calcular_tramo_bici((d_ini["lat"], d_ini["lon"]), (d_fin["lat"], d_fin["lon"]))
                t_total = round(t_w1 + t_bici + t_w2, 1)
                clave_cand = _clave_prioridad(prio, t_total, 0.0)
                if mejor_combo is None or clave_cand < mejor_combo[0]:
                    mejor_combo = (clave_cand, t_total, d_ini, t_w1, m_w1, d_fin, t_w2, m_w2, t_bici, km_bici)

        if mejor_combo is not None and mejor_combo[0] < mejor_clave:
            _, t_total, d_ini, t_w1, m_w1, d_fin, t_w2, m_w2, t_bici, km_bici = mejor_combo
            dist_total_km = round(km_bici + (m_w1 + m_w2) / 1000.0, 2)
            acceso_b = (
                {
                    "desde": origen_lbl,
                    "coord_desde": list(origen_coord),
                    "hacia": d_ini["nombre"],
                    "sistema": "ECOBICI",
                    "linea": "Ecobici",
                    "coord_hacia": [d_ini["lat"], d_ini["lon"]],
                    "tiempo_min": round(t_w1, 1),
                    "distancia_m": m_w1,
                }
                if m_w1 >= 40
                else None
            )
            egreso_b = (
                {
                    "desde": d_fin["nombre"],
                    "sistema": "ECOBICI",
                    "linea": "Ecobici",
                    "coord_desde": [d_fin["lat"], d_fin["lon"]],
                    "hacia": destino_lbl,
                    "coord_hacia": list(destino_coord),
                    "tiempo_min": round(t_w2, 1),
                    "distancia_m": m_w2,
                }
                if m_w2 >= 40
                else None
            )
            seg_bici = {
                "sistema": "ECOBICI",
                "linea": "Ecobici",
                "estaciones": [d_ini["nombre"], d_fin["nombre"]],
                "coords_explicitas": [[d_ini["lat"], d_ini["lon"]], [d_fin["lat"], d_fin["lon"]]],
                "tiempo_min": t_bici,
                "distancia_km": km_bici,
                "detalle_tarifa": f"{d_ini['bicis_disponibles']} bicis libres · {d_fin['puertos_libres']} puertos libres",
            }
            mejor_ruta = {
                "tiempo_min": t_total,
                "distancia_total_km": dist_total_km,
                "segmentos": [seg_bici],
                "transbordos": [],
                "camino_completo": [],
                "costo_mxn": 0,
                "prioridad_usada": prio,
                "es_caminata_directa": False,
                "caminata_directa": None,
                "acceso_pie": acceso_b,
                "egreso_pie": egreso_b,
                "usa_ecobici": True,
                "algoritmo_usado": "ecobici-gbfs",
                "nodos_explorados": (ruta_base.get("nodos_explorados", 0) if ruta_base else 0),
            }
            mejor_clave = mejor_combo[0]

    # 2) Última milla en Ecobici cuando la caminata final de ruta_base es larga (>= 450 m)
    if mejor_ruta is ruta_base and ruta_base is not None and not ruta_base.get("es_caminata_directa"):
        eg = ruta_base.get("egreso_pie")
        if eg and eg.get("distancia_m", 0) >= 450 and eg.get("coord_desde") and eg.get("coord_hacia"):
            d_est = buscar_cicloestaciones_cercanas(
                cicloestaciones, eg["coord_desde"][0], eg["coord_desde"][1], radio_max_m=350, requiere_bici=True, limit=2
            )
            d_pin = buscar_cicloestaciones_cercanas(
                cicloestaciones, eg["coord_hacia"][0], eg["coord_hacia"][1], radio_max_m=350, requiere_puerto=True, limit=2
            )
            mejor_eg = None
            for d1, tw1, mw1 in d_est:
                for d2, tw2, mw2 in d_pin:
                    if d1["id"] == d2["id"]:
                        continue
                    tb, kmb = calcular_tramo_bici((d1["lat"], d1["lon"]), (d2["lat"], d2["lon"]))
                    t_nuevo_eg = tw1 + tb + tw2
                    if t_nuevo_eg + 1.5 < eg["tiempo_min"]:
                        if mejor_eg is None or t_nuevo_eg < mejor_eg[0]:
                            mejor_eg = (t_nuevo_eg, d1, tw1, mw1, d2, tw2, mw2, tb, kmb)

            if mejor_eg is not None:
                t_nuevo_eg, d1, tw1, mw1, d2, tw2, mw2, tb, kmb = mejor_eg
                ahorro = eg["tiempo_min"] - t_nuevo_eg
                copia = {
                    **ruta_base,
                    "tiempo_min": round(max(1.0, ruta_base["tiempo_min"] - ahorro), 1),
                    "segmentos": list(ruta_base["segmentos"]),
                    "transbordos": list(ruta_base["transbordos"]),
                    "usa_ecobici": True,
                }
                copia["transbordos"].append(
                    {
                        "desde": eg["desde"],
                        "hacia": d1["nombre"],
                        "desde_linea": eg["linea"],
                        "hacia_linea": "Ecobici",
                        "tiempo_min": round(tw1, 1),
                        "distancia_m": mw1,
                        "costo_mxn": 0,
                        "desde_coord": eg["coord_desde"],
                        "hacia_coord": [d1["lat"], d1["lon"]],
                    }
                )
                copia["segmentos"].append(
                    {
                        "sistema": "ECOBICI",
                        "linea": "Ecobici",
                        "estaciones": [d1["nombre"], d2["nombre"]],
                        "coords_explicitas": [[d1["lat"], d1["lon"]], [d2["lat"], d2["lon"]]],
                        "tiempo_min": tb,
                        "distancia_km": kmb,
                        "detalle_tarifa": f"{d1['bicis_disponibles']} bicis libres · {d2['puertos_libres']} puertos libres",
                    }
                )
                copia["egreso_pie"] = (
                    {
                        "desde": d2["nombre"],
                        "sistema": "ECOBICI",
                        "linea": "Ecobici",
                        "coord_desde": [d2["lat"], d2["lon"]],
                        "hacia": eg["hacia"],
                        "coord_hacia": eg["coord_hacia"],
                        "tiempo_min": round(tw2, 1),
                        "distancia_m": mw2,
                    }
                    if mw2 >= 40
                    else None
                )
                mejor_ruta = copia

    return mejor_ruta


# Formato compartible (WhatsApp / portapapeles)
NOMBRES_SISTEMA_BONITO = {
    "METRO": "Metro",
    "METROBUS": "Metrobús",
    "TROLEBUS": "Trolebús",
    "CABLEBUS": "Cablebús",
    "TREN_LIGERO": "Tren Ligero",
    "SUBURBANO": "Tren Suburbano",
    "INTERURBANO": "El Insurgente",
    "PUMABUS": "Pumabús",
    "RTP": "RTP",
    "ECOBICI": "Ecobici",
}


def formatear_ruta_whatsapp(route_info, origen_texto: str = "", destino_texto: str = "") -> str:
    """Genera un resumen limpio listo para copiar y compartir en WhatsApp."""
    if not route_info:
        return ""

    segmentos = route_info.get("segmentos", [])
    transbordos = route_info.get("transbordos", [])
    acceso_pie = route_info.get("acceso_pie")
    egreso_pie = route_info.get("egreso_pie")
    caminata_directa = route_info.get("caminata_directa")

    if not segmentos and not caminata_directa and not acceso_pie:
        return ""

    if caminata_directa:
        origen_lbl = origen_texto or caminata_directa["desde"]
        destino_lbl = destino_texto or caminata_directa["hacia"]
        return "\n".join(
            [
                f"*Ruta CDMX* ({route_info.get('prioridad_usada', 'rapida').capitalize()})",
                f"*{origen_lbl}* -> *{destino_lbl}*",
                f"Tiempo: {route_info['tiempo_min']} min | Distancia: {route_info.get('distancia_total_km', 0)} km | Costo: $0 MXN",
                "",
                f"1. *Caminata directa*: {caminata_directa['desde']} -> {caminata_directa['hacia']} (~{caminata_directa['distancia_m']} m, ~{caminata_directa['tiempo_min']} min)",
                "",
                "_Generado con MI Router CDMX_",
            ]
        )

    origen_lbl = origen_texto or (acceso_pie["desde"] if acceso_pie else segmentos[0]["estaciones"][0])
    destino_lbl = destino_texto or (egreso_pie["hacia"] if egreso_pie else segmentos[-1]["estaciones"][-1])
    costo = route_info.get("costo_mxn", 0)
    costo_txt = f"${int(round(costo))}" if abs(costo - round(costo)) < 0.005 else f"${costo:.2f}"

    lineas = [
        f"*Ruta CDMX* ({route_info.get('prioridad_usada', 'rapida').capitalize()})",
        f"*{origen_lbl}* -> *{destino_lbl}*",
        f"Tiempo: {route_info['tiempo_min']} min | Distancia: {route_info.get('distancia_total_km', 0)} km | Costo: {costo_txt} MXN",
        "",
    ]

    if acceso_pie:
        nom_sis_acc = NOMBRES_SISTEMA_BONITO.get(acceso_pie["sistema"], acceso_pie["sistema"])
        lineas.append(
            f"Inicio a pie: _{acceso_pie['desde']}_ -> *{nom_sis_acc} {acceso_pie['hacia']}* "
            f"(~{acceso_pie['distancia_m']} m, ~{acceso_pie['tiempo_min']} min)"
        )

    for i, seg in enumerate(segmentos, start=1):
        sis = seg["sistema"]
        nom_sis = NOMBRES_SISTEMA_BONITO.get(sis, sis)
        paradas = max(0, len(seg["estaciones"]) - 1)
        extra_tarifa = f" · {seg['detalle_tarifa']}" if seg.get("detalle_tarifa") else ""
        lineas.append(
            f"{i}. *{nom_sis} ({seg['linea']})*: "
            f"{seg['estaciones'][0]} -> {seg['estaciones'][-1]} "
            f"({paradas} est., ~{seg.get('tiempo_min', 0)} min{extra_tarifa})"
        )
        if i <= len(transbordos):
            tb = transbordos[i - 1]
            lugar = (
                tb["desde"]
                if normalizar(tb["desde"]) == normalizar(tb["hacia"])
                else f"{tb['desde']} -> {tb['hacia']}"
            )
            cam = f"~{tb['distancia_m']} m a pie, " if tb.get("distancia_m") is not None else ""
            costo_extra = f", +${tb['costo_mxn']:.2f}" if tb.get("costo_mxn", 0) % 1 else (
                f", +${int(tb['costo_mxn'])}" if tb.get("costo_mxn", 0) > 0 else ""
            )
            lineas.append(f"   Transbordo en _{lugar}_ ({cam}~{tb['tiempo_min']} min{costo_extra})")

    if egreso_pie:
        nom_sis_eg = NOMBRES_SISTEMA_BONITO.get(egreso_pie["sistema"], egreso_pie["sistema"])
        lineas.append(
            f"Tramo final a pie: *{nom_sis_eg} {egreso_pie['desde']}* -> _{egreso_pie['hacia']}_ "
            f"(~{egreso_pie['distancia_m']} m, ~{egreso_pie['tiempo_min']} min)"
        )

    lineas.append("")
    lineas.append("_Generado con MI Router CDMX_")
    return "\n".join(lineas)


# Interfaz de consola para pruebas rápidas
def imprimir_ruta(route_info, origen, destino):
    if route_info is None:
        print("\nNo se encontró ninguna ruta disponible.")
        return

    print(f"\n--- Ruta óptima ({route_info['prioridad_usada']}): {origen} -> {destino} ---")
    print(f"Tiempo estimado: {route_info['tiempo_min']} minutos")
    print(f"Distancia estimada: {route_info.get('distancia_total_km', 0.0)} km")
    print(f"Costo estimado: ${route_info['costo_mxn']:.2f} MXN")
    print("\nSegmentos del viaje:")

    segmentos = route_info["segmentos"]
    transbordos = route_info.get("transbordos", [])
    for i, seg in enumerate(segmentos, start=1):
        print(
            f"  {i}) {seg['sistema']} (Línea {seg['linea']}): "
            f"{seg['estaciones'][0]} -> {seg['estaciones'][-1]} "
            f"(~{seg.get('tiempo_min', 0)} min, {seg.get('distancia_km', 0)} km)"
        )
        if i <= len(transbordos):
            tb = transbordos[i - 1]
            nombre_tb = (
                tb["desde"]
                if normalizar(tb["desde"]) == normalizar(tb["hacia"])
                else f"{tb['desde']} -> {tb['hacia']}"
            )
            extra = f"~{tb['tiempo_min']} min"
            if tb["distancia_m"] is not None:
                extra = f"~{tb['distancia_m']} m caminando, {extra}"
            print(f"     └─ Transbordo en: {nombre_tb} ({extra})")


def main():
    print("=== Router CDMX (Modo Consola) ===")
    origen = input("Estación de origen: ").strip()
    destino = input("Estación de destino: ").strip()
    prioridad = input("Prioridad (rapida/barata/equilibrada): ").strip().lower()

    if normalizar(prioridad) not in ("rapida", "barata", "equilibrada"):
        prioridad = "rapida"

    try:
        grafo, indice_nombres = construir_grafo()
        info_ruta = encontrar_ruta_mas_rapida(grafo, indice_nombres, origen, destino, prioridad)
        imprimir_ruta(info_ruta, origen, destino)
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()

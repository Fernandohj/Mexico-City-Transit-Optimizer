#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
datos_red_transporte.py

Gestor de datos para el buscador de rutas de CDMX.
Lee parámetros, listas de estaciones, reglas de transbordo, colores oficiales
y coordenadas geográficas de los 8 sistemas desde red_transporte.json.
"""

import json
import os
import sys


def _obtener_ruta_json() -> str:
    """Resuelve la ruta de data/red_transporte.json en entorno normal o PyInstaller."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidato = os.path.join(sys._MEIPASS, "data", "red_transporte.json")
        if os.path.exists(candidato):
            return candidato
        return os.path.join(sys._MEIPASS, "red_transporte.json")
    raiz_proyecto = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(raiz_proyecto, "data", "red_transporte.json")


RUTA_JSON = _obtener_ruta_json()
RUTA_ACTUAL = os.path.dirname(RUTA_JSON)
ERROR_CARGA = None


def cargar_datos_red():
    """Lee y devuelve el diccionario completo desde el archivo JSON."""
    global ERROR_CARGA
    try:
        with open(RUTA_JSON, "r", encoding="utf-8") as archivo:
            ERROR_CARGA = None
            return json.load(archivo)
    except FileNotFoundError:
        ERROR_CARGA = f"No se encontró el archivo de datos '{RUTA_JSON}'."
        print(f"Error crítico: {ERROR_CARGA}")
        return None
    except json.JSONDecodeError as e:
        ERROR_CARGA = f"Error al decodificar '{RUTA_JSON}': {e}"
        print(f"Error crítico: {ERROR_CARGA}")
        return None


# Cargamos los datos al iniciar el módulo
_datos = cargar_datos_red()
DATOS_CARGADOS = _datos is not None

if _datos:
    params = _datos.get("parametros", {})
    TIME_METRO = params.get("TIME_METRO", 2.0)
    TIME_METROBUS = params.get("TIME_METROBUS", 3.0)
    TIME_TROLEBUS = params.get("TIME_TROLEBUS", 3.0)
    TIME_CABLEBUS = params.get("TIME_CABLEBUS", 4.0)
    TIME_TREN_LIGERO = params.get("TIME_TREN_LIGERO", 2.5)
    TIME_SUBURBANO = params.get("TIME_SUBURBANO", 4.0)
    TIME_INTERURBANO = params.get("TIME_INTERURBANO", 8.0)
    TIME_PUMABUS = params.get("TIME_PUMABUS", 1.5)
    TIME_RTP = params.get("TIME_RTP", 2.5)
    TRANSFER_PENALTY = params.get("TRANSFER_PENALTY", 4.0)

    FARE_METRO = params.get("FARE_METRO", 5)
    FARE_METROBUS = params.get("FARE_METROBUS", 6)
    FARE_TROLEBUS = params.get("FARE_TROLEBUS", 4)
    FARE_CABLEBUS = params.get("FARE_CABLEBUS", 7)
    FARE_TREN_LIGERO = params.get("FARE_TREN_LIGERO", 3)
    FARE_SUBURBANO = params.get("FARE_SUBURBANO", 11.5)
    SUBURBANO_TARIFAS_KM = params.get(
        "SUBURBANO_TARIFAS_KM",
        [
            {"max_km": 12.89, "tarifa": 11.5, "etiqueta": "Viaje corto"},
            {"max_km": 25.59, "tarifa": 26.5, "etiqueta": "Viaje medio"},
            {"max_km": 999.0, "tarifa": 40.0, "etiqueta": "Viaje largo"},
        ],
    )
    FARE_INTERURBANO = params.get("FARE_INTERURBANO", 60)
    FARE_PUMABUS = params.get("FARE_PUMABUS", 0)
    FARE_RTP = params.get("FARE_RTP", 2)
    MAX_DISPLAY = params.get("MAX_DISPLAY", 600)

    # Parámetros geográficos de caminata y velocidad comercial
    WALK_SPEED_KMH = params.get("WALK_SPEED_KMH", 4.5)
    WALK_DETOUR_FACTOR = params.get("WALK_DETOUR_FACTOR", 1.25)
    TRANSFER_BASE_SAME_SYSTEM = params.get("TRANSFER_BASE_SAME_SYSTEM", 2.5)
    TRANSFER_BASE_DIFF_SYSTEM = params.get("TRANSFER_BASE_DIFF_SYSTEM", 3.5)
    SPEED_METRO_KMH = params.get("SPEED_METRO_KMH", 34.0)
    SPEED_METROBUS_KMH = params.get("SPEED_METROBUS_KMH", 18.0)
    SPEED_TROLEBUS_KMH = params.get("SPEED_TROLEBUS_KMH", 15.0)
    SPEED_CABLEBUS_KMH = params.get("SPEED_CABLEBUS_KMH", 18.0)
    SPEED_TREN_LIGERO_KMH = params.get("SPEED_TREN_LIGERO_KMH", 26.0)
    SPEED_SUBURBANO_KMH = params.get("SPEED_SUBURBANO_KMH", 65.0)
    SPEED_INTERURBANO_KMH = params.get("SPEED_INTERURBANO_KMH", 90.0)
    SPEED_PUMABUS_KMH = params.get("SPEED_PUMABUS_KMH", 18.0)
    SPEED_RTP_KMH = params.get("SPEED_RTP_KMH", 16.0)
    DWELL_METRO_MIN = params.get("DWELL_METRO_MIN", 0.5)
    DWELL_METROBUS_MIN = params.get("DWELL_METROBUS_MIN", 0.45)
    DWELL_TROLEBUS_MIN = params.get("DWELL_TROLEBUS_MIN", 0.4)
    DWELL_CABLEBUS_MIN = params.get("DWELL_CABLEBUS_MIN", 0.4)
    DWELL_TREN_LIGERO_MIN = params.get("DWELL_TREN_LIGERO_MIN", 0.5)
    DWELL_SUBURBANO_MIN = params.get("DWELL_SUBURBANO_MIN", 0.8)
    DWELL_INTERURBANO_MIN = params.get("DWELL_INTERURBANO_MIN", 1.0)
    DWELL_PUMABUS_MIN = params.get("DWELL_PUMABUS_MIN", 0.35)
    DWELL_RTP_MIN = params.get("DWELL_RTP_MIN", 0.45)

    SISTEMAS_TRANSBORDO_GRATUITO = set(
        params.get(
            "sistemas_transbordo_gratuito",
            ["METRO", "METROBUS", "CABLEBUS", "TREN_LIGERO", "SUBURBANO", "INTERURBANO", "PUMABUS"],
        )
    )
    TARIFAS_LINEA = params.get("tarifas_linea", {})

    homonimos_por_zona = _datos.get("homonimos_por_zona", {})
    transbordos_alias = _datos.get("transbordos_alias", [])
    colores_lineas = _datos.get("colores_lineas", {})
    coordenadas_estaciones = _datos.get("coordenadas", {})
    info_creador = _datos.get("creador", {})
    lugares_interes = _datos.get("lugares_interes", [])
    rutas_dirigidas_rtp = _datos.get("rutas_dirigidas_rtp", {})
    metadatos_rtp = _datos.get("metadatos_rtp", {})

    lineas = _datos.get("lineas", {})
    metro_lines = lineas.get("metro_lines", {})
    metrobus_lines = lineas.get("metrobus_lines", {})
    trolebus_lines = lineas.get("trolebus_lines", {})
    cablebus_lines = lineas.get("cablebus_lines", {})
    tren_ligero_lines = lineas.get("tren_ligero_lines", {})
    suburbano_lines = lineas.get("suburbano_lines", {})
    interurbano_lines = lineas.get("interurbano_lines", {})
    pumabus_lines = lineas.get("pumabus_lines", {})
    rtp_lines = lineas.get("rtp_lines", {})
else:
    TIME_METRO = TIME_METROBUS = TIME_TROLEBUS = TIME_CABLEBUS = 0
    TIME_TREN_LIGERO = TIME_SUBURBANO = TIME_INTERURBANO = TIME_PUMABUS = TIME_RTP = TRANSFER_PENALTY = 0
    FARE_METRO = FARE_METROBUS = FARE_TROLEBUS = FARE_CABLEBUS = 0
    FARE_TREN_LIGERO = FARE_SUBURBANO = FARE_INTERURBANO = FARE_PUMABUS = FARE_RTP = MAX_DISPLAY = 0
    SUBURBANO_TARIFAS_KM = []
    WALK_SPEED_KMH = 4.5
    WALK_DETOUR_FACTOR = 1.25
    TRANSFER_BASE_SAME_SYSTEM = 2.5
    TRANSFER_BASE_DIFF_SYSTEM = 3.5
    SPEED_METRO_KMH = 34.0
    SPEED_METROBUS_KMH = 18.0
    SPEED_TROLEBUS_KMH = 15.0
    SPEED_CABLEBUS_KMH = 18.0
    SPEED_TREN_LIGERO_KMH = 26.0
    SPEED_SUBURBANO_KMH = 65.0
    SPEED_INTERURBANO_KMH = 90.0
    SPEED_PUMABUS_KMH = 18.0
    SPEED_RTP_KMH = 16.0
    DWELL_METRO_MIN = 0.5
    DWELL_METROBUS_MIN = 0.45
    DWELL_TROLEBUS_MIN = 0.4
    DWELL_CABLEBUS_MIN = 0.4
    DWELL_TREN_LIGERO_MIN = 0.5
    DWELL_SUBURBANO_MIN = 0.8
    DWELL_INTERURBANO_MIN = 1.0
    DWELL_PUMABUS_MIN = 0.35
    DWELL_RTP_MIN = 0.45
    SISTEMAS_TRANSBORDO_GRATUITO = set()
    TARIFAS_LINEA = {}
    homonimos_por_zona = {}
    transbordos_alias = []
    colores_lineas = {}
    coordenadas_estaciones = {}
    info_creador = {}
    lugares_interes = []
    rutas_dirigidas_rtp = {}
    metadatos_rtp = {}
    metro_lines = {}
    metrobus_lines = {}
    trolebus_lines = {}
    cablebus_lines = {}
    tren_ligero_lines = {}
    suburbano_lines = {}
    interurbano_lines = {}
    pumabus_lines = {}
    rtp_lines = {}


def obtener_coordenada(linea: str, estacion: str):
    """Devuelve [lat, lon] de una estación en una línea, o None si no existe."""
    return coordenadas_estaciones.get(linea, {}).get(estacion)


def obtener_color_linea(linea: str, sistema: str = None) -> str:
    """Devuelve el color hexadecimal oficial de una línea."""
    if linea in colores_lineas:
        return colores_lineas[linea]
    por_sistema = {
        "METRO": "#F26522",
        "METROBUS": "#D40D0D",
        "TROLEBUS": "#0077C8",
        "CABLEBUS": "#4EC3E0",
        "TREN_LIGERO": "#0284C7",
        "SUBURBANO": "#E11D48",
        "INTERURBANO": "#83332E",
        "PUMABUS": "#D4AF37",
        "RTP": "#58A618",
    }
    return por_sistema.get((sistema or "").upper(), "#888888")

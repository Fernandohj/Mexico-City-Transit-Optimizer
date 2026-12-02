#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
datos_red_transporte.py

Gestor de datos para el buscador de rutas de CDMX.
Lee parámetros, listas de estaciones, reglas de transbordo, colores oficiales
y coordenadas geográficas desde un archivo JSON externo.
"""

import json
import os
import sys


def _obtener_ruta_base() -> str:
    """Devuelve la carpeta base del proyecto o el directorio temporal de PyInstaller."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


RUTA_ACTUAL = _obtener_ruta_base()
RUTA_JSON = os.path.join(RUTA_ACTUAL, "red_transporte.json")
ERROR_CARGA = None


def cargar_datos_red():
    """
    Lee y devuelve el diccionario completo desde el archivo JSON.
    """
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
    # --- ASIGNACIÓN DE PARÁMETROS GLOBALES ---
    params = _datos.get("parametros", {})
    TIME_METRO = params.get("TIME_METRO", 2.0)
    TIME_METROBUS = params.get("TIME_METROBUS", 3.0)
    TIME_TROLEBUS = params.get("TIME_TROLEBUS", 3.0)
    TIME_CABLEBUS = params.get("TIME_CABLEBUS", 4.0)
    TRANSFER_PENALTY = params.get("TRANSFER_PENALTY", 4.0)
    FARE_METRO = params.get("FARE_METRO", 5)
    FARE_METROBUS = params.get("FARE_METROBUS", 6)
    FARE_TROLEBUS = params.get("FARE_TROLEBUS", 4)
    FARE_CABLEBUS = params.get("FARE_CABLEBUS", 7)
    MAX_DISPLAY = params.get("MAX_DISPLAY", 600)

    # --- PARÁMETROS DE CÁLCULO GEOGRAFICO (CAMINATA Y VELOCIDAD COMERCIAL) ---
    WALK_SPEED_KMH = params.get("WALK_SPEED_KMH", 4.5)
    WALK_DETOUR_FACTOR = params.get("WALK_DETOUR_FACTOR", 1.25)
    TRANSFER_BASE_SAME_SYSTEM = params.get("TRANSFER_BASE_SAME_SYSTEM", 2.5)
    TRANSFER_BASE_DIFF_SYSTEM = params.get("TRANSFER_BASE_DIFF_SYSTEM", 3.5)
    SPEED_METRO_KMH = params.get("SPEED_METRO_KMH", 34.0)
    SPEED_METROBUS_KMH = params.get("SPEED_METROBUS_KMH", 18.0)
    SPEED_TROLEBUS_KMH = params.get("SPEED_TROLEBUS_KMH", 15.0)
    SPEED_CABLEBUS_KMH = params.get("SPEED_CABLEBUS_KMH", 18.0)
    DWELL_METRO_MIN = params.get("DWELL_METRO_MIN", 0.5)
    DWELL_METROBUS_MIN = params.get("DWELL_METROBUS_MIN", 0.45)
    DWELL_TROLEBUS_MIN = params.get("DWELL_TROLEBUS_MIN", 0.4)
    DWELL_CABLEBUS_MIN = params.get("DWELL_CABLEBUS_MIN", 0.4)

    SISTEMAS_TRANSBORDO_GRATUITO = set(
        params.get("sistemas_transbordo_gratuito", ["METRO", "METROBUS", "CABLEBUS"])
    )
    TARIFAS_LINEA = params.get("tarifas_linea", {})

    # --- REGLAS DE TRANSBORDO Y HOMÓNIMOS ---
    homonimos_por_zona = _datos.get("homonimos_por_zona", {})
    transbordos_alias = _datos.get("transbordos_alias", [])

    # --- DATOS GEOGRÁFICOS Y VISUALES PARA MAPA ---
    colores_lineas = _datos.get("colores_lineas", {})
    coordenadas_estaciones = _datos.get("coordenadas", {})

    # --- ASIGNACIÓN DE LISTAS DE LÍNEAS ---
    lineas = _datos.get("lineas", {})
    metro_lines = lineas.get("metro_lines", {})
    metrobus_lines = lineas.get("metrobus_lines", {})
    trolebus_lines = lineas.get("trolebus_lines", {})
    cablebus_lines = lineas.get("cablebus_lines", {})
else:
    # Variables vacías de respaldo para evitar errores al importar el módulo
    TIME_METRO = TIME_METROBUS = TIME_TROLEBUS = TIME_CABLEBUS = TRANSFER_PENALTY = 0
    FARE_METRO = FARE_METROBUS = FARE_TROLEBUS = FARE_CABLEBUS = MAX_DISPLAY = 0
    WALK_SPEED_KMH = 4.5
    WALK_DETOUR_FACTOR = 1.25
    TRANSFER_BASE_SAME_SYSTEM = 2.5
    TRANSFER_BASE_DIFF_SYSTEM = 3.5
    SPEED_METRO_KMH = 34.0
    SPEED_METROBUS_KMH = 18.0
    SPEED_TROLEBUS_KMH = 15.0
    SPEED_CABLEBUS_KMH = 18.0
    DWELL_METRO_MIN = 0.5
    DWELL_METROBUS_MIN = 0.45
    DWELL_TROLEBUS_MIN = 0.4
    DWELL_CABLEBUS_MIN = 0.4
    SISTEMAS_TRANSBORDO_GRATUITO = set()
    TARIFAS_LINEA = {}
    homonimos_por_zona = {}
    transbordos_alias = []
    colores_lineas = {}
    coordenadas_estaciones = {}
    metro_lines = {}
    metrobus_lines = {}
    trolebus_lines = {}
    cablebus_lines = {}


def obtener_coordenada(linea: str, estacion: str):
    """Devuelve [lat, lon] de una estación en una línea, o None si no existe."""
    return coordenadas_estaciones.get(linea, {}).get(estacion)


def obtener_color_linea(linea: str, sistema: str = None) -> str:
    """Devuelve el color hexadecimal oficial de una línea."""
    if linea in colores_lineas:
        return colores_lineas[linea]
    por_sistema = {
        "METRO": "#E87511",
        "METROBUS": "#D40D0D",
        "TROLEBUS": "#1F5AF0",
        "CABLEBUS": "#4EC3E0",
    }
    return por_sistema.get((sistema or "").upper(), "#888888")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
favoritos.py

Persistencia local de rutas favoritas del usuario en formato JSON.
Guarda los favoritos en el directorio de datos de usuario (%APPDATA% en Windows),
de modo que se conserven entre ejecuciones incluso al usar el .exe de PyInstaller.
"""

import json
import os


def obtener_ruta_favoritos(ruta_personalizada: str = None) -> str:
    if ruta_personalizada:
        return ruta_personalizada
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    carpeta = os.path.join(base, "MI_Router_CDMX")
    return os.path.join(carpeta, "favoritos.json")


def cargar_favoritos(ruta_archivo: str = None) -> list:
    """Devuelve la lista de rutas favoritas guardadas."""
    ruta = obtener_ruta_favoritos(ruta_archivo)
    if not os.path.exists(ruta):
        return []
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def guardar_favoritos(favoritos: list, ruta_archivo: str = None) -> bool:
    """Persiste la lista completa de favoritos en disco."""
    ruta = obtener_ruta_favoritos(ruta_archivo)
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(favoritos, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


def agregar_favorito(
    nombre: str,
    origen_sistema: str,
    origen_linea: str,
    origen_estacion: str,
    destino_sistema: str,
    destino_linea: str,
    destino_estacion: str,
    prioridad: str = "Rápida",
    ruta_archivo: str = None,
) -> list:
    """Agrega (o actualiza si existe el mismo nombre) una ruta favorita y guarda."""
    favoritos = cargar_favoritos(ruta_archivo)
    nombre_limpio = (nombre or "").strip() or f"{origen_estacion} → {destino_estacion}"
    nuevo = {
        "nombre": nombre_limpio,
        "origen_sistema": origen_sistema,
        "origen_linea": origen_linea,
        "origen_estacion": origen_estacion,
        "destino_sistema": destino_sistema,
        "destino_linea": destino_linea,
        "destino_estacion": destino_estacion,
        "prioridad": prioridad,
    }
    favoritos = [f for f in favoritos if f.get("nombre", "").lower() != nombre_limpio.lower()]
    favoritos.insert(0, nuevo)
    guardar_favoritos(favoritos, ruta_archivo)
    return favoritos


def eliminar_favorito(nombre: str, ruta_archivo: str = None) -> list:
    """Elimina un favorito por nombre y guarda."""
    favoritos = cargar_favoritos(ruta_archivo)
    favoritos = [f for f in favoritos if f.get("nombre") != nombre]
    guardar_favoritos(favoritos, ruta_archivo)
    return favoritos

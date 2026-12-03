#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
api.py

API REST en FastAPI para MI Router CDMX.
Reutiliza directamente el motor multimodal `buscador_rutas.py` y sirve
la interfaz web interactiva (Leaflet + animación tipo Waze) en `/`.

Documentación interactiva automática:
  - Swagger UI: /docs
  - ReDoc:      /redoc
"""

import os
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import buscador_rutas as br
import datos_red_transporte as drt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")

APP_VERSION = "3.0.0"

app = FastAPI(
    title="MI Router CDMX API",
    description=(
        "API REST multimodal de rutas para los 8 sistemas de transporte público de la CDMX "
        "(Metro, Metrobús, Trolebús, Cablebús, Tren Ligero, Suburbano, El Insurgente y Pumabús), "
        "con tiempos dinámicos por GPS, tarifas oficiales, bloqueos por rango y accesibilidad."
    ),
    version=APP_VERSION,
)

# Permitir consumo desde cualquier frontend o futura app móvil
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SISTEMAS_META = [
    {"codigo": "METRO", "nombre": "Metro", "color": "#F26522", "tarifa": "$5 MXN"},
    {"codigo": "METROBUS", "nombre": "Metrobús", "color": "#D40D0D", "tarifa": "$6 MXN"},
    {"codigo": "TROLEBUS", "nombre": "Trolebús", "color": "#0077C8", "tarifa": "$4–$13 MXN"},
    {"codigo": "CABLEBUS", "nombre": "Cablebús", "color": "#4EC3E0", "tarifa": "$7 MXN"},
    {"codigo": "TREN_LIGERO", "nombre": "Tren Ligero", "color": "#0284C7", "tarifa": "$3 MXN"},
    {"codigo": "SUBURBANO", "nombre": "Suburbano", "color": "#E11D48", "tarifa": "$11.50–$40 MXN"},
    {"codigo": "INTERURBANO", "nombre": "El Insurgente", "color": "#83332E", "tarifa": "$60 MXN"},
    {"codigo": "PUMABUS", "nombre": "Pumabús", "color": "#002B5C", "tarifa": "Gratis ($0)"},
]

LINEAS_POR_SISTEMA = {
    "METRO": drt.metro_lines,
    "METROBUS": drt.metrobus_lines,
    "TROLEBUS": drt.trolebus_lines,
    "CABLEBUS": drt.cablebus_lines,
    "TREN_LIGERO": drt.tren_ligero_lines,
    "SUBURBANO": drt.suburbano_lines,
    "INTERURBANO": drt.interurbano_lines,
    "PUMABUS": drt.pumabus_lines,
}

# Catálogo precalculado para búsquedas instantáneas
_CATALOGO_ESTACIONES = []
for _sis, _lineas in LINEAS_POR_SISTEMA.items():
    for _lin, _ests in _lineas.items():
        for _est in dict.fromkeys(_ests):
            _CATALOGO_ESTACIONES.append((br.normalizar(_est), _est, _sis, _lin))

_CATALOGO_POIS = [
    (br.normalizar(f"{p['nombre']} {p.get('aliases', '')} {p['estacion']}"), p)
    for p in drt.lugares_interes
]


# ---------------------------
# MODELOS PYDANTIC (REQUEST)
# ---------------------------
class NodoEstacion(BaseModel):
    estacion: str = Field(..., examples=["Observatorio"])
    sistema: str = Field(..., examples=["METRO"])
    linea: str = Field(..., examples=["L1"])


class RangoCerrado(BaseModel):
    sistema: str = Field(..., examples=["METRO"])
    linea: str = Field(..., examples=["L1"])
    inicio: str = Field(..., examples=["Observatorio"])
    fin: str = Field(..., examples=["Balderas"])
    incluir_extremos: bool = True


class RutaRequest(BaseModel):
    origen: NodoEstacion
    destino: NodoEstacion
    prioridad: str = Field(default="rapida", examples=["rapida", "equilibrada", "barata"])
    estaciones_cerradas: List[NodoEstacion] = Field(default_factory=list)
    rangos_cerrados: List[RangoCerrado] = Field(default_factory=list)
    sistemas_excluidos: List[str] = Field(default_factory=list)
    max_caminata_transbordo_m: Optional[int] = Field(default=None, ge=50, le=2000)


# ---------------------------
# ENDPOINTS DE LA API REST
# ---------------------------
@app.get("/health", tags=["Sistema"])
def health_check():
    """Verifica el estado del servicio (usado por Docker y Render)."""
    total_lineas = sum(len(v) for v in LINEAS_POR_SISTEMA.values())
    return {
        "status": "ok",
        "version": APP_VERSION,
        "datos_cargados": drt.DATOS_CARGADOS,
        "sistemas": len(SISTEMAS_META),
        "lineas": total_lineas,
    }


@app.get("/api/red", tags=["Red"])
def obtener_red_completa():
    """Devuelve toda la red (líneas, colores, coordenadas GPS, 39 POIs y datos del creador)."""
    return {
        "version": APP_VERSION,
        "sistemas": SISTEMAS_META,
        "lineas": LINEAS_POR_SISTEMA,
        "colores_lineas": drt.colores_lineas,
        "coordenadas": drt.coordenadas_estaciones,
        "lugares_interes": drt.lugares_interes,
        "creador": drt.info_creador,
    }


@app.get("/api/buscar", tags=["Búsqueda"])
def buscar_estaciones_y_lugares(
    q: str = Query(..., min_length=2, description="Texto a buscar (estación o lugar famoso de CDMX)"),
    limit: int = Query(default=8, ge=1, le=25),
):
    """Busca coincidencias en los 39 lugares famosos (POIs) y todas las estaciones de los 8 sistemas."""
    consulta = br.normalizar(q)
    palabras = consulta.split()
    if not palabras:
        return {"pois": [], "estaciones": []}

    pois_hit = []
    for texto_poi, poi in _CATALOGO_POIS:
        if all(p in texto_poi for p in palabras):
            prio = 0 if br.normalizar(poi["nombre"]).startswith(consulta) else 1
            pois_hit.append((prio, poi))
    pois_hit.sort(key=lambda x: (x[0], x[1]["nombre"]))

    est_hit = []
    for norm_e, est, sis, lin in _CATALOGO_ESTACIONES:
        if all(p in norm_e for p in palabras):
            prio = 0 if norm_e.startswith(consulta) else 1
            est_hit.append((prio, len(norm_e), est, sis, lin))
    est_hit.sort(key=lambda x: (x[0], x[1], x[2]))

    pois_res = [
        {
            **poi,
            "color": drt.obtener_color_linea(poi["linea"], poi["sistema"]),
            "coord": drt.obtener_coordenada(poi["linea"], poi["estacion"]),
        }
        for _, poi in pois_hit[: min(4, limit)]
    ]

    cupo_est = max(2, limit - len(pois_res))
    est_res = [
        {
            "estacion": est,
            "sistema": sis,
            "linea": lin,
            "color": drt.obtener_color_linea(lin, sis),
            "coord": drt.obtener_coordenada(lin, est),
        }
        for _, _, est, sis, lin in est_hit[:cupo_est]
    ]

    return {"pois": pois_res, "estaciones": est_res}


@app.post("/api/ruta", tags=["Rutas"])
def calcular_ruta(req: RutaRequest):
    """
    Calcula la ruta óptima multimodal aplicando prioridad, cierres por estación o rango,
    sistemas excluidos y límite máximo de caminata en transbordos.
    """
    sis_orig = req.origen.sistema.strip().upper()
    sis_dest = req.destino.sistema.strip().upper()
    excluidos = {s.strip().upper() for s in req.sistemas_excluidos if s.strip()}

    if sis_orig in excluidos or sis_dest in excluidos:
        raise HTTPException(
            status_code=400,
            detail="Desactivaste en Preferencias el sistema del origen o destino seleccionado.",
        )

    nodo_origen = (req.origen.estacion, sis_orig, req.origen.linea)
    nodo_destino = (req.destino.estacion, sis_dest, req.destino.linea)

    cerradas = [(n.estacion, n.sistema.strip().upper(), n.linea) for n in req.estaciones_cerradas]
    rangos = [
        {
            "sistema": r.sistema.strip().upper(),
            "linea": r.linea,
            "inicio": r.inicio,
            "fin": r.fin,
            "incluir_extremos": r.incluir_extremos,
        }
        for r in req.rangos_cerrados
    ]

    try:
        grafo, indice = br.construir_grafo(
            estaciones_cerradas=cerradas,
            rangos_cerrados=rangos,
            sistemas_excluidos=excluidos,
            max_caminata_transbordo_m=req.max_caminata_transbordo_m,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if nodo_origen not in grafo or nodo_destino not in grafo:
        raise HTTPException(
            status_code=400,
            detail="El origen o destino se encuentra cerrado o no existe en esa línea.",
        )

    try:
        info = br.encontrar_ruta_mas_rapida(
            grafo,
            indice,
            req.origen.estacion,
            req.destino.estacion,
            prioridad=req.prioridad,
            nodo_origen_especifico=nodo_origen,
            nodo_destino_especifico=nodo_destino,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if info is None:
        raise HTTPException(
            status_code=404,
            detail="No se encontró ninguna ruta disponible con las restricciones y preferencias actuales.",
        )

    # Enriquecer segmentos con colores y coordenadas para dibujo directo en Leaflet
    segmentos_geo = []
    for seg in info["segmentos"]:
        lin = seg["linea"]
        sis = seg["sistema"]
        coords_seg = [
            {
                "estacion": est,
                "coord": drt.obtener_coordenada(lin, est),
            }
            for est in seg["estaciones"]
        ]
        segmentos_geo.append(
            {
                **seg,
                "color": drt.obtener_color_linea(lin, sis),
                "puntos": coords_seg,
            }
        )

    transbordos_geo = []
    for tb in info.get("transbordos", []):
        transbordos_geo.append(
            {
                **tb,
                "desde_coord": drt.obtener_coordenada(tb["desde_linea"], tb["desde"]),
                "hacia_coord": drt.obtener_coordenada(tb["hacia_linea"], tb["hacia"]),
            }
        )

    camino_detallado = []
    camino = info.get("camino_completo", [])
    for idx, (est, sis, lin) in enumerate(camino):
        es_tb = idx > 0 and (sis != camino[idx - 1][1] or lin != camino[idx - 1][2])
        camino_detallado.append(
            {
                "estacion": est,
                "sistema": sis,
                "linea": lin,
                "color": drt.obtener_color_linea(lin, sis),
                "coord": drt.obtener_coordenada(lin, est),
                "es_transbordo": es_tb,
            }
        )

    return {
        "tiempo_min": info["tiempo_min"],
        "distancia_total_km": info.get("distancia_total_km", 0.0),
        "costo_mxn": info["costo_mxn"],
        "prioridad_usada": info["prioridad_usada"],
        "segmentos": segmentos_geo,
        "transbordos": transbordos_geo,
        "camino_detallado": camino_detallado,
        "texto_whatsapp": br.formatear_ruta_whatsapp(info, req.origen.estacion, req.destino.estacion),
    }


# ---------------------------
# ARCHIVOS ESTÁTICOS DE LA WEB
# ---------------------------
if os.path.isdir(WEB_DIR):
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/", include_in_schema=False)
def servir_inicio():
    index_path = os.path.join(WEB_DIR, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(status_code=404, detail="Interfaz web no encontrada.")
    return FileResponse(index_path)

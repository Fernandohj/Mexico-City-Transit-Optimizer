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

from contextlib import asynccontextmanager
import os
import threading
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.core import buscador_rutas as br
from src.core import datos_red_transporte as drt
from src.core import ecobici_gbfs
from src.core import rutas_calles

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WEB_DIR = os.path.join(BASE_DIR, "web")

APP_VERSION = "4.0.0"


def _precalentar_motor():
    """Construye el grafo base (9,191 nodos) y tabla ALT en segundo plano al arrancar."""
    try:
        br.construir_grafo()
        br._obtener_tabla_landmarks()
    except Exception:
        pass


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    threading.Thread(target=_precalentar_motor, daemon=True).start()
    yield


app = FastAPI(
    title="MI Router CDMX API",
    description=(
        "API REST multimodal de rutas para los 9 sistemas de transporte público de la CDMX "
        "(Metro, Metrobús, Trolebús, Cablebús, Tren Ligero, Suburbano, El Insurgente, Pumabús y 114 rutas RTP) "
        "+ ECOBICI en tiempo real (GBFS), con algoritmo A* ALT (Landmarks), Spatial Grid O(N), pines GPS y bloqueos dinámicos."
    ),
    version=APP_VERSION,
    lifespan=_lifespan,
)

# Compresión GZip para respuestas grandes (ej. /api/red con 167 líneas)
app.add_middleware(GZipMiddleware, minimum_size=1000)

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
    {"codigo": "RTP", "nombre": "RTP", "color": "#58A618", "tarifa": "$2–$7 MXN"},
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
    "RTP": drt.rtp_lines,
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


# Modelos de petición (Pydantic)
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


class PinUbicacion(BaseModel):
    lat: float = Field(..., ge=18.8, le=20.1, examples=[19.3321])
    lon: float = Field(..., ge=-100.2, le=-98.4, examples=[-99.1865])
    nombre: str = Field(default="Ubicación marcada", max_length=60, examples=["Casa"])


class RutaRequest(BaseModel):
    origen: Optional[NodoEstacion] = None
    destino: Optional[NodoEstacion] = None
    origen_pin: Optional[PinUbicacion] = None
    destino_pin: Optional[PinUbicacion] = None
    prioridad: str = Field(default="rapida", examples=["rapida", "equilibrada", "barata"])
    estaciones_cerradas: List[NodoEstacion] = Field(default_factory=list)
    rangos_cerrados: List[RangoCerrado] = Field(default_factory=list)
    sistemas_excluidos: List[str] = Field(default_factory=list)
    max_caminata_transbordo_m: Optional[int] = Field(default=None, ge=50, le=2000)
    evitar_caminatas_largas: Optional[bool] = Field(
        default=None,
        description="Si es true, prioriza bajar lo más cerca posible del pin y evitar caminatas largas.",
    )
    usar_ecobici: bool = Field(default=False, description="Activar si cuentas con membresía ECOBICI")


# Endpoints de la API REST
@app.api_route("/health", methods=["GET", "HEAD"], tags=["Sistema"])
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
    """Devuelve toda la red (9 sistemas, 167 líneas, colores, GPS, RTP dirigido, 39 POIs y creador)."""
    return {
        "version": APP_VERSION,
        "sistemas": SISTEMAS_META,
        "lineas": LINEAS_POR_SISTEMA,
        "rutas_dirigidas_rtp": drt.rutas_dirigidas_rtp,
        "metadatos_rtp": drt.metadatos_rtp,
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
        texto_busq = f"{norm_e} {br.normalizar(lin)}" if sis == "RTP" else norm_e
        if all(p in texto_busq for p in palabras):
            prio = 0 if norm_e.startswith(consulta) else 1
            es_rtp = 1 if sis == "RTP" else 0
            est_hit.append((es_rtp, prio, len(norm_e), est, sis, lin))
    est_hit.sort(key=lambda x: (x[0], x[1], x[2], x[3]))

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
        for _, _, _, est, sis, lin in est_hit[:cupo_est]
    ]

    return {"pois": pois_res, "estaciones": est_res}


@app.get("/api/cercanas", tags=["Red"])
def obtener_estaciones_cercanas(
    lat: float = Query(..., ge=18.8, le=20.1),
    lon: float = Query(..., ge=-100.2, le=-98.4),
    limit: int = Query(5, ge=1, le=12),
):
    """Devuelve las estaciones abiertas más cercanas caminando a una coordenada GPS."""
    grafo_base, _ = br.construir_grafo()
    cercanas = br.encontrar_estaciones_cercanas(grafo_base, lat, lon, radio_max_m=2500, max_candidatos=limit)
    return {
        "coord": [lat, lon],
        "estaciones": [
            {
                "estacion": nodo[0],
                "sistema": nodo[1],
                "linea": nodo[2],
                "color": drt.obtener_color_linea(nodo[2], nodo[1]),
                "coord": drt.obtener_coordenada(nodo[2], nodo[0]),
                "tiempo_caminata_min": round(t_min, 1),
                "distancia_m": metros,
            }
            for nodo, t_min, metros in cercanas[:limit]
        ],
    }


@app.get("/api/ecobici", tags=["Tiempo Real"])
def obtener_estado_ecobici():
    """Devuelve las ~680 cicloestaciones de ECOBICI CDMX con bicis y puertos libres en tiempo real (GBFS)."""
    return ecobici_gbfs.obtener_cicloestaciones()


@app.post("/api/ruta", tags=["Rutas"])
def calcular_ruta(req: RutaRequest):
    """
    Calcula la ruta óptima multimodal aplicando prioridad, cierres por estación o rango,
    sistemas excluidos, límite máximo de caminata y pines geográficos (primera/última milla).
    """
    if req.origen is None and req.origen_pin is None:
        raise HTTPException(status_code=400, detail="Debes indicar una estación o un pin de origen.")
    if req.destino is None and req.destino_pin is None:
        raise HTTPException(status_code=400, detail="Debes indicar una estación o un pin de destino.")

    excluidos = {s.strip().upper() for s in req.sistemas_excluidos if s.strip()}

    nodo_origen = None
    origen_lbl = ""
    if req.origen_pin is not None:
        origen_lbl = req.origen_pin.nombre
    elif req.origen is not None:
        sis_orig = req.origen.sistema.strip().upper()
        if sis_orig in excluidos:
            raise HTTPException(
                status_code=400,
                detail="Desactivaste en Preferencias el sistema del origen seleccionado.",
            )
        nodo_origen = (req.origen.estacion, sis_orig, req.origen.linea)
        origen_lbl = req.origen.estacion

    nodo_destino = None
    destino_lbl = ""
    if req.destino_pin is not None:
        destino_lbl = req.destino_pin.nombre
    elif req.destino is not None:
        sis_dest = req.destino.sistema.strip().upper()
        if sis_dest in excluidos:
            raise HTTPException(
                status_code=400,
                detail="Desactivaste en Preferencias el sistema del destino seleccionado.",
            )
        nodo_destino = (req.destino.estacion, sis_dest, req.destino.linea)
        destino_lbl = req.destino.estacion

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

    if (nodo_origen is not None and nodo_origen not in grafo) or (
        nodo_destino is not None and nodo_destino not in grafo
    ):
        raise HTTPException(
            status_code=400,
            detail="El origen o destino se encuentra cerrado o no existe en esa línea.",
        )

    origen_pin_dict = req.origen_pin.model_dump() if req.origen_pin is not None else None
    destino_pin_dict = req.destino_pin.model_dump() if req.destino_pin is not None else None

    evitar_largas = (
        req.evitar_caminatas_largas
        if req.evitar_caminatas_largas is not None
        else (req.max_caminata_transbordo_m is not None)
    )

    try:
        info = br.encontrar_ruta_con_pines(
            grafo,
            indice,
            origen_nombre=origen_lbl,
            destino_nombre=destino_lbl,
            prioridad=req.prioridad,
            nodo_origen_especifico=nodo_origen,
            nodo_destino_especifico=nodo_destino,
            origen_pin=origen_pin_dict,
            destino_pin=destino_pin_dict,
            evitar_caminatas_largas=evitar_largas,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if info is None and not req.usar_ecobici:
        raise HTTPException(
            status_code=404,
            detail="No se encontró ninguna ruta disponible con las restricciones y preferencias actuales.",
        )

    # Evaluar alternativa ECOBICI en tiempo real si el usuario activó membresía
    if req.usar_ecobici:
        coord_o_eco = (
            [req.origen_pin.lat, req.origen_pin.lon]
            if req.origen_pin is not None
            else drt.obtener_coordenada(req.origen.linea, req.origen.estacion)
        )
        coord_d_eco = (
            [req.destino_pin.lat, req.destino_pin.lon]
            if req.destino_pin is not None
            else drt.obtener_coordenada(req.destino.linea, req.destino.estacion)
        )
        docks_live = ecobici_gbfs.obtener_cicloestaciones().get("estaciones", [])
        info = br.evaluar_alternativa_ecobici(
            ruta_base=info,
            origen_coord=coord_o_eco,
            destino_coord=coord_d_eco,
            origen_lbl=origen_lbl,
            destino_lbl=destino_lbl,
            cicloestaciones=docks_live,
            prioridad=req.prioridad,
        )

    if info is None:
        raise HTTPException(
            status_code=404,
            detail="No se encontró ninguna ruta disponible con las restricciones y preferencias actuales.",
        )

    # Enriquecer tramos peatonales y ciclistas con calles reales (OSRM OpenStreetMap)
    rutas_calles.enriquecer_ruta_con_calles(info, obtener_coord_fn=drt.obtener_coordenada)

    # Enriquecer segmentos con colores y coordenadas para dibujo directo en Leaflet
    segmentos_geo = []
    for seg in info["segmentos"]:
        lin = seg["linea"]
        sis = seg["sistema"]
        coords_exp = seg.get("coords_explicitas")
        if coords_exp and len(coords_exp) == len(seg["estaciones"]):
            coords_seg = [
                {"estacion": est, "coord": coords_exp[idx]}
                for idx, est in enumerate(seg["estaciones"])
            ]
        else:
            coords_seg = [
                {"estacion": est, "coord": drt.obtener_coordenada(lin, est)}
                for est in seg["estaciones"]
            ]
        color_seg = "#00A651" if sis == "ECOBICI" else drt.obtener_color_linea(lin, sis)
        seg_limpio = {k: v for k, v in seg.items() if k != "coords_explicitas"}
        segmentos_geo.append(
            {
                **seg_limpio,
                "color": color_seg,
                "puntos": coords_seg,
            }
        )

    transbordos_geo = []
    for tb in info.get("transbordos", []):
        transbordos_geo.append(
            {
                **tb,
                "desde_coord": tb.get("desde_coord") or drt.obtener_coordenada(tb["desde_linea"], tb["desde"]),
                "hacia_coord": tb.get("hacia_coord") or drt.obtener_coordenada(tb["hacia_linea"], tb["hacia"]),
            }
        )

    camino_detallado = []
    acceso_pie = info.get("acceso_pie")
    egreso_pie = info.get("egreso_pie")
    caminata_directa = info.get("caminata_directa")

    if caminata_directa:
        camino_detallado = [
            {
                "estacion": caminata_directa["desde"],
                "sistema": "WALK",
                "linea": "A pie",
                "color": "#f59e0b",
                "coord": caminata_directa["coord_desde"],
                "es_transbordo": True,
                "es_caminata": True,
            },
            {
                "estacion": caminata_directa["hacia"],
                "sistema": "WALK",
                "linea": "A pie",
                "color": "#f59e0b",
                "coord": caminata_directa["coord_hacia"],
                "es_transbordo": True,
                "es_caminata": True,
                "traza": caminata_directa.get("geometria"),
            },
        ]
    else:
        if acceso_pie:
            camino_detallado.append(
                {
                    "estacion": acceso_pie["desde"],
                    "sistema": "WALK",
                    "linea": "A pie",
                    "color": "#f59e0b",
                    "coord": acceso_pie["coord_desde"],
                    "es_transbordo": True,
                    "es_caminata": True,
                }
            )

        camino = info.get("camino_completo", [])
        tb_cursor = 0
        for idx, (est, sis, lin) in enumerate(camino):
            es_cambio_linea = idx > 0 and (sis != camino[idx - 1][1] or lin != camino[idx - 1][2])
            es_acceso = idx == 0 and acceso_pie is not None
            es_tb = es_acceso or es_cambio_linea
            traza_paso = None
            if es_acceso:
                traza_paso = acceso_pie.get("geometria")
            elif es_cambio_linea and tb_cursor < len(transbordos_geo):
                traza_paso = transbordos_geo[tb_cursor].get("geometria")
                tb_cursor += 1
            camino_detallado.append(
                {
                    "estacion": est,
                    "sistema": sis,
                    "linea": lin,
                    "color": drt.obtener_color_linea(lin, sis),
                    "coord": drt.obtener_coordenada(lin, est),
                    "es_transbordo": es_tb,
                    "es_caminata": es_acceso,
                    "traza": traza_paso,
                }
            )

        # Agregar tramos ECOBICI al recorrido animado sobre el mapa
        for seg_g in segmentos_geo:
            if seg_g["sistema"] != "ECOBICI":
                continue
            for p_idx, pt in enumerate(seg_g["puntos"]):
                es_llegada_al_dock = p_idx == 0 and len(camino_detallado) > 0
                traza_eco = None
                if es_llegada_al_dock and acceso_pie is not None:
                    traza_eco = acceso_pie.get("geometria")
                elif p_idx == 1:
                    traza_eco = seg_g.get("geometria")
                camino_detallado.append(
                    {
                        "estacion": pt["estacion"],
                        "sistema": "ECOBICI",
                        "linea": "Ecobici",
                        "color": "#00A651",
                        "coord": pt["coord"],
                        "es_transbordo": es_llegada_al_dock,
                        "es_caminata": es_llegada_al_dock,
                        "traza": traza_eco,
                    }
                )

        if egreso_pie:
            camino_detallado.append(
                {
                    "estacion": egreso_pie["hacia"],
                    "sistema": "WALK",
                    "linea": "A pie",
                    "color": "#f59e0b",
                    "coord": egreso_pie["coord_hacia"],
                    "es_transbordo": True,
                    "es_caminata": True,
                    "traza": egreso_pie.get("geometria"),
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
        "es_caminata_directa": bool(info.get("es_caminata_directa", False)),
        "caminata_directa": caminata_directa,
        "acceso_pie": acceso_pie,
        "egreso_pie": egreso_pie,
        "usa_ecobici": bool(info.get("usa_ecobici", False)),
        "algoritmo_usado": info.get("algoritmo_usado", "astar"),
        "nodos_explorados": info.get("nodos_explorados", 0),
        "texto_whatsapp": br.formatear_ruta_whatsapp(info, origen_lbl, destino_lbl),
    }


# Archivos estáticos del cliente web
if os.path.isdir(WEB_DIR):
    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def servir_inicio():
    index_path = os.path.join(WEB_DIR, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(status_code=404, detail="Interfaz web no encontrada.")
    return FileResponse(index_path)

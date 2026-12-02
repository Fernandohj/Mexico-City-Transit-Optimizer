#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mapa_canvas.py

Widget interactivo de mapa georreferenciado de la red de transporte CDMX
(Metro, Metrobús, Trolebús y Cablebús) con identidad visual Movilidad Integrada
y animación paso a paso que ilumina cada tramo y cada estación al llegar a ella.
"""

import math
import tkinter as tk
import customtkinter as ctk

from datos_red_transporte import (
    metro_lines,
    metrobus_lines,
    trolebus_lines,
    cablebus_lines,
    tren_ligero_lines,
    suburbano_lines,
    interurbano_lines,
    pumabus_lines,
    obtener_coordenada,
    obtener_color_linea,
)
from iconos_transporte import dibujar_vehiculo_canvas

# Latitud media de la CDMX para corregir proporción Mercator (cos(lat))
CDMX_COS_LAT = math.cos(math.radians(19.43))

# Orden de pintado (de fondo hacia frente)
SISTEMAS_MAPA = [
    ("PUMABUS", pumabus_lines, "Pumabús"),
    ("TROLEBUS", trolebus_lines, "Trolebús"),
    ("METROBUS", metrobus_lines, "Metrobús"),
    ("CABLEBUS", cablebus_lines, "Cablebús"),
    ("TREN_LIGERO", tren_ligero_lines, "Tren Ligero"),
    ("SUBURBANO", suburbano_lines, "Suburbano"),
    ("INTERURBANO", interurbano_lines, "El Insurgente"),
    ("METRO", metro_lines, "Metro"),
]

# Colores oficiales de identidad Movilidad Integrada CDMX
MI_MAGENTA = "#E4007C"
MI_METRO_NARANJA = "#F26522"
MI_METROBUS_ROJO = "#D40D0D"
MI_TROLE_AZUL = "#0077C8"
MI_CABLE_TURQUESA = "#4EC3E0"
MI_TL_AZUL = "#0284C7"
MI_SUB_ROJO = "#E11D48"
MI_INS_VINO = "#83332E"
MI_PUMA_ORO = "#D4AF37"


class MapaRedCDMX(ctk.CTkFrame):
    """Panel interactivo que dibuja la red CDMX y anima la ruta óptima estación por estación."""

    def __init__(self, master, on_seleccionar_estacion=None, **kwargs):
        super().__init__(master, **kwargs)
        self.on_seleccionar_estacion = on_seleccionar_estacion

        # Estado de cámara
        self.zoom = 1.0
        self.offset_x = 0.0
        self.offset_y = 0.0
        self._vista_inicializada = False
        self._arrastrando = False
        self._drag_start = (0, 0)
        self._drag_origin = (0, 0)

        # Capas visibles
        self.var_metro = ctk.BooleanVar(value=True)
        self.var_metrobus = ctk.BooleanVar(value=True)
        self.var_trolebus = ctk.BooleanVar(value=True)
        self.var_cablebus = ctk.BooleanVar(value=True)
        self.var_tren_ligero = ctk.BooleanVar(value=True)
        self.var_suburbano = ctk.BooleanVar(value=True)
        self.var_interurbano = ctk.BooleanVar(value=True)
        self.var_pumabus = ctk.BooleanVar(value=True)

        # Ruta y bloqueos
        self.ruta_actual = None
        self.nodos_cerrados = set()
        self.tramos_cerrados = set()

        # Estado de animación paso a paso
        self._anim_job = None
        self._anim_activa = False
        self._anim_pasos = []          # lista de dicts por nodo del camino_completo
        self._anim_idx = 0             # índice del último nodo ya alcanzado
        self._anim_frac = 0.0          # avance [0..1] hacia el siguiente nodo
        self._anim_pulso = 0.0         # intensidad de pulso [0..1] en la estación recién alcanzada
        self._anim_subpasos = 4
        self._anim_delay_ms = 42

        # Geometría precalculada
        self._lineas_geo = []
        self._nodos_pantalla = []
        self._min_x = self._max_x = 0.0
        self._min_y = self._max_y = 0.0
        self._preparar_geometria()

        # --- BARRA SUPERIOR DEL MAPA ---
        self.toolbar = ctk.CTkFrame(self, fg_color="transparent")
        self.toolbar.pack(fill="x", padx=12, pady=(10, 4))

        ctk.CTkLabel(self.toolbar, text="Red MI:", font=("Arial", 12, "bold")).pack(side="left", padx=(0, 6))

        self.chk_metro = ctk.CTkCheckBox(
            self.toolbar,
            text="Metro",
            variable=self.var_metro,
            command=self.redibujar,
            width=68,
            font=("Arial", 12, "bold"),
            fg_color=MI_METRO_NARANJA,
            hover_color="#c84e14",
        )
        self.chk_metro.pack(side="left", padx=3)

        self.chk_metrobus = ctk.CTkCheckBox(
            self.toolbar,
            text="Metrobús",
            variable=self.var_metrobus,
            command=self.redibujar,
            width=86,
            font=("Arial", 12, "bold"),
            fg_color=MI_METROBUS_ROJO,
            hover_color="#a30a0a",
        )
        self.chk_metrobus.pack(side="left", padx=3)

        self.chk_trolebus = ctk.CTkCheckBox(
            self.toolbar,
            text="Trolebús",
            variable=self.var_trolebus,
            command=self.redibujar,
            width=84,
            font=("Arial", 12, "bold"),
            fg_color=MI_TROLE_AZUL,
            hover_color="#005b9a",
        )
        self.chk_trolebus.pack(side="left", padx=3)

        self.chk_cablebus = ctk.CTkCheckBox(
            self.toolbar,
            text="Cablebús",
            variable=self.var_cablebus,
            command=self.redibujar,
            width=88,
            font=("Arial", 12, "bold"),
            fg_color=MI_CABLE_TURQUESA,
            hover_color="#35a3be",
        )
        self.chk_cablebus.pack(side="left", padx=3)

        # Controles de cámara y animación a la derecha
        ctk.CTkButton(
            self.toolbar,
            text="Red",
            command=self.centrar_red,
            width=54,
            height=28,
            font=("Arial", 11, "bold"),
            fg_color="transparent",
            border_width=1,
            border_color=("#cbd5e1", "#334155"),
            text_color=("gray15", "#e2e8f0"),
        ).pack(side="right", padx=(3, 0))

        ctk.CTkButton(
            self.toolbar,
            text="Enfocar",
            command=self.enfocar_ruta,
            width=66,
            height=28,
            font=("Arial", 11, "bold"),
            fg_color="transparent",
            border_width=1,
            border_color=("#cbd5e1", "#334155"),
            text_color=("gray15", "#e2e8f0"),
        ).pack(side="right", padx=3)

        self.btn_animar = ctk.CTkButton(
            self.toolbar,
            text="▶ Animar",
            command=self.reproducir_animacion,
            width=78,
            height=28,
            font=("Arial", 11, "bold"),
            fg_color=MI_MAGENTA,
            hover_color="#b80064",
            text_color="#ffffff",
        )
        self.btn_animar.pack(side="right", padx=3)

        ctk.CTkButton(
            self.toolbar,
            text="-",
            command=lambda: self.aplicar_zoom(0.78),
            width=28,
            height=28,
            font=("Arial", 14, "bold"),
            fg_color=("#e2e8f0", "#1e293b"),
            hover_color=("#cbd5e1", "#334155"),
            text_color=("#0f172a", "#f8fafc"),
        ).pack(side="right", padx=2)

        ctk.CTkButton(
            self.toolbar,
            text="+",
            command=lambda: self.aplicar_zoom(1.28),
            width=28,
            height=28,
            font=("Arial", 14, "bold"),
            fg_color=("#e2e8f0", "#1e293b"),
            hover_color=("#cbd5e1", "#334155"),
            text_color=("#0f172a", "#f8fafc"),
        ).pack(side="right", padx=2)

        # Segunda fila compacta de capas (trenes y Pumabús)
        self.toolbar2 = ctk.CTkFrame(self, fg_color="transparent")
        self.toolbar2.pack(fill="x", padx=12, pady=(0, 4))

        ctk.CTkLabel(self.toolbar2, text="Más:", font=("Arial", 11, "bold"), text_color=("gray35", "gray65")).pack(side="left", padx=(0, 6))

        ctk.CTkCheckBox(
            self.toolbar2, text="Tren Ligero", variable=self.var_tren_ligero, command=self.redibujar,
            width=96, font=("Arial", 11, "bold"), fg_color=MI_TL_AZUL, hover_color="#0369a1",
        ).pack(side="left", padx=3)

        ctk.CTkCheckBox(
            self.toolbar2, text="Suburbano", variable=self.var_suburbano, command=self.redibujar,
            width=92, font=("Arial", 11, "bold"), fg_color=MI_SUB_ROJO, hover_color="#be123c",
        ).pack(side="left", padx=3)

        ctk.CTkCheckBox(
            self.toolbar2, text="El Insurgente", variable=self.var_interurbano, command=self.redibujar,
            width=108, font=("Arial", 11, "bold"), fg_color=MI_INS_VINO, hover_color="#642622",
        ).pack(side="left", padx=3)

        ctk.CTkCheckBox(
            self.toolbar2, text="Pumabús", variable=self.var_pumabus, command=self.redibujar,
            width=86, font=("Arial", 11, "bold"), fg_color=MI_PUMA_ORO, hover_color="#b5942b",
        ).pack(side="left", padx=3)

        # --- LIENZO DEL MAPA ---
        self.canvas = tk.Canvas(self, highlightthickness=0, cursor="fleur")
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(2, 4))

        # --- BARRA INFERIOR DE LEYENDA / HOVER ---
        self.barra_estado = ctk.CTkFrame(self, fg_color="transparent")
        self.barra_estado.pack(fill="x", padx=14, pady=(0, 8))

        self._construir_leyenda(self.barra_estado)

        self.lbl_hover = ctk.CTkLabel(
            self.barra_estado,
            text="",
            font=("Arial", 11, "bold"),
            text_color=(MI_MAGENTA, "#ff5ca8"),
        )
        self.lbl_hover.pack(side="right")

        # Eventos de interacción
        self.canvas.bind("<Configure>", self._on_resize)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Button-4>", lambda e: self.aplicar_zoom(1.18, e.x, e.y))
        self.canvas.bind("<Button-5>", lambda e: self.aplicar_zoom(0.85, e.x, e.y))
        self.canvas.bind("<ButtonPress-1>", self._on_drag_start)
        self.canvas.bind("<B1-Motion>", self._on_drag_move)
        self.canvas.bind("<ButtonRelease-1>", self._on_drag_end)
        self.canvas.bind("<Motion>", self._on_hover)
        self.canvas.bind("<Leave>", self._limpiar_tooltip)

        self._tooltip_ids = []

    def _construir_leyenda(self, parent):
        items = [
            ("#22c55e", "Origen"),
            ("#fbbf24", "Transbordo"),
            ("#ef4444", "Destino / Cierre"),
        ]
        for color, texto in items:
            ctk.CTkLabel(parent, text="●", font=("Arial", 12, "bold"), text_color=color).pack(side="left", padx=(0, 2))
            ctk.CTkLabel(parent, text=texto, font=("Arial", 11), text_color=("gray35", "gray70")).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(
            parent,
            text="|  Clic en estación: Elegir A/B · Rueda: Zoom · Arrastrar: Mover",
            font=("Arial", 11),
            text_color=("gray45", "gray60"),
        ).pack(side="left")

    # ---------------------------
    # PROYECCIÓN Y GEOMETRÍA
    # ---------------------------
    @staticmethod
    def _proyectar(lat: float, lon: float):
        return lon * CDMX_COS_LAT, -lat

    def _preparar_geometria(self):
        xs, ys = [], []
        self._lineas_geo = []
        # Centrado inicial enfocado en el Valle de México (sin que Toluca aleje demasiado la CDMX)
        sistemas_encuadre = {"METRO", "METROBUS", "TROLEBUS", "CABLEBUS", "TREN_LIGERO", "PUMABUS"}
        for sis_cod, lineas_dict, _ in SISTEMAS_MAPA:
            for linea_id, estaciones in lineas_dict.items():
                puntos = []
                for est in estaciones:
                    coord = obtener_coordenada(linea_id, est)
                    if coord:
                        wx, wy = self._proyectar(coord[0], coord[1])
                        puntos.append((est, wx, wy))
                        if sis_cod in sistemas_encuadre:
                            xs.append(wx)
                            ys.append(wy)
                if puntos:
                    self._lineas_geo.append(
                        {
                            "sistema": sis_cod,
                            "linea": linea_id,
                            "color": obtener_color_linea(linea_id, sis_cod),
                            "puntos": puntos,
                        }
                    )
        if xs and ys:
            self._min_x, self._max_x = min(xs), max(xs)
            self._min_y, self._max_y = min(ys), max(ys)

    def _mundo_a_pantalla(self, wx: float, wy: float):
        return wx * self.zoom + self.offset_x, wy * self.zoom + self.offset_y

    def _encuadrar_bbox(self, min_x, max_x, min_y, max_y, margen_px=52):
        w = max(self.canvas.winfo_width(), 200)
        h = max(self.canvas.winfo_height(), 200)
        span_x = max(max_x - min_x, 0.008)
        span_y = max(max_y - min_y, 0.008)

        usable_w = max(w - 2 * margen_px, 80)
        usable_h = max(h - 2 * margen_px, 80)
        self.zoom = min(usable_w / span_x, usable_h / span_y)

        cx_world = (min_x + max_x) / 2.0
        cy_world = (min_y + max_y) / 2.0
        self.offset_x = (w / 2.0) - cx_world * self.zoom
        self.offset_y = (h / 2.0) - cy_world * self.zoom
        self.redibujar()

    # ---------------------------
    # ANIMACIÓN PASO A PASO
    # ---------------------------
    def detener_animacion(self):
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None
        self._anim_activa = False

    def _preparar_pasos_animacion(self, info_ruta):
        pasos = []
        if not info_ruta:
            return pasos
        camino = info_ruta.get("camino_completo", [])
        for idx, (est, sis, linea) in enumerate(camino):
            coord = obtener_coordenada(linea, est)
            if not coord:
                continue
            wx, wy = self._proyectar(coord[0], coord[1])
            es_transbordo = False
            if idx > 0:
                _, sis_prev, lin_prev = camino[idx - 1]
                es_transbordo = (sis != sis_prev) or (linea != lin_prev)
            pasos.append(
                {
                    "estacion": est,
                    "sistema": sis,
                    "linea": linea,
                    "color": obtener_color_linea(linea, sis),
                    "wx": wx,
                    "wy": wy,
                    "es_transbordo": es_transbordo,
                }
            )
        return pasos

    def reproducir_animacion(self):
        """Inicia o repite la animación estación por estación de la ruta actual."""
        if not self.ruta_actual:
            return
        self.detener_animacion()
        self._anim_pasos = self._preparar_pasos_animacion(self.ruta_actual)
        if not self._anim_pasos:
            return

        total = len(self._anim_pasos)
        # Ajustar ritmo automáticamente según el largo del viaje (rápido y fluido)
        if total <= 10:
            self._anim_subpasos = 5
            self._anim_delay_ms = 55
        elif total <= 22:
            self._anim_subpasos = 4
            self._anim_delay_ms = 42
        else:
            self._anim_subpasos = 3
            self._anim_delay_ms = 32

        self._anim_idx = 0
        self._anim_frac = 0.0
        self._anim_pulso = 1.0
        self._anim_activa = True
        self.redibujar()

        if total > 1:
            self._anim_job = self.after(140, self._avanzar_animacion)
        else:
            self._anim_activa = False

    def _avanzar_animacion(self):
        self._anim_job = None
        if not self._anim_activa or not self._anim_pasos:
            return

        total = len(self._anim_pasos)
        if self._anim_idx >= total - 1:
            # Terminar con un suave decaimiento del pulso en el destino
            if self._anim_pulso > 0.05:
                self._anim_pulso = max(0.0, self._anim_pulso - 0.22)
                self.redibujar()
                self._anim_job = self.after(45, self._avanzar_animacion)
            else:
                self._anim_pulso = 0.0
                self._anim_activa = False
                self.redibujar()
            return

        paso_frac = 1.0 / self._anim_subpasos
        self._anim_frac += paso_frac
        self._anim_pulso = max(0.0, self._anim_pulso - 0.35)

        if self._anim_frac >= 0.999:
            self._anim_idx += 1
            self._anim_frac = 0.0
            self._anim_pulso = 1.0  # Destello al llegar a la estación

        self.redibujar()
        pausa = 95 if (self._anim_frac == 0.0 and self._anim_pasos[self._anim_idx]["es_transbordo"]) else self._anim_delay_ms
        self._anim_job = self.after(pausa, self._avanzar_animacion)

    # ---------------------------
    # API PÚBLICA PARA LA INTERFAZ
    # ---------------------------
    def centrar_red(self):
        self._encuadrar_bbox(self._min_x, self._max_x, self._min_y, self._max_y, margen_px=34)

    def enfocar_ruta(self):
        if not self.ruta_actual:
            self.centrar_red()
            return
        camino = self.ruta_actual.get("camino_completo", [])
        pts = []
        for est, _, linea in camino:
            coord = obtener_coordenada(linea, est)
            if coord:
                pts.append(self._proyectar(coord[0], coord[1]))
        if not pts:
            self.centrar_red()
            return
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self._encuadrar_bbox(min(xs), max(xs), min(ys), max(ys), margen_px=78)

    def actualizar_bloqueos(self, nodos_cerrados, tramos_cerrados=None):
        self.nodos_cerrados = set(nodos_cerrados or [])
        self.tramos_cerrados = set(tramos_cerrados or [])
        self.redibujar()

    def mostrar_ruta(self, info_ruta, animar: bool = True):
        self.detener_animacion()
        self.ruta_actual = info_ruta
        self._anim_pasos = self._preparar_pasos_animacion(info_ruta) if info_ruta else []
        if info_ruta:
            self._anim_idx = max(0, len(self._anim_pasos) - 1)
            self._anim_frac = 0.0
            self._anim_pulso = 0.0
            self.enfocar_ruta()
            if animar and len(self._anim_pasos) > 1:
                self.reproducir_animacion()
        else:
            self.redibujar()

    def limpiar_ruta(self):
        self.detener_animacion()
        self.ruta_actual = None
        self._anim_pasos = []
        self.centrar_red()

    # ---------------------------
    # CONTROLES DE CÁMARA Y EVENTOS
    # ---------------------------
    def aplicar_zoom(self, factor: float, pivot_x=None, pivot_y=None):
        w = max(self.canvas.winfo_width(), 200)
        h = max(self.canvas.winfo_height(), 200)
        px = w / 2.0 if pivot_x is None else pivot_x
        py = h / 2.0 if pivot_y is None else pivot_y

        nuevo_zoom = max(650.0, min(self.zoom * factor, 95000.0))
        escala = nuevo_zoom / self.zoom if self.zoom else 1.0
        self.offset_x = px - (px - self.offset_x) * escala
        self.offset_y = py - (py - self.offset_y) * escala
        self.zoom = nuevo_zoom
        self.redibujar()

    def _on_resize(self, _event):
        if not self._vista_inicializada and self.canvas.winfo_width() > 50:
            self._vista_inicializada = True
            self.centrar_red()
        else:
            self.redibujar()

    def _on_mousewheel(self, event):
        factor = 1.18 if event.delta > 0 else 0.85
        self.aplicar_zoom(factor, event.x, event.y)

    def _on_drag_start(self, event):
        self._arrastrando = True
        self._drag_start = (event.x, event.y)
        self._drag_origin = (event.x, event.y)

    def _on_drag_move(self, event):
        if not self._arrastrando:
            return
        dx = event.x - self._drag_start[0]
        dy = event.y - self._drag_start[1]
        self._drag_start = (event.x, event.y)
        self.offset_x += dx
        self.offset_y += dy
        self.redibujar()

    def _on_drag_end(self, event):
        self._arrastrando = False
        # Si fue un clic limpio (sin arrastrar), ofrecer seleccionar la estación cercana
        dist_click = math.hypot(event.x - self._drag_origin[0], event.y - self._drag_origin[1])
        if dist_click < 5.0 and self.on_seleccionar_estacion is not None:
            estacion_hit = self._buscar_estacion_cercana(event.x, event.y)
            if estacion_hit:
                est, sis, lin = estacion_hit
                self._mostrar_menu_estacion(event, est, sis, lin)

    def _buscar_estacion_cercana(self, mx: float, my: float):
        mejor_d2 = 169.0  # radio de 13 px
        elegida = None
        for sx, sy, est, sis, lin in self._nodos_pantalla:
            d2 = (sx - mx) ** 2 + (sy - my) ** 2
            if d2 <= mejor_d2:
                mejor_d2 = d2
                elegida = (est, sis, lin)
        return elegida

    def _mostrar_menu_estacion(self, event, est: str, sis: str, lin: str):
        menu = tk.Menu(self.canvas, tearoff=0)
        menu.add_command(label=f"{est} ({sis} {lin})", state="disabled")
        menu.add_separator()
        menu.add_command(
            label="Fijar como Origen (A)",
            command=lambda: self.on_seleccionar_estacion("origen", est, sis, lin),
        )
        menu.add_command(
            label="Fijar como Destino (B)",
            command=lambda: self.on_seleccionar_estacion("destino", est, sis, lin),
        )
        menu.add_separator()
        menu.add_command(
            label="Bloquear esta estación",
            command=lambda: self.on_seleccionar_estacion("bloquear", est, sis, lin),
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _limpiar_tooltip(self, _event=None):
        for tid in self._tooltip_ids:
            self.canvas.delete(tid)
        self._tooltip_ids.clear()
        self.lbl_hover.configure(text="")

    def _on_hover(self, event):
        if self._arrastrando or not self._nodos_pantalla:
            return
        mx, my = event.x, event.y
        mejor_dist_sq = 144.0
        cercanos = []

        for sx, sy, est, sis, lin in self._nodos_pantalla:
            d2 = (sx - mx) ** 2 + (sy - my) ** 2
            if d2 <= mejor_dist_sq:
                cercanos.append((d2, sx, sy, est, sis, lin))

        self._limpiar_tooltip()
        if not cercanos:
            return

        cercanos.sort(key=lambda item: item[0])
        _, sx, sy, est_ref, _, _ = cercanos[0]
        lineas_cerca = []
        cerrada_alguna = False
        for _, x2, y2, e2, s2, l2 in cercanos:
            if (x2 - sx) ** 2 + (y2 - sy) ** 2 <= 64.0:
                if l2 not in lineas_cerca:
                    lineas_cerca.append(l2)
                if (e2, s2, l2) in self.nodos_cerrados:
                    cerrada_alguna = True

        prefijo = "[CERRADA] " if cerrada_alguna else ""
        texto = f"{prefijo}{est_ref} ({', '.join(lineas_cerca[:5])})"
        self.lbl_hover.configure(text=texto)

        es_oscuro = ctk.get_appearance_mode().lower() == "dark"
        bg = "#161d2f" if es_oscuro else "#ffffff"
        fg = "#f8fafc" if es_oscuro else "#0f172a"
        borde = "#ef4444" if cerrada_alguna else MI_MAGENTA

        tx = min(max(sx + 14, 12), max(self.canvas.winfo_width() - 240, 12))
        ty = max(sy - 28, 12)
        txt_id = self.canvas.create_text(tx + 6, ty + 4, text=texto, anchor="nw", fill=fg, font=("Arial", 10, "bold"))
        bbox = self.canvas.bbox(txt_id)
        if bbox:
            rect_id = self.canvas.create_rectangle(
                bbox[0] - 6,
                bbox[1] - 3,
                bbox[2] + 6,
                bbox[3] + 3,
                fill=bg,
                outline=borde,
                width=1.6,
            )
            self.canvas.tag_raise(txt_id, rect_id)
            self._tooltip_ids.extend([rect_id, txt_id])
        else:
            self._tooltip_ids.append(txt_id)

    # ---------------------------
    # RENDERIZADO DEL MAPA
    # ---------------------------
    @staticmethod
    def _mezclar_color(hex_color: str, fondo_hex: str, alfa: float) -> str:
        c1 = tuple(int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
        c2 = tuple(int(fondo_hex[i : i + 2], 16) for i in (1, 3, 5))
        mix = tuple(int(c1[k] * alfa + c2[k] * (1.0 - alfa)) for k in range(3))
        return f"#{mix[0]:02x}{mix[1]:02x}{mix[2]:02x}"

    def _sistema_visible(self, sis_cod: str) -> bool:
        mapa_vis = {
            "METRO": self.var_metro,
            "METROBUS": self.var_metrobus,
            "TROLEBUS": self.var_trolebus,
            "CABLEBUS": self.var_cablebus,
            "TREN_LIGERO": self.var_tren_ligero,
            "SUBURBANO": self.var_suburbano,
            "INTERURBANO": self.var_interurbano,
            "PUMABUS": self.var_pumabus,
        }
        var = mapa_vis.get(sis_cod)
        return True if var is None else bool(var.get())

    def _dibujar_etiqueta_pill(self, sx, sy, texto, color_borde, bg, fg, dy=-22, fuente=("Arial", 9, "bold")):
        txt_id = self.canvas.create_text(
            sx,
            sy + dy,
            text=texto,
            fill=fg,
            font=fuente,
            anchor="center",
        )
        bbox = self.canvas.bbox(txt_id)
        if bbox:
            pad_x, pad_y = 7, 3
            rect_id = self.canvas.create_rectangle(
                bbox[0] - pad_x,
                bbox[1] - pad_y,
                bbox[2] + pad_x,
                bbox[3] + pad_y,
                fill=bg,
                outline=color_borde,
                width=1.6,
            )
            self.canvas.tag_raise(txt_id, rect_id)

    def redibujar(self):
        self.canvas.delete("all")
        self._tooltip_ids.clear()
        self._nodos_pantalla = []

        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 10 or h < 10 or not self._lineas_geo:
            return

        es_oscuro = ctk.get_appearance_mode().lower() == "dark"
        fondo = "#0c111d" if es_oscuro else "#f4f6f9"
        grid_color = "#151d2e" if es_oscuro else "#e3e8ef"
        texto_pill = "#f8fafc" if es_oscuro else "#0f172a"
        fondo_pill = "#161f33" if es_oscuro else "#ffffff"
        halo_color = "#ffffff" if es_oscuro else "#0f172a"

        self.canvas.configure(bg=fondo)

        # Cuadrícula sutil de fondo
        paso = 64
        for x in range(0, w, paso):
            self.canvas.create_line(x, 0, x, h, fill=grid_color, width=1)
        for y in range(0, h, paso):
            self.canvas.create_line(0, y, w, y, fill=grid_color, width=1)

        hay_ruta = len(self._anim_pasos) > 0
        alfa_metro = 0.22 if hay_ruta else 0.94
        alfa_cable = 0.24 if hay_ruta else 0.92
        alfa_mb = 0.16 if hay_ruta else 0.74
        alfa_trole = 0.12 if hay_ruta else 0.46

        escala_zoom = max(0.75, min(self.zoom / 3500.0, 2.5))

        # 1) Red base completa
        for info_linea in self._lineas_geo:
            sis = info_linea["sistema"]
            if not self._sistema_visible(sis):
                continue

            linea_id = info_linea["linea"]
            color_oficial = info_linea["color"]
            puntos = info_linea["puntos"]

            dash_estilo = None
            if sis in ("METRO", "TREN_LIGERO", "SUBURBANO", "INTERURBANO"):
                alfa, grosor, radio_pto = alfa_metro, max(2.2, 2.8 * escala_zoom), max(2.2, 2.8 * escala_zoom)
            elif sis == "CABLEBUS":
                alfa, grosor, radio_pto = alfa_cable, max(2.0, 2.4 * escala_zoom), max(2.4, 2.8 * escala_zoom)
                dash_estilo = (8, 4)  # Estilo teleférico aéreo
            elif sis == "METROBUS":
                alfa, grosor, radio_pto = alfa_mb, max(1.4, 1.8 * escala_zoom), max(1.6, 2.0 * escala_zoom)
            else:
                alfa, grosor, radio_pto = alfa_trole, max(1.0, 1.3 * escala_zoom), max(1.2, 1.5 * escala_zoom)

            color_linea = self._mezclar_color(color_oficial, fondo, alfa)

            coords_pantalla = []
            for est, wx, wy in puntos:
                sx, sy = self._mundo_a_pantalla(wx, wy)
                coords_pantalla.append((est, sx, sy))
                if -20 <= sx <= w + 20 and -20 <= sy <= h + 20:
                    self._nodos_pantalla.append((sx, sy, est, sis, linea_id))

            for i in range(len(coords_pantalla) - 1):
                est_a, x1, y1 = coords_pantalla[i]
                est_b, x2, y2 = coords_pantalla[i + 1]
                if max(x1, x2) < -20 or min(x1, x2) > w + 20 or max(y1, y2) < -20 or min(y1, y2) > h + 20:
                    continue
                cerrado = (
                    (est_a, sis, linea_id) in self.nodos_cerrados
                    or (est_b, sis, linea_id) in self.nodos_cerrados
                    or (est_a, est_b, sis, linea_id) in self.tramos_cerrados
                    or (est_b, est_a, sis, linea_id) in self.tramos_cerrados
                )
                if cerrado:
                    self.canvas.create_line(x1, y1, x2, y2, fill="#ef4444", width=max(2.2, grosor), dash=(4, 4))
                elif dash_estilo:
                    self.canvas.create_line(x1, y1, x2, y2, fill=color_linea, width=grosor, dash=dash_estilo, capstyle="round")
                else:
                    self.canvas.create_line(x1, y1, x2, y2, fill=color_linea, width=grosor, capstyle="round")

            if (not hay_ruta and (sis in ("METRO", "CABLEBUS", "TREN_LIGERO", "SUBURBANO", "INTERURBANO") or self.zoom > 3600)) or self.zoom > 6200:
                for est, sx, sy in coords_pantalla:
                    if -10 <= sx <= w + 10 and -10 <= sy <= h + 10:
                        if (est, sis, linea_id) not in self.nodos_cerrados:
                            self.canvas.create_oval(
                                sx - radio_pto,
                                sy - radio_pto,
                                sx + radio_pto,
                                sy + radio_pto,
                                fill=fondo,
                                outline=color_linea,
                                width=1.4,
                            )

        # 2) Estaciones cerradas con 'X' roja
        for est, sis, lin in self.nodos_cerrados:
            if not self._sistema_visible(sis):
                continue
            coord = obtener_coordenada(lin, est)
            if not coord:
                continue
            sx, sy = self._mundo_a_pantalla(*self._proyectar(coord[0], coord[1]))
            if -20 <= sx <= w + 20 and -20 <= sy <= h + 20:
                r = max(4.5, 4.5 * escala_zoom)
                self.canvas.create_oval(sx - r, sy - r, sx + r, sy + r, fill="#7f1d1d", outline="#ef4444", width=1.6)
                self.canvas.create_line(sx - r * 0.6, sy - r * 0.6, sx + r * 0.6, sy + r * 0.6, fill="#ffffff", width=1.8)
                self.canvas.create_line(sx - r * 0.6, sy + r * 0.6, sx + r * 0.6, sy - r * 0.6, fill="#ffffff", width=1.8)

        # 3) RUTA ILUMINADA PASO A PASO
        if hay_ruta:
            self._dibujar_ruta_animada(w, escala_zoom, fondo, halo_color, fondo_pill, texto_pill)

    def _dibujar_ruta_animada(self, w, escala_zoom, fondo, halo_color, fondo_pill, texto_pill):
        pasos = self._anim_pasos
        total = len(pasos)
        if total == 0:
            return

        grosor_ruta = max(5.2, 5.4 * escala_zoom)
        grosor_halo = grosor_ruta + 5.0
        radio_est = max(4.6, 4.4 * escala_zoom)

        # Proyectar todos los pasos a pantalla
        pts = []
        for p in pasos:
            sx, sy = self._mundo_a_pantalla(p["wx"], p["wy"])
            pts.append((sx, sy, p))
            self._nodos_pantalla.append((sx, sy, p["estacion"], p["sistema"], p["linea"]))

        idx_actual = min(self._anim_idx, total - 1)
        frac = self._anim_frac if idx_actual < total - 1 else 0.0

        # A) Trazo guía tenue del recorrido completo por iluminar (preview suave)
        for i in range(total - 1):
            x1, y1, p1 = pts[i]
            x2, y2, p2 = pts[i + 1]
            color_guia = self._mezclar_color(p2["color"], fondo, 0.30)
            if p2["es_transbordo"]:
                self.canvas.create_line(x1, y1, x2, y2, fill=self._mezclar_color("#fbbf24", fondo, 0.35), width=2.4, dash=(5, 4))
            else:
                self.canvas.create_line(x1, y1, x2, y2, fill=color_guia, width=max(3.0, grosor_ruta * 0.65), capstyle="round")

        # Círculos tenues de estaciones aún no alcanzadas
        for i in range(idx_actual + 1, total):
            sx, sy, p = pts[i]
            color_apagado = self._mezclar_color(p["color"], fondo, 0.42)
            self.canvas.create_oval(
                sx - radio_est * 0.85,
                sy - radio_est * 0.85,
                sx + radio_est * 0.85,
                sy + radio_est * 0.85,
                fill=fondo,
                outline=color_apagado,
                width=1.8,
            )

        # B) Tramos YA ILUMINADOS hasta idx_actual
        for i in range(idx_actual):
            x1, y1, p1 = pts[i]
            x2, y2, p2 = pts[i + 1]
            self._dibujar_tramo_iluminado(x1, y1, x2, y2, p2, grosor_ruta, grosor_halo, halo_color)

        # C) Tramo en progreso parcial entre idx_actual y idx_actual + 1
        cabeza_x, cabeza_y = pts[idx_actual][0], pts[idx_actual][1]
        paso_vehiculo = pts[idx_actual][2]
        vehiculo_en_transbordo = False
        if frac > 0.0 and idx_actual < total - 1:
            x1, y1, p1 = pts[idx_actual]
            x2, y2, p2 = pts[idx_actual + 1]
            cabeza_x = x1 + (x2 - x1) * frac
            cabeza_y = y1 + (y2 - y1) * frac
            paso_vehiculo = p2
            vehiculo_en_transbordo = p2["es_transbordo"]
            self._dibujar_tramo_iluminado(x1, y1, cabeza_x, cabeza_y, p2, grosor_ruta, grosor_halo, halo_color)

        # D) Estaciones YA ALCANZADAS (círculo iluminado una por una!)
        for i in range(idx_actual + 1):
            sx, sy, p = pts[i]
            color_est = p["color"]
            # Resplandor suave detrás del círculo de cada estación iluminada
            brillo_ext = self._mezclar_color(color_est, halo_color, 0.55)
            r_glow = radio_est + 3.0
            self.canvas.create_oval(
                sx - r_glow,
                sy - r_glow,
                sx + r_glow,
                sy + r_glow,
                fill="",
                outline=brillo_ext,
                width=2.0,
            )
            self.canvas.create_oval(
                sx - radio_est,
                sy - radio_est,
                sx + radio_est,
                sy + radio_est,
                fill="#ffffff",
                outline=color_est,
                width=2.8,
            )
            # Nombres de estaciones intermedias al acercar zoom
            if self.zoom >= 7200 and 0 < i < total - 1 and not p["es_transbordo"]:
                self.canvas.create_text(
                    sx + 9,
                    sy - 8,
                    text=p["estacion"],
                    anchor="w",
                    fill=texto_pill,
                    font=("Arial", 8),
                )

        # E) Anillo de pulso expansivo en la estación recién iluminada
        if self._anim_activa and self._anim_pulso > 0.05:
            px, py, p_cur = pts[idx_actual]
            r_pulso = radio_est + 5.0 + (1.0 - self._anim_pulso) * 18.0
            col_pulso = self._mezclar_color(p_cur["color"], halo_color, 0.4)
            self.canvas.create_oval(
                px - r_pulso,
                py - r_pulso,
                px + r_pulso,
                py + r_pulso,
                fill="",
                outline=col_pulso,
                width=2.8,
            )

        # F) Pines destacados de Transbordos ya alcanzados, Origen (A) y Destino (B)
        for i in range(1, idx_actual + 1):
            if pts[i][2]["es_transbordo"]:
                x1, y1, p_prev = pts[i - 1]
                x2, y2, p_cur = pts[i]
                tx, ty = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                r = 8.5
                self.canvas.create_oval(tx - r - 2, ty - r - 2, tx + r + 2, ty + r + 2, fill="#78350f", outline="#fbbf24", width=2.4)
                self.canvas.create_text(tx, ty, text="T", fill="#fef3c7", font=("Arial", 9, "bold"))
                self._dibujar_etiqueta_pill(
                    tx,
                    ty,
                    f"Transbordo: {p_prev['estacion']} → {p_cur['linea']}",
                    "#fbbf24",
                    fondo_pill,
                    texto_pill,
                    dy=21,
                )

        # Origen A (siempre visible desde paso 0)
        ox, oy, p_orig = pts[0]
        r_pin = 10.5
        self.canvas.create_oval(ox - r_pin - 3, oy - r_pin - 3, ox + r_pin + 3, oy + r_pin + 3, fill="#064e3b", outline="#22c55e", width=2.8)
        self.canvas.create_text(ox, oy, text="A", fill="#ffffff", font=("Arial", 10, "bold"))
        self._dibujar_etiqueta_pill(ox, oy, f"Origen: {p_orig['estacion']} ({p_orig['linea']})", "#22c55e", fondo_pill, texto_pill, dy=-25)

        # Destino B (se muestra tenue hasta que llega la animación, y luego brilla completo)
        dx, dy, p_dest = pts[-1]
        llegado = idx_actual >= total - 1
        borde_b = "#ef4444" if llegado else self._mezclar_color("#ef4444", fondo, 0.55)
        relleno_b = "#7f1d1d" if llegado else fondo
        self.canvas.create_oval(dx - r_pin - 3, dy - r_pin - 3, dx + r_pin + 3, dy + r_pin + 3, fill=relleno_b, outline=borde_b, width=2.8)
        self.canvas.create_text(dx, dy, text="B", fill="#ffffff" if llegado else borde_b, font=("Arial", 10, "bold"))
        if llegado or not self._anim_activa:
            self._dibujar_etiqueta_pill(dx, dy, f"Destino: {p_dest['estacion']} ({p_dest['linea']})", "#ef4444", fondo_pill, texto_pill, dy=-25)

        # F2) Vehículo animado tipo Waze siempre al frente de los pines
        if self._anim_activa:
            dibujar_vehiculo_canvas(
                self.canvas,
                cabeza_x,
                cabeza_y,
                sistema=paso_vehiculo["sistema"],
                color_linea=paso_vehiculo["color"],
                es_transbordo=vehiculo_en_transbordo,
            )

        # G) Etiqueta HUD en la parte superior central mostrando la estación actual
        p_now = pts[idx_actual][2]
        if self._anim_activa:
            if p_now["es_transbordo"]:
                hud_txt = f"⇄ Transbordo ({idx_actual + 1}/{total}) · {p_now['estacion']} → {p_now['sistema']} {p_now['linea']}"
                hud_borde = "#fbbf24"
            else:
                hud_txt = f"● Estación {idx_actual + 1}/{total} · {p_now['estacion']} ({p_now['linea']})"
                hud_borde = p_now["color"]
        else:
            hud_txt = f"✓ Recorrido completo · {p_orig['estacion']} → {p_dest['estacion']} ({total} estaciones)"
            hud_borde = MI_MAGENTA

        self._dibujar_etiqueta_pill(
            w / 2.0,
            24,
            hud_txt,
            hud_borde,
            fondo_pill,
            texto_pill,
            dy=0,
            fuente=("Arial", 10, "bold"),
        )

    def _dibujar_tramo_iluminado(self, x1, y1, x2, y2, paso_destino, grosor_ruta, grosor_halo, halo_color):
        if paso_destino["es_transbordo"]:
            self.canvas.create_line(x1, y1, x2, y2, fill="#fbbf24", width=3.6, dash=(6, 4), capstyle="round")
            return
        color = paso_destino["color"]
        halo_mix = self._mezclar_color(color, halo_color, 0.55)
        if paso_destino["sistema"] == "CABLEBUS":
            self.canvas.create_line(x1, y1, x2, y2, fill=halo_mix, width=grosor_halo, capstyle="round")
            self.canvas.create_line(x1, y1, x2, y2, fill=color, width=grosor_ruta, dash=(10, 4), capstyle="round")
        else:
            self.canvas.create_line(x1, y1, x2, y2, fill=halo_mix, width=grosor_halo, capstyle="round")
            self.canvas.create_line(x1, y1, x2, y2, fill=color, width=grosor_ruta, capstyle="round")

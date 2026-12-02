#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
iconos_transporte.py

Genera:
1) Logos oficiales estilizados de cada sistema (Metro, Metrobús, Trolebús, Cablebús, Caminata)
   y escudos de color por línea como CTkImage nítidos (supersampling 2x con Pillow).
2) Íconos vectoriales tipo Waze en Tkinter Canvas que representan el transporte activo
   (tren del Metro, Metrobús, Trolebús con astas, cabina de Cablebús y peatón en transbordo)
   para animar el recorrido estación por estación.
"""

from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import customtkinter as ctk

from datos_red_transporte import obtener_color_linea

COLOR_SISTEMA = {
    "METRO": "#F26522",
    "METROBUS": "#D40D0D",
    "TROLEBUS": "#0077C8",
    "CABLEBUS": "#4EC3E0",
    "TREN_LIGERO": "#0284C7",
    "SUBURBANO": "#E11D48",
    "INTERURBANO": "#83332E",
    "PUMABUS": "#002B5C",
    "WALK": "#F59E0B",
}


def _hex_a_rgb(hex_color: str):
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _texto_contraste(hex_color: str) -> str:
    r, g, b = _hex_a_rgb(hex_color)
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return "#111827" if lum > 175 else "#ffffff"


def _cargar_fuente(size_px: int):
    for nombre in ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(nombre, size_px)
        except OSError:
            continue
    return ImageFont.load_default()


# ------------------------------------------------------------
# 1) LOGOS DE SISTEMAS Y ESCUDOS DE LÍNEA (CTkImage con Pillow)
# ------------------------------------------------------------
@lru_cache(maxsize=64)
def _crear_pil_logo_sistema(sistema: str, size: int = 26) -> Image.Image:
    sis = (sistema or "METRO").upper()
    s = size * 3  # supersampling 3x para bordes ultra nítidos
    bg = COLOR_SISTEMA.get(sis, "#64748b")
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    rad = int(s * 0.24)
    d.rounded_rectangle((2, 2, s - 3, s - 3), radius=rad, fill=bg)

    if sis == "METRO":
        # Emblema estilizado estilo Metro CDMX: 'M' robusta + 3 barras inferiores
        w = max(2, int(s * 0.11))
        # Barras de la M
        d.line([(s * 0.24, s * 0.64), (s * 0.24, s * 0.24)], fill="#ffffff", width=w)
        d.line([(s * 0.76, s * 0.64), (s * 0.76, s * 0.24)], fill="#ffffff", width=w)
        d.line([(s * 0.24, s * 0.25), (s * 0.50, s * 0.52)], fill="#ffffff", width=w)
        d.line([(s * 0.76, s * 0.25), (s * 0.50, s * 0.52)], fill="#ffffff", width=w)
        # 3 rayas base
        for k, y_f in enumerate((0.72, 0.80)):
            d.rounded_rectangle((s * 0.20, s * y_f, s * 0.80, s * (y_f + 0.055)), radius=2, fill="#ffffff")

    elif sis == "METROBUS":
        # Frente de autobús BRT estilizado
        d.rounded_rectangle((s * 0.22, s * 0.18, s * 0.78, s * 0.74), radius=int(s * 0.10), fill="#ffffff")
        # Parabrisas
        d.rounded_rectangle((s * 0.28, s * 0.28, s * 0.72, s * 0.52), radius=int(s * 0.05), fill=bg)
        # Faros
        r_faro = s * 0.055
        d.ellipse((s * 0.29 - r_faro, s * 0.63 - r_faro, s * 0.29 + r_faro, s * 0.63 + r_faro), fill=bg)
        d.ellipse((s * 0.71 - r_faro, s * 0.63 - r_faro, s * 0.71 + r_faro, s * 0.63 + r_faro), fill=bg)
        # Llantas
        d.rounded_rectangle((s * 0.26, s * 0.73, s * 0.37, s * 0.83), radius=3, fill="#ffffff")
        d.rounded_rectangle((s * 0.63, s * 0.73, s * 0.74, s * 0.83), radius=3, fill="#ffffff")

    elif sis == "TROLEBUS":
        # Trolebús con sus 2 astas eléctricas en V en el techo
        lw = max(2, int(s * 0.055))
        d.line([(s * 0.42, s * 0.31), (s * 0.32, s * 0.12)], fill="#ffffff", width=lw)
        d.line([(s * 0.58, s * 0.31), (s * 0.68, s * 0.12)], fill="#ffffff", width=lw)
        d.line([(s * 0.24, s * 0.12), (s * 0.76, s * 0.12)], fill="#ffffff", width=max(2, int(s * 0.04)))
        # Cuerpo
        d.rounded_rectangle((s * 0.23, s * 0.30, s * 0.77, s * 0.76), radius=int(s * 0.09), fill="#ffffff")
        # Parabrisas
        d.rounded_rectangle((s * 0.29, s * 0.37, s * 0.71, s * 0.56), radius=int(s * 0.05), fill=bg)
        # Faros
        r_f = s * 0.05
        d.ellipse((s * 0.31 - r_f, s * 0.66 - r_f, s * 0.31 + r_f, s * 0.66 + r_f), fill=bg)
        d.ellipse((s * 0.69 - r_f, s * 0.66 - r_f, s * 0.69 + r_f, s * 0.66 + r_f), fill=bg)
        # Llantas
        d.rounded_rectangle((s * 0.27, s * 0.75, s * 0.37, s * 0.85), radius=3, fill="#ffffff")
        d.rounded_rectangle((s * 0.63, s * 0.75, s * 0.73, s * 0.85), radius=3, fill="#ffffff")

    elif sis == "CABLEBUS":
        # Cable aéreo diagonal + soporte + cabina panorámica
        lw = max(2, int(s * 0.06))
        d.line([(s * 0.14, s * 0.24), (s * 0.86, s * 0.16)], fill="#ffffff", width=lw)
        d.line([(s * 0.50, s * 0.20), (s * 0.50, s * 0.38)], fill="#ffffff", width=lw)
        d.rounded_rectangle((s * 0.24, s * 0.38, s * 0.76, s * 0.82), radius=int(s * 0.14), fill="#ffffff")
        # Ventana panorámica
        d.rounded_rectangle((s * 0.31, s * 0.46, s * 0.69, s * 0.66), radius=int(s * 0.06), fill=bg)

    elif sis == "TREN_LIGERO":
        # Pantógrafo superior en rombo + frente de tren ligero + rieles
        lw = max(2, int(s * 0.05))
        d.polygon([(s * 0.50, s * 0.12), (s * 0.62, s * 0.21), (s * 0.50, s * 0.30), (s * 0.38, s * 0.21)], outline="#ffffff", width=lw)
        d.rounded_rectangle((s * 0.24, s * 0.29, s * 0.76, s * 0.76), radius=int(s * 0.12), fill="#ffffff")
        d.rounded_rectangle((s * 0.30, s * 0.36, s * 0.70, s * 0.56), radius=int(s * 0.05), fill=bg)
        r_f = s * 0.05
        d.ellipse((s * 0.33 - r_f, s * 0.66 - r_f, s * 0.33 + r_f, s * 0.66 + r_f), fill=bg)
        d.ellipse((s * 0.67 - r_f, s * 0.66 - r_f, s * 0.67 + r_f, s * 0.66 + r_f), fill=bg)
        d.line([(s * 0.26, s * 0.88), (s * 0.38, s * 0.77)], fill="#ffffff", width=lw)
        d.line([(s * 0.74, s * 0.88), (s * 0.62, s * 0.77)], fill="#ffffff", width=lw)

    elif sis == "SUBURBANO":
        # Tren suburbano rápido aerodinámico + rieles
        lw = max(2, int(s * 0.055))
        d.rounded_rectangle((s * 0.23, s * 0.17, s * 0.77, s * 0.74), radius=int(s * 0.18), fill="#ffffff")
        d.polygon([(s * 0.30, s * 0.27), (s * 0.70, s * 0.27), (s * 0.66, s * 0.50), (s * 0.34, s * 0.50)], fill=bg)
        r_f = s * 0.055
        d.ellipse((s * 0.34 - r_f, s * 0.62 - r_f, s * 0.34 + r_f, s * 0.62 + r_f), fill=bg)
        d.ellipse((s * 0.66 - r_f, s * 0.62 - r_f, s * 0.66 + r_f, s * 0.62 + r_f), fill=bg)
        d.line([(s * 0.24, s * 0.87), (s * 0.38, s * 0.75)], fill="#ffffff", width=lw)
        d.line([(s * 0.76, s * 0.87), (s * 0.62, s * 0.75)], fill="#ffffff", width=lw)

    elif sis == "INTERURBANO":
        # Tren bala Interurbano "El Insurgente" (vino + franja dorada)
        lw = max(2, int(s * 0.055))
        d.rounded_rectangle((s * 0.24, s * 0.16, s * 0.76, s * 0.74), radius=int(s * 0.22), fill="#ffffff")
        d.rounded_rectangle((s * 0.31, s * 0.25, s * 0.69, s * 0.48), radius=int(s * 0.09), fill=bg)
        d.rounded_rectangle((s * 0.26, s * 0.52, s * 0.74, s * 0.58), radius=2, fill="#D4AF37")
        r_f = s * 0.05
        d.ellipse((s * 0.34 - r_f, s * 0.65 - r_f, s * 0.34 + r_f, s * 0.65 + r_f), fill=bg)
        d.ellipse((s * 0.66 - r_f, s * 0.65 - r_f, s * 0.66 + r_f, s * 0.65 + r_f), fill=bg)
        d.line([(s * 0.22, s * 0.86), (s * 0.39, s * 0.75)], fill="#D4AF37", width=lw)
        d.line([(s * 0.78, s * 0.86), (s * 0.61, s * 0.75)], fill="#D4AF37", width=lw)

    elif sis == "PUMABUS":
        # Escudo UNAM Azul Marino + Autobús Dorado
        gold = "#D4AF37"
        d.rounded_rectangle((s * 0.22, s * 0.19, s * 0.78, s * 0.74), radius=int(s * 0.10), fill=gold)
        d.rounded_rectangle((s * 0.28, s * 0.28, s * 0.72, s * 0.51), radius=int(s * 0.05), fill=bg)
        r_f = s * 0.05
        d.ellipse((s * 0.31 - r_f, s * 0.63 - r_f, s * 0.31 + r_f, s * 0.63 + r_f), fill="#ffffff")
        d.ellipse((s * 0.69 - r_f, s * 0.63 - r_f, s * 0.69 + r_f, s * 0.63 + r_f), fill="#ffffff")
        d.rounded_rectangle((s * 0.27, s * 0.74, s * 0.38, s * 0.84), radius=3, fill=gold)
        d.rounded_rectangle((s * 0.62, s * 0.74, s * 0.73, s * 0.84), radius=3, fill=gold)

    else:
        # Peatón / transbordo (WALK)
        d.ellipse((s * 0.41, s * 0.16, s * 0.59, s * 0.34), fill="#ffffff")
        lw = max(3, int(s * 0.09))
        d.line([(s * 0.50, s * 0.36), (s * 0.48, s * 0.60)], fill="#ffffff", width=lw)
        d.line([(s * 0.49, s * 0.42), (s * 0.32, s * 0.54)], fill="#ffffff", width=max(2, int(s * 0.07)))
        d.line([(s * 0.49, s * 0.42), (s * 0.67, s * 0.50)], fill="#ffffff", width=max(2, int(s * 0.07)))
        d.line([(s * 0.48, s * 0.58), (s * 0.34, s * 0.82)], fill="#ffffff", width=max(2, int(s * 0.08)))
        d.line([(s * 0.48, s * 0.58), (s * 0.64, s * 0.82)], fill="#ffffff", width=max(2, int(s * 0.08)))

    return img.resize((size, size), Image.Resampling.LANCZOS)


@lru_cache(maxsize=128)
def _crear_pil_escudo_linea(linea: str, sistema: str, width: int = 44, height: int = 24) -> Image.Image:
    color = obtener_color_linea(linea, sistema)
    txt_color = _texto_contraste(color)
    # Etiqueta corta legible estilo placa CDMX
    etiqueta = linea.replace("_Norte", "N").replace("_Sur", "S").replace("_Tlalpexco", "T")

    sw, sh = width * 3, height * 3
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, sw - 3, sh - 3), radius=int(sh * 0.28), fill=color)

    # Franja gris inferior especial para Línea B del Metro (verde y gris oficial)
    if linea == "LB":
        d.rounded_rectangle((2, int(sh * 0.66), sw - 3, sh - 3), radius=int(sh * 0.22), fill="#7c878e")

    tam_fuente = int(sh * (0.50 if len(etiqueta) <= 3 else 0.40))
    fuente = _cargar_fuente(tam_fuente)
    bbox = d.textbbox((0, 0), etiqueta, font=fuente)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (sw - tw) / 2 - bbox[0]
    ty = (sh - th) / 2 - bbox[1] - (sh * 0.04 if linea == "LB" else 0)
    d.text((tx, ty), etiqueta, fill=txt_color, font=fuente)

    return img.resize((width, height), Image.Resampling.LANCZOS)


_cache_ctk_logos = {}
_cache_ctk_escudos = {}


def obtener_logo_sistema(sistema: str, size: int = 24) -> ctk.CTkImage:
    clave = ((sistema or "METRO").upper(), size)
    if clave not in _cache_ctk_logos:
        pil_img = _crear_pil_logo_sistema(*clave)
        _cache_ctk_logos[clave] = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(size, size))
    return _cache_ctk_logos[clave]


def obtener_escudo_linea(linea: str, sistema: str = "", width: int = 44, height: int = 24) -> ctk.CTkImage:
    clave = (linea, (sistema or "").upper(), width, height)
    if clave not in _cache_ctk_escudos:
        pil_img = _crear_pil_escudo_linea(*clave)
        _cache_ctk_escudos[clave] = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(width, height))
    return _cache_ctk_escudos[clave]


# ------------------------------------------------------------
# 2) VEHÍCULOS ANIMADOS TIPO WAZE SOBRE TKINTER CANVAS
# ------------------------------------------------------------
def dibujar_vehiculo_canvas(canvas, cx: float, cy: float, sistema: str, color_linea: str, es_transbordo: bool = False):
    """
    Dibuja un ícono tipo Waze (tren del Metro, Metrobús, Trolebús, cabina de Cablebús
    o peatón caminando en transbordo) centrado en (cx, cy) sobre `canvas`.
    """
    sis = (sistema or "METRO").upper()
    r = 15.0

    # Sombra / halo brillante estilo marcador Waze
    borde_ext = "#fbbf24" if es_transbordo else color_linea
    canvas.create_oval(cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4, fill="#0f172a", outline=borde_ext, width=2.8)
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#1e293b", outline="#ffffff", width=1.6)

    if es_transbordo:
        # Peatón caminando en amarillo/ámbar
        canvas.create_oval(cx - 3.2, cy - 10.5, cx + 3.2, cy - 4.1, fill="#fbbf24", outline="")
        canvas.create_line(cx, cy - 4, cx - 0.5, cy + 3, fill="#fbbf24", width=3.0, capstyle="round")
        canvas.create_line(cx, cy - 2, cx - 5.5, cy + 2, fill="#fbbf24", width=2.2, capstyle="round")
        canvas.create_line(cx, cy - 2, cx + 5.5, cy + 1, fill="#fbbf24", width=2.2, capstyle="round")
        canvas.create_line(cx - 0.5, cy + 2.5, cx - 5.0, cy + 10.0, fill="#fbbf24", width=2.4, capstyle="round")
        canvas.create_line(cx - 0.5, cy + 2.5, cx + 5.0, cy + 10.0, fill="#fbbf24", width=2.4, capstyle="round")
        return

    if sis == "METRO":
        # Tren del Metro (frente estilizado en el color de la línea + faros)
        canvas.create_rectangle(cx - 8, cy - 8, cx + 8, cy + 7, fill=color_linea, outline="#ffffff", width=1.2)
        # Techo redondeado
        canvas.create_arc(cx - 8, cy - 11, cx + 8, cy - 4, start=0, extent=180, fill=color_linea, outline="#ffffff", width=1.2)
        # Parabrisas panorámico
        canvas.create_rectangle(cx - 6, cy - 5.5, cx + 6, cy + 0.5, fill="#0f172a", outline="#e2e8f0", width=0.8)
        # Faros iluminados
        canvas.create_oval(cx - 6.5, cy + 2.5, cx - 3.0, cy + 5.5, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.0, cy + 2.5, cx + 6.5, cy + 5.5, fill="#fef08a", outline="")
        # Rieles debajo
        canvas.create_line(cx - 6, cy + 9.5, cx - 3.5, cy + 7, fill="#cbd5e1", width=1.6)
        canvas.create_line(cx + 6, cy + 9.5, cx + 3.5, cy + 7, fill="#cbd5e1", width=1.6)

    elif sis == "METROBUS":
        # Metrobús articulado rojo / color de línea
        canvas.create_rectangle(cx - 8.5, cy - 9, cx + 8.5, cy + 6.5, fill=color_linea, outline="#ffffff", width=1.2)
        # Letrero superior LED
        canvas.create_rectangle(cx - 5.5, cy - 7.8, cx + 5.5, cy - 5.5, fill="#fef08a", outline="")
        # Parabrisas amplio
        canvas.create_rectangle(cx - 6.5, cy - 4.2, cx + 6.5, cy + 1.5, fill="#0f172a", outline="#e2e8f0", width=0.8)
        # Faros y llantas
        canvas.create_oval(cx - 6.8, cy + 2.8, cx - 3.8, cy + 5.4, fill="#ffffff", outline="")
        canvas.create_oval(cx + 3.8, cy + 2.8, cx + 6.8, cy + 5.4, fill="#ffffff", outline="")
        canvas.create_rectangle(cx - 7.2, cy + 6.5, cx - 4.0, cy + 9.5, fill="#94a3b8", outline="")
        canvas.create_rectangle(cx + 4.0, cy + 6.5, cx + 7.2, cy + 9.5, fill="#94a3b8", outline="")

    elif sis == "TROLEBUS":
        # Astas eléctricas en V en el techo (sello clásico del Trolebús)
        canvas.create_line(cx - 2.5, cy - 6, cx - 6.5, cy - 11.5, fill="#93c5fd", width=1.8)
        canvas.create_line(cx + 2.5, cy - 6, cx + 6.5, cy - 11.5, fill="#93c5fd", width=1.8)
        canvas.create_line(cx - 8.5, cy - 11.5, cx + 8.5, cy - 11.5, fill="#e2e8f0", width=1.2)
        # Carrocería azul eléctrico
        canvas.create_rectangle(cx - 8, cy - 6, cx + 8, cy + 7, fill=color_linea, outline="#ffffff", width=1.2)
        canvas.create_rectangle(cx - 6, cy - 4, cx + 6, cy + 1.5, fill="#0f172a", outline="#e2e8f0", width=0.8)
        canvas.create_oval(cx - 6.2, cy + 3, cx - 3.4, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.4, cy + 3, cx + 6.2, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_rectangle(cx - 6.8, cy + 7, cx - 3.8, cy + 9.5, fill="#94a3b8", outline="")
        canvas.create_rectangle(cx + 3.8, cy + 7, cx + 6.8, cy + 9.5, fill="#94a3b8", outline="")

    elif sis == "CABLEBUS":
        # Cable aéreo + brazo + cabina colgante turquesa
        canvas.create_line(cx - 10, cy - 9.5, cx + 10, cy - 11.5, fill="#e2e8f0", width=2.0)
        canvas.create_line(cx, cy - 10.5, cx, cy - 4.5, fill="#ffffff", width=2.0)
        canvas.create_oval(cx - 2.2, cy - 12.2, cx + 2.2, cy - 8.0, fill="#ffffff", outline="")
        # Cabina panorámica
        canvas.create_polygon(
            cx - 7.5, cy - 4.5,
            cx + 7.5, cy - 4.5,
            cx + 9.0, cy + 2.0,
            cx + 6.5, cy + 9.0,
            cx - 6.5, cy + 9.0,
            cx - 9.0, cy + 2.0,
            fill=color_linea,
            outline="#ffffff",
            width=1.3,
        )
        canvas.create_rectangle(cx - 6.0, cy - 2.5, cx + 6.0, cy + 3.0, fill="#0f172a", outline="#e2e8f0", width=0.8)

    elif sis == "TREN_LIGERO":
        # Pantógrafo superior en rombo + tranvía/tren ligero azul
        canvas.create_polygon(cx, cy - 12, cx + 4.5, cy - 9, cx, cy - 6, cx - 4.5, cy - 9, fill="", outline="#bae6fd", width=1.4)
        canvas.create_rectangle(cx - 8, cy - 6, cx + 8, cy + 7, fill=color_linea, outline="#ffffff", width=1.2)
        canvas.create_rectangle(cx - 6, cy - 4, cx + 6, cy + 1.5, fill="#0f172a", outline="#e2e8f0", width=0.8)
        canvas.create_oval(cx - 6.2, cy + 3, cx - 3.2, cy + 5.8, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.2, cy + 3, cx + 6.2, cy + 5.8, fill="#fef08a", outline="")
        canvas.create_line(cx - 6, cy + 9.5, cx - 3.5, cy + 7, fill="#cbd5e1", width=1.6)
        canvas.create_line(cx + 6, cy + 9.5, cx + 3.5, cy + 7, fill="#cbd5e1", width=1.6)

    elif sis == "SUBURBANO":
        # Tren Suburbano aerodinámico rojo + franja plateada
        canvas.create_polygon(
            cx - 7.5, cy - 9, cx + 7.5, cy - 9,
            cx + 9.0, cy + 6.5, cx - 9.0, cy + 6.5,
            fill=color_linea, outline="#ffffff", width=1.2,
        )
        canvas.create_rectangle(cx - 6.2, cy - 6.5, cx + 6.2, cy - 0.5, fill="#0f172a", outline="#e2e8f0", width=0.8)
        canvas.create_line(cx - 8, cy + 1.5, cx + 8, cy + 1.5, fill="#e2e8f0", width=1.8)
        canvas.create_oval(cx - 6.5, cy + 2.8, cx - 3.2, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.2, cy + 2.8, cx + 6.5, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_line(cx - 6.5, cy + 9.5, cx - 3.5, cy + 6.8, fill="#cbd5e1", width=1.6)
        canvas.create_line(cx + 6.5, cy + 9.5, cx + 3.5, cy + 6.8, fill="#cbd5e1", width=1.6)

    elif sis == "INTERURBANO":
        # Tren bala "El Insurgente" vino + franja dorada
        canvas.create_polygon(
            cx, cy - 11.5,
            cx + 8.5, cy - 4.5,
            cx + 8.5, cy + 6.5,
            cx - 8.5, cy + 6.5,
            cx - 8.5, cy - 4.5,
            fill=color_linea, outline="#ffffff", width=1.2,
        )
        canvas.create_polygon(
            cx, cy - 8.5, cx + 6.2, cy - 3.5, cx + 6.2, cy + 0.2, cx - 6.2, cy + 0.2, cx - 6.2, cy - 3.5,
            fill="#0f172a", outline="#e2e8f0", width=0.8,
        )
        canvas.create_line(cx - 8, cy + 2.0, cx + 8, cy + 2.0, fill="#D4AF37", width=2.0)
        canvas.create_oval(cx - 6.0, cy + 3.2, cx - 3.0, cy + 5.8, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.0, cy + 3.2, cx + 6.0, cy + 5.8, fill="#fef08a", outline="")

    elif sis == "PUMABUS":
        # Autobús Pumabús UNAM (azul marino + techo dorado)
        canvas.create_rectangle(cx - 8.5, cy - 8.5, cx + 8.5, cy + 6.5, fill="#002B5C", outline="#D4AF37", width=1.6)
        canvas.create_rectangle(cx - 6.5, cy - 7.0, cx + 6.5, cy - 4.8, fill="#D4AF37", outline="")
        canvas.create_rectangle(cx - 6.5, cy - 3.6, cx + 6.5, cy + 1.6, fill="#0f172a", outline="#e2e8f0", width=0.8)
        canvas.create_oval(cx - 6.5, cy + 2.8, cx - 3.6, cy + 5.4, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.6, cy + 2.8, cx + 6.5, cy + 5.4, fill="#fef08a", outline="")
        canvas.create_rectangle(cx - 7.0, cy + 6.5, cx - 4.0, cy + 9.2, fill="#D4AF37", outline="")
        canvas.create_rectangle(cx + 4.0, cy + 6.5, cx + 7.0, cy + 9.2, fill="#D4AF37", outline="")

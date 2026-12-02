#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
iconos_transporte.py

Genera:
1) Logos oficiales estilizados y completamente diferenciados para los 8 sistemas
   (Metro, Metrobús articulado, Trolebús eléctrico con rayo/astas, Cablebús cabina,
   Tren Ligero con pantógrafo, Suburbano expreso, Tren bala El Insurgente y
   Puma dorado UNAM para Pumabús) + escudos de color por línea (CTkImage 3x supersampling).
2) Íconos vectoriales tipo Waze en Tkinter Canvas, cada uno con silueta única
   que recorre la ruta e ilumina cada estación al pasar por ella.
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
        # Emblema clásico estilo Metro CDMX: 'M' robusta + barras base
        w = max(2, int(s * 0.11))
        d.line([(s * 0.23, s * 0.64), (s * 0.23, s * 0.24)], fill="#ffffff", width=w)
        d.line([(s * 0.77, s * 0.64), (s * 0.77, s * 0.24)], fill="#ffffff", width=w)
        d.line([(s * 0.23, s * 0.25), (s * 0.50, s * 0.52)], fill="#ffffff", width=w)
        d.line([(s * 0.77, s * 0.25), (s * 0.50, s * 0.52)], fill="#ffffff", width=w)
        for y_f in (0.72, 0.81):
            d.rounded_rectangle((s * 0.19, s * y_f, s * 0.81, s * (y_f + 0.055)), radius=2, fill="#ffffff")

    elif sis == "METROBUS":
        # Autobús BRT articulado de perfil (dos módulos + fuelle central)
        d.rounded_rectangle((s * 0.12, s * 0.34, s * 0.50, s * 0.68), radius=int(s * 0.07), fill="#ffffff")
        d.rounded_rectangle((s * 0.55, s * 0.34, s * 0.88, s * 0.68), radius=int(s * 0.07), fill="#ffffff")
        # Fuelle articulado central
        d.rectangle((s * 0.49, s * 0.38, s * 0.56, s * 0.65), fill="#fca5a5")
        # Ventanas
        d.rounded_rectangle((s * 0.17, s * 0.40, s * 0.45, s * 0.53), radius=2, fill=bg)
        d.rounded_rectangle((s * 0.60, s * 0.40, s * 0.83, s * 0.53), radius=2, fill=bg)
        # 3 ruedas características del articulado
        rr = s * 0.065
        for wx in (0.24, 0.53, 0.77):
            d.ellipse((s * wx - rr, s * 0.70 - rr, s * wx + rr, s * 0.70 + rr), fill="#ffffff", outline=bg, width=max(1, int(s * 0.025)))

    elif sis == "TROLEBUS":
        # Trolebús con astas en diagonal + rayo eléctrico ⚡
        lw = max(2, int(s * 0.05))
        d.line([(s * 0.18, s * 0.15), (s * 0.82, s * 0.15)], fill="#bae6fd", width=max(2, int(s * 0.04)))
        d.line([(s * 0.44, s * 0.35), (s * 0.28, s * 0.15)], fill="#ffffff", width=lw)
        d.line([(s * 0.58, s * 0.35), (s * 0.42, s * 0.15)], fill="#ffffff", width=lw)
        d.rounded_rectangle((s * 0.22, s * 0.34, s * 0.78, s * 0.76), radius=int(s * 0.09), fill="#ffffff")
        # Rayo eléctrico amarillo al centro
        d.polygon(
            [
                (s * 0.54, s * 0.39),
                (s * 0.39, s * 0.57),
                (s * 0.50, s * 0.57),
                (s * 0.45, s * 0.72),
                (s * 0.62, s * 0.53),
                (s * 0.51, s * 0.53),
            ],
            fill="#facc15",
            outline=bg,
        )
        d.rounded_rectangle((s * 0.27, s * 0.75, s * 0.38, s * 0.85), radius=3, fill="#ffffff")
        d.rounded_rectangle((s * 0.62, s * 0.75, s * 0.73, s * 0.85), radius=3, fill="#ffffff")

    elif sis == "CABLEBUS":
        # Cable aéreo diagonal + polea + cabina panorámica
        lw = max(2, int(s * 0.06))
        d.line([(s * 0.13, s * 0.25), (s * 0.87, s * 0.15)], fill="#ffffff", width=lw)
        d.line([(s * 0.50, s * 0.20), (s * 0.50, s * 0.38)], fill="#ffffff", width=lw)
        d.ellipse((s * 0.43, s * 0.13, s * 0.57, s * 0.27), fill="#ffffff")
        d.polygon(
            [
                (s * 0.28, s * 0.38),
                (s * 0.72, s * 0.38),
                (s * 0.78, s * 0.58),
                (s * 0.68, s * 0.82),
                (s * 0.32, s * 0.82),
                (s * 0.22, s * 0.58),
            ],
            fill="#ffffff",
        )
        d.rounded_rectangle((s * 0.30, s * 0.46, s * 0.70, s * 0.65), radius=int(s * 0.05), fill=bg)

    elif sis == "TREN_LIGERO":
        # Pantógrafo superior en rombo + tranvía urbano
        lw = max(2, int(s * 0.05))
        d.line([(s * 0.16, s * 0.13), (s * 0.84, s * 0.13)], fill="#bae6fd", width=max(2, int(s * 0.035)))
        d.polygon([(s * 0.50, s * 0.13), (s * 0.64, s * 0.22), (s * 0.50, s * 0.31), (s * 0.36, s * 0.22)], outline="#ffffff", width=lw)
        d.rounded_rectangle((s * 0.24, s * 0.31, s * 0.76, s * 0.75), radius=int(s * 0.12), fill="#ffffff")
        d.rounded_rectangle((s * 0.30, s * 0.38, s * 0.70, s * 0.56), radius=int(s * 0.05), fill=bg)
        r_f = s * 0.05
        d.ellipse((s * 0.34 - r_f, s * 0.65 - r_f, s * 0.34 + r_f, s * 0.65 + r_f), fill="#facc15")
        d.ellipse((s * 0.66 - r_f, s * 0.65 - r_f, s * 0.66 + r_f, s * 0.65 + r_f), fill="#facc15")
        d.line([(s * 0.25, s * 0.88), (s * 0.38, s * 0.76)], fill="#ffffff", width=lw)
        d.line([(s * 0.75, s * 0.88), (s * 0.62, s * 0.76)], fill="#ffffff", width=lw)

    elif sis == "SUBURBANO":
        # Tren suburbano de perfil rápido con nariz inclinada + vía
        lw = max(2, int(s * 0.05))
        d.polygon(
            [
                (s * 0.14, s * 0.30),
                (s * 0.66, s * 0.30),
                (s * 0.87, s * 0.54),
                (s * 0.84, s * 0.69),
                (s * 0.14, s * 0.69),
            ],
            fill="#ffffff",
        )
        # Ventana panorámica inclinada
        d.polygon(
            [(s * 0.54, s * 0.36), (s * 0.66, s * 0.36), (s * 0.78, s * 0.51), (s * 0.54, s * 0.51)],
            fill=bg,
        )
        d.rounded_rectangle((s * 0.20, s * 0.38, s * 0.48, s * 0.51), radius=3, fill=bg)
        # Franja roja expreso
        d.line([(s * 0.15, s * 0.59), (s * 0.84, s * 0.59)], fill=bg, width=lw)
        # Vía férrea
        d.line([(s * 0.14, s * 0.78), (s * 0.86, s * 0.78)], fill="#fecdd3", width=lw)

    elif sis == "INTERURBANO":
        # Tren bala "El Insurgente" con nariz cónica + franja dorada + líneas de velocidad
        lw = max(2, int(s * 0.05))
        d.polygon(
            [
                (s * 0.50, s * 0.14),
                (s * 0.74, s * 0.34),
                (s * 0.77, s * 0.74),
                (s * 0.23, s * 0.74),
                (s * 0.26, s * 0.34),
            ],
            fill="#ffffff",
        )
        d.polygon(
            [(s * 0.50, s * 0.22), (s * 0.66, s * 0.38), (s * 0.66, s * 0.49), (s * 0.34, s * 0.49), (s * 0.34, s * 0.38)],
            fill=bg,
        )
        d.rounded_rectangle((s * 0.24, s * 0.54, s * 0.76, s * 0.60), radius=2, fill="#D4AF37")
        d.line([(s * 0.16, s * 0.84), (s * 0.37, s * 0.75)], fill="#D4AF37", width=lw)
        d.line([(s * 0.84, s * 0.84), (s * 0.63, s * 0.75)], fill="#D4AF37", width=lw)

    elif sis == "PUMABUS":
        # ¡PUMA DORADO UNAM! Cabeza estilizada de puma con orejas, ojos rasgados y hocico
        gold = "#D4AF37"
        gold_light = "#FDE047"
        # Silueta de cabeza de puma con orejas triangulares
        d.polygon(
            [
                (s * 0.21, s * 0.18),  # punta oreja izq
                (s * 0.39, s * 0.29),  # base interna oreja izq
                (s * 0.61, s * 0.29),  # base interna oreja der
                (s * 0.79, s * 0.18),  # punta oreja der
                (s * 0.82, s * 0.44),  # sien der
                (s * 0.76, s * 0.66),  # mejilla der
                (s * 0.60, s * 0.84),  # mandíbula der
                (s * 0.40, s * 0.84),  # mandíbula izq
                (s * 0.24, s * 0.66),  # mejilla izq
                (s * 0.18, s * 0.44),  # sien izq
            ],
            fill=gold,
            outline=gold_light,
            width=max(1, int(s * 0.025)),
        )
        # Interior de orejas
        d.polygon([(s * 0.25, s * 0.25), (s * 0.34, s * 0.32), (s * 0.24, s * 0.38)], fill=bg)
        d.polygon([(s * 0.75, s * 0.25), (s * 0.66, s * 0.32), (s * 0.76, s * 0.38)], fill=bg)
        # Ojos felinos rasgados
        d.polygon([(s * 0.30, s * 0.44), (s * 0.44, s * 0.48), (s * 0.39, s * 0.54), (s * 0.31, s * 0.50)], fill=bg)
        d.polygon([(s * 0.70, s * 0.44), (s * 0.56, s * 0.48), (s * 0.61, s * 0.54), (s * 0.69, s * 0.50)], fill=bg)
        # Nariz triangular felina + línea de boca
        d.polygon([(s * 0.42, s * 0.59), (s * 0.58, s * 0.59), (s * 0.50, s * 0.68)], fill=bg)
        lw = max(2, int(s * 0.04))
        d.line([(s * 0.50, s * 0.67), (s * 0.50, s * 0.74)], fill=bg, width=lw)
        d.line([(s * 0.50, s * 0.73), (s * 0.39, s * 0.77)], fill=bg, width=lw)
        d.line([(s * 0.50, s * 0.73), (s * 0.61, s * 0.77)], fill=bg, width=lw)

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
    etiqueta = linea.replace("_Norte", "N").replace("_Sur", "S").replace("_Tlalpexco", "T")

    sw, sh = width * 3, height * 3
    img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, sw - 3, sh - 3), radius=int(sh * 0.28), fill=color)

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
# 2) VEHÍCULOS ANIMADOS TIPO WAZE (SILUETA ÚNICA POR TRANSPORTE)
# ------------------------------------------------------------
def dibujar_vehiculo_canvas(canvas, cx: float, cy: float, sistema: str, color_linea: str, es_transbordo: bool = False):
    """
    Dibuja un ícono tipo Waze único y reconocible para cada uno de los 8 transportes
    (o un peatón caminando en transbordos) centrado en (cx, cy).
    """
    sis = (sistema or "METRO").upper()
    r = 16.0

    # Halo exterior tipo marcador Waze
    borde_ext = "#fbbf24" if es_transbordo else ("#D4AF37" if sis == "PUMABUS" else color_linea)
    fondo_medalla = "#002B5C" if (sis == "PUMABUS" and not es_transbordo) else "#161f33"
    canvas.create_oval(cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4, fill="#0b101b", outline=borde_ext, width=2.8)
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=fondo_medalla, outline="#ffffff", width=1.6)

    if es_transbordo:
        # Peatón caminando en amarillo/ámbar
        canvas.create_oval(cx - 3.2, cy - 11.0, cx + 3.2, cy - 4.6, fill="#fbbf24", outline="")
        canvas.create_line(cx, cy - 4.5, cx - 0.5, cy + 3, fill="#fbbf24", width=3.0, capstyle="round")
        canvas.create_line(cx, cy - 2, cx - 5.5, cy + 2, fill="#fbbf24", width=2.2, capstyle="round")
        canvas.create_line(cx, cy - 2, cx + 5.5, cy + 1, fill="#fbbf24", width=2.2, capstyle="round")
        canvas.create_line(cx - 0.5, cy + 2.5, cx - 5.2, cy + 10.2, fill="#fbbf24", width=2.4, capstyle="round")
        canvas.create_line(cx - 0.5, cy + 2.5, cx + 5.2, cy + 10.2, fill="#fbbf24", width=2.4, capstyle="round")
        return

    if sis == "METRO":
        # Tren clásico del Metro (frente redondeado en color de la línea + 'M' + faros)
        canvas.create_arc(cx - 8.5, cy - 11.5, cx + 8.5, cy - 3.5, start=0, extent=180, fill=color_linea, outline="#ffffff", width=1.2)
        canvas.create_rectangle(cx - 8.5, cy - 7.5, cx + 8.5, cy + 7.0, fill=color_linea, outline="#ffffff", width=1.2)
        canvas.create_rectangle(cx - 6.2, cy - 5.5, cx + 6.2, cy + 0.2, fill="#0f172a", outline="#e2e8f0", width=0.8)
        canvas.create_oval(cx - 6.8, cy + 2.2, cx - 3.2, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.2, cy + 2.2, cx + 6.8, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_line(cx - 6.5, cy + 10.0, cx - 3.8, cy + 7.2, fill="#cbd5e1", width=1.6)
        canvas.create_line(cx + 6.5, cy + 10.0, cx + 3.8, cy + 7.2, fill="#cbd5e1", width=1.6)

    elif sis == "METROBUS":
        # Autobús BRT articulado de perfil (2 vagones + fuelle + 3 ruedas)
        canvas.create_rectangle(cx - 11.5, cy - 5.5, cx - 0.8, cy + 4.8, fill=color_linea, outline="#ffffff", width=1.1)
        canvas.create_rectangle(cx + 1.5, cy - 5.5, cx + 11.5, cy + 4.8, fill=color_linea, outline="#ffffff", width=1.1)
        # Fuelle central
        canvas.create_rectangle(cx - 1.2, cy - 4.5, cx + 1.8, cy + 4.2, fill="#fca5a5", outline="")
        # Ventanas
        canvas.create_rectangle(cx - 9.8, cy - 3.8, cx - 2.4, cy + 0.5, fill="#0f172a", outline="#e2e8f0", width=0.7)
        canvas.create_rectangle(cx + 3.0, cy - 3.8, cx + 9.8, cy + 0.5, fill="#0f172a", outline="#e2e8f0", width=0.7)
        # 3 llantas
        for wx in (-7.8, 0.2, 7.8):
            canvas.create_oval(cx + wx - 2.4, cy + 3.0, cx + wx + 2.4, cy + 7.8, fill="#0f172a", outline="#e2e8f0", width=1.1)

    elif sis == "TROLEBUS":
        # Trolebús eléctrico azul con 2 astas a catenaria + rayo ⚡
        canvas.create_line(cx - 9.5, cy - 11.2, cx + 9.5, cy - 11.2, fill="#bae6fd", width=1.2)
        canvas.create_line(cx - 2.0, cy - 5.5, cx - 6.8, cy - 11.2, fill="#ffffff", width=1.7)
        canvas.create_line(cx + 3.0, cy - 5.5, cx - 1.8, cy - 11.2, fill="#ffffff", width=1.7)
        canvas.create_rectangle(cx - 8.5, cy - 5.5, cx + 8.5, cy + 6.8, fill=color_linea, outline="#ffffff", width=1.2)
        # Rayo eléctrico amarillo al frente
        canvas.create_polygon(
            cx + 1.5, cy - 4.2,
            cx - 3.5, cy + 0.8,
            cx + 0.2, cy + 0.8,
            cx - 1.5, cy + 5.5,
            cx + 4.0, cy - 0.3,
            cx + 0.3, cy - 0.3,
            fill="#facc15",
            outline="#0f172a",
            width=0.7,
        )
        canvas.create_rectangle(cx - 7.0, cy + 6.8, cx - 4.0, cy + 9.5, fill="#94a3b8", outline="")
        canvas.create_rectangle(cx + 4.0, cy + 6.8, cx + 7.0, cy + 9.5, fill="#94a3b8", outline="")

    elif sis == "CABLEBUS":
        # Cabina panorámica colgando de cable aéreo diagonal
        canvas.create_line(cx - 11, cy - 9.2, cx + 11, cy - 11.8, fill="#e2e8f0", width=2.0)
        canvas.create_line(cx, cy - 10.5, cx, cy - 4.5, fill="#ffffff", width=2.0)
        canvas.create_oval(cx - 2.3, cy - 12.6, cx + 2.3, cy - 8.0, fill="#ffffff", outline="")
        canvas.create_polygon(
            cx - 7.5, cy - 4.5, cx + 7.5, cy - 4.5,
            cx + 9.2, cy + 2.2, cx + 6.5, cy + 9.2,
            cx - 6.5, cy + 9.2, cx - 9.2, cy + 2.2,
            fill=color_linea, outline="#ffffff", width=1.3,
        )
        canvas.create_rectangle(cx - 6.0, cy - 2.5, cx + 6.0, cy + 3.0, fill="#0f172a", outline="#e2e8f0", width=0.8)

    elif sis == "TREN_LIGERO":
        # Tranvía/Tren Ligero con pantógrafo romboidal prominente + rieles
        canvas.create_line(cx - 9, cy - 12.2, cx + 9, cy - 12.2, fill="#bae6fd", width=1.1)
        canvas.create_polygon(cx, cy - 12.2, cx + 5.0, cy - 8.8, cx, cy - 5.5, cx - 5.0, cy - 8.8, fill="", outline="#ffffff", width=1.5)
        canvas.create_rectangle(cx - 8.2, cy - 5.5, cx + 8.2, cy + 6.8, fill=color_linea, outline="#ffffff", width=1.2)
        canvas.create_rectangle(cx - 6.0, cy - 3.6, cx + 6.0, cy + 1.5, fill="#0f172a", outline="#e2e8f0", width=0.8)
        canvas.create_oval(cx - 6.2, cy + 2.8, cx - 3.2, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.2, cy + 2.8, cx + 6.2, cy + 5.6, fill="#fef08a", outline="")
        canvas.create_line(cx - 6.2, cy + 9.8, cx - 3.6, cy + 7.0, fill="#cbd5e1", width=1.6)
        canvas.create_line(cx + 6.2, cy + 9.8, cx + 3.6, cy + 7.0, fill="#cbd5e1", width=1.6)

    elif sis == "SUBURBANO":
        # Tren Suburbano expreso de perfil rápido (nariz inclinada + franja blanca + vía)
        canvas.create_polygon(
            cx - 11.0, cy - 6.0,
            cx + 4.5, cy - 6.0,
            cx + 11.5, cy + 1.5,
            cx + 10.5, cy + 6.2,
            cx - 11.0, cy + 6.2,
            fill=color_linea, outline="#ffffff", width=1.2,
        )
        canvas.create_polygon(cx + 1.5, cy - 4.2, cx + 4.5, cy - 4.2, cx + 8.8, cy + 0.5, cx + 1.5, cy + 0.5, fill="#0f172a", outline="#e2e8f0", width=0.7)
        canvas.create_rectangle(cx - 9.2, cy - 4.0, cx - 0.5, cy + 0.5, fill="#0f172a", outline="#e2e8f0", width=0.7)
        canvas.create_line(cx - 10.5, cy + 3.0, cx + 10.2, cy + 3.0, fill="#ffffff", width=1.8)
        canvas.create_line(cx - 11.0, cy + 9.0, cx + 11.0, cy + 9.0, fill="#fecdd3", width=1.6)

    elif sis == "INTERURBANO":
        # Tren bala "El Insurgente" cónico vino + franja dorada
        canvas.create_polygon(
            cx, cy - 12.0,
            cx + 8.5, cy - 4.5,
            cx + 8.8, cy + 6.8,
            cx - 8.8, cy + 6.8,
            cx - 8.5, cy - 4.5,
            fill=color_linea, outline="#ffffff", width=1.2,
        )
        canvas.create_polygon(
            cx, cy - 8.8, cx + 6.0, cy - 3.5, cx + 6.0, cy + 0.2, cx - 6.0, cy + 0.2, cx - 6.0, cy - 3.5,
            fill="#0f172a", outline="#e2e8f0", width=0.8,
        )
        canvas.create_line(cx - 8.2, cy + 2.2, cx + 8.2, cy + 2.2, fill="#D4AF37", width=2.2)
        canvas.create_oval(cx - 6.2, cy + 3.5, cx - 3.2, cy + 6.0, fill="#fef08a", outline="")
        canvas.create_oval(cx + 3.2, cy + 3.5, cx + 6.2, cy + 6.0, fill="#fef08a", outline="")

    elif sis == "PUMABUS":
        # ¡PUMA DORADO UNAM recorriendo Ciudad Universitaria!
        gold = "#D4AF37"
        navy = "#002B5C"
        canvas.create_polygon(
            cx - 9.5, cy - 10.5,  # oreja izq
            cx - 3.5, cy - 6.5,
            cx + 3.5, cy - 6.5,
            cx + 9.5, cy - 10.5,  # oreja der
            cx + 10.5, cy - 2.0,  # sien der
            cx + 8.5, cy + 5.0,   # mejilla der
            cx + 3.5, cy + 10.5,  # barbilla der
            cx - 3.5, cy + 10.5,  # barbilla izq
            cx - 8.5, cy + 5.0,   # mejilla izq
            cx - 10.5, cy - 2.0,  # sien izq
            fill=gold,
            outline="#fef08a",
            width=1.2,
        )
        # Interior de orejas
        canvas.create_polygon(cx - 8.0, cy - 8.2, cx - 4.8, cy - 5.6, cx - 8.2, cy - 4.0, fill=navy, outline="")
        canvas.create_polygon(cx + 8.0, cy - 8.2, cx + 4.8, cy - 5.6, cx + 8.2, cy - 4.0, fill=navy, outline="")
        # Ojos felinos rasgados
        canvas.create_polygon(cx - 6.8, cy - 2.2, cx - 2.0, cy - 0.8, cx - 3.4, cy + 1.2, cx - 6.4, cy - 0.2, fill=navy, outline="")
        canvas.create_polygon(cx + 6.8, cy - 2.2, cx + 2.0, cy - 0.8, cx + 3.4, cy + 1.2, cx + 6.4, cy - 0.2, fill=navy, outline="")
        # Nariz y boca felina
        canvas.create_polygon(cx - 2.8, cy + 2.6, cx + 2.8, cy + 2.6, cx, cy + 5.6, fill=navy, outline="")
        canvas.create_line(cx, cy + 5.2, cx, cy + 7.4, fill=navy, width=1.4)
        canvas.create_line(cx, cy + 7.2, cx - 3.8, cy + 8.6, fill=navy, width=1.3)
        canvas.create_line(cx, cy + 7.2, cx + 3.8, cy + 8.6, fill=navy, width=1.3)

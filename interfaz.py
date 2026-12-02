import sys
from tkinter import messagebox
import customtkinter as ctk

# 1. IMPORTACIONES
from datos_red_transporte import (
    DATOS_CARGADOS,
    ERROR_CARGA,
    metro_lines,
    metrobus_lines,
    trolebus_lines,
    cablebus_lines,
    obtener_color_linea,
)
from buscador_rutas import (
    construir_grafo,
    encontrar_ruta_mas_rapida,
    normalizar,
    obtener_estaciones_en_rango,
    obtener_tramos_en_rango,
)
from mapa_canvas import MapaRedCDMX

# --- PALETA MOVILIDAD INTEGRADA CDMX ---
MI_MAGENTA = "#E4007C"
MI_MAGENTA_HOVER = "#B80064"
MI_METRO_NARANJA = "#F26522"
MI_METROBUS_ROJO = "#D40D0D"
MI_TROLE_AZUL = "#0077C8"
MI_CABLE_TURQUESA = "#4EC3E0"
MI_OLIVO = "#AD9B0C"

CARD_BG = ("#ffffff", "#141c2e")
CARD_BORDER = ("#dbe3ef", "#23304a")
APP_BG = ("#edf1f7", "#0b101b")
HEADER_BG = ("#ffffff", "#101726")
KPI_BG = ("#f4f7fb", "#1b253b")
MENU_BG = ("#e6edf6", "#1e293f")
MENU_BTN = ("#cfd9e8", "#2a3956")
MENU_BTN_HOVER = ("#bcc9dc", "#374b70")
MENU_TEXT = ("#0f172a", "#f1f5f9")

# 2. PREPARACION DE DATOS
red_completa = {
    "Metro": metro_lines,
    "Metrobús": metrobus_lines,
    "Trolebús": trolebus_lines,
    "Cablebús": cablebus_lines,
}
SISTEMA_A_CODIGO = {
    "Metro": "METRO",
    "Metrobús": "METROBUS",
    "Trolebús": "TROLEBUS",
    "Cablebús": "CABLEBUS",
}
sistemas_nombres = list(red_completa.keys())

# Lista de tuplas (estacion, codigo_sistema, linea)
estaciones_bloqueadas_lista = []
# Lista de dicts {"sistema", "linea", "inicio", "fin", "incluir_extremos"}
rangos_bloqueados_lista = []


# --- UTILIDADES DE UI ---

def _obtener_paleta_resultados():
    es_oscuro = ctk.get_appearance_mode().lower() == "dark"
    if es_oscuro:
        return {
            "error": "#ff6b6b",
            "exito": "#4ade80",
            "peligro": "#fbbf24",
            "destacado": "#ff5ca8",
            "transbordo": "#94a3b8",
        }
    return {
        "error": "#c62828",
        "exito": "#15803d",
        "peligro": "#b45309",
        "destacado": MI_MAGENTA,
        "transbordo": "#475569",
    }


def _configurar_tags_resultados():
    paleta = _obtener_paleta_resultados()
    for nombre_tag, color in paleta.items():
        caja_resultados.tag_config(nombre_tag, foreground=color)


def _color_legible_texto(hex_color: str) -> str:
    """Ajusta colores muy oscuros (ej. L9 café o MB5 marino) para legibilidad en modo oscuro."""
    es_oscuro = ctk.get_appearance_mode().lower() == "dark"
    if not es_oscuro:
        if hex_color.upper() in ("#F9D616", "#4EC3E0"):
            return "#0e7490" if hex_color.upper() == "#4EC3E0" else "#a16207"
        return hex_color
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    luminancia = 0.299 * r + 0.587 * g + 0.114 * b
    if luminancia < 95:
        r = min(255, int(r + (255 - r) * 0.52))
        g = min(255, int(g + (255 - g) * 0.52))
        b = min(255, int(b + (255 - b) * 0.52))
        return f"#{r:02x}{g:02x}{b:02x}"
    return hex_color


def _escribir_resultados(lineas_con_tag):
    _configurar_tags_resultados()
    caja_resultados.configure(state="normal")
    caja_resultados.delete("1.0", "end")
    for item in lineas_con_tag:
        texto, tag = item[0], item[1]
        if tag.startswith("linea_"):
            color_hex = item[2]
            caja_resultados.tag_config(tag, foreground=_color_legible_texto(color_hex))
            caja_resultados.insert("end", texto, tag)
        elif tag == "normal":
            caja_resultados.insert("end", texto)
        else:
            caja_resultados.insert("end", texto, tag)
    caja_resultados.configure(state="disabled")


def _actualizar_tarjetas_kpi(tiempo="-- min", distancia="-- km", costo="$--", color_costo=None):
    lbl_kpi_tiempo_val.configure(text=tiempo)
    lbl_kpi_dist_val.configure(text=distancia)
    if color_costo:
        lbl_kpi_costo_val.configure(text=costo, text_color=color_costo)
    else:
        lbl_kpi_costo_val.configure(text=costo, text_color=("#0f172a", "#f8fafc"))


def _bloqueos_activos():
    nodos = set(estaciones_bloqueadas_lista)
    tramos = set()
    for r in rangos_bloqueados_lista:
        ests = obtener_estaciones_en_rango(
            r["sistema"],
            r["linea"],
            r["inicio"],
            r["fin"],
            incluir_extremos=r["incluir_extremos"],
        )
        for est in ests:
            nodos.add((est, r["sistema"], r["linea"]))
        for a, b in obtener_tramos_en_rango(r["sistema"], r["linea"], r["inicio"], r["fin"]):
            tramos.add((a, b, r["sistema"], r["linea"]))
    return nodos, tramos


def _sincronizar_bloqueos_ui():
    partes = [f"{est} ({linea})" for est, _, linea in estaciones_bloqueadas_lista]
    for r in rangos_bloqueados_lista:
        tipo = "cerrado" if r["incluir_extremos"] else "solo tramo"
        partes.append(f"{r['linea']}: {r['inicio']} ↔ {r['fin']} ({tipo})")
    lbl_lista_bloqueadas.configure(text=" · ".join(partes) if partes else "Ninguno")
    nodos, tramos = _bloqueos_activos()
    mapa_red.actualizar_bloqueos(nodos, tramos)


def cambiar_tema(modo_seleccionado):
    mapa_modos = {"Oscuro": "Dark", "Claro": "Light", "Sistema": "System"}
    ctk.set_appearance_mode(mapa_modos.get(modo_seleccionado, "Dark"))
    _configurar_tags_resultados()
    ventana.after(40, mapa_red.redibujar)


def _actualizar_badge_linea(badge_widget, sistema_ui: str, linea_id: str):
    sis_cod = SISTEMA_A_CODIGO.get(sistema_ui, "")
    color = obtener_color_linea(linea_id, sis_cod)
    badge_widget.configure(fg_color=color, text=linea_id)


# --- FUNCIONES DE ACTUALIZACION EN CASCADA ---

def actualizar_lineas(sistema_seleccionado, menu_linea, callback_estacion):
    lineas = list(red_completa[sistema_seleccionado].keys())
    if not lineas:
        menu_linea.configure(values=[""])
        menu_linea.set("")
        return
    menu_linea.configure(values=lineas)
    menu_linea.set(lineas[0])
    callback_estacion(lineas[0])


def actualizar_estaciones_origen(linea_seleccionada):
    sis = menu_sistema_origen.get()
    estaciones = list(dict.fromkeys(red_completa[sis].get(linea_seleccionada, [])))
    if not estaciones:
        return
    menu_estacion_origen.configure(values=estaciones)
    menu_estacion_origen.set(estaciones[0])
    _actualizar_badge_linea(badge_linea_origen, sis, linea_seleccionada)


def actualizar_estaciones_destino(linea_seleccionada):
    sis = menu_sistema_destino.get()
    estaciones = list(dict.fromkeys(red_completa[sis].get(linea_seleccionada, [])))
    if not estaciones:
        return
    menu_estacion_destino.configure(values=estaciones)
    menu_estacion_destino.set(estaciones[0])
    _actualizar_badge_linea(badge_linea_destino, sis, linea_seleccionada)


def actualizar_estaciones_bloqueo(linea_seleccionada):
    sis = menu_sistema_bloqueo.get()
    estaciones = list(dict.fromkeys(red_completa[sis].get(linea_seleccionada, [])))
    if not estaciones:
        return
    menu_estacion_bloqueo_ini.configure(values=estaciones)
    menu_estacion_bloqueo_ini.set(estaciones[0])
    menu_estacion_bloqueo_fin.configure(values=estaciones)
    menu_estacion_bloqueo_fin.set(estaciones[0])
    _actualizar_badge_linea(badge_linea_bloqueo, sis, linea_seleccionada)


def cmd_actualizar_lineas_origen(sis):
    actualizar_lineas(sis, menu_linea_origen, actualizar_estaciones_origen)


def cmd_actualizar_lineas_destino(sis):
    actualizar_lineas(sis, menu_linea_destino, actualizar_estaciones_destino)


def cmd_actualizar_lineas_bloqueo(sis):
    actualizar_lineas(sis, menu_linea_bloqueo, actualizar_estaciones_bloqueo)


# --- FUNCIONES DE CONTROL GENERAL ---

def intercambiar_origen_destino():
    s_o, l_o, e_o = menu_sistema_origen.get(), menu_linea_origen.get(), menu_estacion_origen.get()
    s_d, l_d, e_d = menu_sistema_destino.get(), menu_linea_destino.get(), menu_estacion_destino.get()

    menu_sistema_origen.set(s_d)
    cmd_actualizar_lineas_origen(s_d)
    menu_linea_origen.set(l_d)
    actualizar_estaciones_origen(l_d)
    menu_estacion_origen.set(e_d)

    menu_sistema_destino.set(s_o)
    cmd_actualizar_lineas_destino(s_o)
    menu_linea_destino.set(l_o)
    actualizar_estaciones_destino(l_o)
    menu_estacion_destino.set(e_o)


def agregar_bloqueo():
    sistema_cod = SISTEMA_A_CODIGO[menu_sistema_bloqueo.get()]
    linea = menu_linea_bloqueo.get()
    est_ini = menu_estacion_bloqueo_ini.get()
    est_fin = menu_estacion_bloqueo_fin.get()

    if not est_ini:
        return

    if not est_fin or est_ini == est_fin:
        nodo_bloqueo = (est_ini, sistema_cod, linea)
        if nodo_bloqueo not in estaciones_bloqueadas_lista:
            estaciones_bloqueadas_lista.append(nodo_bloqueo)
            _sincronizar_bloqueos_ui()
        return

    rango = {
        "sistema": sistema_cod,
        "linea": linea,
        "inicio": est_ini,
        "fin": est_fin,
        "incluir_extremos": bool(var_incluir_extremos.get()),
    }
    if rango not in rangos_bloqueados_lista:
        rangos_bloqueados_lista.append(rango)
        _sincronizar_bloqueos_ui()


def limpiar_bloqueos():
    estaciones_bloqueadas_lista.clear()
    rangos_bloqueados_lista.clear()
    _sincronizar_bloqueos_ui()


def reiniciar_todo():
    limpiar_bloqueos()
    _escribir_resultados([("Selecciona origen y destino y presiona 'Encontrar Ruta'.\n", "transbordo")])
    _actualizar_tarjetas_kpi()
    menu_sistema_origen.set(sistemas_nombres[0])
    cmd_actualizar_lineas_origen(sistemas_nombres[0])
    menu_sistema_destino.set(sistemas_nombres[0])
    cmd_actualizar_lineas_destino(sistemas_nombres[0])
    menu_sistema_bloqueo.set(sistemas_nombres[0])
    cmd_actualizar_lineas_bloqueo(sistemas_nombres[0])
    var_incluir_extremos.set(True)
    seg_prioridad.set("Rápida")
    mapa_red.limpiar_ruta()


# --- FUNCION PRINCIPAL DE BUSQUEDA ---

def buscar_ruta_gui():
    sistema_origen = SISTEMA_A_CODIGO[menu_sistema_origen.get()]
    linea_origen = menu_linea_origen.get()
    origen = menu_estacion_origen.get()
    nodo_origen = (origen, sistema_origen, linea_origen)

    sistema_destino = SISTEMA_A_CODIGO[menu_sistema_destino.get()]
    linea_destino = menu_linea_destino.get()
    destino = menu_estacion_destino.get()
    nodo_destino = (destino, sistema_destino, linea_destino)

    prioridad_etiqueta = seg_prioridad.get()
    prioridad_seleccionada = normalizar(prioridad_etiqueta)

    nodos_bloq, _ = _bloqueos_activos()
    if nodo_origen in nodos_bloq or nodo_destino in nodos_bloq:
        _actualizar_tarjetas_kpi("-- min", "-- km", "$--")
        mapa_red.mostrar_ruta(None)
        _escribir_resultados(
            [("Error: El origen o destino están dentro de una estación o rango cerrado.\n", "error")]
        )
        return

    try:
        grafo, indice_nombres = construir_grafo(
            estaciones_cerradas=estaciones_bloqueadas_lista,
            tramos_cerrados=None,
            rangos_cerrados=rangos_bloqueados_lista,
        )
        info_ruta = encontrar_ruta_mas_rapida(
            grafo,
            indice_nombres,
            origen,
            destino,
            prioridad=prioridad_seleccionada,
            nodo_origen_especifico=nodo_origen,
            nodo_destino_especifico=nodo_destino,
        )

        if info_ruta is None:
            _actualizar_tarjetas_kpi("-- min", "-- km", "$--")
            mapa_red.mostrar_ruta(None)
            _escribir_resultados(
                [("No se encontró ninguna ruta disponible con las restricciones actuales.\n", "error")]
            )
            return

        if info_ruta["tiempo_min"] == 0 and info_ruta["costo_mxn"] == 0:
            _actualizar_tarjetas_kpi("0 min", "0.0 km", "$0 MXN", color_costo="#22c55e")
            mapa_red.mostrar_ruta(info_ruta, animar=False)
            _escribir_resultados(
                [("Ya te encuentras en el punto de destino (misma estación o correspondencia).\n", "exito")]
            )
            return

        costo = info_ruta["costo_mxn"]
        color_kpi_costo = "#f59e0b" if costo > 10 else "#22c55e"
        _actualizar_tarjetas_kpi(
            tiempo=f"{info_ruta['tiempo_min']} min",
            distancia=f"{info_ruta.get('distancia_total_km', 0.0)} km",
            costo=f"${costo:.0f} MXN",
            color_costo=color_kpi_costo,
        )

        # Iluminar la ruta estación por estación en el mapa
        mapa_red.mostrar_ruta(info_ruta, animar=True)

        salida = [
            (f"Itinerario ({prioridad_etiqueta}): {origen} → {destino}\n", "destacado"),
            ("─" * 44 + "\n", "transbordo"),
        ]

        segmentos = info_ruta["segmentos"]
        transbordos = info_ruta.get("transbordos", [])
        for i, seg in enumerate(segmentos, start=1):
            paradas = len(seg["estaciones"]) - 1
            color_seg = obtener_color_linea(seg["linea"], seg["sistema"])
            tag_linea = f"linea_{seg['linea']}"
            salida.append((f" ● {i}. {seg['sistema']} [{seg['linea']}]\n", tag_linea, color_seg))
            salida.append(
                (
                    f"    {seg['estaciones'][0]} → {seg['estaciones'][-1]}\n"
                    f"    ({paradas} est. · ~{seg.get('tiempo_min', 0)} min · {seg.get('distancia_km', 0)} km)\n",
                    "normal",
                )
            )
            if i <= len(transbordos):
                tb = transbordos[i - 1]
                lugar = (
                    tb["desde"]
                    if normalizar(tb["desde"]) == normalizar(tb["hacia"])
                    else f"{tb['desde']} → {tb['hacia']}"
                )
                detalle = f"~{tb['tiempo_min']} min"
                if tb.get("distancia_m") is not None:
                    detalle = f"~{tb['distancia_m']} m a pie, {detalle}"
                if tb.get("costo_mxn", 0) > 0:
                    detalle += f", +${tb['costo_mxn']:.0f} MXN"
                salida.append((f"    ↳ Transbordo en {lugar} ({detalle})\n", "transbordo"))

        _escribir_resultados(salida)

    except Exception as e:
        _actualizar_tarjetas_kpi("-- min", "-- km", "$--")
        mapa_red.mostrar_ruta(None)
        _escribir_resultados([(f"Error inesperado: {e}\n", "error")])


# --- CONFIGURACION DE LA VENTANA ---

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

ventana = ctk.CTk()
ventana.title("MI Router CDMX — Movilidad Integrada")
ventana.geometry("1340x850")
ventana.minsize(1080, 710)
ventana.configure(fg_color=APP_BG)

if not DATOS_CARGADOS or not any(red_completa.values()):
    ventana.withdraw()
    messagebox.showerror(
        "Error al cargar datos",
        ERROR_CARGA or "No se encontraron líneas en 'red_transporte.json'.",
    )
    sys.exit(1)

ventana.grid_columnconfigure(0, weight=0)
ventana.grid_columnconfigure(1, weight=1)
ventana.grid_rowconfigure(2, weight=1)

# --- FRANJA SUPERIOR IDENTIDAD MOVILIDAD INTEGRADA CDMX ---
franja_mi = ctk.CTkFrame(ventana, height=5, corner_radius=0, fg_color="transparent")
franja_mi.grid(row=0, column=0, columnspan=2, sticky="ew")
colores_franja = [MI_MAGENTA, MI_METRO_NARANJA, MI_METROBUS_ROJO, MI_OLIVO, MI_TROLE_AZUL, MI_CABLE_TURQUESA]
for idx_c, col_hex in enumerate(colores_franja):
    franja_mi.grid_columnconfigure(idx_c, weight=1)
    ctk.CTkFrame(franja_mi, height=5, corner_radius=0, fg_color=col_hex).grid(row=0, column=idx_c, sticky="ew")

# --- ENCABEZADO SUPERIOR ---
header = ctk.CTkFrame(ventana, corner_radius=0, height=58, fg_color=HEADER_BG)
header.grid(row=1, column=0, columnspan=2, sticky="ew")

badge_mi = ctk.CTkLabel(
    header,
    text="MI",
    font=("Arial", 16, "bold"),
    fg_color=MI_MAGENTA,
    text_color="#ffffff",
    corner_radius=8,
    width=40,
    height=32,
)
badge_mi.pack(side="left", padx=(16, 10), pady=10)

lbl_titulo = ctk.CTkLabel(header, text="Router CDMX", font=("Arial", 20, "bold"))
lbl_titulo.pack(side="left", padx=(0, 10), pady=10)

lbl_subtitulo = ctk.CTkLabel(
    header,
    text="Movilidad Integrada · Metro · Metrobús · Trolebús · Cablebús",
    font=("Arial", 12),
    text_color=("gray35", "#94a3b8"),
)
lbl_subtitulo.pack(side="left", pady=10)

menu_tema = ctk.CTkSegmentedButton(
    header,
    values=["Oscuro", "Claro", "Sistema"],
    command=cambiar_tema,
    selected_color=MI_MAGENTA,
    selected_hover_color=MI_MAGENTA_HOVER,
    width=210,
)
menu_tema.set("Oscuro")
menu_tema.pack(side="right", padx=16, pady=10)

# --- PANEL IZQUIERDO (CONTROLES Y RESULTADOS) ---
panel_izq = ctk.CTkScrollableFrame(ventana, width=455, corner_radius=0, fg_color="transparent")
panel_izq.grid(row=2, column=0, sticky="nsew", padx=(10, 6), pady=8)

# 1) Tarjeta Origen y Destino
card_viaje = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_viaje.pack(fill="x", padx=4, pady=(2, 8))

hdr_viaje = ctk.CTkFrame(card_viaje, fg_color="transparent")
hdr_viaje.pack(fill="x", padx=12, pady=(10, 4))

ctk.CTkLabel(hdr_viaje, text="Planificar Viaje", font=("Arial", 14, "bold")).pack(side="left")
ctk.CTkButton(
    hdr_viaje,
    text="⇄ Intercambiar",
    command=intercambiar_origen_destino,
    width=108,
    height=26,
    font=("Arial", 11, "bold"),
    fg_color="transparent",
    border_width=1,
    border_color=(MI_MAGENTA, "#ff5ca8"),
    text_color=(MI_MAGENTA, "#ff77b7"),
    hover_color=("#fce7f3", "#2b1224"),
).pack(side="right")

# Origen
fila_lbl_o = ctk.CTkFrame(card_viaje, fg_color="transparent")
fila_lbl_o.pack(fill="x", padx=12, pady=(4, 2))
ctk.CTkLabel(fila_lbl_o, text="● Origen (A)", font=("Arial", 12, "bold"), text_color="#22c55e").pack(side="left")
badge_linea_origen = ctk.CTkLabel(fila_lbl_o, text="L1", font=("Arial", 10, "bold"), text_color="#ffffff", fg_color=MI_MAGENTA, corner_radius=6, width=54, height=20)
badge_linea_origen.pack(side="right")

fila_orig_1 = ctk.CTkFrame(card_viaje, fg_color="transparent")
fila_orig_1.pack(fill="x", padx=12, pady=2)
menu_sistema_origen = ctk.CTkOptionMenu(
    fila_orig_1, values=sistemas_nombres, command=cmd_actualizar_lineas_origen, width=135,
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_sistema_origen.pack(side="left", padx=(0, 6))
menu_linea_origen = ctk.CTkOptionMenu(
    fila_orig_1, values=[], command=actualizar_estaciones_origen, width=110,
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_linea_origen.pack(side="left", fill="x", expand=True)

menu_estacion_origen = ctk.CTkOptionMenu(
    card_viaje, values=[],
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_estacion_origen.pack(fill="x", padx=12, pady=(3, 6))

# Destino
fila_lbl_d = ctk.CTkFrame(card_viaje, fg_color="transparent")
fila_lbl_d.pack(fill="x", padx=12, pady=(2, 2))
ctk.CTkLabel(fila_lbl_d, text="● Destino (B)", font=("Arial", 12, "bold"), text_color="#ef4444").pack(side="left")
badge_linea_destino = ctk.CTkLabel(fila_lbl_d, text="L3", font=("Arial", 10, "bold"), text_color="#ffffff", fg_color=MI_OLIVO, corner_radius=6, width=54, height=20)
badge_linea_destino.pack(side="right")

fila_dest_1 = ctk.CTkFrame(card_viaje, fg_color="transparent")
fila_dest_1.pack(fill="x", padx=12, pady=2)
menu_sistema_destino = ctk.CTkOptionMenu(
    fila_dest_1, values=sistemas_nombres, command=cmd_actualizar_lineas_destino, width=135,
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_sistema_destino.pack(side="left", padx=(0, 6))
menu_linea_destino = ctk.CTkOptionMenu(
    fila_dest_1, values=[], command=actualizar_estaciones_destino, width=110,
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_linea_destino.pack(side="left", fill="x", expand=True)

menu_estacion_destino = ctk.CTkOptionMenu(
    card_viaje, values=[],
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_estacion_destino.pack(fill="x", padx=12, pady=(3, 10))

# Prioridad y botones principales
ctk.CTkLabel(card_viaje, text="Prioridad de optimización:", font=("Arial", 12, "bold")).pack(anchor="w", padx=12, pady=(0, 4))
seg_prioridad = ctk.CTkSegmentedButton(
    card_viaje,
    values=["Rápida", "Equilibrada", "Barata"],
    selected_color=MI_METRO_NARANJA,
    selected_hover_color="#c84e14",
)
seg_prioridad.set("Rápida")
seg_prioridad.pack(fill="x", padx=12, pady=(0, 10))

fila_btns = ctk.CTkFrame(card_viaje, fg_color="transparent")
fila_btns.pack(fill="x", padx=12, pady=(0, 12))
btn_buscar = ctk.CTkButton(
    fila_btns,
    text="Encontrar Ruta",
    command=buscar_ruta_gui,
    height=40,
    font=("Arial", 14, "bold"),
    fg_color=MI_MAGENTA,
    hover_color=MI_MAGENTA_HOVER,
    text_color="#ffffff",
)
btn_buscar.pack(side="left", fill="x", expand=True, padx=(0, 6))
btn_reiniciar = ctk.CTkButton(
    fila_btns,
    text="Reiniciar",
    command=reiniciar_todo,
    height=40,
    width=92,
    fg_color="transparent",
    border_width=1,
    border_color=CARD_BORDER,
    text_color=("gray15", "#e2e8f0"),
)
btn_reiniciar.pack(side="right")

# 2) Tarjeta Bloqueos (estación individual o rango)
card_bloq = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_bloq.pack(fill="x", padx=4, pady=(0, 8))

fila_hdr_b = ctk.CTkFrame(card_bloq, fg_color="transparent")
fila_hdr_b.pack(fill="x", padx=12, pady=(10, 4))
ctk.CTkLabel(fila_hdr_b, text="Cierres (Estación o Rango)", font=("Arial", 13, "bold")).pack(side="left")
badge_linea_bloqueo = ctk.CTkLabel(fila_hdr_b, text="L1", font=("Arial", 10, "bold"), text_color="#ffffff", fg_color=MI_MAGENTA, corner_radius=6, width=54, height=20)
badge_linea_bloqueo.pack(side="right")

fila_b1 = ctk.CTkFrame(card_bloq, fg_color="transparent")
fila_b1.pack(fill="x", padx=12, pady=2)
menu_sistema_bloqueo = ctk.CTkOptionMenu(
    fila_b1, values=sistemas_nombres, command=cmd_actualizar_lineas_bloqueo, width=135,
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_sistema_bloqueo.pack(side="left", padx=(0, 6))
menu_linea_bloqueo = ctk.CTkOptionMenu(
    fila_b1, values=[], command=actualizar_estaciones_bloqueo, width=110,
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_linea_bloqueo.pack(side="left", fill="x", expand=True)

fila_b2 = ctk.CTkFrame(card_bloq, fg_color="transparent")
fila_b2.pack(fill="x", padx=12, pady=2)
ctk.CTkLabel(fila_b2, text="Desde:", width=48, anchor="w", font=("Arial", 11)).pack(side="left")
menu_estacion_bloqueo_ini = ctk.CTkOptionMenu(
    fila_b2, values=[],
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_estacion_bloqueo_ini.pack(side="left", fill="x", expand=True)

fila_b3 = ctk.CTkFrame(card_bloq, fg_color="transparent")
fila_b3.pack(fill="x", padx=12, pady=2)
ctk.CTkLabel(fila_b3, text="Hasta:", width=48, anchor="w", font=("Arial", 11)).pack(side="left")
menu_estacion_bloqueo_fin = ctk.CTkOptionMenu(
    fila_b3, values=[],
    fg_color=MENU_BG, button_color=MENU_BTN, button_hover_color=MENU_BTN_HOVER, text_color=MENU_TEXT,
)
menu_estacion_bloqueo_fin.pack(side="left", fill="x", expand=True)

var_incluir_extremos = ctk.BooleanVar(value=True)
ctk.CTkCheckBox(
    card_bloq,
    text="Cerrar también estaciones extremas del rango",
    variable=var_incluir_extremos,
    font=("Arial", 11),
    fg_color=MI_METROBUS_ROJO,
    hover_color="#991b1b",
).pack(anchor="w", padx=12, pady=(4, 6))

fila_b_btns = ctk.CTkFrame(card_bloq, fg_color="transparent")
fila_b_btns.pack(fill="x", padx=12, pady=(0, 6))
ctk.CTkButton(
    fila_b_btns,
    text="Aplicar bloqueo",
    command=agregar_bloqueo,
    height=30,
    fg_color=MI_METROBUS_ROJO,
    hover_color="#991b1b",
    font=("Arial", 12, "bold"),
).pack(side="left", fill="x", expand=True, padx=(0, 6))
ctk.CTkButton(
    fila_b_btns,
    text="Limpiar",
    command=limpiar_bloqueos,
    height=30,
    width=80,
    fg_color="transparent",
    border_width=1,
    border_color=CARD_BORDER,
    text_color=("gray15", "#e2e8f0"),
).pack(side="right")

lbl_lista_bloqueadas = ctk.CTkLabel(
    card_bloq,
    text="Ninguno",
    font=("Arial", 11, "italic"),
    text_color=("gray40", "#94a3b8"),
    wraplength=395,
    justify="left",
)
lbl_lista_bloqueadas.pack(anchor="w", padx=12, pady=(0, 10))

# 3) Tarjeta Resumen KPI + Itinerario
card_res = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_res.pack(fill="both", expand=True, padx=4, pady=(0, 4))

kpi_row = ctk.CTkFrame(card_res, fg_color="transparent")
kpi_row.pack(fill="x", padx=10, pady=(10, 4))
kpi_row.grid_columnconfigure((0, 1, 2), weight=1)


def _crear_kpi(parent, col, titulo, color_acento):
    box = ctk.CTkFrame(parent, corner_radius=10, fg_color=KPI_BG, border_width=1, border_color=CARD_BORDER)
    box.grid(row=0, column=col, padx=3, sticky="ew")
    ctk.CTkFrame(box, height=3, corner_radius=2, fg_color=color_acento).pack(fill="x", padx=8, pady=(6, 2))
    ctk.CTkLabel(box, text=titulo, font=("Arial", 10, "bold"), text_color=("gray40", "#94a3b8")).pack(pady=(1, 0))
    val = ctk.CTkLabel(box, text="--", font=("Arial", 15, "bold"))
    val.pack(pady=(0, 7))
    return val


lbl_kpi_tiempo_val = _crear_kpi(kpi_row, 0, "TIEMPO", MI_METRO_NARANJA)
lbl_kpi_dist_val = _crear_kpi(kpi_row, 1, "DISTANCIA", MI_CABLE_TURQUESA)
lbl_kpi_costo_val = _crear_kpi(kpi_row, 2, "COSTO", MI_MAGENTA)
_actualizar_tarjetas_kpi()

caja_resultados = ctk.CTkTextbox(
    card_res,
    font=("Consolas", 12),
    height=230,
    state="disabled",
    fg_color=("#f8fafc", "#0f1626"),
    border_width=1,
    border_color=CARD_BORDER,
)
caja_resultados.pack(fill="both", expand=True, padx=10, pady=(4, 10))
_configurar_tags_resultados()
_escribir_resultados([("Selecciona origen y destino y presiona 'Encontrar Ruta'.\n", "transbordo")])

# --- PANEL DERECHO (MAPA INTERACTIVO CDMX) ---
mapa_red = MapaRedCDMX(ventana, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
mapa_red.grid(row=2, column=1, sticky="nsew", padx=(4, 12), pady=8)

# Inicializar todos los menús al arrancar
cmd_actualizar_lineas_origen(sistemas_nombres[0])
cmd_actualizar_lineas_destino(sistemas_nombres[0])
cmd_actualizar_lineas_bloqueo(sistemas_nombres[0])
# Preseleccionar un viaje real multi-línea listo para probar
menu_linea_destino.set("L3")
actualizar_estaciones_destino("L3")
menu_estacion_destino.set("Universidad")

if __name__ == "__main__":
    ventana.mainloop()

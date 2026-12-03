import sys
import webbrowser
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
    tren_ligero_lines,
    suburbano_lines,
    interurbano_lines,
    pumabus_lines,
    info_creador,
    lugares_interes,
    obtener_color_linea,
)
from buscador_rutas import (
    construir_grafo,
    encontrar_ruta_mas_rapida,
    formatear_ruta_whatsapp,
    normalizar,
    obtener_estaciones_en_rango,
    obtener_tramos_en_rango,
)
from favoritos import cargar_favoritos, agregar_favorito, eliminar_favorito
from iconos_transporte import obtener_logo_sistema, obtener_escudo_linea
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
STEP_BG = ("#f8fafc", "#0f172a")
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
    "Tren Ligero": tren_ligero_lines,
    "Suburbano": suburbano_lines,
    "El Insurgente": interurbano_lines,
    "Pumabús": pumabus_lines,
}
SISTEMA_A_CODIGO = {
    "Metro": "METRO",
    "Metrobús": "METROBUS",
    "Trolebús": "TROLEBUS",
    "Cablebús": "CABLEBUS",
    "Tren Ligero": "TREN_LIGERO",
    "Suburbano": "SUBURBANO",
    "El Insurgente": "INTERURBANO",
    "Pumabús": "PUMABUS",
}
CODIGO_A_SISTEMA = {v: k for k, v in SISTEMA_A_CODIGO.items()}
sistemas_nombres = list(red_completa.keys())

# Índice plano para buscador rápido universal: [(norm_est, estacion, sistema_ui, codigo_sis, linea)]
catalogo_estaciones = []
for sis_ui, lineas_dict in red_completa.items():
    cod_sis = SISTEMA_A_CODIGO[sis_ui]
    for lin_id, ests in lineas_dict.items():
        for est in dict.fromkeys(ests):
            catalogo_estaciones.append((normalizar(est), est, sis_ui, cod_sis, lin_id))

estaciones_bloqueadas_lista = []
rangos_bloqueados_lista = []
ultima_ruta_info = None

# Índice plano para lugares famosos (POIs de CDMX): [(texto_busqueda_norm, poi_dict)]
catalogo_pois = [
    (normalizar(f"{p['nombre']} {p.get('aliases', '')} {p['estacion']}"), p)
    for p in lugares_interes
]


# --- UTILIDADES DE UI ---

def _actualizar_tarjetas_kpi(tiempo="-- min", distancia="-- km", costo="$--", color_costo=None):
    lbl_kpi_tiempo_val.configure(text=tiempo)
    lbl_kpi_dist_val.configure(text=distancia)
    if color_costo:
        lbl_kpi_costo_val.configure(text=costo, text_color=color_costo)
    else:
        lbl_kpi_costo_val.configure(text=costo, text_color=("#0f172a", "#f8fafc"))


def _limpiar_itinerario():
    for widget in frame_itinerario.winfo_children():
        widget.destroy()


def _mostrar_mensaje_itinerario(texto: str, tipo: str = "info"):
    _limpiar_itinerario()
    colores = {
        "info": ("#475569", "#94a3b8"),
        "error": ("#c62828", "#ff6b6b"),
        "exito": ("#15803d", "#4ade80"),
    }
    ctk.CTkLabel(
        frame_itinerario,
        text=texto,
        font=("Arial", 12),
        text_color=colores.get(tipo, colores["info"]),
        wraplength=385,
        justify="left",
    ).pack(anchor="w", padx=10, pady=12)


def _copiar_ruta_whatsapp():
    if not ultima_ruta_info:
        return
    texto = formatear_ruta_whatsapp(
        ultima_ruta_info,
        origen_texto=menu_estacion_origen.get(),
        destino_texto=menu_estacion_destino.get(),
    )
    if not texto:
        return
    ventana.clipboard_clear()
    ventana.clipboard_append(texto)
    ventana.update_idletasks()
    btn_copiar_wsp.configure(text="✓ ¡Copiado!")
    ventana.after(2000, lambda: btn_copiar_wsp.configure(text="Copiar para WhatsApp"))


def _renderizar_tarjetas_itinerario(info_ruta, prioridad_etiqueta: str):
    """Dibuja el itinerario paso a paso como tarjetas visuales con logos y escudos."""
    _limpiar_itinerario()
    segmentos = info_ruta["segmentos"]
    transbordos = info_ruta.get("transbordos", [])

    hdr_it = ctk.CTkFrame(frame_itinerario, fg_color="transparent")
    hdr_it.pack(fill="x", padx=4, pady=(2, 6))

    ctk.CTkLabel(
        hdr_it,
        text=f"Ruta {prioridad_etiqueta} · {len(segmentos)} {'tramo' if len(segmentos) == 1 else 'tramos'}",
        font=("Arial", 11, "bold"),
        text_color=(MI_MAGENTA, "#ff69b4"),
    ).pack(side="left", padx=2)

    global btn_copiar_wsp
    btn_copiar_wsp = ctk.CTkButton(
        hdr_it,
        text="Copiar para WhatsApp",
        command=_copiar_ruta_whatsapp,
        width=142,
        height=24,
        font=("Arial", 10, "bold"),
        fg_color="#16a34a",
        hover_color="#15803d",
        text_color="#ffffff",
    )
    btn_copiar_wsp.pack(side="right")

    for i, seg in enumerate(segmentos):
        sis = seg["sistema"]
        lin = seg["linea"]
        ests = seg["estaciones"]
        paradas = len(ests) - 1
        color_lin = obtener_color_linea(lin, sis)

        # Tarjeta del segmento con barra lateral en el color oficial de la línea
        card = ctk.CTkFrame(
            frame_itinerario,
            fg_color=STEP_BG,
            border_width=1,
            border_color=CARD_BORDER,
            corner_radius=10,
        )
        card.pack(fill="x", padx=4, pady=3)

        barra = ctk.CTkFrame(card, width=5, corner_radius=3, fg_color=color_lin)
        barra.pack(side="left", fill="y", padx=(4, 6), pady=5)

        cuerpo = ctk.CTkFrame(card, fg_color="transparent")
        cuerpo.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=6)

        # Fila superior: Logo del sistema + Escudo de línea + Nombre del transporte
        fila_top = ctk.CTkFrame(cuerpo, fg_color="transparent")
        fila_top.pack(fill="x")

        ctk.CTkLabel(fila_top, text="", image=obtener_logo_sistema(sis, size=22)).pack(side="left", padx=(0, 5))
        ctk.CTkLabel(fila_top, text="", image=obtener_escudo_linea(lin, sis, width=44, height=22)).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(
            fila_top,
            text=CODIGO_A_SISTEMA.get(sis, sis),
            font=("Arial", 12, "bold"),
        ).pack(side="left")
        ctk.CTkLabel(
            fila_top,
            text=f"~{seg.get('tiempo_min', 0)} min",
            font=("Arial", 11, "bold"),
            text_color=(MI_METRO_NARANJA, "#fb923c"),
        ).pack(side="right")

        # Recorrido inicio -> fin
        ctk.CTkLabel(
            cuerpo,
            text=f"{ests[0]}  →  {ests[-1]}",
            font=("Arial", 12, "bold"),
            wraplength=330,
            justify="left",
        ).pack(anchor="w", pady=(4, 1))

        # Detalle de paradas, km y tarifa por distancia (ej. Tren Suburbano)
        texto_detalle = f"{paradas} {'estación' if paradas == 1 else 'estaciones'}  ·  {seg.get('distancia_km', 0)} km"
        if seg.get("detalle_tarifa"):
            texto_detalle += f"  ·  {seg['detalle_tarifa']}"
        ctk.CTkLabel(
            cuerpo,
            text=texto_detalle,
            font=("Arial", 11),
            text_color=("gray40", "#94a3b8"),
        ).pack(anchor="w")

        # Tarjeta de transbordo (si sigue otro segmento)
        if i < len(transbordos):
            tb = transbordos[i]
            lugar = (
                tb["desde"]
                if normalizar(tb["desde"]) == normalizar(tb["hacia"])
                else f"{tb['desde']} → {tb['hacia']}"
            )
            fila_tb = ctk.CTkFrame(frame_itinerario, fg_color="transparent")
            fila_tb.pack(fill="x", padx=12, pady=2)

            ctk.CTkLabel(fila_tb, text="", image=obtener_logo_sistema("WALK", size=20)).pack(side="left", padx=(0, 6))

            detalle = f"~{tb['tiempo_min']} min"
            if tb.get("distancia_m") is not None:
                detalle = f"~{tb['distancia_m']} m a pie · {detalle}"
            if tb.get("costo_mxn", 0) > 0:
                detalle += f" · +${tb['costo_mxn']:.0f} MXN"

            ctk.CTkLabel(
                fila_tb,
                text=f"Transbordo en {lugar}\n{detalle}",
                font=("Arial", 11),
                text_color=("#b45309", "#fbbf24"),
                justify="left",
                wraplength=335,
            ).pack(side="left")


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
    ventana.after(40, mapa_red.redibujar)


def _actualizar_emblemas_selector(logo_widget, escudo_widget, sistema_ui: str, linea_id: str):
    sis_cod = SISTEMA_A_CODIGO.get(sistema_ui, "METRO")
    logo_widget.configure(image=obtener_logo_sistema(sis_cod, size=22))
    escudo_widget.configure(image=obtener_escudo_linea(linea_id, sis_cod, width=44, height=22))


# --- SELECCION PROGRAMATICA (DESDE BUSCADOR RAPIDO O CLIC EN EL MAPA) ---

def seleccionar_en_panel(rol: str, estacion: str, codigo_sistema: str, linea: str):
    sis_ui = CODIGO_A_SISTEMA.get(codigo_sistema.upper())
    if not sis_ui or linea not in red_completa.get(sis_ui, {}):
        return

    if rol == "origen":
        menu_sistema_origen.set(sis_ui)
        cmd_actualizar_lineas_origen(sis_ui)
        menu_linea_origen.set(linea)
        actualizar_estaciones_origen(linea)
        menu_estacion_origen.set(estacion)
    elif rol == "destino":
        menu_sistema_destino.set(sis_ui)
        cmd_actualizar_lineas_destino(sis_ui)
        menu_linea_destino.set(linea)
        actualizar_estaciones_destino(linea)
        menu_estacion_destino.set(estacion)
    elif rol == "bloquear":
        nodo = (estacion, codigo_sistema.upper(), linea)
        if nodo not in estaciones_bloqueadas_lista:
            estaciones_bloqueadas_lista.append(nodo)
            _sincronizar_bloqueos_ui()


# --- BUSCADOR RAPIDO UNIVERSAL DE ESTACIONES Y LUGARES FAMOSOS (POIs) ---

def _actualizar_sugerencias_busqueda(_event=None):
    for w in frame_sugerencias.winfo_children():
        w.destroy()

    consulta = normalizar(entry_busqueda.get())
    if len(consulta) < 2:
        frame_sugerencias.pack_forget()
        return

    palabras = consulta.split()

    # 1) Buscar en Puntos de Interés famosos de la CDMX (Aeropuerto, Ángel, Estadio Azteca, etc.)
    pois_hit = []
    for texto_poi, poi in catalogo_pois:
        if all(pal in texto_poi for pal in palabras):
            prio = 0 if normalizar(poi["nombre"]).startswith(consulta) else 1
            pois_hit.append((prio, poi))
    pois_hit.sort(key=lambda x: (x[0], x[1]["nombre"]))
    top_pois = [p for _, p in pois_hit[:4]]

    # 2) Buscar en estaciones de los 8 sistemas
    coincidencias = []
    for norm_est, est, sis_ui, cod_sis, lin in catalogo_estaciones:
        if all(pal in norm_est for pal in palabras):
            prioridad_match = 0 if norm_est.startswith(consulta) else 1
            coincidencias.append((prioridad_match, len(norm_est), est, sis_ui, cod_sis, lin))

    coincidencias.sort(key=lambda x: (x[0], x[1], x[2]))
    cupo_est = max(2, 6 - len(top_pois))
    top_est = coincidencias[:cupo_est]

    if not top_pois and not top_est:
        frame_sugerencias.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkLabel(
            frame_sugerencias,
            text="Sin coincidencias.",
            font=("Arial", 11, "italic"),
            text_color=("gray45", "#94a3b8"),
        ).pack(anchor="w", padx=6, pady=4)
        return

    frame_sugerencias.pack(fill="x", padx=12, pady=(0, 8))

    # Renderizar POIs encontrados primero con etiqueta de lugar
    for poi in top_pois:
        cod_sis, lin, est = poi["sistema"], poi["linea"], poi["estacion"]
        fila = ctk.CTkFrame(frame_sugerencias, fg_color=("#fef3c7", "#1e293b"), corner_radius=7)
        fila.pack(fill="x", pady=2, padx=2)

        ctk.CTkLabel(fila, text="", image=obtener_logo_sistema(cod_sis, size=18)).pack(side="left", padx=(5, 3), pady=3)
        ctk.CTkLabel(fila, text="", image=obtener_escudo_linea(lin, cod_sis, width=36, height=18)).pack(side="left", padx=(0, 5), pady=3)
        ctk.CTkLabel(
            fila,
            text=f"📍 {poi['nombre']}\n    → {est}",
            font=("Arial", 10, "bold"),
            anchor="w",
            justify="left",
        ).pack(side="left", fill="x", expand=True, pady=2)

        ctk.CTkButton(
            fila, text="A", width=26, height=22, font=("Arial", 10, "bold"),
            fg_color="#16a34a", hover_color="#15803d",
            command=lambda e=est, s=cod_sis, l=lin: _aplicar_sugerencia("origen", e, s, l),
        ).pack(side="right", padx=(2, 4), pady=3)
        ctk.CTkButton(
            fila, text="B", width=26, height=22, font=("Arial", 10, "bold"),
            fg_color="#dc2626", hover_color="#b91c1c",
            command=lambda e=est, s=cod_sis, l=lin: _aplicar_sugerencia("destino", e, s, l),
        ).pack(side="right", padx=2, pady=3)

    for _, _, est, sis_ui, cod_sis, lin in top_est:
        fila = ctk.CTkFrame(frame_sugerencias, fg_color=STEP_BG, corner_radius=7)
        fila.pack(fill="x", pady=2, padx=2)

        ctk.CTkLabel(fila, text="", image=obtener_logo_sistema(cod_sis, size=18)).pack(side="left", padx=(5, 3), pady=3)
        ctk.CTkLabel(fila, text="", image=obtener_escudo_linea(lin, cod_sis, width=36, height=18)).pack(side="left", padx=(0, 5), pady=3)
        ctk.CTkLabel(fila, text=est, font=("Arial", 11, "bold"), anchor="w").pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            fila,
            text="A",
            width=26,
            height=22,
            font=("Arial", 10, "bold"),
            fg_color="#16a34a",
            hover_color="#15803d",
            command=lambda e=est, s=cod_sis, l=lin: _aplicar_sugerencia("origen", e, s, l),
        ).pack(side="right", padx=(2, 4), pady=3)

        ctk.CTkButton(
            fila,
            text="B",
            width=26,
            height=22,
            font=("Arial", 10, "bold"),
            fg_color="#dc2626",
            hover_color="#b91c1c",
            command=lambda e=est, s=cod_sis, l=lin: _aplicar_sugerencia("destino", e, s, l),
        ).pack(side="right", padx=2, pady=3)


def _aplicar_sugerencia(rol: str, estacion: str, codigo_sis: str, linea: str):
    seleccionar_en_panel(rol, estacion, codigo_sis, linea)
    entry_busqueda.delete(0, "end")
    frame_sugerencias.pack_forget()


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
    _actualizar_emblemas_selector(ico_sis_origen, ico_lin_origen, sis, linea_seleccionada)


def actualizar_estaciones_destino(linea_seleccionada):
    sis = menu_sistema_destino.get()
    estaciones = list(dict.fromkeys(red_completa[sis].get(linea_seleccionada, [])))
    if not estaciones:
        return
    menu_estacion_destino.configure(values=estaciones)
    menu_estacion_destino.set(estaciones[0])
    _actualizar_emblemas_selector(ico_sis_destino, ico_lin_destino, sis, linea_seleccionada)


def actualizar_estaciones_bloqueo(linea_seleccionada):
    sis = menu_sistema_bloqueo.get()
    estaciones = list(dict.fromkeys(red_completa[sis].get(linea_seleccionada, [])))
    if not estaciones:
        return
    menu_estacion_bloqueo_ini.configure(values=estaciones)
    menu_estacion_bloqueo_ini.set(estaciones[0])
    menu_estacion_bloqueo_fin.configure(values=estaciones)
    menu_estacion_bloqueo_fin.set(estaciones[0])
    _actualizar_emblemas_selector(ico_sis_bloqueo, ico_lin_bloqueo, sis, linea_seleccionada)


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


def _sistemas_excluidos_activos():
    return {cod for cod, var in vars_sistemas_permitidos.items() if not var.get()}


def _preset_sistemas(solo_metro: bool = False):
    for cod, var in vars_sistemas_permitidos.items():
        var.set(cod == "METRO" if solo_metro else True)


def reiniciar_todo():
    global ultima_ruta_info
    ultima_ruta_info = None
    limpiar_bloqueos()
    _preset_sistemas(solo_metro=False)
    var_caminatas_cortas.set(False)
    entry_busqueda.delete(0, "end")
    frame_sugerencias.pack_forget()
    _mostrar_mensaje_itinerario(
        "Elige tu origen y destino (en los menús, buscando un lugar/estación o haciendo clic en el mapa) y presiona 'Encontrar Ruta'.",
        "info",
    )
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

def _formatear_mxn(valor: float) -> str:
    if abs(valor - round(valor)) < 0.005:
        return f"${int(round(valor))} MXN"
    return f"${valor:.2f} MXN"


def _renderizar_favoritos():
    for w in frame_lista_favoritos.winfo_children():
        w.destroy()
    favs = cargar_favoritos()
    if not favs:
        ctk.CTkLabel(
            frame_lista_favoritos,
            text="Aún no tienes rutas guardadas. Usa '★ Guardar' arriba.",
            font=("Arial", 11, "italic"),
            text_color=("gray45", "#94a3b8"),
        ).pack(anchor="w", padx=4, pady=4)
        return

    for fav in favs[:8]:
        fila = ctk.CTkFrame(frame_lista_favoritos, fg_color=STEP_BG, corner_radius=8)
        fila.pack(fill="x", pady=2, padx=2)

        nombre = fav.get("nombre", "Favorito")
        subtxt = f"{fav.get('origen_estacion', '')} → {fav.get('destino_estacion', '')} ({fav.get('prioridad', 'Rápida')})"

        btn_cargar = ctk.CTkButton(
            fila,
            text=f"★  {nombre}",
            anchor="w",
            height=28,
            font=("Arial", 11, "bold"),
            fg_color="transparent",
            hover_color=("#e2e8f0", "#1e293b"),
            text_color=MENU_TEXT,
            command=lambda f=fav: _cargar_y_buscar_favorito(f),
        )
        btn_cargar.pack(side="left", fill="x", expand=True, padx=(4, 2), pady=2)

        ctk.CTkButton(
            fila,
            text="✕",
            width=26,
            height=24,
            font=("Arial", 10, "bold"),
            fg_color="transparent",
            hover_color=("#fee2e2", "#3b151a"),
            text_color=("#b91c1c", "#f87171"),
            command=lambda n=nombre: _borrar_favorito(n),
        ).pack(side="right", padx=(2, 4), pady=2)

        ctk.CTkLabel(
            frame_lista_favoritos,
            text=f"    {subtxt}",
            font=("Arial", 10),
            text_color=("gray45", "#64748b"),
        ).pack(anchor="w", padx=6, pady=(0, 3))


def _guardar_ruta_actual_como_favorito():
    orig_est = menu_estacion_origen.get()
    dest_est = menu_estacion_destino.get()
    if not orig_est or not dest_est:
        return
    dialogo = ctk.CTkInputDialog(
        text=f"Nombre para esta ruta favorita:\n({orig_est} → {dest_est})",
        title="Guardar ruta favorita",
    )
    nombre = dialogo.get_input()
    if nombre is None:
        return
    agregar_favorito(
        nombre=nombre.strip() or f"{orig_est} → {dest_est}",
        origen_sistema=SISTEMA_A_CODIGO[menu_sistema_origen.get()],
        origen_linea=menu_linea_origen.get(),
        origen_estacion=orig_est,
        destino_sistema=SISTEMA_A_CODIGO[menu_sistema_destino.get()],
        destino_linea=menu_linea_destino.get(),
        destino_estacion=dest_est,
        prioridad=seg_prioridad.get(),
    )
    _renderizar_favoritos()


def _cargar_y_buscar_favorito(fav: dict):
    seleccionar_en_panel("origen", fav["origen_estacion"], fav["origen_sistema"], fav["origen_linea"])
    seleccionar_en_panel("destino", fav["destino_estacion"], fav["destino_sistema"], fav["destino_linea"])
    if fav.get("prioridad") in ("Rápida", "Equilibrada", "Barata"):
        seg_prioridad.set(fav["prioridad"])
    buscar_ruta_gui()


def _borrar_favorito(nombre: str):
    eliminar_favorito(nombre)
    _renderizar_favoritos()


def abrir_ventana_contacto():
    """Muestra la tarjeta de información del proyecto y redes de contacto del creador."""
    modal = ctk.CTkToplevel(ventana)
    modal.title("Acerca de — MI Router CDMX")
    modal.geometry("430x360")
    modal.resizable(False, False)
    modal.configure(fg_color=APP_BG)
    modal.transient(ventana)
    modal.grab_set()

    # Franja MI superior
    franja = ctk.CTkFrame(modal, height=5, corner_radius=0, fg_color="transparent")
    franja.pack(fill="x")
    for idx_c, col_hex in enumerate([MI_MAGENTA, MI_METRO_NARANJA, MI_METROBUS_ROJO, MI_OLIVO, MI_TROLE_AZUL, MI_CABLE_TURQUESA]):
        franja.grid_columnconfigure(idx_c, weight=1)
        ctk.CTkFrame(franja, height=5, corner_radius=0, fg_color=col_hex).grid(row=0, column=idx_c, sticky="ew")

    card = ctk.CTkFrame(modal, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=14)
    card.pack(fill="both", expand=True, padx=16, pady=16)

    nombre_creador = info_creador.get("nombre", "Fernando Hernández Juárez")
    rol_creador = info_creador.get("rol", "Creador y Desarrollador")
    url_linkedin = info_creador.get("linkedin", "")
    url_github = info_creador.get("github", "https://github.com/Fernandohj/Mexico-City-Transit-Optimizer")
    correo = info_creador.get("email", "")

    ctk.CTkLabel(
        card,
        text="MI Router CDMX · v2.4",
        font=("Arial", 18, "bold"),
        text_color=(MI_MAGENTA, "#ff5ca8"),
    ).pack(pady=(16, 2))

    ctk.CTkLabel(
        card,
        text=f"Desarrollado por {nombre_creador}",
        font=("Arial", 13, "bold"),
    ).pack(pady=(2, 0))

    ctk.CTkLabel(
        card,
        text=f"{rol_creador}\nOptimizador multimodal CDMX con datos abiertos GTFS.",
        font=("Arial", 11),
        text_color=("gray40", "#94a3b8"),
        justify="center",
    ).pack(pady=(2, 14))

    if url_linkedin:
        ctk.CTkButton(
            card,
            text="in   Conectar en LinkedIn",
            height=36,
            font=("Arial", 13, "bold"),
            fg_color="#0A66C2",
            hover_color="#004182",
            text_color="#ffffff",
            command=lambda: webbrowser.open(url_linkedin),
        ).pack(fill="x", padx=24, pady=4)

    if url_github:
        ctk.CTkButton(
            card,
            text="</>  Ver repositorio en GitHub",
            height=36,
            font=("Arial", 13, "bold"),
            fg_color=("#24292F", "#2d3748"),
            hover_color=("#1b1f23", "#3b485e"),
            text_color="#ffffff",
            command=lambda: webbrowser.open(url_github),
        ).pack(fill="x", padx=24, pady=4)

    if correo:
        ctk.CTkButton(
            card,
            text=f"✉   {correo}",
            height=34,
            font=("Arial", 12, "bold"),
            fg_color="transparent",
            border_width=1,
            border_color=(MI_MAGENTA, "#ff5ca8"),
            text_color=(MI_MAGENTA, "#ff77b7"),
            hover_color=("#fce7f3", "#2b1224"),
            command=lambda: webbrowser.open(f"mailto:{correo}"),
        ).pack(fill="x", padx=24, pady=4)

    ctk.CTkButton(
        card,
        text="Cerrar",
        width=96,
        height=28,
        font=("Arial", 11),
        fg_color="transparent",
        border_width=1,
        border_color=CARD_BORDER,
        text_color=("gray20", "#cbd5e1"),
        command=modal.destroy,
    ).pack(pady=(12, 10))


def buscar_ruta_gui():
    global ultima_ruta_info
    ultima_ruta_info = None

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

    excluidos = _sistemas_excluidos_activos()
    if sistema_origen in excluidos or sistema_destino in excluidos:
        _actualizar_tarjetas_kpi("-- min", "-- km", "$--")
        mapa_red.mostrar_ruta(None)
        _mostrar_mensaje_itinerario(
            "Error: Desactivaste en Preferencias el sistema del origen o destino seleccionado.",
            "error",
        )
        return

    nodos_bloq, _ = _bloqueos_activos()
    if nodo_origen in nodos_bloq or nodo_destino in nodos_bloq:
        _actualizar_tarjetas_kpi("-- min", "-- km", "$--")
        mapa_red.mostrar_ruta(None)
        _mostrar_mensaje_itinerario(
            "Error: El origen o destino están dentro de una estación o rango cerrado.",
            "error",
        )
        return

    max_caminata = 350 if var_caminatas_cortas.get() else None

    try:
        grafo, indice_nombres = construir_grafo(
            estaciones_cerradas=estaciones_bloqueadas_lista,
            tramos_cerrados=None,
            rangos_cerrados=rangos_bloqueados_lista,
            sistemas_excluidos=excluidos,
            max_caminata_transbordo_m=max_caminata,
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
            _mostrar_mensaje_itinerario(
                "No se encontró ninguna ruta disponible con las restricciones y preferencias actuales.",
                "error",
            )
            return

        ultima_ruta_info = info_ruta

        if info_ruta["tiempo_min"] == 0 and info_ruta["costo_mxn"] == 0:
            _actualizar_tarjetas_kpi("0 min", "0.0 km", "$0 MXN", color_costo="#22c55e")
            mapa_red.mostrar_ruta(info_ruta, animar=False)
            _mostrar_mensaje_itinerario(
                "Ya te encuentras en el punto de destino (misma estación o correspondencia).",
                "exito",
            )
            return

        costo = info_ruta["costo_mxn"]
        color_kpi_costo = "#f59e0b" if costo > 10 else "#22c55e"
        _actualizar_tarjetas_kpi(
            tiempo=f"{info_ruta['tiempo_min']} min",
            distancia=f"{info_ruta.get('distancia_total_km', 0.0)} km",
            costo=_formatear_mxn(costo),
            color_costo=color_kpi_costo,
        )

        # Animar vehículo tipo Waze e iluminar estación por estación en el mapa
        mapa_red.mostrar_ruta(info_ruta, animar=True)
        _renderizar_tarjetas_itinerario(info_ruta, prioridad_etiqueta)

    except Exception as e:
        _actualizar_tarjetas_kpi("-- min", "-- km", "$--")
        mapa_red.mostrar_ruta(None)
        _mostrar_mensaje_itinerario(f"Error inesperado: {e}", "error")


# --- CONFIGURACION DE LA VENTANA ---

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

ventana = ctk.CTk()
ventana.title("MI Router CDMX — Movilidad Integrada")
ventana.geometry("1360x860")
ventana.minsize(1100, 720)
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

# --- ENCABEZADO SUPERIOR CON LOGOS DE LOS 4 TRANSPORTES ---
header = ctk.CTkFrame(ventana, corner_radius=0, height=60, fg_color=HEADER_BG)
header.grid(row=1, column=0, columnspan=2, sticky="ew")

ctk.CTkLabel(
    header,
    text="MI",
    font=("Arial", 16, "bold"),
    fg_color=MI_MAGENTA,
    text_color="#ffffff",
    corner_radius=8,
    width=40,
    height=32,
).pack(side="left", padx=(16, 10), pady=10)

ctk.CTkLabel(header, text="Router CDMX", font=("Arial", 20, "bold")).pack(side="left", padx=(0, 12), pady=10)

# Logos de los 8 sistemas integrados desde el GTFS oficial de la CDMX
for cod_sis in ("METRO", "METROBUS", "TROLEBUS", "CABLEBUS", "TREN_LIGERO", "SUBURBANO", "INTERURBANO", "PUMABUS"):
    ctk.CTkLabel(header, text="", image=obtener_logo_sistema(cod_sis, size=24)).pack(side="left", padx=3, pady=10)

ctk.CTkLabel(
    header,
    text="8 sistemas integrados (GTFS CDMX)",
    font=("Arial", 11, "bold"),
    text_color=("gray35", "#94a3b8"),
).pack(side="left", padx=(8, 0), pady=10)

menu_tema = ctk.CTkSegmentedButton(
    header,
    values=["Oscuro", "Claro", "Sistema"],
    command=cambiar_tema,
    selected_color=MI_MAGENTA,
    selected_hover_color=MI_MAGENTA_HOVER,
    width=200,
)
menu_tema.set("Oscuro")
menu_tema.pack(side="right", padx=(6, 16), pady=10)

ctk.CTkButton(
    header,
    text="Contacto / Redes",
    command=abrir_ventana_contacto,
    width=128,
    height=30,
    font=("Arial", 11, "bold"),
    fg_color="transparent",
    border_width=1,
    border_color=(MI_MAGENTA, "#ff5ca8"),
    text_color=(MI_MAGENTA, "#ff77b7"),
    hover_color=("#fce7f3", "#2b1224"),
).pack(side="right", padx=6, pady=10)

# --- PANEL IZQUIERDO (CONTROLES Y TARJETAS DE ITINERARIO) ---
panel_izq = ctk.CTkScrollableFrame(ventana, width=465, corner_radius=0, fg_color="transparent")
panel_izq.grid(row=2, column=0, sticky="nsew", padx=(10, 6), pady=8)

# 1) Tarjeta Planificar Viaje + Buscador Rápido
card_viaje = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_viaje.pack(fill="x", padx=4, pady=(2, 8))

hdr_viaje = ctk.CTkFrame(card_viaje, fg_color="transparent")
hdr_viaje.pack(fill="x", padx=12, pady=(10, 6))

ctk.CTkLabel(hdr_viaje, text="Planificar Viaje", font=("Arial", 14, "bold")).pack(side="left")
ctk.CTkButton(
    hdr_viaje,
    text="★ Guardar",
    command=_guardar_ruta_actual_como_favorito,
    width=82,
    height=26,
    font=("Arial", 11, "bold"),
    fg_color="transparent",
    border_width=1,
    border_color=("#d97706", "#f59e0b"),
    text_color=("#b45309", "#fbbf24"),
    hover_color=("#fef3c7", "#33260b"),
).pack(side="right", padx=(6, 0))
ctk.CTkButton(
    hdr_viaje,
    text="⇄ Intercambiar",
    command=intercambiar_origen_destino,
    width=104,
    height=26,
    font=("Arial", 11, "bold"),
    fg_color="transparent",
    border_width=1,
    border_color=(MI_MAGENTA, "#ff5ca8"),
    text_color=(MI_MAGENTA, "#ff77b7"),
    hover_color=("#fce7f3", "#2b1224"),
).pack(side="right")

# Buscador rápido universal (estaciones y lugares famosos de CDMX)
entry_busqueda = ctk.CTkEntry(
    card_viaje,
    placeholder_text="Buscar estación o lugar (ej. Aeropuerto, Ángel, UNAM, Azteca)...",
    height=32,
    font=("Arial", 12),
    fg_color=STEP_BG,
    border_color=CARD_BORDER,
)
entry_busqueda.pack(fill="x", padx=12, pady=(0, 6))
entry_busqueda.bind("<KeyRelease>", _actualizar_sugerencias_busqueda)

frame_sugerencias = ctk.CTkFrame(card_viaje, fg_color="transparent")

# Origen (A)
fila_lbl_o = ctk.CTkFrame(card_viaje, fg_color="transparent")
fila_lbl_o.pack(fill="x", padx=12, pady=(4, 2))
ctk.CTkLabel(fila_lbl_o, text="● Origen (A)", font=("Arial", 12, "bold"), text_color="#22c55e").pack(side="left")
ico_lin_origen = ctk.CTkLabel(fila_lbl_o, text="", image=obtener_escudo_linea("L1", "METRO", width=44, height=22))
ico_lin_origen.pack(side="right")
ico_sis_origen = ctk.CTkLabel(fila_lbl_o, text="", image=obtener_logo_sistema("METRO", size=22))
ico_sis_origen.pack(side="right", padx=(0, 5))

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

# Destino (B)
fila_lbl_d = ctk.CTkFrame(card_viaje, fg_color="transparent")
fila_lbl_d.pack(fill="x", padx=12, pady=(2, 2))
ctk.CTkLabel(fila_lbl_d, text="● Destino (B)", font=("Arial", 12, "bold"), text_color="#ef4444").pack(side="left")
ico_lin_destino = ctk.CTkLabel(fila_lbl_d, text="", image=obtener_escudo_linea("L3", "METRO", width=44, height=22))
ico_lin_destino.pack(side="right")
ico_sis_destino = ctk.CTkLabel(fila_lbl_d, text="", image=obtener_logo_sistema("METRO", size=22))
ico_sis_destino.pack(side="right", padx=(0, 5))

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

# 2) Tarjeta Resumen KPI + Itinerario Visual con Escudos
card_res = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_res.pack(fill="x", padx=4, pady=(0, 8))

kpi_row = ctk.CTkFrame(card_res, fg_color="transparent")
kpi_row.pack(fill="x", padx=10, pady=(10, 6))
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

frame_itinerario = ctk.CTkFrame(card_res, fg_color="transparent")
frame_itinerario.pack(fill="x", padx=8, pady=(2, 10))
_mostrar_mensaje_itinerario(
    "Elige tu origen y destino (en los menús, con el buscador rápido o haciendo clic en el mapa) y presiona 'Encontrar Ruta'.",
    "info",
)

# 3) Tarjeta Bloqueos (estación individual o rango)
card_bloq = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_bloq.pack(fill="x", padx=4, pady=(0, 6))

fila_hdr_b = ctk.CTkFrame(card_bloq, fg_color="transparent")
fila_hdr_b.pack(fill="x", padx=12, pady=(10, 4))
ctk.CTkLabel(fila_hdr_b, text="Cierres (Estación o Rango)", font=("Arial", 13, "bold")).pack(side="left")
ico_lin_bloqueo = ctk.CTkLabel(fila_hdr_b, text="", image=obtener_escudo_linea("L1", "METRO", width=44, height=22))
ico_lin_bloqueo.pack(side="right")
ico_sis_bloqueo = ctk.CTkLabel(fila_hdr_b, text="", image=obtener_logo_sistema("METRO", size=22))
ico_sis_bloqueo.pack(side="right", padx=(0, 5))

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

# 4) Tarjeta Preferencias y Accesibilidad (evitar sistemas / caminatas largas)
card_pref = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_pref.pack(fill="x", padx=4, pady=(0, 8))

hdr_pref = ctk.CTkFrame(card_pref, fg_color="transparent")
hdr_pref.pack(fill="x", padx=12, pady=(10, 4))
ctk.CTkLabel(hdr_pref, text="Preferencias y Accesibilidad", font=("Arial", 13, "bold")).pack(side="left")

ctk.CTkButton(
    hdr_pref, text="Solo Metro", width=76, height=22, font=("Arial", 10, "bold"),
    fg_color="transparent", border_width=1, border_color=(MI_METRO_NARANJA, MI_METRO_NARANJA),
    text_color=(MI_METRO_NARANJA, "#fb923c"), hover_color=("#ffedd5", "#2d1a0d"),
    command=lambda: _preset_sistemas(solo_metro=True),
).pack(side="right", padx=(4, 0))
ctk.CTkButton(
    hdr_pref, text="Todos", width=56, height=22, font=("Arial", 10, "bold"),
    fg_color="transparent", border_width=1, border_color=CARD_BORDER,
    text_color=("gray20", "#cbd5e1"),
    command=lambda: _preset_sistemas(solo_metro=False),
).pack(side="right")

grid_sis = ctk.CTkFrame(card_pref, fg_color="transparent")
grid_sis.pack(fill="x", padx=12, pady=(2, 4))
grid_sis.grid_columnconfigure((0, 1), weight=1)

vars_sistemas_permitidos = {}
for idx_s, sis_ui in enumerate(sistemas_nombres):
    cod = SISTEMA_A_CODIGO[sis_ui]
    v = ctk.BooleanVar(value=True)
    vars_sistemas_permitidos[cod] = v
    ctk.CTkCheckBox(
        grid_sis,
        text=sis_ui,
        variable=v,
        font=("Arial", 11),
        checkbox_width=18,
        checkbox_height=18,
        fg_color=MI_MAGENTA,
        hover_color=MI_MAGENTA_HOVER,
    ).grid(row=idx_s // 2, column=idx_s % 2, sticky="w", pady=2, padx=2)

var_caminatas_cortas = ctk.BooleanVar(value=False)
ctk.CTkCheckBox(
    card_pref,
    text="Evitar caminatas largas en transbordos (≤ 350 m)",
    variable=var_caminatas_cortas,
    font=("Arial", 11, "bold"),
    fg_color=MI_CABLE_TURQUESA,
    hover_color="#0e7490",
).pack(anchor="w", padx=12, pady=(4, 10))

# 5) Tarjeta Rutas Favoritas (guardadas localmente)
card_favs = ctk.CTkFrame(panel_izq, fg_color=CARD_BG, border_width=1, border_color=CARD_BORDER, corner_radius=12)
card_favs.pack(fill="x", padx=4, pady=(0, 8))

ctk.CTkLabel(
    card_favs,
    text="★ Rutas Favoritas",
    font=("Arial", 13, "bold"),
    text_color=("#b45309", "#fbbf24"),
).pack(anchor="w", padx=12, pady=(10, 4))

frame_lista_favoritos = ctk.CTkFrame(card_favs, fg_color="transparent")
frame_lista_favoritos.pack(fill="x", padx=10, pady=(0, 10))
_renderizar_favoritos()

# Pie de crédito discreto con acceso rápido a redes del creador
footer_creador = ctk.CTkFrame(panel_izq, fg_color="transparent")
footer_creador.pack(fill="x", padx=8, pady=(2, 8))
ctk.CTkLabel(
    footer_creador,
    text=f"Creado por {info_creador.get('nombre', 'Fernando Hernández Juárez')}",
    font=("Arial", 10),
    text_color=("gray45", "#64748b"),
).pack(side="left")
ctk.CTkButton(
    footer_creador,
    text="LinkedIn / GitHub",
    command=abrir_ventana_contacto,
    width=105,
    height=22,
    font=("Arial", 10, "bold"),
    fg_color="transparent",
    hover_color=("#e2e8f0", "#1e293b"),
    text_color=(MI_MAGENTA, "#ff69b4"),
).pack(side="right")

# --- PANEL DERECHO (MAPA INTERACTIVO CDMX CON VEHICULO ANIMADO) ---
mapa_red = MapaRedCDMX(
    ventana,
    on_seleccionar_estacion=seleccionar_en_panel,
    fg_color=CARD_BG,
    border_width=1,
    border_color=CARD_BORDER,
    corner_radius=12,
)
mapa_red.grid(row=2, column=1, sticky="nsew", padx=(4, 12), pady=8)

# Inicializar todos los menús al arrancar
cmd_actualizar_lineas_origen(sistemas_nombres[0])
cmd_actualizar_lineas_destino(sistemas_nombres[0])
cmd_actualizar_lineas_bloqueo(sistemas_nombres[0])
# Preseleccionar un viaje multimodal de ejemplo listo para animar (Cablebús CB3 -> Metro L7 -> Metro L3)
menu_linea_destino.set("L3")
actualizar_estaciones_destino("L3")
menu_estacion_destino.set("Universidad")

if __name__ == "__main__":
    ventana.mainloop()

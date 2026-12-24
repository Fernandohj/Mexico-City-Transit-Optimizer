/* MI Router CDMX v3.0 — Cliente Web + Mapa Leaflet + Animación tipo Waze */

const FAV_STORAGE_KEY = "mi_router_cdmx_favoritos_v3";
const PINS_STORAGE_KEY = "mi_router_cdmx_pines_v4";
const GUIDE_STORAGE_KEY = "mi_router_cdmx_guia_oculta_v3";

const state = {
  red: null,
  prioridad: "rapida",
  modoBloqueo: "estacion", // "estacion" | "tramo"
  origenPin: null,         // {lat, lon, nombre} | null
  destinoPin: null,        // {lat, lon, nombre} | null
  estacionesCerradas: [],  // [{estacion, sistema, linea}]
  rangosCerrados: [],      // [{sistema, linea, inicio, fin, incluir_extremos}]
  sistemasVisibles: {},
  sistemasPermitidos: {},
  ultimaRuta: null,
  tema: "dark",
  // Leaflet
  map: null,
  tileLayer: null,
  layerGroups: {},
  ecobiciLayer: null,
  pinLayer: null,
  blockLayer: null,
  routeLayer: null,
  // Animación
  animRaf: null,
  animActiva: false,
};

// Logos SVG de sistemas de transporte y escudos de línea
function svgLogoSistema(sistema, size = 22) {
  const s = (sistema || "METRO").toUpperCase();
  const colors = {
    METRO: "#F26522",
    METROBUS: "#D40D0D",
    TROLEBUS: "#0077C8",
    CABLEBUS: "#4EC3E0",
    TREN_LIGERO: "#0284C7",
    SUBURBANO: "#E11D48",
    INTERURBANO: "#83332E",
    PUMABUS: "#002B5C",
    RTP: "#58A618",
    ECOBICI: "#00A651",
    WALK: "#F59E0B",
  };
  const bg = colors[s] || "#64748b";
  let inner = "";

  if (s === "METRO") {
    inner = `
      <path d="M7 20V8l5 6 5-6v12" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>
      <rect x="6" y="22.5" width="12" height="1.8" rx="0.9" fill="#fff"/>
      <rect x="6" y="25.2" width="12" height="1.8" rx="0.9" fill="#fff"/>`;
  } else if (s === "METROBUS") {
    inner = `
      <rect x="3" y="10" width="11" height="10" rx="2" fill="#fff"/>
      <rect x="16" y="10" width="10" height="10" rx="2" fill="#fff"/>
      <rect x="13.5" y="11" width="3" height="8" fill="#fca5a5"/>
      <rect x="4.8" y="12" width="7.4" height="3.8" rx="1" fill="${bg}"/>
      <rect x="17.8" y="12" width="6.5" height="3.8" rx="1" fill="${bg}"/>
      <circle cx="7" cy="21" r="2.1" fill="#fff" stroke="${bg}" stroke-width="1"/>
      <circle cx="15" cy="21" r="2.1" fill="#fff" stroke="${bg}" stroke-width="1"/>
      <circle cx="22.5" cy="21" r="2.1" fill="#fff" stroke="${bg}" stroke-width="1"/>`;
  } else if (s === "TROLEBUS") {
    inner = `
      <line x1="5" y1="5" x2="25" y2="5" stroke="#bae6fd" stroke-width="1.5"/>
      <line x1="13" y1="10" x2="9" y2="5" stroke="#fff" stroke-width="1.8"/>
      <line x1="18" y1="10" x2="14" y2="5" stroke="#fff" stroke-width="1.8"/>
      <rect x="7" y="10" width="16" height="12.5" rx="2.5" fill="#fff"/>
      <polygon points="16.5,11.5 11.5,17 15,17 13.5,21.5 18.8,15.5 15.2,15.5" fill="#facc15" stroke="${bg}" stroke-width="0.6"/>
      <rect x="8.5" y="22.5" width="3" height="2.6" rx="1" fill="#fff"/>
      <rect x="18.5" y="22.5" width="3" height="2.6" rx="1" fill="#fff"/>`;
  } else if (s === "CABLEBUS") {
    inner = `
      <line x1="4" y1="8" x2="26" y2="4.5" stroke="#fff" stroke-width="2"/>
      <circle cx="15" cy="6.2" r="2.2" fill="#fff"/>
      <line x1="15" y1="6.5" x2="15" y2="11.5" stroke="#fff" stroke-width="2"/>
      <polygon points="8.5,11.5 21.5,11.5 23.5,17.5 20.5,24.5 9.5,24.5 6.5,17.5" fill="#fff"/>
      <rect x="9.5" y="14" width="11" height="5.5" rx="1.5" fill="${bg}"/>`;
  } else if (s === "TREN_LIGERO") {
    inner = `
      <line x1="5" y1="4.2" x2="25" y2="4.2" stroke="#bae6fd" stroke-width="1.3"/>
      <polygon points="15,4.2 19.5,7 15,9.8 10.5,7" fill="none" stroke="#fff" stroke-width="1.6"/>
      <rect x="7.5" y="9.8" width="15" height="12.5" rx="3" fill="#fff"/>
      <rect x="9.5" y="11.8" width="11" height="5" rx="1.2" fill="${bg}"/>
      <circle cx="10.5" cy="19.6" r="1.5" fill="#facc15"/>
      <circle cx="19.5" cy="19.6" r="1.5" fill="#facc15"/>
      <line x1="8" y1="26" x2="11.5" y2="22.5" stroke="#fff" stroke-width="1.8"/>
      <line x1="22" y1="26" x2="18.5" y2="22.5" stroke="#fff" stroke-width="1.8"/>`;
  } else if (s === "SUBURBANO") {
    inner = `
      <polygon points="4,9.5 19.5,9.5 26,16.5 25,21 4,21" fill="#fff"/>
      <polygon points="16.5,11.5 19.8,11.5 23.2,15.5 16.5,15.5" fill="${bg}"/>
      <rect x="6" y="11.5" width="8.5" height="4" rx="1" fill="${bg}"/>
      <line x1="4.5" y1="18" x2="25" y2="18" stroke="${bg}" stroke-width="1.8"/>
      <line x1="4" y1="24" x2="26" y2="24" stroke="#fecdd3" stroke-width="1.8"/>`;
  } else if (s === "INTERURBANO") {
    inner = `
      <polygon points="15,4.5 22.5,10.5 23,22 7,22 7.5,10.5" fill="#fff"/>
      <polygon points="15,7.2 20,11.8 20,14.8 10,14.8 10,11.8" fill="${bg}"/>
      <rect x="7.5" y="16.2" width="15" height="2" fill="#D4AF37"/>
      <line x1="5.5" y1="25.5" x2="11" y2="22.5" stroke="#D4AF37" stroke-width="1.8"/>
      <line x1="24.5" y1="25.5" x2="19" y2="22.5" stroke="#D4AF37" stroke-width="1.8"/>`;
  } else if (s === "PUMABUS") {
    inner = `
      <polygon points="6.5,5.5 11.8,9 18.2,9 23.5,5.5 24.5,13.5 22.8,20 18,25 12,25 7.2,20 5.5,13.5" fill="#D4AF37" stroke="#fde047" stroke-width="0.9"/>
      <polygon points="7.5,7.5 10.5,9.8 7.2,11.5" fill="${bg}"/>
      <polygon points="22.5,7.5 19.5,9.8 22.8,11.5" fill="${bg}"/>
      <polygon points="9,13.3 13.4,14.6 11.8,16.4 9.4,15" fill="${bg}"/>
      <polygon points="21,13.3 16.6,14.6 18.2,16.4 20.6,15" fill="${bg}"/>
      <polygon points="12.6,17.8 17.4,17.8 15,20.5" fill="${bg}"/>
      <path d="M15 20.2v2.2m0-0.2l-3.2 1.2m3.2-1.2l3.2 1.2" stroke="${bg}" stroke-width="1.4" stroke-linecap="round"/>`;
  } else if (s === "RTP") {
    inner = `
      <rect x="6" y="7.5" width="18" height="14.5" rx="3" fill="#fff"/>
      <rect x="8.2" y="9.8" width="13.6" height="5.4" rx="1.2" fill="${bg}"/>
      <line x1="7.5" y1="17.2" x2="22.5" y2="17.2" stroke="${bg}" stroke-width="1.3"/>
      <circle cx="10.2" cy="19.6" r="1.4" fill="${bg}"/>
      <circle cx="19.8" cy="19.6" r="1.4" fill="${bg}"/>
      <rect x="8.2" y="22.2" width="3.2" height="2.4" rx="1" fill="#fff"/>
      <rect x="18.6" y="22.2" width="3.2" height="2.4" rx="1" fill="#fff"/>`;
  } else if (s === "ECOBICI") {
    inner = `
      <circle cx="9.2" cy="19.5" r="3.7" fill="none" stroke="#fff" stroke-width="2"/>
      <circle cx="20.8" cy="19.5" r="3.7" fill="none" stroke="#fff" stroke-width="2"/>
      <path d="M9.2 19.5l4.3-7.2h5.2l2.1 7.2M13.5 12.3l2.2 7.2h-6.5M18.7 12.3l1-3h2.2M11.6 10.5h3.2" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>`;
  } else {
    inner = `
      <circle cx="15" cy="7.5" r="2.6" fill="#fff"/>
      <path d="M15 10.5v7.5m0-5.5l-4.8 3.5m4.8-3.5l5 2.5m-5 2.5l-4 7m4-7l4.2 7" stroke="#fff" stroke-width="2.3" stroke-linecap="round"/>`;
  }

  return `<svg width="${size}" height="${size}" viewBox="0 0 30 30" style="flex-shrink:0;display:inline-block;vertical-align:middle">
    <rect x="0.5" y="0.5" width="29" height="29" rx="7" fill="${bg}"/>
    ${inner}
  </svg>`;
}

function textoContraste(hex) {
  const h = (hex || "#888888").replace("#", "");
  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);
  return 0.299 * r + 0.587 * g + 0.114 * b > 175 ? "#111827" : "#ffffff";
}

function htmlEscudoLinea(linea, color) {
  const c = color || state.red?.colores_lineas?.[linea] || "#64748b";
  const fg = textoContraste(c);
  const et = linea.replace("_Norte", "N").replace("_Sur", "S").replace("_Tlalpexco", "T");
  const cls = linea === "LB" ? "line-shield lb" : "line-shield";
  return `<span class="${cls}" style="background:${c};color:${fg}"><span>${et}</span></span>`;
}

function formatearMxn(valor) {
  if (Math.abs(valor - Math.round(valor)) < 0.005) return `$${Math.round(valor)} MXN`;
  return `$${valor.toFixed(2)} MXN`;
}

function nombreSistemaBonito(cod) {
  if ((cod || "").toUpperCase() === "ECOBICI") return "Ecobici";
  const found = state.red?.sistemas?.find((s) => s.codigo === cod);
  return found ? found.nombre : cod;
}

// Inicialización y renderizado del mapa Leaflet
function initMap() {
  state.map = L.map("map", {
    center: [19.405, -99.145],
    zoom: 12,
    zoomControl: true,
    preferCanvas: true,
  });

  aplicarTileMapa();
  state.ecobiciLayer = L.layerGroup();
  state.pinLayer = L.layerGroup().addTo(state.map);
  state.blockLayer = L.layerGroup().addTo(state.map);
  state.routeLayer = L.layerGroup().addTo(state.map);

  state.map.on("click", (e) => {
    abrirPopupMapaLibre(e.latlng.lat, e.latlng.lng);
  });
}

function aplicarTileMapa() {
  if (state.tileLayer) return;
  state.tileLayer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> · Datos SEMOVI GTFS',
    maxZoom: 19,
  }).addTo(state.map);
}

function construirCapaRtp(hayRuta) {
  const lg = L.layerGroup();
  const lineasRtp = state.red.lineas.RTP || {};
  const dirigidas = state.red.rutas_dirigidas_rtp || {};
  const meta = state.red.metadatos_rtp || {};
  const opacidad = hayRuta ? 0.16 : 0.65;

  Object.keys(lineasRtp).forEach((lineaId) => {
    const color = state.red.colores_lineas[lineaId] || "#58A618";
    const info = meta[lineaId];
    const tip = info ? `${lineaId} · ${info.nombre_largo} ($${info.tarifa} MXN)` : lineaId;
    const sent = dirigidas[lineaId];
    const secuencias = sent ? [sent.ida || [], sent.vuelta || []] : [lineasRtp[lineaId]];
    secuencias.forEach((seq) => {
      const pts = seq.map((e) => state.red.coordenadas?.[lineaId]?.[e]).filter(Boolean);
      if (pts.length >= 2) {
        L.polyline(pts, { color, weight: 1.7, opacity: opacidad })
          .bindTooltip(tip, { sticky: true })
          .addTo(lg);
      }
    });
  });
  return lg;
}

function dibujarRedBase() {
  Object.values(state.layerGroups).forEach((lg) => state.map.removeLayer(lg));
  state.layerGroups = {};

  const orden = ["PUMABUS", "TROLEBUS", "METROBUS", "CABLEBUS", "TREN_LIGERO", "SUBURBANO", "INTERURBANO", "METRO"];
  const hayRuta = Boolean(state.ultimaRuta);

  // Capa RTP ligera: solo se construye si el usuario activó el checkbox de RTP
  if (state.sistemasVisibles.RTP) {
    const lgRtp = construirCapaRtp(hayRuta);
    state.layerGroups.RTP = lgRtp;
    lgRtp.addTo(state.map);
  }

  orden.forEach((sis) => {
    const lg = L.layerGroup();
    const lineasDict = state.red.lineas[sis] || {};
    const opacidadBase = hayRuta
      ? 0.22
      : sis === "TROLEBUS" || sis === "PUMABUS"
      ? 0.55
      : 0.9;
    const peso = ["METRO", "TREN_LIGERO", "SUBURBANO", "INTERURBANO"].includes(sis)
      ? 3.6
      : sis === "CABLEBUS"
      ? 3.0
      : sis === "METROBUS"
      ? 2.4
      : 1.8;

    Object.entries(lineasDict).forEach(([lineaId, estaciones]) => {
      const color = state.red.colores_lineas[lineaId] || "#888888";
      const latlngs = [];
      const vistas = new Set();

      estaciones.forEach((est) => {
        const c = state.red.coordenadas?.[lineaId]?.[est];
        if (!c) return;
        latlngs.push(c);
        if (!vistas.has(est)) {
          vistas.add(est);
          const radio = ["METRO", "CABLEBUS", "TREN_LIGERO", "SUBURBANO", "INTERURBANO"].includes(sis) ? 4.2 : 2.8;
          const marker = L.circleMarker(c, {
            radius: radio,
            color: color,
            weight: 1.5,
            fillColor: state.tema === "dark" ? "#0c111d" : "#ffffff",
            fillOpacity: hayRuta ? 0.35 : 0.95,
            opacity: opacidadBase,
          });
          marker.bindTooltip(`${est} (${lineaId})`, { direction: "top", offset: [0, -5] });
          marker.on("click", (ev) => {
            L.DomEvent.stopPropagation(ev);
            abrirPopupEstacion(c, est, sis, lineaId);
          });
          marker.addTo(lg);
        }
      });

      if (latlngs.length >= 2) {
        L.polyline(latlngs, {
          color: color,
          weight: peso,
          opacity: opacidadBase,
          dashArray: sis === "CABLEBUS" ? "8, 6" : null,
        }).addTo(lg);
      }
    });

    state.layerGroups[sis] = lg;
    if (state.sistemasVisibles[sis]) lg.addTo(state.map);
  });

  dibujarBloqueosEnMapa();
  dibujarPinesEnMapa();
}

function dentroDeZonaCDMX(lat, lon) {
  return lat >= 18.8 && lat <= 20.1 && lon >= -100.2 && lon <= -98.4;
}

function abrirPopupMapaLibre(lat, lon) {
  if (!dentroDeZonaCDMX(lat, lon)) {
    return;
  }
  const latR = Number(lat.toFixed(5));
  const lonR = Number(lon.toFixed(5));
  const cont = document.createElement("div");
  cont.innerHTML = `
    <div class="map-popup-title">Punto en el mapa <span style="opacity:0.7">(${latR}, ${lonR})</span></div>
    <div class="map-popup-btns">
      <button data-act="pin-origen" style="background:#16a34a">Fijar pin como Origen (A)</button>
      <button data-act="pin-destino" style="background:#dc2626">Fijar pin como Destino (B)</button>
      <button data-act="guardar-pin" style="background:#0284c7">Guardar pin (Casa / Trabajo / ...)</button>
    </div>`;

  const popup = L.popup().setLatLng([latR, lonR]).setContent(cont).openOn(state.map);
  cont.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const act = btn.dataset.act;
      if (act === "pin-origen") {
        fijarPinActivo("origen", { lat: latR, lon: lonR, nombre: "Pin en mapa" });
      } else if (act === "pin-destino") {
        fijarPinActivo("destino", { lat: latR, lon: lonR, nombre: "Pin en mapa" });
      } else if (act === "guardar-pin") {
        guardarPinLocal(latR, lonR, "Casa");
      }
      state.map.closePopup(popup);
    });
  });
}

function abrirPopupEstacion(coord, estacion, sistema, linea) {
  const cont = document.createElement("div");
  cont.innerHTML = `
    <div class="map-popup-title">${estacion} <span style="opacity:0.7">(${linea})</span></div>
    <div class="map-popup-btns">
      <button data-act="origen" style="background:#16a34a">Fijar como Origen (A)</button>
      <button data-act="destino" style="background:#dc2626">Fijar como Destino (B)</button>
      <button data-act="bloquear" style="background:#7f1d1d">Bloquear esta estación</button>
    </div>`;

  const popup = L.popup().setLatLng(coord).setContent(cont).openOn(state.map);
  cont.querySelectorAll("button").forEach((btn) => {
    btn.addEventListener("click", () => {
      const act = btn.dataset.act;
      if (act === "origen") seleccionarEstacion("origen", sistema, linea, estacion);
      if (act === "destino") seleccionarEstacion("destino", sistema, linea, estacion);
      if (act === "bloquear") {
        agregarBloqueoIndividual(estacion, sistema, linea);
      }
      state.map.closePopup(popup);
    });
  });
}

function dibujarBloqueosEnMapa() {
  state.blockLayer.clearLayers();

  // Estaciones individuales cerradas
  state.estacionesCerradas.forEach((n) => {
    const c = state.red.coordenadas?.[n.linea]?.[n.estacion];
    if (!c) return;
    L.marker(c, {
      icon: L.divIcon({ className: "", html: `<div class="pin-marker pin-x">✕</div>`, iconSize: [22, 22], iconAnchor: [11, 11] }),
    })
      .bindTooltip(`[CERRADA] ${n.estacion} (${n.linea})`)
      .addTo(state.blockLayer);
  });

  // Rangos cerrados
  state.rangosCerrados.forEach((r) => {
    const ests = state.red.lineas?.[r.sistema]?.[r.linea] || [];
    const i1 = ests.indexOf(r.inicio);
    const i2 = ests.indexOf(r.fin);
    if (i1 < 0 || i2 < 0) return;
    const a = Math.min(i1, i2);
    const b = Math.max(i1, i2);
    const slice = ests.slice(a, b + 1);
    const pts = slice.map((e) => state.red.coordenadas?.[r.linea]?.[e]).filter(Boolean);
    if (pts.length >= 2) {
      L.polyline(pts, { color: "#ef4444", weight: 5, dashArray: "6, 6", opacity: 0.95 }).addTo(state.blockLayer);
    }
    const cerradasEnRango = r.incluir_extremos ? slice : slice.slice(1, -1);
    cerradasEnRango.forEach((e) => {
      const c = state.red.coordenadas?.[r.linea]?.[e];
      if (!c) return;
      L.marker(c, {
        icon: L.divIcon({ className: "", html: `<div class="pin-marker pin-x">✕</div>`, iconSize: [22, 22], iconAnchor: [11, 11] }),
      })
        .bindTooltip(`[RANGO CERRADO] ${e} (${r.linea})`)
        .addTo(state.blockLayer);
    });
  });
}

function centrarRedCDMX() {
  state.map.setView([19.405, -99.145], 12, { animate: true });
}

function enfocarRutaActual() {
  if (!state.ultimaRuta?.camino_detallado?.length) {
    centrarRedCDMX();
    return;
  }
  const pts = [];
  state.ultimaRuta.camino_detallado.forEach((p) => {
    if (Array.isArray(p.traza) && p.traza.length >= 2) {
      p.traza.forEach((c) => pts.push(c));
    } else if (p.coord) {
      pts.push(p.coord);
    }
  });
  if (pts.length === 1) {
    state.map.setView(pts[0], 15, { animate: true });
  } else if (pts.length > 1) {
    state.map.fitBounds(L.latLngBounds(pts), { padding: [60, 60], maxZoom: 15 });
  }
}

function obtenerTrazaTramo(p1, p2) {
  if (Array.isArray(p2.traza) && p2.traza.length >= 2) {
    return p2.traza;
  }
  return [p1.coord, p2.coord];
}

function interpolarPolilinea(puntos, t) {
  if (!puntos || puntos.length < 2) {
    const p = puntos?.[0] || [19.4326, -99.1332];
    return { pos: p, subPuntos: [p] };
  }
  if (t <= 0) return { pos: puntos[0], subPuntos: [puntos[0]] };
  if (t >= 1) return { pos: puntos[puntos.length - 1], subPuntos: puntos };

  const dists = [0];
  let total = 0;
  for (let i = 1; i < puntos.length; i++) {
    const dLat = puntos[i][0] - puntos[i - 1][0];
    const dLon = puntos[i][1] - puntos[i - 1][1];
    total += Math.hypot(dLat, dLon);
    dists.push(total);
  }
  if (total <= 1e-12) {
    return { pos: puntos[puntos.length - 1], subPuntos: [puntos[0], puntos[puntos.length - 1]] };
  }

  const objetivo = total * t;
  const subPuntos = [puntos[0]];
  for (let i = 1; i < puntos.length; i++) {
    if (dists[i] < objetivo) {
      subPuntos.push(puntos[i]);
    } else {
      const segLen = dists[i] - dists[i - 1];
      const frac = segLen > 0 ? (objetivo - dists[i - 1]) / segLen : 0;
      const lat = puntos[i - 1][0] + (puntos[i][0] - puntos[i - 1][0]) * frac;
      const lon = puntos[i - 1][1] + (puntos[i][1] - puntos[i - 1][1]) * frac;
      const pos = [lat, lon];
      subPuntos.push(pos);
      return { pos, subPuntos };
    }
  }
  return { pos: puntos[puntos.length - 1], subPuntos: puntos };
}

// Animación de recorrido estación por estación sobre Leaflet
function detenerAnimacion() {
  if (state.animRaf) {
    cancelAnimationFrame(state.animRaf);
    state.animRaf = null;
  }
  state.animActiva = false;
}

function mostrarRutaEnMapa(infoRuta, animar = true) {
  detenerAnimacion();
  state.routeLayer.clearLayers();
  dibujarRedBase();

  const hud = document.getElementById("route-hud");
  if (!infoRuta || !infoRuta.camino_detallado?.length) {
    hud.classList.add("hidden");
    return;
  }

  const pasos = infoRuta.camino_detallado.filter((p) => p.coord);
  if (!pasos.length) return;

  enfocarRutaActual();

  // 1) Guía tenue de la ruta completa
  for (let i = 0; i < pasos.length - 1; i++) {
    const p1 = pasos[i];
    const p2 = pasos[i + 1];
    const traza = obtenerTrazaTramo(p1, p2);
    L.polyline(traza, {
      color: p2.es_transbordo ? "#fbbf24" : p2.color,
      weight: p2.es_transbordo ? 3 : 5,
      opacity: 0.28,
      dashArray: p2.es_transbordo ? "6, 6" : null,
    }).addTo(state.routeLayer);
  }

  // 2) Círculos apagados pendientes de iluminarse al paso del vehículo
  const circulosEstaciones = pasos.map((p) =>
    L.circleMarker(p.coord, {
      radius: 5.5,
      color: p.color,
      weight: 2,
      fillColor: state.tema === "dark" ? "#0c111d" : "#ffffff",
      fillOpacity: 0.55,
      opacity: 0.45,
    })
      .bindTooltip(`${p.estacion} (${p.linea})`, { direction: "top" })
      .addTo(state.routeLayer)
  );

  // Pin Origen A (siempre visible)
  const pOrig = pasos[0];
  const pDest = pasos[pasos.length - 1];
  L.marker(pOrig.coord, {
    zIndexOffset: 700,
    icon: L.divIcon({ className: "", html: `<div class="pin-marker pin-a">A</div>`, iconSize: [28, 28], iconAnchor: [14, 14] }),
  })
    .bindTooltip(`Origen: ${pOrig.estacion} (${pOrig.linea})`, { direction: "top", offset: [0, -14] })
    .addTo(state.routeLayer);

  const markerDest = L.marker(pDest.coord, {
    zIndexOffset: 700,
    opacity: animar && pasos.length > 1 ? 0.45 : 1,
    icon: L.divIcon({ className: "", html: `<div class="pin-marker pin-b">B</div>`, iconSize: [28, 28], iconAnchor: [14, 14] }),
  })
    .bindTooltip(`Destino: ${pDest.estacion} (${pDest.linea})`, { direction: "top", offset: [0, -14] })
    .addTo(state.routeLayer);

  function encenderEstacion(idx) {
    const p = pasos[idx];
    circulosEstaciones[idx].setStyle({
      radius: 6.5,
      color: p.color,
      weight: 3,
      fillColor: "#ffffff",
      fillOpacity: 1,
      opacity: 1,
    });
    // Pulso expansivo CSS
    const pulso = L.marker(p.coord, {
      interactive: false,
      icon: L.divIcon({
        className: "",
        html: `<div class="station-pulse" style="--pulse-color:${p.color}"></div>`,
        iconSize: [18, 18],
        iconAnchor: [9, 9],
      }),
    }).addTo(state.routeLayer);
    setTimeout(() => state.routeLayer.removeLayer(pulso), 760);

    // Pin de transbordo (solo en transbordos reales entre transportes, no en acceso/egreso a pie de pines)
    if (idx > 0 && p.es_transbordo && !p.es_caminata) {
      const pPrev = pasos[idx - 1];
      const trazaTb = obtenerTrazaTramo(pPrev, p);
      const mid = interpolarPolilinea(trazaTb, 0.5).pos;
      L.marker(mid, {
        zIndexOffset: 650,
        icon: L.divIcon({ className: "", html: `<div class="pin-marker pin-t">T</div>`, iconSize: [24, 24], iconAnchor: [12, 12] }),
      })
        .bindTooltip(`Transbordo: ${pPrev.estacion} → ${p.linea}`, { direction: "top" })
        .addTo(state.routeLayer);
    }
  }

  function dibujarTramoFijo(p1, p2) {
    const traza = obtenerTrazaTramo(p1, p2);
    if (p2.es_transbordo) {
      L.polyline(traza, { color: "#fbbf24", weight: 4, dashArray: "7, 5", opacity: 1 }).addTo(state.routeLayer);
    } else {
      L.polyline(traza, { color: "#ffffff", weight: 9, opacity: 0.35 }).addTo(state.routeLayer);
      L.polyline(traza, {
        color: p2.color,
        weight: 5.5,
        opacity: 1,
        dashArray: p2.sistema === "CABLEBUS" ? "10, 5" : null,
      }).addTo(state.routeLayer);
    }
  }

  if (!animar || pasos.length <= 1) {
    for (let i = 0; i < pasos.length; i++) {
      encenderEstacion(i);
      if (i > 0) dibujarTramoFijo(pasos[i - 1], pasos[i]);
    }
    hud.textContent = `✓ Ruta completa · ${pOrig.estacion} → ${pDest.estacion} (${pasos.length} estaciones)`;
    hud.style.borderColor = "#E4007C";
    hud.classList.remove("hidden");
    return;
  }

  // Animación fluida con requestAnimationFrame
  state.animActiva = true;
  encenderEstacion(0);

  let idx = 0;
  let segStart = performance.now();
  const msPorTramo = pasos.length > 25 ? 165 : pasos.length > 14 ? 220 : 290;

  let tramoActivoHalo = null;
  let tramoActivoLinea = null;

  function crearIconoVehiculo(paso) {
    const sis = paso.es_transbordo ? "WALK" : paso.sistema;
    const borde = paso.es_transbordo ? "#fbbf24" : paso.sistema === "PUMABUS" ? "#D4AF37" : paso.color;
    return L.divIcon({
      className: "",
      html: `<div class="waze-vehicle" style="background:#0f172a;border:2.5px solid ${borde}">${svgLogoSistema(sis, 28)}</div>`,
      iconSize: [38, 38],
      iconAnchor: [19, 19],
    });
  }

  const vehiculoMarker = L.marker(pasos[0].coord, {
    zIndexOffset: 1000,
    interactive: false,
    icon: crearIconoVehiculo(pasos[0]),
  }).addTo(state.routeLayer);

  let ultimoTipoIcono = "";

  function actualizarHud(pasoActual, numeroPaso) {
    hud.classList.remove("hidden");
    if (pasoActual.es_caminata) {
      hud.textContent = `A pie (${numeroPaso}/${pasos.length}) · ${pasoActual.estacion}`;
      hud.style.borderColor = "#fbbf24";
    } else if (pasoActual.es_transbordo) {
      hud.textContent = `Transbordo (${numeroPaso}/${pasos.length}) · ${pasoActual.estacion} → ${nombreSistemaBonito(pasoActual.sistema)} ${pasoActual.linea}`;
      hud.style.borderColor = "#fbbf24";
    } else {
      hud.textContent = `● Estación ${numeroPaso}/${pasos.length} · ${pasoActual.estacion} (${nombreSistemaBonito(pasoActual.sistema)} ${pasoActual.linea})`;
      hud.style.borderColor = pasoActual.color;
    }
  }

  actualizarHud(pasos[0], 1);

  function frame(now) {
    if (!state.animActiva) return;
    const p1 = pasos[idx];
    const p2 = pasos[idx + 1];
    const traza = obtenerTrazaTramo(p1, p2);
    const dur = traza.length > 6 ? msPorTramo * 2.4 : p2.es_transbordo ? msPorTramo * 1.45 : msPorTramo;
    const t = Math.min(1, (now - segStart) / dur);

    const { pos, subPuntos } = interpolarPolilinea(traza, t);

    vehiculoMarker.setLatLng(pos);
    const claveIcono = `${p2.es_transbordo ? "WALK" : p2.sistema}:${p2.color}`;
    if (claveIcono !== ultimoTipoIcono) {
      ultimoTipoIcono = claveIcono;
      vehiculoMarker.setIcon(crearIconoVehiculo(p2));
    }

    if (tramoActivoHalo) state.routeLayer.removeLayer(tramoActivoHalo);
    if (tramoActivoLinea) state.routeLayer.removeLayer(tramoActivoLinea);

    if (p2.es_transbordo) {
      tramoActivoLinea = L.polyline(subPuntos, { color: "#fbbf24", weight: 4, dashArray: "7, 5" }).addTo(state.routeLayer);
    } else {
      tramoActivoHalo = L.polyline(subPuntos, { color: "#ffffff", weight: 9, opacity: 0.35 }).addTo(state.routeLayer);
      tramoActivoLinea = L.polyline(subPuntos, { color: p2.color, weight: 5.5, opacity: 1 }).addTo(state.routeLayer);
    }

    if (t >= 1) {
      if (tramoActivoHalo) state.routeLayer.removeLayer(tramoActivoHalo);
      if (tramoActivoLinea) state.routeLayer.removeLayer(tramoActivoLinea);
      tramoActivoHalo = null;
      tramoActivoLinea = null;

      dibujarTramoFijo(p1, p2);
      idx += 1;
      encenderEstacion(idx);
      actualizarHud(pasos[idx], idx + 1);
      segStart = now;

      if (idx >= pasos.length - 1) {
        markerDest.setOpacity(1);
        state.routeLayer.removeLayer(vehiculoMarker);
        state.animActiva = false;
        hud.textContent = `✓ Recorrido completo · ${pOrig.estacion} → ${pDest.estacion} (${pasos.length} estaciones)`;
        hud.style.borderColor = "#E4007C";
        return;
      }
    }
    state.animRaf = requestAnimationFrame(frame);
  }

  state.animRaf = requestAnimationFrame(frame);
}

// Selectores en cascada, buscador de estaciones y controles
function escaparHtml(txt) {
  return String(txt ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function acortarEtiqueta(txt, maxLen = 28) {
  const s = String(txt || "").trim();
  return s.length > maxLen ? `${s.slice(0, maxLen - 1)}…` : s;
}

function formatearEtiquetaLineaRtp(lineaId) {
  const info = state.red.metadatos_rtp?.[lineaId];
  if (!info) return lineaId;
  const nombreLimpio = info.nombre_largo
    .replace(/\s*\((Ordinario|Expreso|Ecobús|Nochebús)\)\s*$/i, "")
    .trim();
  const codigo = lineaId.replace(/^RTP-/i, "").replace(/\s*\((Ordinario|Expreso|Ecobús|Nochebús)\)/i, "").trim();
  const sufServicio = info.servicio && info.servicio !== "Ordinario" ? ` ${info.servicio}` : "";
  return `${nombreLimpio} (${codigo}${sufServicio} · $${info.tarifa})`;
}

function ordenarLineasRtp(lineas) {
  const meta = state.red.metadatos_rtp || {};
  return [...lineas].sort((a, b) => {
    const na = (meta[a]?.nombre_largo || a).trim();
    const nb = (meta[b]?.nombre_largo || b).trim();
    return na.localeCompare(nb, "es", { sensitivity: "base", numeric: true });
  });
}

function construirOpcionesEstacionesHtml(sis, lin) {
  if (sis === "RTP") {
    const dir = state.red.rutas_dirigidas_rtp?.[lin];
    if (dir && (dir.ida?.length || dir.vuelta?.length)) {
      const bloques = [];
      if (dir.ida?.length) {
        const lblIda = `Ida: ${acortarEtiqueta(dir.ida[0])} → ${acortarEtiqueta(dir.ida[dir.ida.length - 1])} (${dir.ida.length})`;
        const optsIda = dir.ida
          .map((e, i) => `<option value="${escaparHtml(e)}">${i + 1}. ${escaparHtml(e)}</option>`)
          .join("");
        bloques.push(`<optgroup label="${escaparHtml(lblIda)}">${optsIda}</optgroup>`);
      }
      if (dir.vuelta?.length) {
        const lblVue = `Vuelta: ${acortarEtiqueta(dir.vuelta[0])} → ${acortarEtiqueta(dir.vuelta[dir.vuelta.length - 1])} (${dir.vuelta.length})`;
        const optsVue = dir.vuelta
          .map((e, i) => `<option value="${escaparHtml(e)}">${i + 1}. ${escaparHtml(e)}</option>`)
          .join("");
        bloques.push(`<optgroup label="${escaparHtml(lblVue)}">${optsVue}</optgroup>`);
      }
      return bloques.join("");
    }
  }
  const ests = [...new Set(state.red.lineas[sis]?.[lin] || [])];
  return ests.map((e) => `<option value="${escaparHtml(e)}">${escaparHtml(e)}</option>`).join("");
}

function poblarSistemas(selectEl) {
  selectEl.innerHTML = state.red.sistemas
    .map((s) => `<option value="${s.codigo}">${s.nombre}</option>`)
    .join("");
}

function poblarLineas(selectSis, selectLin, onEstaciones) {
  const sis = selectSis.value;
  let lineas = Object.keys(state.red.lineas[sis] || {});
  if (sis === "RTP") {
    lineas = ordenarLineasRtp(lineas);
    selectLin.innerHTML = lineas
      .map((l) => `<option value="${escaparHtml(l)}">${escaparHtml(formatearEtiquetaLineaRtp(l))}</option>`)
      .join("");
  } else {
    selectLin.innerHTML = lineas.map((l) => `<option value="${escaparHtml(l)}">${escaparHtml(l)}</option>`).join("");
  }
  if (lineas.length) onEstaciones();
}

function poblarEstaciones(selectSis, selectLin, selectEst, badgesContainer) {
  const sis = selectSis.value;
  const lin = selectLin.value;
  selectEst.innerHTML = construirOpcionesEstacionesHtml(sis, lin);
  if (badgesContainer) {
    badgesContainer.innerHTML = svgLogoSistema(sis, 20) + htmlEscudoLinea(lin);
  }
}

function poblarEstacionesBloqueo() {
  const sis = document.getElementById("sel-sis-bloq").value;
  const lin = document.getElementById("sel-lin-bloq").value;
  const opts = construirOpcionesEstacionesHtml(sis, lin);
  document.getElementById("sel-est-bloq-ini").innerHTML = opts;
  document.getElementById("sel-est-bloq-fin").innerHTML = opts;
  document.getElementById("badges-bloqueo").innerHTML = svgLogoSistema(sis, 20) + htmlEscudoLinea(lin);
}

function seleccionarEstacion(rol, sistema, linea, estacion) {
  limpiarPinActivo(rol);
  const suf = rol === "origen" ? "origen" : "destino";
  const sSis = document.getElementById(`sel-sis-${suf}`);
  const sLin = document.getElementById(`sel-lin-${suf}`);
  const sEst = document.getElementById(`sel-est-${suf}`);
  const badges = document.getElementById(`badges-${suf}`);

  sSis.value = sistema;
  poblarLineas(sSis, sLin, () => poblarEstaciones(sSis, sLin, sEst, badges));
  sLin.value = linea;
  poblarEstaciones(sSis, sLin, sEst, badges);
  sEst.value = estacion;
}

let searchTimeout = null;
async function buscarSugerencias() {
  const q = document.getElementById("input-busqueda").value.trim();
  const box = document.getElementById("lista-sugerencias");
  if (q.length < 2) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }

  try {
    const resp = await fetch(`/api/buscar?q=${encodeURIComponent(q)}&limit=7`);
    const data = await resp.json();
    box.innerHTML = "";

    const total = (data.pois?.length || 0) + (data.estaciones?.length || 0);
    if (!total) {
      box.innerHTML = `<span class="muted-italic" style="padding:4px 6px">Sin coincidencias</span>`;
      box.classList.remove("hidden");
      return;
    }

    (data.pois || []).forEach((poi) => {
      const el = document.createElement("div");
      el.className = "suggestion-item poi";
      el.innerHTML = `
        ${svgLogoSistema(poi.sistema, 20)}
        ${htmlEscudoLinea(poi.linea, poi.color)}
        <div class="suggestion-text">${poi.nombre}<span class="suggestion-sub">→ ${poi.estacion}</span></div>
        <div class="mini-ab">
          <button class="btn-ab a" title="Fijar Origen">A</button>
          <button class="btn-ab b" title="Fijar Destino">B</button>
        </div>`;
      el.querySelector(".a").addEventListener("click", () => aplicarSugerencia("origen", poi.sistema, poi.linea, poi.estacion));
      el.querySelector(".b").addEventListener("click", () => aplicarSugerencia("destino", poi.sistema, poi.linea, poi.estacion));
      box.appendChild(el);
    });

    (data.estaciones || []).forEach((e) => {
      const el = document.createElement("div");
      el.className = "suggestion-item";
      el.innerHTML = `
        ${svgLogoSistema(e.sistema, 20)}
        ${htmlEscudoLinea(e.linea, e.color)}
        <div class="suggestion-text">${e.estacion}</div>
        <div class="mini-ab">
          <button class="btn-ab a" title="Fijar Origen">A</button>
          <button class="btn-ab b" title="Fijar Destino">B</button>
        </div>`;
      el.querySelector(".a").addEventListener("click", () => aplicarSugerencia("origen", e.sistema, e.linea, e.estacion));
      el.querySelector(".b").addEventListener("click", () => aplicarSugerencia("destino", e.sistema, e.linea, e.estacion));
      box.appendChild(el);
    });

    box.classList.remove("hidden");
  } catch (err) {
    console.error("Error buscando sugerencias:", err);
  }
}

function aplicarSugerencia(rol, sis, lin, est) {
  seleccionarEstacion(rol, sis, lin, est);
  document.getElementById("input-busqueda").value = "";
  document.getElementById("lista-sugerencias").classList.add("hidden");
}

// Cálculo de ruta vía API REST (POST /api/ruta)
async function calcularRutaWeb() {
  const sistemasExcluidos = Object.entries(state.sistemasPermitidos)
    .filter(([, ok]) => !ok)
    .map(([cod]) => cod);

  const maxCaminata = document.getElementById("chk-caminatas-cortas").checked ? 350 : null;
  const usarEcobici = Boolean(document.getElementById("chk-usar-ecobici")?.checked);

  const payload = {
    prioridad: state.prioridad,
    estaciones_cerradas: state.estacionesCerradas,
    rangos_cerrados: state.rangosCerrados,
    sistemas_excluidos: sistemasExcluidos,
    max_caminata_transbordo_m: maxCaminata,
    usar_ecobici: usarEcobici,
  };

  if (state.origenPin) {
    payload.origen_pin = state.origenPin;
  } else {
    payload.origen = {
      sistema: document.getElementById("sel-sis-origen").value,
      linea: document.getElementById("sel-lin-origen").value,
      estacion: document.getElementById("sel-est-origen").value,
    };
  }

  if (state.destinoPin) {
    payload.destino_pin = state.destinoPin;
  } else {
    payload.destino = {
      sistema: document.getElementById("sel-sis-destino").value,
      linea: document.getElementById("sel-lin-destino").value,
      estacion: document.getElementById("sel-est-destino").value,
    };
  }

  const btn = document.getElementById("btn-buscar");
  btn.disabled = true;
  btn.textContent = "Calculando...";

  try {
    const resp = await fetch("/api/ruta", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();

    if (!resp.ok) {
      state.ultimaRuta = null;
      actualizarKpis("-- min", "-- km", "$--");
      mostrarRutaEnMapa(null);
      document.getElementById("itinerario-contenedor").innerHTML = `<div class="error-msg">${data.detail || "Error al calcular ruta."}</div>`;
      return;
    }

    state.ultimaRuta = data;
    actualizarKpis(
      `${data.tiempo_min} min`,
      `${data.distancia_total_km} km`,
      formatearMxn(data.costo_mxn),
      data.costo_mxn > 10 ? "#f59e0b" : "#22c55e"
    );
    renderizarItinerario(data);
    mostrarRutaEnMapa(data, true);
  } catch (err) {
    document.getElementById("itinerario-contenedor").innerHTML = `<div class="error-msg">Error de conexión con la API: ${err.message}</div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Encontrar Ruta";
  }
}

function actualizarKpis(tiempo, dist, costo, colorCosto = null) {
  document.getElementById("kpi-tiempo").textContent = tiempo;
  document.getElementById("kpi-distancia").textContent = dist;
  const elCosto = document.getElementById("kpi-costo");
  elCosto.textContent = costo;
  elCosto.style.color = colorCosto || "";
}

function renderizarItinerario(data) {
  const box = document.getElementById("itinerario-contenedor");
  if (data.tiempo_min === 0 && data.costo_mxn === 0 && !data.caminata_directa && !data.acceso_pie) {
    box.innerHTML = `<p class="empty-msg" style="color:#22c55e;font-weight:600">Ya te encuentras en el destino (misma estación o correspondencia).</p>`;
    return;
  }

  const segs = data.segmentos || [];
  const tbs = data.transbordos || [];
  const acceso = data.acceso_pie || null;
  const egreso = data.egreso_pie || null;
  const directa = data.caminata_directa || null;
  const prioLabel = data.prioridad_usada.charAt(0).toUpperCase() + data.prioridad_usada.slice(1);
  const wspUrl = `https://wa.me/?text=${encodeURIComponent(data.texto_whatsapp || "")}`;

  const metaResumen = directa
    ? "Caminata directa ($0 MXN)"
    : `Ruta ${prioLabel} · ${segs.length} ${segs.length === 1 ? "tramo" : "tramos"}`;

  let html = `
    <div class="itinerary-header">
      <span class="itinerary-meta">${metaResumen}</span>
      <div class="itinerary-actions">
        <button id="btn-copiar-wsp" class="btn-wsp">Copiar WhatsApp</button>
        <a href="${wspUrl}" target="_blank" rel="noopener" class="btn-outline btn-xs" title="Abrir en WhatsApp Web">Enviar ↗</a>
      </div>
    </div>`;

  if (directa) {
    html += `
      <div class="walk-step-card">
        ${svgLogoSistema("WALK", 22)}
        <div>
          <strong>Camina directo a tu destino</strong><br/>
          ${directa.desde} → ${directa.hacia} · ~${directa.distancia_m} m (~${directa.tiempo_min} min)
        </div>
      </div>`;
  }

  if (acceso) {
    html += `
      <div class="walk-step-card">
        ${svgLogoSistema("WALK", 22)}
        <div>
          <strong>Inicio a pie hacia ${nombreSistemaBonito(acceso.sistema)} (${acceso.linea})</strong><br/>
          ${acceso.desde} → ${acceso.hacia} · ~${acceso.distancia_m} m (~${acceso.tiempo_min} min)
        </div>
      </div>`;
  }

  segs.forEach((seg, idx) => {
    const paradas = Math.max(0, seg.estaciones.length - 1);
    const detTarifa = seg.detalle_tarifa ? ` · ${seg.detalle_tarifa}` : "";
    const tituloSis =
      seg.sistema === "RTP" && state.red.metadatos_rtp?.[seg.linea]
        ? `RTP · ${state.red.metadatos_rtp[seg.linea].nombre_largo}`
        : nombreSistemaBonito(seg.sistema);
    html += `
      <div class="step-card">
        <div class="step-accent" style="background:${seg.color}"></div>
        <div class="step-body">
          <div class="step-top">
            ${svgLogoSistema(seg.sistema, 22)}
            ${htmlEscudoLinea(seg.linea, seg.color)}
            <span class="step-sys-name">${tituloSis}</span>
            <span class="step-time">~${seg.tiempo_min} min</span>
          </div>
          <div class="step-route">${seg.estaciones[0]} → ${seg.estaciones[seg.estaciones.length - 1]}</div>
          <div class="step-sub">${paradas} ${paradas === 1 ? "estación" : "estaciones"} · ${seg.distancia_km} km${detTarifa}</div>
        </div>
      </div>`;

    if (idx < tbs.length) {
      const tb = tbs[idx];
      const lugar = tb.desde.toLowerCase() === tb.hacia.toLowerCase() ? tb.desde : `${tb.desde} → ${tb.hacia}`;
      const cam = tb.distancia_m != null ? `~${tb.distancia_m} m a pie · ` : "";
      const extraCosto = tb.costo_mxn > 0 ? ` · +${formatearMxn(tb.costo_mxn)}` : "";
      html += `
        <div class="transfer-row">
          ${svgLogoSistema("WALK", 20)}
          <div><strong>Transbordo en ${lugar}</strong><br/>${cam}~${tb.tiempo_min} min${extraCosto}</div>
        </div>`;
    }
  });

  if (egreso) {
    html += `
      <div class="walk-step-card">
        ${svgLogoSistema("WALK", 22)}
        <div>
          <strong>Tramo final a pie hacia ${egreso.hacia}</strong><br/>
          ${egreso.desde} (${egreso.linea}) → ${egreso.hacia} · ~${egreso.distancia_m} m (~${egreso.tiempo_min} min)
        </div>
      </div>`;
  }

  box.innerHTML = html;

  const btnCopy = document.getElementById("btn-copiar-wsp");
  btnCopy?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(data.texto_whatsapp || "");
      btnCopy.textContent = "✓ ¡Copiado!";
      setTimeout(() => (btnCopy.textContent = "Copiar WhatsApp"), 2000);
    } catch {
      alert(data.texto_whatsapp);
    }
  });
}

// Bloqueos, favoritos (localStorage), preferencias y contacto
function agregarBloqueoIndividual(estacion, sistema, linea) {
  const existe = state.estacionesCerradas.some((e) => e.estacion === estacion && e.sistema === sistema && e.linea === linea);
  if (!existe) {
    state.estacionesCerradas.push({ estacion, sistema, linea });
    renderizarBloqueos();
  }
}

function setModoBloqueo(modo) {
  state.modoBloqueo = modo === "tramo" ? "tramo" : "estacion";
  const esTramo = state.modoBloqueo === "tramo";

  document.querySelectorAll("#seg-modo-bloq .seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.modo === state.modoBloqueo);
  });

  const grid = document.getElementById("grid-bloq-estaciones");
  const wrapFin = document.getElementById("wrap-bloq-fin");
  const wrapExt = document.getElementById("wrap-chk-extremos");
  const lblIni = document.getElementById("lbl-bloq-ini");
  const btnAplicar = document.getElementById("btn-aplicar-bloq");

  grid.classList.toggle("single", !esTramo);
  wrapFin.classList.toggle("hidden", !esTramo);
  wrapExt.classList.toggle("hidden", !esTramo);
  lblIni.textContent = esTramo ? "Desde:" : "Estación:";
  btnAplicar.textContent = esTramo ? "Bloquear Tramo" : "Bloquear Estación";
}

function aplicarBloqueoDesdePanel() {
  const sistema = document.getElementById("sel-sis-bloq").value;
  const linea = document.getElementById("sel-lin-bloq").value;
  const ini = document.getElementById("sel-est-bloq-ini").value;
  const fin = document.getElementById("sel-est-bloq-fin").value;
  const incluir = document.getElementById("chk-extremos").checked;

  if (!ini) return;
  if (state.modoBloqueo === "estacion" || !fin || ini === fin) {
    agregarBloqueoIndividual(ini, sistema, linea);
    return;
  }
  state.rangosCerrados.push({ sistema, linea, inicio: ini, fin, incluir_extremos: incluir });
  renderizarBloqueos();
}

function renderizarBloqueos() {
  const box = document.getElementById("lista-bloqueos");
  box.innerHTML = "";

  if (!state.estacionesCerradas.length && !state.rangosCerrados.length) {
    box.innerHTML = `<span class="muted-italic">Sin bloqueos activos</span>`;
    dibujarBloqueosEnMapa();
    return;
  }

  state.estacionesCerradas.forEach((n, idx) => {
    const chip = document.createElement("span");
    chip.className = "chip-bloq";
    chip.innerHTML = `${n.estacion} (${n.linea}) <button title="Quitar">✕</button>`;
    chip.querySelector("button").addEventListener("click", () => {
      state.estacionesCerradas.splice(idx, 1);
      renderizarBloqueos();
    });
    box.appendChild(chip);
  });

  state.rangosCerrados.forEach((r, idx) => {
    const chip = document.createElement("span");
    chip.className = "chip-bloq";
    chip.innerHTML = `${r.linea}: ${r.inicio} ↔ ${r.fin} <button title="Quitar">✕</button>`;
    chip.querySelector("button").addEventListener("click", () => {
      state.rangosCerrados.splice(idx, 1);
      renderizarBloqueos();
    });
    box.appendChild(chip);
  });

  dibujarBloqueosEnMapa();
}

function fijarPinActivo(rol, pin) {
  const suf = rol === "origen" ? "origen" : "destino";
  const pinLimpio = {
    lat: Number(Number(pin.lat).toFixed(5)),
    lon: Number(Number(pin.lon).toFixed(5)),
    nombre: (pin.nombre || "Ubicación marcada").trim(),
  };

  if (rol === "origen") state.origenPin = pinLimpio;
  else state.destinoPin = pinLimpio;

  document.getElementById(`selects-${suf}`)?.classList.add("hidden");
  document.getElementById(`badges-${suf}`)?.classList.add("hidden");
  document.getElementById(`pin-activo-${suf}`)?.classList.remove("hidden");
  document.getElementById(`pin-activo-${suf}-nombre`).textContent = pinLimpio.nombre;
  document.getElementById(`pin-activo-${suf}-coords`).textContent = `${pinLimpio.lat}, ${pinLimpio.lon}`;
  dibujarPinesEnMapa();
}

function limpiarPinActivo(rol) {
  const suf = rol === "origen" ? "origen" : "destino";
  if (rol === "origen") state.origenPin = null;
  else state.destinoPin = null;

  document.getElementById(`selects-${suf}`)?.classList.remove("hidden");
  document.getElementById(`badges-${suf}`)?.classList.remove("hidden");
  document.getElementById(`pin-activo-${suf}`)?.classList.add("hidden");
  dibujarPinesEnMapa();
}

function cargarPinesLocales() {
  try {
    return JSON.parse(localStorage.getItem(PINS_STORAGE_KEY) || "[]");
  } catch {
    return [];
  }
}

function guardarPinesLocales(lista) {
  try {
    localStorage.setItem(PINS_STORAGE_KEY, JSON.stringify(lista));
  } catch {
    // Ignorar si el navegador bloquea almacenamiento local
  }
}

function guardarPinLocal(lat, lon, nombreSugerido = "Casa") {
  const nombre = prompt("Nombre para este pin (ej. Casa, Trabajo, Escuela):", nombreSugerido);
  if (nombre === null) return;
  const limpio = nombre.trim() || nombreSugerido;
  const latR = Number(Number(lat).toFixed(5));
  const lonR = Number(Number(lon).toFixed(5));
  const lista = cargarPinesLocales().filter((p) => p.nombre.toLowerCase() !== limpio.toLowerCase());
  lista.unshift({ nombre: limpio, lat: latR, lon: lonR });
  guardarPinesLocales(lista);
  renderizarPinesGuardados();
}

function dibujarPinesEnMapa() {
  if (!state.pinLayer) return;
  state.pinLayer.clearLayers();

  const guardados = cargarPinesLocales();
  guardados.forEach((pin) => {
    const inicial = (pin.nombre || "P").trim().charAt(0).toUpperCase();
    const marker = L.marker([pin.lat, pin.lon], {
      zIndexOffset: 550,
      icon: L.divIcon({
        className: "",
        html: `<div class="pin-saved-marker">${inicial}</div>`,
        iconSize: [24, 24],
        iconAnchor: [12, 12],
      }),
    });
    marker.bindTooltip(`Pin guardado: ${pin.nombre}`, { direction: "top", offset: [0, -10] });
    marker.on("click", (ev) => {
      L.DomEvent.stopPropagation(ev);
      const cont = document.createElement("div");
      cont.innerHTML = `
        <div class="map-popup-title">Pin: ${pin.nombre}</div>
        <div class="map-popup-btns">
          <button data-act="a" style="background:#16a34a">Usar como Origen (A)</button>
          <button data-act="b" style="background:#dc2626">Usar como Destino (B)</button>
          <button data-act="del" style="background:#7f1d1d">Eliminar pin guardado</button>
        </div>`;
      const popup = L.popup().setLatLng([pin.lat, pin.lon]).setContent(cont).openOn(state.map);
      cont.querySelectorAll("button").forEach((btn) => {
        btn.addEventListener("click", () => {
          if (btn.dataset.act === "a") fijarPinActivo("origen", pin);
          if (btn.dataset.act === "b") fijarPinActivo("destino", pin);
          if (btn.dataset.act === "del") {
            guardarPinesLocales(cargarPinesLocales().filter((x) => x.nombre !== pin.nombre));
            renderizarPinesGuardados();
          }
          state.map.closePopup(popup);
        });
      });
    });
    marker.addTo(state.pinLayer);
  });

  // Si hay un pin activo temporal (ej. Mi ubicación actual) y aún no se dibuja ruta, mostrarlo en el mapa
  if (!state.ultimaRuta) {
    if (state.origenPin) {
      L.marker([state.origenPin.lat, state.origenPin.lon], {
        zIndexOffset: 620,
        interactive: false,
        icon: L.divIcon({ className: "", html: `<div class="pin-marker pin-a">A</div>`, iconSize: [28, 28], iconAnchor: [14, 14] }),
      }).addTo(state.pinLayer);
    }
    if (state.destinoPin) {
      L.marker([state.destinoPin.lat, state.destinoPin.lon], {
        zIndexOffset: 620,
        interactive: false,
        icon: L.divIcon({ className: "", html: `<div class="pin-marker pin-b">B</div>`, iconSize: [28, 28], iconAnchor: [14, 14] }),
      }).addTo(state.pinLayer);
    }
  }
}

function renderizarPinesGuardados() {
  const box = document.getElementById("lista-pines");
  if (!box) return;
  const pines = cargarPinesLocales();
  if (!pines.length) {
    box.innerHTML = `<span class="muted-italic">Aún no tienes pines guardados. Haz clic en cualquier calle del mapa o usa "Guardar ubicación actual".</span>`;
    dibujarPinesEnMapa();
    return;
  }

  box.innerHTML = "";
  pines.forEach((pin) => {
    const item = document.createElement("div");
    item.className = "fav-item";
    item.innerHTML = `
      <button class="fav-main" type="button" title="Centrar este pin en el mapa">
        <span class="fav-name">${pin.nombre}</span>
        <span class="fav-sub">${pin.lat}, ${pin.lon}</span>
      </button>
      <div class="mini-ab">
        <button class="btn-ab a" type="button" title="Fijar como Origen (A)">A</button>
        <button class="btn-ab b" type="button" title="Fijar como Destino (B)">B</button>
      </div>
      <button class="fav-del" type="button" title="Eliminar pin">✕</button>`;

    item.querySelector(".fav-main").addEventListener("click", () => {
      state.map.setView([pin.lat, pin.lon], 15, { animate: true });
    });
    item.querySelector(".a").addEventListener("click", () => {
      fijarPinActivo("origen", pin);
      state.map.setView([pin.lat, pin.lon], 15, { animate: true });
    });
    item.querySelector(".b").addEventListener("click", () => {
      fijarPinActivo("destino", pin);
      state.map.setView([pin.lat, pin.lon], 15, { animate: true });
    });
    item.querySelector(".fav-del").addEventListener("click", () => {
      guardarPinesLocales(cargarPinesLocales().filter((x) => x.nombre !== pin.nombre));
      renderizarPinesGuardados();
    });
    box.appendChild(item);
  });

  dibujarPinesEnMapa();
}

function obtenerUbicacionActual(btnEl, onSuccess) {
  if (!navigator.geolocation) {
    alert("Tu navegador no soporta geolocalización GPS.");
    return;
  }
  const textoOriginal = btnEl.textContent;
  btnEl.disabled = true;
  btnEl.textContent = "Ubicando...";

  navigator.geolocation.getCurrentPosition(
    (pos) => {
      btnEl.disabled = false;
      btnEl.textContent = textoOriginal;
      const lat = Number(pos.coords.latitude.toFixed(5));
      const lon = Number(pos.coords.longitude.toFixed(5));
      if (!dentroDeZonaCDMX(lat, lon)) {
        alert("Tu ubicación actual parece estar fuera del Valle de México / Toluca. Puedes marcar manualmente un punto en el mapa.");
        return;
      }
      state.map.setView([lat, lon], 15, { animate: true });
      onSuccess(lat, lon);
    },
    (err) => {
      btnEl.disabled = false;
      btnEl.textContent = textoOriginal;
      if (err.code === 1) {
        alert("Permiso de ubicación denegado. Actívalo en el candado de la barra del navegador o haz clic directamente en el mapa.");
      } else {
        alert("No se pudo obtener tu ubicación GPS en este momento. Intenta de nuevo o haz clic en el mapa.");
      }
    },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 }
  );
}

function cargarFavoritos() {
  try {
    return JSON.parse(localStorage.getItem(FAV_STORAGE_KEY) || "[]");
  } catch {
    return [];
  }
}

function guardarFavoritosLista(lista) {
  localStorage.setItem(FAV_STORAGE_KEY, JSON.stringify(lista));
}

function renderizarFavoritos() {
  const box = document.getElementById("lista-favoritos");
  const favs = cargarFavoritos();
  if (!favs.length) {
    box.innerHTML = `<span class="muted-italic">Aún no tienes rutas guardadas. Usa 'Guardar' arriba.</span>`;
    return;
  }
  box.innerHTML = "";
  favs.forEach((fav) => {
    const oLabel = fav.origenPin ? fav.origenPin.nombre : fav.origen.estacion;
    const dLabel = fav.destinoPin ? fav.destinoPin.nombre : fav.destino.estacion;
    const item = document.createElement("div");
    item.className = "fav-item";
    item.innerHTML = `
      <button class="fav-main">
        <span class="fav-name">${fav.nombre}</span>
        <span class="fav-sub">${oLabel} → ${dLabel} (${fav.prioridad})</span>
      </button>
      <button class="fav-del" title="Eliminar favorito">✕</button>`;

    item.querySelector(".fav-main").addEventListener("click", () => {
      if (fav.origenPin) fijarPinActivo("origen", fav.origenPin);
      else seleccionarEstacion("origen", fav.origen.sistema, fav.origen.linea, fav.origen.estacion);
      if (fav.destinoPin) fijarPinActivo("destino", fav.destinoPin);
      else seleccionarEstacion("destino", fav.destino.sistema, fav.destino.linea, fav.destino.estacion);
      setPrioridad(fav.prioridad);
      calcularRutaWeb();
    });
    item.querySelector(".fav-del").addEventListener("click", () => {
      guardarFavoritosLista(cargarFavoritos().filter((x) => x.nombre !== fav.nombre));
      renderizarFavoritos();
    });
    box.appendChild(item);
  });
}

function setPrioridad(prio) {
  state.prioridad = prio;
  document.querySelectorAll("#seg-prioridad .seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.prio === prio);
  });
}

function construirControlesCapasYPreferencias() {
  const headerLogos = document.getElementById("header-logos");
  const layerBox = document.getElementById("map-layer-toggles");
  const prefBox = document.getElementById("grid-preferencias");

  headerLogos.innerHTML = "";
  layerBox.innerHTML = "";
  prefBox.innerHTML = "";

  state.red.sistemas.forEach((sis) => {
    // RTP viene apagado visualmente por defecto para mantener el mapa limpio (pero activo en el motor de rutas)
    const visibleInicial = sis.codigo !== "RTP";
    state.sistemasVisibles[sis.codigo] = visibleInicial;
    state.sistemasPermitidos[sis.codigo] = true;

    // Header logos
    headerLogos.insertAdjacentHTML("beforeend", `<span title="${sis.nombre} (${sis.tarifa})">${svgLogoSistema(sis.codigo, 22)}</span>`);

    // Layer pills sobre el mapa
    const pill = document.createElement("label");
    pill.className = "layer-pill";
    pill.innerHTML = `<input type="checkbox" ${visibleInicial ? "checked" : ""} /> <span class="layer-dot" style="background:${sis.color}"></span> ${sis.nombre}`;
    pill.querySelector("input").addEventListener("change", (ev) => {
      state.sistemasVisibles[sis.codigo] = ev.target.checked;
      if (sis.codigo === "RTP") {
        if (ev.target.checked) {
          if (!state.layerGroups.RTP) {
            state.layerGroups.RTP = construirCapaRtp(Boolean(state.ultimaRuta));
          }
          state.layerGroups.RTP.addTo(state.map);
        } else if (state.layerGroups.RTP) {
          state.map.removeLayer(state.layerGroups.RTP);
        }
        return;
      }
      const lg = state.layerGroups[sis.codigo];
      if (!lg) return;
      if (ev.target.checked) lg.addTo(state.map);
      else state.map.removeLayer(lg);
    });
    layerBox.appendChild(pill);

    // Preferencias de ruta (accesibilidad)
    const prefLbl = document.createElement("label");
    prefLbl.innerHTML = `<input type="checkbox" data-pref-sis="${sis.codigo}" checked /> ${sis.nombre}`;
    prefLbl.querySelector("input").addEventListener("change", (ev) => {
      state.sistemasPermitidos[sis.codigo] = ev.target.checked;
    });
    prefBox.appendChild(prefLbl);
  });

  // Logo ECOBICI en el encabezado y capa opcional en vivo (~680 cicloestaciones GBFS)
  headerLogos.insertAdjacentHTML("beforeend", `<span title="Ecobici (disponibilidad en vivo · GBFS)">${svgLogoSistema("ECOBICI", 22)}</span>`);

  const pillEco = document.createElement("label");
  pillEco.className = "layer-pill";
  pillEco.title = "Mostrar cicloestaciones ECOBICI con disponibilidad en tiempo real";
  pillEco.innerHTML = `<input type="checkbox" id="chk-capa-ecobici" /> <span class="layer-dot" style="background:#00A651"></span> Ecobici`;
  pillEco.querySelector("input").addEventListener("change", async (ev) => {
    if (ev.target.checked) {
      await cargarCapaEcobiciEnVivo();
      state.ecobiciLayer.addTo(state.map);
    } else if (state.ecobiciLayer) {
      state.map.removeLayer(state.ecobiciLayer);
    }
  });
  layerBox.appendChild(pillEco);
}

async function cargarCapaEcobiciEnVivo() {
  if (!state.ecobiciLayer) return;
  try {
    const resp = await fetch("/api/ecobici");
    const data = await resp.json();
    state.ecobiciLayer.clearLayers();
    (data.estaciones || []).forEach((est) => {
      if (!est.activa) return;
      const bicis = est.bicis_disponibles || 0;
      const puertos = est.puertos_libres || 0;
      const color = bicis >= 4 ? "#16a34a" : bicis >= 1 ? "#f59e0b" : "#ef4444";
      const marker = L.circleMarker([est.lat, est.lon], {
        radius: 3.4,
        color: "#ffffff",
        weight: 0.9,
        fillColor: color,
        fillOpacity: 0.9,
      });
      marker.bindTooltip(`${est.nombre} · ${bicis} bicis · ${puertos} puertos libres`, { direction: "top" });
      marker.on("click", (ev) => {
        L.DomEvent.stopPropagation(ev);
        const cont = document.createElement("div");
        cont.innerHTML = `
          <div class="map-popup-title">${est.nombre}</div>
          <div style="font-size:11px;margin-bottom:6px;opacity:0.85">${bicis} bicis disponibles · ${puertos} puertos libres</div>
          <div class="map-popup-btns">
            <button data-act="a" style="background:#16a34a">Fijar como Origen (A)</button>
            <button data-act="b" style="background:#dc2626">Fijar como Destino (B)</button>
          </div>`;
        const popup = L.popup().setLatLng([est.lat, est.lon]).setContent(cont).openOn(state.map);
        cont.querySelectorAll("button").forEach((btn) => {
          btn.addEventListener("click", () => {
            const pin = { lat: est.lat, lon: est.lon, nombre: est.nombre };
            if (btn.dataset.act === "a") fijarPinActivo("origen", pin);
            if (btn.dataset.act === "b") fijarPinActivo("destino", pin);
            state.map.closePopup(popup);
          });
        });
      });
      marker.addTo(state.ecobiciLayer);
    });
  } catch (err) {
    console.error("No se pudo cargar capa ECOBICI en vivo:", err);
  }
}

function configurarContacto() {
  const c = state.red.creador || {};
  const nombre = c.nombre || "Fernando Hernández Juárez";
  document.getElementById("footer-creador-nombre").textContent = `Creado por ${nombre}`;
  document.getElementById("modal-creador-nombre").textContent = `Desarrollado por ${nombre}`;

  const lnkIn = document.getElementById("link-linkedin");
  if (c.linkedin) lnkIn.href = c.linkedin; else lnkIn.classList.add("hidden");

  const lnkGh = document.getElementById("link-github");
  if (c.github) lnkGh.href = c.github; else lnkGh.classList.add("hidden");

  const modal = document.getElementById("modal-contacto");
  const abrir = () => modal.classList.remove("hidden");
  const cerrar = () => modal.classList.add("hidden");
  document.getElementById("btn-contacto").addEventListener("click", abrir);
  document.getElementById("btn-footer-contacto").addEventListener("click", abrir);
  document.getElementById("btn-cerrar-modal").addEventListener("click", cerrar);
  modal.addEventListener("click", (e) => { if (e.target === modal) cerrar(); });
}

function clasificarPoi(poi) {
  const txt = `${poi.nombre || ""} ${poi.aliases || ""}`.toLowerCase();
  if (/aeropuerto|aicm|central de autobuses|tapo/.test(txt)) return "Terminales";
  if (/estadio|arena |palacio de los deportes|auditorio|wtc|foro sol/.test(txt)) return "Estadios";
  if (/unam \/|ipn |uam /.test(txt)) return "Universidades";
  if (/hospital|santa fe|perisur/.test(txt)) return "Plazas y Salud";
  return "Turismo";
}

function inicializarMenuPois() {
  const pois = state.red.lugares_interes || [];
  const btnToggle = document.getElementById("btn-toggle-pois");
  const drawer = document.getElementById("panel-pois");
  const catsBox = document.getElementById("poi-cats");
  const listBox = document.getElementById("poi-lista");
  const countEl = document.getElementById("poi-count");
  if (!btnToggle || !drawer || !catsBox || !listBox) return;

  if (countEl) countEl.textContent = `(${pois.length})`;

  const categorias = ["Todos", "Turismo", "Estadios", "Universidades", "Terminales", "Plazas y Salud"];
  let catActiva = "Todos";

  function cerrarDrawer() {
    drawer.classList.add("hidden");
    btnToggle.setAttribute("aria-expanded", "false");
  }

  function renderLista() {
    listBox.innerHTML = "";
    const filtrados = catActiva === "Todos" ? pois : pois.filter((p) => clasificarPoi(p) === catActiva);
    filtrados.forEach((p) => {
      const color = state.red.colores_lineas[p.linea] || "#888";
      const item = document.createElement("div");
      item.className = "suggestion-item poi";
      item.innerHTML = `
        ${svgLogoSistema(p.sistema, 20)}
        ${htmlEscudoLinea(p.linea, color)}
        <div class="suggestion-text">
          ${p.nombre}
          <span class="suggestion-sub">${p.estacion} · ${nombreSistemaBonito(p.sistema)}</span>
        </div>
        <div class="mini-ab">
          <button class="btn-ab a" type="button" title="Fijar como Origen (A)">A</button>
          <button class="btn-ab b" type="button" title="Fijar como Destino (B)">B</button>
        </div>`;

      item.querySelector(".a").addEventListener("click", () => {
        seleccionarEstacion("origen", p.sistema, p.linea, p.estacion);
        cerrarDrawer();
      });
      item.querySelector(".b").addEventListener("click", () => {
        seleccionarEstacion("destino", p.sistema, p.linea, p.estacion);
        cerrarDrawer();
      });
      listBox.appendChild(item);
    });
  }

  catsBox.innerHTML = "";
  categorias.forEach((cat) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `poi-cat-btn${cat === catActiva ? " active" : ""}`;
    btn.textContent = cat;
    btn.addEventListener("click", () => {
      catActiva = cat;
      catsBox.querySelectorAll(".poi-cat-btn").forEach((b) => b.classList.toggle("active", b === btn));
      renderLista();
    });
    catsBox.appendChild(btn);
  });

  btnToggle.addEventListener("click", () => {
    const abrir = drawer.classList.contains("hidden");
    drawer.classList.toggle("hidden", !abrir);
    btnToggle.setAttribute("aria-expanded", abrir ? "true" : "false");
    if (abrir && !listBox.children.length) renderLista();
  });
}

function configurarGuiaUso() {
  const modal = document.getElementById("modal-guia");
  const btnAbrir = document.getElementById("btn-guia");
  const btnCerrar = document.getElementById("btn-cerrar-guia");
  const chkNoMostrar = document.getElementById("chk-no-mostrar-guia");
  const logosBox = document.getElementById("guide-logos");
  if (!modal || !btnAbrir || !btnCerrar) return;

  if (logosBox && state.red?.sistemas) {
    logosBox.innerHTML =
      state.red.sistemas
        .map((s) => `<span title="${s.nombre}">${svgLogoSistema(s.codigo, 22)}</span>`)
        .join("") +
      `<span title="Ecobici (en vivo)">${svgLogoSistema("ECOBICI", 22)}</span>`;
  }

  const abrir = () => modal.classList.remove("hidden");
  const cerrar = () => {
    modal.classList.add("hidden");
    try {
      if (chkNoMostrar?.checked) {
        localStorage.setItem(GUIDE_STORAGE_KEY, "1");
      } else {
        localStorage.removeItem(GUIDE_STORAGE_KEY);
      }
    } catch {
      // Ignorar si el navegador bloquea almacenamiento local
    }
  };

  btnAbrir.addEventListener("click", abrir);
  btnCerrar.addEventListener("click", cerrar);
  modal.addEventListener("click", (e) => { if (e.target === modal) cerrar(); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !modal.classList.contains("hidden")) cerrar();
  });

  // Mostrar automáticamente al ingresar la primera vez
  let oculta = false;
  try {
    oculta = localStorage.getItem(GUIDE_STORAGE_KEY) === "1";
  } catch {
    oculta = false;
  }
  if (!oculta) {
    abrir();
  }
}

// Arranque de la aplicación web
async function bootstrap() {
  initMap();

  const resp = await fetch("/api/red");
  state.red = await resp.json();

  construirControlesCapasYPreferencias();
  configurarContacto();
  configurarGuiaUso();
  inicializarMenuPois();
  dibujarRedBase();

  // Selectores
  const sSisO = document.getElementById("sel-sis-origen");
  const sLinO = document.getElementById("sel-lin-origen");
  const sEstO = document.getElementById("sel-est-origen");
  const bO = document.getElementById("badges-origen");

  const sSisD = document.getElementById("sel-sis-destino");
  const sLinD = document.getElementById("sel-lin-destino");
  const sEstD = document.getElementById("sel-est-destino");
  const bD = document.getElementById("badges-destino");

  const sSisB = document.getElementById("sel-sis-bloq");
  const sLinB = document.getElementById("sel-lin-bloq");

  [sSisO, sSisD, sSisB].forEach(poblarSistemas);

  sSisO.addEventListener("change", () => poblarLineas(sSisO, sLinO, () => poblarEstaciones(sSisO, sLinO, sEstO, bO)));
  sLinO.addEventListener("change", () => poblarEstaciones(sSisO, sLinO, sEstO, bO));
  sSisD.addEventListener("change", () => poblarLineas(sSisD, sLinD, () => poblarEstaciones(sSisD, sLinD, sEstD, bD)));
  sLinD.addEventListener("change", () => poblarEstaciones(sSisD, sLinD, sEstD, bD));
  sSisB.addEventListener("change", () => poblarLineas(sSisB, sLinB, poblarEstacionesBloqueo));
  sLinB.addEventListener("change", poblarEstacionesBloqueo);

  seleccionarEstacion("origen", "METRO", "L1", "Observatorio");
  seleccionarEstacion("destino", "METRO", "L3", "Universidad");
  poblarLineas(sSisB, sLinB, poblarEstacionesBloqueo);

  // Buscador rápido con debounce
  document.getElementById("input-busqueda").addEventListener("input", () => {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(buscarSugerencias, 160);
  });

  // Prioridad
  document.querySelectorAll("#seg-prioridad .seg-btn").forEach((b) => {
    b.addEventListener("click", () => setPrioridad(b.dataset.prio));
  });

  // Botones GPS y Pines
  const btnGpsO = document.getElementById("btn-gps-origen");
  btnGpsO?.addEventListener("click", () => {
    obtenerUbicacionActual(btnGpsO, (lat, lon) => {
      fijarPinActivo("origen", { lat, lon, nombre: "Mi ubicación actual" });
    });
  });

  const btnGpsD = document.getElementById("btn-gps-destino");
  btnGpsD?.addEventListener("click", () => {
    obtenerUbicacionActual(btnGpsD, (lat, lon) => {
      fijarPinActivo("destino", { lat, lon, nombre: "Mi ubicación actual" });
    });
  });

  const btnGuardarGpsPin = document.getElementById("btn-guardar-gps-pin");
  btnGuardarGpsPin?.addEventListener("click", () => {
    obtenerUbicacionActual(btnGuardarGpsPin, (lat, lon) => {
      guardarPinLocal(lat, lon, "Casa");
    });
  });

  document.getElementById("btn-quitar-pin-origen")?.addEventListener("click", () => limpiarPinActivo("origen"));
  document.getElementById("btn-quitar-pin-destino")?.addEventListener("click", () => limpiarPinActivo("destino"));

  // Botones principales
  document.getElementById("btn-buscar").addEventListener("click", calcularRutaWeb);
  document.getElementById("btn-intercambiar").addEventListener("click", () => {
    const o = { s: sSisO.value, l: sLinO.value, e: sEstO.value, pin: state.origenPin };
    const d = { s: sSisD.value, l: sLinD.value, e: sEstD.value, pin: state.destinoPin };
    if (d.pin) fijarPinActivo("origen", d.pin);
    else seleccionarEstacion("origen", d.s, d.l, d.e);
    if (o.pin) fijarPinActivo("destino", o.pin);
    else seleccionarEstacion("destino", o.s, o.l, o.e);
  });

  document.getElementById("btn-guardar-fav").addEventListener("click", () => {
    const oLabel = state.origenPin ? state.origenPin.nombre : sEstO.value;
    const dLabel = state.destinoPin ? state.destinoPin.nombre : sEstD.value;
    const nombre = prompt("Nombre para esta ruta favorita:", `${oLabel} → ${dLabel}`);
    if (nombre === null) return;
    const limpio = nombre.trim() || `${oLabel} → ${dLabel}`;
    const lista = cargarFavoritos().filter((x) => x.nombre.toLowerCase() !== limpio.toLowerCase());
    lista.unshift({
      nombre: limpio,
      origen: { sistema: sSisO.value, linea: sLinO.value, estacion: sEstO.value },
      destino: { sistema: sSisD.value, linea: sLinD.value, estacion: sEstD.value },
      origenPin: state.origenPin,
      destinoPin: state.destinoPin,
      prioridad: state.prioridad,
    });
    guardarFavoritosLista(lista);
    renderizarFavoritos();
  });

  // Modo de bloqueo (Una estación vs Tramo / Rango)
  document.querySelectorAll("#seg-modo-bloq .seg-btn").forEach((b) => {
    b.addEventListener("click", () => setModoBloqueo(b.dataset.modo));
  });
  setModoBloqueo("estacion");

  document.getElementById("btn-aplicar-bloq").addEventListener("click", aplicarBloqueoDesdePanel);
  document.getElementById("btn-limpiar-bloq").addEventListener("click", () => {
    state.estacionesCerradas = [];
    state.rangosCerrados = [];
    renderizarBloqueos();
  });

  document.getElementById("btn-pref-todos").addEventListener("click", () => {
    document.querySelectorAll("[data-pref-sis]").forEach((cb) => {
      cb.checked = true;
      state.sistemasPermitidos[cb.dataset.prefSis] = true;
    });
  });
  document.getElementById("btn-pref-metro").addEventListener("click", () => {
    document.querySelectorAll("[data-pref-sis]").forEach((cb) => {
      const esMetro = cb.dataset.prefSis === "METRO";
      cb.checked = esMetro;
      state.sistemasPermitidos[cb.dataset.prefSis] = esMetro;
    });
  });

  document.getElementById("btn-reiniciar").addEventListener("click", () => {
    limpiarPinActivo("origen");
    limpiarPinActivo("destino");
    state.estacionesCerradas = [];
    state.rangosCerrados = [];
    state.ultimaRuta = null;
    renderizarBloqueos();
    document.getElementById("btn-pref-todos").click();
    document.getElementById("chk-caminatas-cortas").checked = false;
    const chkEco = document.getElementById("chk-usar-ecobici");
    if (chkEco) chkEco.checked = false;
    setPrioridad("rapida");
    actualizarKpis("-- min", "-- km", "$--");
    mostrarRutaEnMapa(null);
    centrarRedCDMX();
    document.getElementById("itinerario-contenedor").innerHTML = `<p class="empty-msg">Elige tu origen y destino y presiona <strong>Encontrar Ruta</strong>.</p>`;
  });

  // Controles de mapa
  document.getElementById("btn-animar").addEventListener("click", () => {
    if (state.ultimaRuta) mostrarRutaEnMapa(state.ultimaRuta, true);
  });
  document.getElementById("btn-enfocar").addEventListener("click", enfocarRutaActual);
  document.getElementById("btn-centrar").addEventListener("click", centrarRedCDMX);

  // Cambio de tema Oscuro / Claro
  document.getElementById("btn-tema").addEventListener("click", (ev) => {
    state.tema = state.tema === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", state.tema);
    ev.target.textContent = state.tema === "dark" ? "Tema Claro" : "Tema Oscuro";
    aplicarTileMapa();
    dibujarRedBase();
    if (state.ultimaRuta) mostrarRutaEnMapa(state.ultimaRuta, false);
  });

  renderizarPinesGuardados();
  renderizarFavoritos();
}

bootstrap().catch((err) => console.error("Error iniciando MI Router CDMX Web:", err));

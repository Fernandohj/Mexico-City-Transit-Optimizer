# MI Router CDMX — Mexico City Transit Optimizer

[![Demo en Vivo](https://img.shields.io/badge/Demo%20en%20Vivo-MI%20Router%20CDMX-E4007C?style=for-the-badge&logo=render&logoColor=white)](https://mi-router-cdmx.onrender.com)
[![API Docs](https://img.shields.io/badge/API%20REST-Swagger%20UI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://mi-router-cdmx.onrender.com/docs)
[![CI Tests](https://github.com/Fernandohj/Mexico-City-Transit-Optimizer/actions/workflows/ci.yml/badge.svg)](https://github.com/Fernandohj/Mexico-City-Transit-Optimizer/actions/workflows/ci.yml)

> **Pruébala ahora en vivo:** [https://mi-router-cdmx.onrender.com](https://mi-router-cdmx.onrender.com) · **Documentación API (Swagger):** [https://mi-router-cdmx.onrender.com/docs](https://mi-router-cdmx.onrender.com/docs)

Optimizador multimodal de rutas para la red de transporte público de la **Ciudad de México y Zona Metropolitana del Valle de México**, disponible en **Aplicación Web + API REST (FastAPI + Leaflet + Docker)** y **Aplicación de Escritorio (CustomTkinter + PyInstaller)**, combinando datos geográficos reales del **GTFS oficial de SEMOVI** y disponibilidad en tiempo real de **ECOBICI (API GBFS)**.

---

## Sistemas de transporte integrados (9 sistemas · 167 líneas + ECOBICI en vivo)

Red modelada como un **grafo multimodal dirigido de 9,191 nodos y 42,928 aristas** con coordenadas GPS reales, tarifas oficiales, logos diferenciados y vehículos animados sobre el mapa:

| Sistema | Líneas / Rutas | Tarifa | Conexiones clave |
| :--- | :--- | :---: | :--- |
| **Metro** | L1–L12, LA y LB (12 líneas) | \$5 MXN | Red troncal central (transbordo gratuito) |
| **Metrobús** | MB1–MB7 incl. MB4 Norte y Sur (8 rutas) | \$6 MXN | Corredores BRT en toda la CDMX |
| **Trolebús** | T1–T13 incl. T5A, T10 Elevado (\$7) y T11 Chalco (\$13) | \$4 MXN | Ejes viales, Iztapalapa y Chalco |
| **Cablebús** | CB1 (+ ramal Tlalpexco), CB2 y CB3 (4 tramos) | \$7 MXN | Indios Verdes, Constitución de 1917, Santa Marta y Constituyentes |
| **Tren Ligero** | TL1: Tasqueña ↔ Xochimilco (18 estaciones) | \$3 MXN | Tasqueña (Metro L2 y Trolebús T1/T7/T12) |
| **Tren Suburbano** | SUB1: Buenavista ↔ Cuautitlán (7 estaciones) | \$11.50 / \$26.50 / \$40 (por km) | Buenavista (LB, MB1/MB3/MB4) y Fortuna (Metro L6 Ferrería) |
| **Tren Interurbano "El Insurgente"** | INS1: Santa Fe ↔ Lerma ↔ Metepec ↔ Toluca ↔ Zinacantepec | \$60 MXN | Corredor ferroviario poniente CDMX–Toluca |
| **Pumabús (UNAM)** | PB1–PB11 y PB13 (12 rutas internas en CU) | Gratis (\$0) | Metro L3 Universidad, MB1 CU/CCU y Trolebús T7 |
| **RTP** | **114 rutas oficiales** con sentido real ida y vuelta (dirigido) | \$2 / \$4 / \$5 / \$7 MXN | Milpa Alta, Ajusco, Cuajimalpa, Santa Fe, Xochimilco, Circuito Bicentenario |
| **ECOBICI (en vivo · GBFS)** | **677 cicloestaciones** con bicis y puertos libres en tiempo real | \$0 (con membresía) | Primera y última milla / viajes urbanos directos en alcaldías centrales |

---

## Arquitectura algorítmica y benchmark (`Dijkstra` vs `A* ALT`)

Para escalar a **9,191 nodos y 42,928 aristas dirigidas** manteniendo tiempos de respuesta de pocos milisegundos:

- **Algoritmo A\* con Landmarks (ALT — *A\*, Landmarks & Triangle Inequality*):** precalcula cotas inferiores exactas desde y hacia 8 estaciones ancla estratégicas de la CDMX (100% admisibles incluso con cierres activos), manteniendo Dijkstra exacto en modo *Barata* (donde la tarifa no es monótona con la distancia).
- **Índice Espacial (*Spatial Grid* en $O(N)$):** celdas de ~275 m para conectar automáticamente las 114 rutas de RTP con los sistemas troncales a ≤ 250 m sin falsos transbordos por nombres repetidos.
- **Compresión GZip + Precalentamiento en segundo plano:** `/api/red` se comprime de `974 KB` a **`181 KB`** y el grafo + tabla ALT se inicializan al arrancar el servidor.

| Ruta de prueba (`9,191 nodos · 42,928 aristas`) | Dijkstra | **A\* ALT (Landmarks)** | Reducción de nodos |
| :--- | :---: | :---: | :---: |
| Cuatro Caminos → Xochimilco (`rapida`) | 2,193 nodos (`20.1 ms`) | **220 nodos (`3.3 ms`)** | **-90.0%** (6× más rápido) |
| Indios Verdes → Universidad (`rapida`) | 2,557 nodos (`26.5 ms`) | **123 nodos (`2.6 ms`)** | **-95.2%** (10× más rápido) |
| Observatorio → Pantitlán (`rapida`) | 1,307 nodos (`13.5 ms`) | **24 nodos (`0.7 ms`)** | **-98.2%** (19× más rápido) |
| Buenavista → Santa Fe (`rapida`) | 8,167 nodos (`76.6 ms`) | **35 nodos (`1.3 ms`)** | **-99.6%** (58× más rápido) |

---

## Características principales

- **Versión Web + API REST (`FastAPI` + `Leaflet` + `Docker`):**
  - Mapa real de calles de la CDMX (**OpenStreetMap** sin API key, modo oscuro/claro) con capas inteligentes (RTP y Ecobici opcionales para mantener el mapa limpio) y animación estación por estación.
  - **Pines locales (*Casa / Trabajo*) y GPS *Mi ubicación*:** calcula automáticamente la primera y última milla a pie desde cualquier calle hasta las mejores estaciones cercanas (o recomienda caminata directa por \$0 si están cerca).
  - **ECOBICI en tiempo real (API GBFS):** cliente con caché TTL (60 s para disponibilidad en vivo, 24 h para estaciones) y tolerancia a fallos.
  - API REST documentada con **Swagger UI (`/docs`)** y **ReDoc (`/redoc`)**:
    - `GET /health` — Estado del servicio (`GET`/`HEAD` para monitoreo 24/7).
    - `GET /api/red` — Red completa comprimida con GZip (9 sistemas, 167 líneas, GPS, 39 POIs).
    - `GET /api/buscar?q=...` — Búsqueda normalizada sin acentos por estación, ruta RTP o lugar famoso.
    - `GET /api/cercanas?lat=...&lon=...` — Estaciones abiertas más cercanas caminando a un pin GPS.
    - `GET /api/ecobici` — Disponibilidad en vivo de las 677 cicloestaciones (bicis y puertos libres).
    - `POST /api/ruta` — Cálculo óptimo multimodal (estaciones o pines, cierres por estación/tramo, accesibilidad, Ecobici y formato WhatsApp).
- **Experiencia pensada para cualquier usuario:**
  - **Mini-menú categorizado de 39 lugares populares** (*Aeropuerto AICM, Ángel, Basílica, Estadio Azteca, Foro Sol, UNAM, IPN, TAPO, Xochimilco, Soumaya...*).
  - **Cierres por Una estación o Tramo / Rango completo** y exclusión de sistemas o caminatas largas (`≤ 350 m`).
  - **Pines guardados y Rutas Favoritas** persistentes en `localStorage`, guía rápida de bienvenida y botón **Copiar / Enviar por WhatsApp**.

---

## Estructura del proyecto

```text
Mexico-City-Transit-Optimizer/
├── data/
│   └── red_transporte.json          # Base de datos unificada (167 líneas, GPS, tarifas, 39 POIs)
├── src/
│   ├── core/                        # Motor algorítmico compartido
│   │   ├── datos_red_transporte.py  # Cargador de red y parámetros desde JSON
│   │   ├── buscador_rutas.py        # Grafo dirigido, Spatial Grid O(N), A* ALT, pines y WhatsApp
│   │   └── ecobici_gbfs.py          # Cliente oficial GBFS ECOBICI en tiempo real con caché TTL
│   ├── api/                         # Backend API REST (FastAPI + Pydantic + GZip)
│   │   └── main.py                  # Endpoints REST, Swagger UI y servidor Web
│   └── desktop/                     # Cliente de escritorio Windows (CustomTkinter)
│       ├── interfaz.py              # Ventana principal de escritorio
│       ├── mapa_canvas.py           # Mapa offline con animación paso a paso
│       ├── iconos_transporte.py     # Logos vectoriales de sistemas y vehículos
│       └── favoritos.py             # Persistencia local de favoritos (%APPDATA%)
├── web/                             # Frontend Web (Leaflet + HTML/CSS/JS)
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/                           # 32 pruebas automatizadas (unittest)
│   ├── test_buscador_rutas.py
│   └── test_api.py
├── .github/workflows/ci.yml         # CI en GitHub Actions (pruebas en cada push)
├── Dockerfile                       # Contenedor Python 3.11-slim (usuario no-root)
├── docker-compose.yml               # Arranque local en un comando
├── render.yaml                      # Despliegue continuo (CD) en Render.com
├── interfaz.spec                    # Configuración de empaquetado PyInstaller (.exe)
├── requirements-web.txt             # Dependencias del servidor Web / API
└── requirements.txt                 # Dependencias de la app de escritorio
```

---

## Cómo ejecutar

### Opción 1 — Web + API REST en local (Python)

```bash
pip install -r requirements-web.txt
python -m uvicorn src.api.main:app --reload
```

Abre en tu navegador:
- **Aplicación Web:** `http://127.0.0.1:8000`
- **Swagger API Docs:** `http://127.0.0.1:8000/docs`

### Opción 2 — Con Docker (1 comando)

```bash
docker compose up --build
```

Disponible en `http://localhost:8000`.

### Opción 3 — Desplegar gratis en internet (Render.com)

1. Crea cuenta gratuita en [render.com](https://render.com) conectada a tu GitHub.
2. Elige **New → Blueprint** y selecciona este repositorio (`render.yaml` ya está configurado con `Dockerfile` y `/health`).
3. En ~2 minutos tendrás tu URL pública HTTPS gratuita lista para compartir en tu CV y LinkedIn.

### Opción 4 — Aplicación de escritorio (Windows)

```bash
pip install -r requirements.txt
python -m src.desktop.interfaz
```

Para generar el ejecutable `.exe`:

```bash
pip install pyinstaller
python -m PyInstaller --clean -y interfaz.spec
```

### Ejecutar todas las pruebas unitarias

```bash
python -m unittest discover -s tests -v
```

---

## Flujo de control de versiones (Git)

- **`main`**: contiene siempre la **versión estable más reciente** (`v2.0.0` → `v3.2.0` → `v4.0.0`) con despliegue continuo automático en Render.com.
- **`Desarrollo`**: rama activa de integración donde se desarrollan y prueban nuevas funciones antes de integrarlas a `main`.

---

## Contacto del creador

- **Fernando Hernández Juárez**
- LinkedIn: [linkedin.com/in/fernando-hernandez-juarez](https://www.linkedin.com/in/fernando-hernandez-juarez)
- GitHub: [github.com/Fernandohj/Mexico-City-Transit-Optimizer](https://github.com/Fernandohj/Mexico-City-Transit-Optimizer)

---

## Licencia y fuentes de datos

Distribuido bajo licencia **MIT** — consulta [LICENSE](LICENSE).
Datos geográficos basados en el paquete abierto **GTFS Estático de la Secretaría de Movilidad (SEMOVI CDMX)** bajo licencia CC-BY-4.0 y el feed oficial abierto **GBFS de ECOBICI CDMX**.

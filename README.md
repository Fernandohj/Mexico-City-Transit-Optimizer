# MI Router CDMX — Mexico City Transit Optimizer

[![Demo en Vivo](https://img.shields.io/badge/Demo%20en%20Vivo-MI%20Router%20CDMX-E4007C?style=for-the-badge&logo=render&logoColor=white)](https://mi-router-cdmx.onrender.com)
[![API Docs](https://img.shields.io/badge/API%20REST-Swagger%20UI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://mi-router-cdmx.onrender.com/docs)
[![CI Tests](https://github.com/Fernandohj/Mexico-City-Transit-Optimizer/actions/workflows/ci.yml/badge.svg)](https://github.com/Fernandohj/Mexico-City-Transit-Optimizer/actions/workflows/ci.yml)

> **Pruébala ahora en vivo:** [https://mi-router-cdmx.onrender.com](https://mi-router-cdmx.onrender.com) · **Documentación API (Swagger):** [https://mi-router-cdmx.onrender.com/docs](https://mi-router-cdmx.onrender.com/docs)  
> *(Hospedada en el plan gratuito de Render: si lleva inactiva >15 min, la primera carga puede tardar ~25–30 s mientras despierta el contenedor Docker).*

Optimizador multimodal de rutas para la red de transporte público de la **Ciudad de México y Zona Metropolitana del Valle de México**, disponible en **Aplicación Web + API REST (FastAPI + Leaflet + Docker)** y **Aplicación de Escritorio (CustomTkinter + PyInstaller)**, con datos geográficos reales del **GTFS oficial de SEMOVI**.

---

## Sistemas de transporte integrados (8 sistemas · 53 líneas)

Todos los sistemas cuentan con coordenadas GPS reales, tarifas oficiales, logos diferenciados (incluyendo el **Puma dorado UNAM**), escudos de línea y su propio vehículo animado tipo Waze:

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

---

## Características principales

- **Versión Web + API REST (`FastAPI` + `Leaflet` + `Docker`):**
  - Mapa real de calles de la CDMX (**OpenStreetMap** sin API key, con modo oscuro y claro) con las 53 líneas, clic directo en estaciones y **animación tipo Waze** estación por estación.
  - API REST documentada automáticamente con **Swagger UI (`/docs`)** y **ReDoc (`/redoc`)**:
    - `GET /health` — Estado del servicio.
    - `GET /api/red` — Red completa (líneas, GPS, colores, 39 POIs, metadatos).
    - `GET /api/buscar?q=...` — Búsqueda instantánea por estación o lugar famoso.
    - `POST /api/ruta` — Cálculo óptimo multimodal con cierres, accesibilidad y formato WhatsApp.
- **Cálculo dinámico con coordenadas GPS reales:**
  - Distancia geodésica (**Haversine**) con velocidad comercial por sistema y **caminata real en transbordos** (`4.5 km/h` con rodeo urbano `1.25`).
  - Tarifas oficiales por distancia del **Tren Suburbano** (`0–12.89 km`: \$11.50 · `12.90–25.59 km`: \$26.50 · `> 25.59 km`: \$40.00).
  - Separación geográfica de homónimos (`Hidalgo`, `Cuauhtémoc`, `Zaragoza`, `Centro Médico`, `Fortuna`, `Vasco de Quiroga`, `La Virgen`, `Nezahualpilli`, etc.).
- **Experiencia pensada para cualquier usuario:**
  - **Búsqueda por 39 lugares famosos (POIs):** *Aeropuerto AICM, Ángel de la Independencia, Basílica, Estadio Azteca, Foro Sol, UNAM, IPN, TAPO, Xochimilco, Soumaya...*
  - **Cierres por estación o por rango completo** (con opción de dejar abiertos o cerrados los extremos).
  - **Preferencias y accesibilidad:** excluir sistemas (*ej. Solo Metro*) y evitar caminatas largas (`≤ 350 m`).
  - **Rutas Favoritas persistentes** (`localStorage` en Web / `%APPDATA%` en Escritorio) y botón **Copiar / Enviar por WhatsApp**.

---

## Estructura del proyecto

```text
Mexico-City-Transit-Optimizer/
├── data/
│   └── red_transporte.json          # Base de datos unificada (53 líneas, GPS, tarifas, 39 POIs)
├── src/
│   ├── core/                        # Motor algorítmico compartido (grafos, GPS, Dijkstra)
│   │   ├── datos_red_transporte.py  # Cargador de red y parámetros desde JSON
│   │   └── buscador_rutas.py        # Grafo multimodal, Haversine, Suburbano y WhatsApp
│   ├── api/                         # Backend API REST (FastAPI + Pydantic)
│   │   └── main.py                  # Endpoints REST, Swagger UI y servidor Web
│   └── desktop/                     # Cliente de escritorio Windows (CustomTkinter)
│       ├── interfaz.py              # Ventana principal de escritorio
│       ├── mapa_canvas.py           # Mapa offline con animación paso a paso
│       ├── iconos_transporte.py     # Logos de los 8 sistemas y vehículos vectoriales
│       └── favoritos.py             # Persistencia local de favoritos (%APPDATA%)
├── web/                             # Frontend Web (Leaflet + HTML/CSS/JS)
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/                           # Pruebas automatizadas (unittest)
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

- **`main`**: contiene siempre la **versión estable más reciente** (`v2.0.0` → `v2.4.0` → `v3.0.3`) con despliegue continuo automático en Render.com.
- **`Desarrollo`**: rama activa de integración donde se desarrollan y prueban nuevas funciones antes de integrarlas a `main`.

---

## Contacto del creador

- **Fernando Hernández Juárez**
- LinkedIn: [linkedin.com/in/fernando-hernandez-juarez](https://www.linkedin.com/in/fernando-hernandez-juarez)
- GitHub: [github.com/Fernandohj/Mexico-City-Transit-Optimizer](https://github.com/Fernandohj/Mexico-City-Transit-Optimizer)

---

## Licencia y fuentes de datos

Distribuido bajo licencia **MIT** — consulta [LICENSE](LICENSE).
Datos geográficos basados en el paquete abierto **GTFS Estático de la Secretaría de Movilidad (SEMOVI CDMX)** bajo licencia CC-BY-4.0.

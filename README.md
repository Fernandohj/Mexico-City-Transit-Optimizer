# MI Router CDMX — Mexico City Transit Optimizer

Optimizador multimodal de rutas para la red de transporte público de la **Ciudad de México y Zona Metropolitana del Valle de México**, construido en Python con datos geográficos reales del **GTFS oficial de SEMOVI**, tiempos dinámicos por distancia y caminata, bloqueos por estación o rango y un mapa interactivo offline con animación tipo Waze.

---

## Sistemas de transporte integrados (8 sistemas · 53 líneas)

Todos los sistemas cuentan con coordenadas GPS reales, tarifas diferenciadas, logos oficiales estilizados, escudos de línea y su propio vehículo animado en el mapa:

| Sistema | Líneas / Rutas | Tarifa base | Conexiones clave |
| :--- | :--- | :---: | :--- |
| **Metro** | L1–L12, LA y LB (12 líneas) | \$5 MXN | Red troncal central (transbordo gratuito) |
| **Metrobús** | MB1–MB7 incl. MB4 Norte y Sur (8 rutas) | \$6 MXN | Corredores BRT en toda la CDMX |
| **Trolebús** | T1–T13 incl. T5A, T10 Elevado (\$7) y T11 Chalco (\$13) | \$4 MXN | Ejes viales, Iztapalapa y Chalco |
| **Cablebús** | CB1 (+ ramal Tlalpexco), CB2 y CB3 (4 tramos) | \$7 MXN | Indios Verdes, Constitución de 1917, Santa Marta y Constituyentes |
| **Tren Ligero** | TL1: Tasqueña ↔ Xochimilco (18 estaciones) | \$3 MXN | Tasqueña (Metro L2 y Trolebús T1/T7/T12) |
| **Tren Suburbano** | SUB1: Buenavista ↔ Cuautitlán (7 estaciones) | \$11.50 / \$26.50 / \$40 MXN (por km) | Buenavista (Metro LB, MB1/MB3/MB4) y Fortuna (Metro L6 Ferrería) |
| **Tren Interurbano "El Insurgente"** | INS1: Santa Fe ↔ Lerma ↔ Metepec ↔ Toluca ↔ Zinacantepec | \$60 MXN | Corredor ferroviario poniente CDMX–Toluca |
| **Pumabús (UNAM)** | PB1–PB11 y PB13 (12 rutas internas en Ciudad Universitaria) | Gratis (\$0) | Metro L3 Universidad, MB1 CU/CCU y Trolebús T7 |

---

## Características principales

- **Cálculo dinámico de tiempos con coordenadas GPS reales:**
  - Distancia geodésica (**Haversine**) entre estaciones con velocidad comercial diferenciada por sistema (Metro `34 km/h`, Metrobús `18 km/h`, Trolebús `15 km/h`, Cablebús `18 km/h`, Tren Ligero `26 km/h`, Suburbano `65 km/h`, El Insurgente `90 km/h`, Pumabús `18 km/h`).
  - **Caminata real en transbordos:** estima metros a pie (con factor de rodeo urbano `1.25`) a velocidad peatonal (`4.5 km/h`) más tiempo base de acceso/espera.
  - Separación geográfica de **estaciones homónimas** (como `Hidalgo`, `Cuauhtémoc`, `Zaragoza`, `Centro Médico`, `Fortuna`, `Vasco de Quiroga`, `La Virgen`, `Nezahualpilli`) y transbordos explícitos por alias.
- **Optimización multiobjetivo (Dijkstra lexicográfico):**
  - **Rápida:** minimiza estrictamente el tiempo (desempata por menor costo).
  - **Barata:** minimiza estrictamente el costo en MXN (desempata por menor tiempo).
  - **Equilibrada:** balancea tiempo y costo.
- **Cierres individuales y por rangos:**
  - Permite bloquear una estación específica o un rango completo de una línea (con opción de cerrar o mantener abiertos los extremos como terminales provisionales), visible al instante en el mapa.
- **Interfaz amigable con identidad Movilidad Integrada (MI CDMX):**
  - **Mapa interactivo 100 % offline** con zoom, arrastre, filtros independientes para los 8 sistemas y **selección directa haciendo clic en cualquier estación**.
  - **Animación estación por estación con vehículo tipo Waze:** un ícono dinámico (tren del Metro, Metrobús, Trolebús con astas, cabina de Cablebús, Tren Ligero, Suburbano, tren bala El Insurgente, Pumabús UNAM o peatón en transbordo) recorre la ruta e ilumina cada estación al llegar a ella.
  - **Buscador rápido universal + 39 lugares famosos (POIs):** busca cualquier estación **o lugar emblemático de la CDMX** (*Aeropuerto AICM, Ángel de la Independencia, Basílica, Estadio Azteca, Foro Sol, UNAM, IPN, TAPO, Xochimilco, Soumaya...*) y asígnalo como Origen (`A`) o Destino (`B`) en 1 clic.
  - **Preferencias y accesibilidad:** permite activar/desactivar cualquier sistema (*ej. Solo Metro* o *evitar Trolebús*) y **evitar caminatas largas en transbordos (`≤ 350 m`)**.
  - **Compartir por WhatsApp:** botón **Copiar para WhatsApp** que genera un itinerario limpio con emojis, tiempos, caminata y costo listo para pegar.
  - **Rutas Favoritas persistentes (`★`):** guarda tus trayectos frecuentes (ej. *Casa → Trabajo*) y ejecútalos con un clic.
  - **Tarifas reales por distancia en Tren Suburbano:** calcula automáticamente viaje corto (`0–12.89 km`: \$11.50), viaje medio (`12.90–25.59 km`: \$26.50) y viaje largo (`> 25.59 km`: \$40.00).
  - **Tarjetas visuales de itinerario** con logos de transporte, escudos oficiales de color, selector de tema (`Oscuro / Claro / Sistema`) y ventana de **Contacto / Redes del creador**.

---

## Estructura del proyecto

```text
Mexico-City-Transit-Optimizer/
├── interfaz.py              # Aplicación de escritorio (CustomTkinter + favoritos + contacto)
├── mapa_canvas.py           # Mapa georreferenciado offline, capas y animación paso a paso
├── iconos_transporte.py     # Logos de los 8 sistemas (incl. Puma UNAM), escudos y vehículos Waze
├── favoritos.py             # Persistencia local de rutas favoritas (%APPDATA%)
├── buscador_rutas.py        # Grafo multimodal, tiempos GPS, tarifas Suburbano y Dijkstra
├── datos_red_transporte.py  # Cargador de parámetros, colores, coordenadas y metadatos desde JSON
├── red_transporte.json      # Base de datos unificada (53 líneas, GPS, colores, homónimos, alias)
├── interfaz.spec            # Configuración de empaquetado PyInstaller (.exe)
├── requirements.txt         # Dependencias de Python (customtkinter, Pillow)
└── tests/
    └── test_buscador_rutas.py  # Pruebas unitarias automatizadas
```

---

## Instalación y uso

### 1. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 2. Ejecutar la aplicación de escritorio

```bash
python interfaz.py
```

### 3. Modo consola

```bash
python buscador_rutas.py
```

### 4. Ejecutar pruebas unitarias

```bash
python -m unittest discover -s tests -v
```

### 5. Generar ejecutable `.exe` (Windows)

```bash
pip install pyinstaller
python -m PyInstaller --clean -y interfaz.spec
```

El ejecutable autocontenido se genera en `dist/interfaz.exe`.

---

## Flujo de control de versiones (Git)

- **`main`**: contiene siempre la **versión estable más reciente** (etiquetada con versiones semánticas: `v2.0.0`, `v2.1.0`, `v2.2.0`...).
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

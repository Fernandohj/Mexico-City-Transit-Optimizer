# MI Router CDMX — Mexico City Transit Optimizer

Optimizador multimodal de rutas para la red de **Movilidad Integrada de la Ciudad de México** (**Metro, Metrobús, Trolebús y Cablebús**), con tiempos de recorrido y caminata calculados con coordenadas GPS oficiales (SEMOVI GTFS), bloqueo por estación o rango completo y mapa interactivo con animación paso a paso.

---

## Características principales

- **Red multimodal completa (4 sistemas, 38 líneas, ~1,000 estaciones):**
  - **Metro:** Líneas L1 a L12, LA y LB.
  - **Metrobús:** Líneas MB1 a MB7 (incluyendo MB4 Norte y Sur).
  - **Trolebús:** Líneas T1 a T13 (incluyendo T5A, T10 Elevado y T11 Chalco–Santa Marta).
  - **Cablebús:** Líneas CB1 (+ ramal Tlalpexco), CB2 y CB3.
- **Tiempos dinámicos basados en coordenadas GPS reales:**
  - Distancia geodésica (Haversine) entre estaciones y velocidades comerciales diferenciadas por sistema.
  - Cálculo de **caminata real en transbordos** (velocidad promedio `4.5 km/h` con factor de rodeo urbano y espera en andén).
  - Separación de estaciones homónimas por zona geográfica y transbordos explícitos por alias.
- **Optimización multiobjetivo (Dijkstra lexicográfico):**
  - **Rápida:** minimiza estrictamente el tiempo (desempata por menor costo).
  - **Barata:** minimiza estrictamente el costo en MXN (desempata por menor tiempo).
  - **Equilibrada:** balancea tiempo y tarifa.
- **Cierres individuales y por rangos:**
  - Permite bloquear una estación específica o un rango completo de una línea (con opción de cerrar o mantener abiertos los extremos como terminales provisionales).
- **Interfaz de escritorio con identidad Movilidad Integrada y mapa interactivo offline:**
  - Mapa georreferenciado con colores oficiales de SEMOVI, zoom/arrastre, filtros por capa y **animación estación por estación**.
  - Selector de tema en vivo (`Oscuro / Claro / Sistema`).

---

## Estructura del proyecto

```text
Mexico-City-Transit-Optimizer/
├── interfaz.py              # Interfaz de escritorio (CustomTkinter)
├── mapa_canvas.py           # Mapa interactivo offline y animación de ruta
├── buscador_rutas.py        # Grafo multimodal, tiempos GPS, cierres por rango y Dijkstra
├── datos_red_transporte.py  # Cargador de parámetros, colores y coordenadas desde JSON
├── red_transporte.json      # Base de datos (líneas, tarifas, homónimos, alias, colores y GPS)
├── interfaz.spec            # Configuración de empaquetado PyInstaller (.exe)
├── requirements.txt         # Dependencias de Python
└── tests/
    └── test_buscador_rutas.py  # Pruebas unitarias (integridad de red, GPS, Cablebús, rangos)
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

El ejecutable se genera en `dist/interfaz.exe`.

---

## Flujo de control de versiones (Git)

- **`main`**: contiene siempre la **versión estable más reciente** (etiquetada con versiones semánticas como `v2.0.0`).
- **`Desarrollo`**: rama activa de integración donde se prueban nuevas funciones antes de integrarlas a `main`.

---

## Licencia

Distribuido bajo licencia **MIT**. Consulta [LICENSE](LICENSE) para más detalles.
Datos geográficos basados en el paquete abierto **GTFS Estático de SEMOVI (CDMX)** bajo licencia CC-BY-4.0.

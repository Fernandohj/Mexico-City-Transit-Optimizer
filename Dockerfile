FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_ROOT_USER_ACTION=ignore \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

# Instalar dependencias ligeras del servidor web (sin tkinter/GUI de escritorio)
COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt

# Copiar motor, datos, API y frontend web
COPY red_transporte.json datos_red_transporte.py buscador_rutas.py api.py ./
COPY web ./web

# Ejecutar como usuario sin privilegios (buena práctica de seguridad en producción)
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Respeta la variable PORT inyectada por Render / Railway / Fly.io
CMD ["sh", "-c", "uvicorn api:app --host 0.0.0.0 --port ${PORT:-8000}"]

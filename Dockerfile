# Imagen de la aplicación LeakedCheck (Python + Flask)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

# Primero las dependencias, para aprovechar la caché de Docker
COPY requirements.txt .
# Tiempo de espera y reintentos ampliados por si la conexión es lenta
RUN pip install --no-cache-dir --default-timeout=120 --retries 10 -r requirements.txt

COPY app ./app

# La aplicación no se ejecuta como root
RUN useradd --create-home leakedcheck
USER leakedcheck

EXPOSE 5000

# Un único proceso (worker) para que el planificador diario no se ejecute por duplicado
CMD ["gunicorn", "--workers", "1", "--threads", "4", "--bind", "0.0.0.0:5000", "app:create_app()"]

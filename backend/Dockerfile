# The SlabMeUp backend as a container, for any host that runs one (Fly.io, Render,
# Cloud Run, ...). Build from this folder:
#   docker build -t slabmeup-backend .
#   docker run -p 8000:8000 --env-file .env slabmeup-backend
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENVIRONMENT=production \
    PORT=8000

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py schemas.py ./
COPY services ./services

RUN useradd --create-home --uid 1000 app
USER app

EXPOSE 8000
# Hosts tell the app which port to use through $PORT
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]

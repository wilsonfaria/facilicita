FROM python:3.12-slim-bookworm

# TZ: horário de Brasília no log, nas datas da planilha e nas faixas dos comprovantes (o compose pode trocar)
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PLAYWRIGHT_BROWSERS_PATH=/ms-playwright DATA_DIR=/data TZ=America/Sao_Paulo
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 tzdata && rm -rf /var/lib/apt/lists/*

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt && playwright install --with-deps chromium && rm -rf /var/lib/apt/lists/*

COPY app ./app
COPY itens_exemplo.csv .
RUN useradd -m -u 1000 app && mkdir -p /data && chown -R app /data /srv
USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

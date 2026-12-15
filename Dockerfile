FROM node:24-bookworm-slim AS ui
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
COPY data/sample_sops.json /data/sample_sops.json
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STATE_DIR=/var/lib/opspilot OMP_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 tesseract-ocr tesseract-ocr-hin tesseract-ocr-ben && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 10001 ops && install -d -o ops -g ops /var/lib/opspilot
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY data /app/data
COPY --from=ui /web/dist /app/frontend/dist
USER ops
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=3)"
CMD ["python","-m","uvicorn","main:app","--host","0.0.0.0","--port","8000","--workers","1","--no-proxy-headers"]

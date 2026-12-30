# KOCH Spool – filamentlager (KOCH Engineering, Henrik J. Koch, Denmark)
# Bygger på både arm64 (Raspberry Pi 5) og amd64.

# 1) Filamentkataloget bygges fra OpenPrintTag-databasen (kører på byggemaskinens egen arkitektur)
FROM --platform=$BUILDPLATFORM python:3.12-slim AS catalog
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir pyyaml
ARG CATALOG_BUST=0
RUN git clone --depth 1 https://github.com/OpenPrintTag/openprinttag-database /src
COPY tools/build_catalog.py /build_catalog.py
RUN python /build_catalog.py /src/data /catalog.json.gz

# 2) Selve appen
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN pip install "fastapi>=0.110" "uvicorn[standard]>=0.29" python-multipart Pillow reportlab "qrcode>=7.4" pypdfium2 "cbor2~=5.7.1" "ndeflib~=0.3.3" "pyyaml>=6"
WORKDIR /app
COPY app/ /app/
COPY docs/ /app/docs/
COPY --from=catalog /catalog.json.gz /app/catalog.json.gz
ARG GIT_SHA=dev
ARG BUILD_NUM=0
ARG BUILD_DATE=
ENV APP_SHA=$GIT_SHA APP_BUILD=$BUILD_NUM APP_BUILD_DATE=$BUILD_DATE DATA_DIR=/data
RUN sed -i "s/__APP_SHA__/$GIT_SHA/g" /app/static/index.html && mkdir -p /data
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')" || exit 1
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]

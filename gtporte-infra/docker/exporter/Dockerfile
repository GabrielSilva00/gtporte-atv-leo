FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY docker/exporter/requirements.txt .
RUN pip install -r requirements.txt
COPY docker/exporter/exporter.py .
RUN useradd -r -u 10001 exporter
USER 10001
EXPOSE 9200
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:9200/metrics')" || exit 1
CMD ["python", "exporter.py"]

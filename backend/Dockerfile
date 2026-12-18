FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
ENV FASTEMBED_CACHE_PATH=/opt/fastembed
ENV EMBEDDING_MODEL=${EMBEDDING_MODEL}
RUN python -c "from fastembed import TextEmbedding; import os; TextEmbedding(model_name='${EMBEDDING_MODEL}', cache_dir=os.environ['FASTEMBED_CACHE_PATH'], threads=1)"
COPY . .
RUN useradd --system --uid 10001 app \
    && mkdir -p /data/uploads \
    && chown -R app:app /data /opt/fastembed
USER app

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

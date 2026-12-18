FROM python:3.12-slim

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

CMD ["python", "worker_main.py"]

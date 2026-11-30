FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MODEL_PATH=/app/model/model.pth \
    RABBITMQ_HOST=rabbitmq \
    RABBITMQ_PORT=5672 \
    API_URL=http://api:8000

WORKDIR /app

# Wheel CPU de PyTorch: evita arrastrar dependencias CUDA (~2 GB).
RUN pip install --no-cache-dir "torch>=2.2,<3" --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY recsys_core/ ./recsys_core/
COPY model/ ./model/
COPY reports/ ./reports/
COPY tests/ ./tests/
COPY api.py worker.py app.py ./

RUN useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000 8501

CMD ["python", "-m", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]

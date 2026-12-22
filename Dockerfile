FROM python:3.12-slim
WORKDIR /srv/truthlens
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m appuser && mkdir instance && chown appuser:appuser instance
COPY app/ app/
COPY data/ data/
COPY models/ models/
COPY web/dist/ web/dist/
USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

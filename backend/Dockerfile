FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Log tingkat info memuat alamat WebSocket lengkap, termasuk token mesin analitik.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn --factory app.main:create_app --log-level warning --host 0.0.0.0 --port 8000"]

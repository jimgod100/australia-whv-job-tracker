FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home tracker && mkdir -p /home/tracker/.local/share/whv /home/tracker/.local/share/sync-control && chmod 700 /home/tracker/.local/share/whv /home/tracker/.local/share/sync-control && chown -R tracker:tracker /home/tracker/.local
COPY app ./app
RUN pip install --no-cache-dir --no-deps .
COPY . .
USER tracker
EXPOSE 8000
CMD ["sh", "-c", "chmod 700 /home/tracker/.local/share/whv && alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]

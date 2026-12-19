FROM python:3.11-slim
WORKDIR /app
COPY requirements-web.txt .
RUN python -m pip install --no-cache-dir -r requirements-web.txt
COPY backend ./backend
COPY core ./core
COPY frontend ./frontend
COPY models ./models
COPY config.py resource_paths.py ./
COPY scripts ./scripts
CMD ["python", "-m", "backend.web"]

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MALLOC_ARENA_MAX=2 AKCIE_DATA=/tmp/kompas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py srovnani.json ./
COPY web ./web
RUN useradd --create-home kompas
USER kompas
CMD ["python", "server.py"]

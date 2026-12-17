FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ src/

RUN pip install --no-cache-dir -e "."

EXPOSE 8101

CMD ["sh", "-c", "uvicorn alpha_engine.main:app --host 0.0.0.0 --port ${ALPHA_PORT:-8101}"]

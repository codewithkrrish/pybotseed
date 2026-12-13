FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY bot ./bot
COPY run.py .

RUN useradd --create-home botuser && mkdir -p logs && chown -R botuser:botuser /app
USER botuser

# Pass configuration at runtime, never bake the token into the image:
#   docker build -t pybotseed .
#   docker run --env-file .env pybotseed
CMD ["python", "run.py"]

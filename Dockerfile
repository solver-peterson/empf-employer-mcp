FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY pyproject.toml LICENSE ./
COPY empf_employer ./empf_employer

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8080

CMD ["python3", "-m", "empf_employer", "serve-http", "--host", "0.0.0.0"]

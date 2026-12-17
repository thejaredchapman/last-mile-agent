FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev \
    && useradd --system app \
    && mkdir /var/lib/oms /var/lib/app && chown app /var/lib/oms /var/lib/app
USER app
EXPOSE 8080
CMD ["/app/.venv/bin/uvicorn", "--factory", "legacy_oms.app:app_from_env", "--host", "0.0.0.0", "--port", "8080"]

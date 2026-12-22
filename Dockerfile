FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV DATA_DIR=/app/data
ENV APP_ROOT=/app
ENV PYTHONPATH=/app

COPY pyproject.toml uv.lock ./
COPY kb ./kb
COPY agent ./agent
COPY app ./app
COPY eval ./eval
COPY tests ./tests
COPY README.md ./
COPY .streamlit ./.streamlit
COPY data ./data
COPY seed ./seed

RUN uv sync --no-dev
RUN uv run python -c "from kb.pipeline.embed import embed_texts; embed_texts(['warmup italiano english'])"

EXPOSE 8501 8502
CMD ["uv", "run", "streamlit", "run", "app/chat/app.py", "--server.port", "8501", "--server.address", "0.0.0.0"]

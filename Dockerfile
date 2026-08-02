FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install --yes --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements-prod.txt .
# The runtime needs none of the build tooling. Removing pip and setuptools
# after the install drops setuptools' path-traversal advisory and the msgpack
# copy vendored inside pip, neither of which the application imports.
RUN python -m pip install --upgrade pip \
    && pip install --requirement requirements-prod.txt \
    && pip uninstall --yes pip setuptools \
    && rm -rf /usr/local/lib/python3.12/site-packages/pkg_resources

COPY app ./app
COPY scripts ./scripts
COPY static ./static
COPY templates ./templates

RUN groupadd --system app \
    && useradd --system --gid app --create-home app \
    && chown --recursive app:app /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl --fail --silent http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

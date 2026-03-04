ARG BAKU_PYTHON_VERSION=3.13

FROM artifactory.cd-tech26.de/docker/n26/n26-certs:latest@sha256:351573d757f5fec5cac4bcfe487c365a18ffbb8cb367484c0ee96771fe5bc45e AS n26-certs
RUN cat /certs/*.crt > /certs/cert.crt

# --------------------------
# Environment's requirements
# --------------------------
FROM artifactory.cd-tech26.de/docker/python:${BAKU_PYTHON_VERSION}-slim-bookworm AS base

# Copy certificates
COPY --from=n26-certs /certs/cert.crt /cert/cert.crt
COPY --from=n26-certs /certs/* /usr/local/share/ca-certificates/
RUN /usr/sbin/update-ca-certificates

ARG N26_ENV
ARG LOG_DIR=/home/ubuntu/etl_logs
ARG ARGON_DIR=argon

# Consolidated environment variables
ENV REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    LOG_DIR=${LOG_DIR} \
    PYROOT=/pyroot \
    PYTHONUSERBASE=/pyroot \
    PATH=/pyroot/bin:$PATH \
    N26_ENV=${N26_ENV}

# Install required system dependencies
RUN set -ex \
    && apt-get update \
    && apt-get upgrade -yq \
    && apt-get install -y --no-install-recommends \
        libpq-dev \
        default-libmysqlclient-dev \
        git \
        curl \
        gnupg \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install MSSQL dependencies in separate layer for better caching
RUN set -ex \
    && curl -sSL -O https://packages.microsoft.com/config/debian/$(grep VERSION_ID /etc/os-release | cut -d '"' -f 2 | cut -d '.' -f 1)/packages-microsoft-prod.deb \
    && dpkg -i packages-microsoft-prod.deb \
    && rm packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y msodbcsql17 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# --------------------------
# Application's requirements
# --------------------------
FROM base AS requirements

WORKDIR /app

# Copy requirements first for better caching
COPY ./requirements ./requirements/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_USER=1 \
    PIP_IGNORE_INSTALLED=1

RUN --mount=type=cache,target=/root/.cache/pip \
    set -ex \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        gcc \
        unzip \
    && pip install --user --upgrade pip==25.1.1 \
    && pip install --user --upgrade --no-compile --disable-pip-version-check awscli==1.43.5 \
    && pip install --user --no-compile --disable-pip-version-check -r requirements/core-requirements.txt -r requirements/api-requirements.txt \
    && rm -rf /var/lib/apt/lists/*

# Installing argon2 artifacts in a separate layer, otherwise Artifactory is too slow
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=secret,id=n26_pip_index_url \
    set -ex \
    && PIP_EXTRA_INDEX_URL=$(cat /run/secrets/n26_pip_index_url) \
      pip install --user --no-compile --disable-pip-version-check argon2==2.6.1719

# Clean up Python cache
ARG BAKU_PYTHON_VERSION
RUN find $PYROOT/lib/python${BAKU_PYTHON_VERSION} \( -name '*.c' -o -name '*.pxd' -o -name '*.pyd' \) -delete \
    && find $PYROOT/lib/python${BAKU_PYTHON_VERSION} -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true

# ----------------
# Production Image
# ----------------
FROM base AS live

LABEL service="baku" \
      version="2.0.0"

WORKDIR /app

# ensure log dir exists
RUN mkdir -p $LOG_DIR

# Copy Baku application files and dependencies
COPY --from=requirements $PYROOT/lib/ $PYROOT/lib/
COPY --from=requirements $PYROOT/bin/ $PYROOT/bin/
COPY ./helm/*.sh .
COPY ./configs ./configs
COPY ./pipelines ./pipelines
COPY ./src .

# Development Image
FROM live AS dev
COPY ./requirements/dev-requirements.txt ./requirements/
RUN --mount=type=cache,target=/root/.cache/pip \
    set -ex \
    && pip install --user --no-compile --disable-pip-version-check -r requirements/dev-requirements.txt
COPY pyproject.toml wait-for-local-services.sh ./
COPY ./tests ./tests

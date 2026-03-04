ARG AIRFLOW_VERSION=2.11.0
ARG PYTHON_VERSION=3.12

FROM artifactory.cd-tech26.de/docker/apache/airflow:${AIRFLOW_VERSION}-python${PYTHON_VERSION}

# Install N26 certificates for internal services
USER root

# Copy certificates from N26 certs image
COPY --from=artifactory.cd-tech26.de/docker/n26/n26-certs:latest@sha256:351573d757f5fec5cac4bcfe487c365a18ffbb8cb367484c0ee96771fe5bc45e /certs/*.crt /usr/local/share/ca-certificates/
RUN update-ca-certificates

# Install system dependencies required for Python packages
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        curl \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements files as root and set ownership
COPY --chown=airflow:root requirements/airflow-requirements.txt /tmp/airflow-requirements.txt
COPY --chown=airflow:root requirements/airflow-constraints-2.11.0-py3.12.txt /tmp/airflow-constraints-2.11.0-py3.12.txt

# Switch back to airflow user
USER airflow

# Set working directory
WORKDIR /opt/airflow

# Install Airflow requirements with constraints
# Use --mount=type=secret for N26 Artifactory credentials
RUN --mount=type=secret,id=n26_pip_index_url,uid=50000 \
    if [ -f /run/secrets/n26_pip_index_url ]; then \
        export PIP_EXTRA_INDEX_URL=$(cat /run/secrets/n26_pip_index_url); \
    fi && \
    pip install --no-cache-dir -r /tmp/airflow-requirements.txt

# Set environment variables
ENV REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    AIRFLOW_HOME=/opt/airflow \
    PYTHONPATH=/opt/airflow

# Healthcheck
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=30s \
  CMD curl -f http://localhost:8080/health || exit 1

# Default command (overridden by docker-compose)
CMD ["airflow", "webserver"]

FROM artifactory.cd-tech26.de/docker/python:3.12-slim-bullseye

ENV config=$config
ENV credentials=$credentials

LABEL maintainer="dataengineering-dwh@n26.com"
LABEL service=baku_ui

WORKDIR /app

COPY ./ui/requirements.txt ui/

RUN pip install --upgrade pip==24.3

RUN set -ex \
    && buildDeps=' \
    build-essential \
    python3-dev \
    ' \
    && apt-get update -yqq \
    && apt-get install -yqq --no-install-recommends $buildDeps \
    && apt-get install graphviz -y \
    && pip install --no-cache-dir --upgrade --upgrade-strategy=eager -r /app/ui/requirements.txt \
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf \
    /var/lib/apt/lists/* \
    /tmp/* \
    /var/tmp/* \
    /usr/share/man \
    /usr/share/doc \
    /usr/share/doc-base

# Copy source code and resources
COPY ./ui /app/ui
# Copy pipelines
COPY ./pipelines ./pipelines

EXPOSE 5000/tcp

WORKDIR /app/ui

CMD python3 ui.py --config $config --credentials $credentials

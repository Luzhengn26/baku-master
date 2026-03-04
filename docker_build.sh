#!/usr/bin/env bash
set -e
set -o pipefail

REGISTRY=artifactory.cd-tech26.de/docker-n26
REPOSITORY=n26
TAG="$(git rev-parse --short=6 HEAD)"

# Note! Argon dependency is required by Baku1 and Baku2
# First time for local testing, ensure it is cloned in the root directory of this repository

# Build Baku v2
echo "Building Baku v2 ..."
DOCKER_BUILDKIT=1 docker build -f Dockerfile \
            --target live \
            --cache-from type=registry,ref=${REGISTRY}/${REPOSITORY}/baku-v2:latest \
            --secret id=n26_pip_index_url,env=N26_PIP_INDEX_URL \
            --platform linux/amd64 \
            -t ${REGISTRY}/${REPOSITORY}/baku-v2:${TAG} \
            -t ${REGISTRY}/${REPOSITORY}/baku-v2:latest .

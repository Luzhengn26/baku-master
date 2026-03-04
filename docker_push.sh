#!/usr/bin/env bash
set -e

REGISTRY=artifactory.cd-tech26.de/docker-n26
REPOSITORY=n26
TAG="$(git rev-parse --short=6 HEAD)"

# TODO: replace with simpple "docker push ..." once we deprecate Jenkins workflow
echo ">>> Pushing Baku v2 to registry ${REGISTRY} with tag ${TAG}."
if ! docker push ${REGISTRY}/${REPOSITORY}/baku-v2:${TAG}; then
  echo ">>> Push failed. Checking if image already exists in registry..."
  if docker manifest inspect ${REGISTRY}/${REPOSITORY}/baku-v2:${TAG} > /dev/null 2>&1; then
    echo ">>> Image ${REGISTRY}/${REPOSITORY}/baku-v2:${TAG} already exists. Skipping."
    exit 0
  else
    echo ">>> Image ${REGISTRY}/${REPOSITORY}/baku-v2:${TAG} does not exist in registry. Failing."
    exit 1
  fi
fi

echo ">>> Pushing Baku v2 to registry ${REGISTRY} with tag latest."
docker push ${REGISTRY}/${REPOSITORY}/baku-v2:latest

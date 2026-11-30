#!/usr/bin/env bash
# Constrói as imagens do projeto. O código vem do GitHub (REPO_URL#REPO_REF) — nada do
# repositório original é alterado.
set -euo pipefail
cd "$(dirname "$0")/.."
REPO_URL="${REPO_URL:-https://github.com/GabrielSilva00/gtporte.git}"
REPO_REF="${REPO_REF:-main}"
TAG="${TAG:-latest}"
export DOCKER_BUILDKIT=1

args=(--build-arg "REPO_URL=$REPO_URL" --build-arg "REPO_REF=$REPO_REF")
docker build "${args[@]}" -f docker/web/Dockerfile --build-arg APP_DIR=.               -t "gtporte/web-admin:$TAG" .
docker build "${args[@]}" -f docker/web/Dockerfile --build-arg APP_DIR=estudante-app   -t "gtporte/web-estudante:$TAG" .
docker build "${args[@]}" -f docker/web/Dockerfile --build-arg APP_DIR=motorista-app   -t "gtporte/web-motorista:$TAG" .
docker build "${args[@]}" -f docker/migrator/Dockerfile -t "gtporte/migrator:$TAG" .
docker build -f docker/exporter/Dockerfile -t "gtporte/exporter:$TAG" .
echo "imagens construídas (tag $TAG)"

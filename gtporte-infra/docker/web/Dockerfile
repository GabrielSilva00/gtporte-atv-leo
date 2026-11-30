# syntax=docker/dockerfile:1.7
#
# Imagem dos front-ends do GTPORTE (admin, estudante, motorista).
# O código-fonte é baixado direto do GitHub no build (ADD git), então o
# repositório original NÃO é modificado nem copiado para este repositório.
#
#   docker build -f docker/web/Dockerfile --build-arg APP_DIR=.               -t gtporte/web-admin .
#   docker build -f docker/web/Dockerfile --build-arg APP_DIR=estudante-app   -t gtporte/web-estudante .
#   docker build -f docker/web/Dockerfile --build-arg APP_DIR=motorista-app   -t gtporte/web-motorista .
#
# As variáveis VITE_* são embutidas no bundle pelo Vite em tempo de build.
# Para ter UMA imagem válida em qualquer ambiente, o build usa marcadores
# (__SUPABASE_URL__ etc.) que o entrypoint troca pelos valores reais quando
# o container sobe (ver 40-runtime-config.sh).

ARG REPO_URL=https://github.com/GabrielSilva00/gtporte.git
ARG REPO_REF=main

FROM node:22-alpine AS build
ARG REPO_URL
ARG REPO_REF
ARG APP_DIR=.
WORKDIR /src
ADD --keep-git-dir=false ${REPO_URL}#${REPO_REF} /src
WORKDIR /src/${APP_DIR}
RUN npm ci --no-audit --no-fund
ENV VITE_SUPABASE_URL=__SUPABASE_URL__ \
    VITE_SUPABASE_ANON_KEY=__SUPABASE_ANON_KEY__ \
    VITE_URL_APP_ESTUDANTE=__URL_APP_ESTUDANTE__ \
    VITE_URL_APP_MOTORISTA=__URL_APP_MOTORISTA__
RUN npm run build

FROM nginxinc/nginx-unprivileged:1.27-alpine AS runtime
ARG APP_DIR=.
LABEL org.opencontainers.image.title="gtporte-web" \
      org.opencontainers.image.source="https://github.com/GabrielSilva00/gtporte"
COPY docker/web/default.conf /etc/nginx/conf.d/default.conf
COPY --chmod=0755 docker/web/40-runtime-config.sh /docker-entrypoint.d/40-runtime-config.sh
COPY --from=build --chown=nginx:nginx /src/${APP_DIR}/dist /usr/share/nginx/html
EXPOSE 8080 8081
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1

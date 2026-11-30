# syntax=docker/dockerfile:1.7
# Job de provisionamento do banco: aplica as migrations do projeto (baixadas
# do GitHub no build, sem alterar o repositório), cria o papel de monitoramento
# e o primeiro usuário administrador.
ARG REPO_URL=https://github.com/GabrielSilva00/gtporte.git
ARG REPO_REF=main

FROM alpine:3.20 AS fetch
RUN apk add --no-cache git
ARG REPO_URL
ARG REPO_REF
RUN git clone --depth 1 --branch "${REPO_REF}" "${REPO_URL}" /src

FROM postgres:15-alpine
RUN apk add --no-cache curl jq
COPY --from=fetch /src/supabase/migrations /migrations
COPY --chmod=0755 docker/migrator/migrate.sh /usr/local/bin/migrate.sh
ENTRYPOINT ["/usr/local/bin/migrate.sh"]

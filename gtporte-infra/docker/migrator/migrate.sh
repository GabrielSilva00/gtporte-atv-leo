#!/bin/sh
# Aplica migrations em ordem numérica, de forma idempotente.
# Variáveis: PGHOST PGPORT PGUSER PGPASSWORD PGDATABASE
#            AUTH_URL SERVICE_ROLE_KEY ADMIN_EMAIL ADMIN_PASSWORD ADMIN_LOGIN ADMIN_NOME
#            MONITOR_PASSWORD
set -eu

: "${PGHOST:=db}" "${PGPORT:=5432}" "${PGUSER:=supabase_admin}" "${PGDATABASE:=postgres}"
: "${AUTH_URL:=http://auth:9999}"
export PGHOST PGPORT PGUSER PGDATABASE
PSQL="psql -v ON_ERROR_STOP=1 -X -q"

log() { echo "[migrator] $*"; }

# 1) Espera o Postgres e os schemas criados pelo GoTrue (auth) e Storage (storage).
#    As migrations do projeto referenciam auth.users e storage.buckets.
log "aguardando banco e schemas auth/storage..."
i=0
until $PSQL -tA -c "select to_regclass('auth.users') is not null and to_regclass('storage.buckets') is not null" 2>/dev/null | grep -q '^t$'; do
  i=$((i+1)); [ "$i" -gt 120 ] && { log "timeout esperando auth.users/storage.buckets"; exit 1; }
  sleep 2
done

# 2) Controle de versão de migrations
$PSQL -c "create schema if not exists infra;
          create table if not exists infra.migrations(name text primary key, applied_at timestamptz not null default now());"

for f in $(ls /migrations/*.sql | sort); do
  n=$(basename "$f")
  if [ "$($PSQL -tA -c "select 1 from infra.migrations where name='$n'")" = "1" ]; then
    log "já aplicada: $n"; continue
  fi
  log "aplicando: $n"
  $PSQL -1 -f "$f"
  $PSQL -c "insert into infra.migrations(name) values ('$n')"
done

# 3) Papel somente-leitura para exporters (ignora RLS para contar registros)
if [ -n "${MONITOR_PASSWORD:-}" ]; then
  log "configurando papel gtporte_monitor"
  $PSQL -v mp="$MONITOR_PASSWORD" <<'SQL'
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'gtporte_monitor') then
    create role gtporte_monitor login bypassrls;
  end if;
end $$;
select format('alter role gtporte_monitor with password %L', :'mp') \gexec
grant pg_monitor to gtporte_monitor;
grant usage on schema public to gtporte_monitor;
grant select on all tables in schema public to gtporte_monitor;
alter default privileges in schema public grant select on tables to gtporte_monitor;
SQL
fi

# 4) Primeiro administrador (passo 3 do README do projeto), via API admin do GoTrue
if [ -n "${ADMIN_EMAIL:-}" ] && [ -n "${ADMIN_PASSWORD:-}" ] && [ -n "${SERVICE_ROLE_KEY:-}" ]; then
  EXISTE=$($PSQL -tA -c "select count(*) from auth.users where email = '${ADMIN_EMAIL}'")
  if [ "$EXISTE" = "0" ]; then
    log "criando administrador ${ADMIN_EMAIL}"
    BODY=$(jq -n --arg e "$ADMIN_EMAIL" --arg p "$ADMIN_PASSWORD" \
                 --arg n "${ADMIN_NOME:-Administrador}" --arg l "${ADMIN_LOGIN:-admin}" \
      '{email:$e,password:$p,email_confirm:true,user_metadata:{nome:$n,tipo:"admin",login:$l}}')
    curl -fsS -X POST "${AUTH_URL}/admin/users" \
      -H "Authorization: Bearer ${SERVICE_ROLE_KEY}" -H "apikey: ${SERVICE_ROLE_KEY}" \
      -H "Content-Type: application/json" -d "$BODY" >/dev/null
  else
    log "administrador já existe"
  fi
fi

log "concluído"

#!/usr/bin/env bash
# Teste de fumaça fim a fim (funciona para Compose e para kind: mesmas portas no host).
set -uo pipefail
cd "$(dirname "$0")/.."
set -a; [[ -f .env ]] && source .env; set +a

API="${PUBLIC_API_URL:-http://localhost:8000}"
fail=0
check() { # nome, comando...
  local name="$1"; shift
  if "$@" >/dev/null 2>&1; then echo "  OK   $name"; else echo "  FALHA $name"; fail=1; fi
}

# Repete por até ~2 min (o Prometheus precisa fazer o primeiro scrape depois do deploy)
check_retry() {
  local name="$1"; shift
  for _ in $(seq 1 12); do
    if "$@" >/dev/null 2>&1; then echo "  OK   $name"; return; fi
    sleep 10
  done
  echo "  FALHA $name"; fail=1
}

echo "== Aplicação =="
check "gateway /healthz"        curl -fsS "$API/healthz"
check "auth /health"            curl -fsS "$API/auth/v1/health" -H "apikey: $ANON_KEY"
check "rest responde"           curl -sS -o /dev/null -w '%{http_code}' "$API/rest/v1/" -H "apikey: $ANON_KEY"
check "front admin"             curl -fsS http://localhost:8080/
check "front estudante"         curl -fsS http://localhost:8082/
check "front motorista"         curl -fsS http://localhost:8083/
check "marcadores de config substituídos" bash -c "! curl -fsS http://localhost:8080/ | grep -q '__SUPABASE_URL__'"

echo "== Login do administrador (GoTrue) =="
check "login admin" bash -c "curl -fsS -X POST '$API/auth/v1/token?grant_type=password' \
  -H 'apikey: $ANON_KEY' -H 'Content-Type: application/json' \
  -d '{\"email\":\"${ADMIN_EMAIL:-admin@gtporte.local}\",\"password\":\"$ADMIN_PASSWORD\"}' | grep -q access_token"

echo "== Observabilidade =="
check "prometheus ready"        curl -fsS http://localhost:9090/-/ready
check "grafana health"          curl -fsS http://localhost:3000/api/health
# alvos de scrape: nenhum 'down' (aguarda até ~2 min)
sleep_ok=0; for _ in $(seq 1 12); do
down=$(curl -fsS http://localhost:9090/api/v1/targets 2>/dev/null | python3 -c "
import json,sys
d=json.load(sys.stdin)['data']['activeTargets']
print(sum(1 for t in d if t['health']!='up'))" 2>/dev/null || echo 99)
[[ "$down" == "0" ]] && break; sleep 10; done
if [[ "$down" == "0" ]]; then echo "  OK   todos os alvos do Prometheus estão UP"; else echo "  FALHA $down alvo(s) do Prometheus DOWN"; fail=1; fi
check_retry "métrica de negócio no Prometheus" bash -c "curl -fsS 'http://localhost:9090/api/v1/query?query=gtporte_estudantes_ativos' | grep -q '\"result\":\[{'"
check "dashboard provisionado" bash -c "curl -fsS -u admin:$GRAFANA_ADMIN_PASSWORD 'http://localhost:3000/api/search?query=GTPORTE' | grep -q dashboard"

exit $fail

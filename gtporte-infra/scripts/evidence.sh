#!/usr/bin/env bash
# Evidências de texto (saída de comandos) + prints. Uso: scripts/evidence.sh compose|k8s
set -uo pipefail
cd "$(dirname "$0")/.."
set -a; [[ -f .env ]] && source .env; set +a
MODE="${1:?uso: evidence.sh compose|k8s}"
OUT="evidencias/$MODE"; mkdir -p "$OUT"

if [[ "$MODE" == "compose" ]]; then
  docker compose ps -a                                   > "$OUT/docker-compose-ps.txt"
  docker compose config --services                       > "$OUT/docker-compose-services.txt"
  docker images --filter 'reference=gtporte/*'           > "$OUT/docker-images.txt"
  docker compose logs --no-color --tail=40 alert-sink    > "$OUT/alert-sink-logs.txt" 2>&1
else
  { kubectl get nodes -o wide
    echo; kubectl get ns
    echo; kubectl -n gtporte get all,pvc,hpa,cm,secret
    echo; kubectl -n monitoring get all,pvc
  } > "$OUT/kubectl-get-all.txt" 2>&1
  kubectl -n gtporte get pods -o wide                    > "$OUT/kubectl-pods-wide.txt" 2>&1
  kubectl -n gtporte describe deploy web-admin           > "$OUT/kubectl-describe-web-admin.txt" 2>&1
  kubectl top nodes                                      > "$OUT/kubectl-top.txt" 2>&1
  kubectl top pods -A                                   >> "$OUT/kubectl-top.txt" 2>&1
  kubectl -n gtporte logs job/migrator --tail=60         > "$OUT/migrator-logs.txt" 2>&1
  kubectl -n monitoring logs deploy/alert-sink --tail=60 > "$OUT/alert-sink-logs.txt" 2>&1
fi
./scripts/smoke-test.sh | tee "$OUT/smoke-test.txt"
python3 scripts/capture_evidence.py --env "$MODE" --out "$OUT"

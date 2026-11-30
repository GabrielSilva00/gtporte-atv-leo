#!/usr/bin/env bash
# Provoca uma falha controlada para demonstrar o alerta do Grafana disparando.
# Uso: scripts/demo-alert.sh compose|k8s [stop|start]
set -euo pipefail
cd "$(dirname "$0")/.."
MODE="${1:?compose|k8s}"; ACTION="${2:-stop}"

if [[ "$MODE" == "compose" ]]; then
  [[ "$ACTION" == stop ]] && docker compose stop web-estudante || docker compose start web-estudante
else
  [[ "$ACTION" == stop ]] && kubectl -n gtporte scale deploy/web-estudante --replicas=0 \
                          || kubectl -n gtporte scale deploy/web-estudante --replicas=2
fi
if [[ "$ACTION" == stop ]]; then
  echo "web-estudante parado. O alerta 'Componente GTPORTE fora do ar' dispara em ~3-4 min"
  echo "(2 min de 'for' + intervalo de avaliação de 1 min). Veja:"
  echo "  Grafana > Alerting > Alert rules    e    logs do alert-sink (webhook recebido)"
fi

#!/usr/bin/env bash
# Sobe o cluster Kubernetes local (kind), constrói/carrega as imagens e faz o deploy.
# Requisitos: docker, kind, kubectl, python3.
set -euo pipefail
cd "$(dirname "$0")/.."

for c in docker kind kubectl python3; do command -v "$c" >/dev/null || { echo "faltando: $c"; exit 1; }; done

./scripts/gen-secrets.sh
python3 tools/generate.py

if ! kind get clusters | grep -qx gtporte; then
  kind create cluster --config k8s/kind-config.yaml
fi
kubectl config use-context kind-gtporte >/dev/null

if [[ "${SKIP_BUILD:-0}" != "1" ]]; then ./scripts/build-images.sh; fi
for img in web-admin web-estudante web-motorista migrator exporter; do
  kind load docker-image "gtporte/$img:latest" --name gtporte
done

# metrics-server (necessário ao HPA e ao `kubectl top`); kind usa certificados autoassinados
if ! kubectl -n kube-system get deploy metrics-server >/dev/null 2>&1; then
  kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
  kubectl -n kube-system patch deploy metrics-server --type=json \
    -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
fi

kubectl delete job migrator -n gtporte --ignore-not-found
kubectl apply -k k8s

echo "aguardando os componentes..."
kubectl -n gtporte rollout status statefulset/db --timeout=300s
for d in auth rest storage gateway web-admin web-estudante web-motorista exporter-gtporte exporter-postgres; do
  kubectl -n gtporte rollout status deploy/$d --timeout=300s
done
kubectl -n gtporte wait --for=condition=complete job/migrator --timeout=600s
for d in prometheus grafana kube-state-metrics alert-sink; do
  kubectl -n monitoring rollout status deploy/$d --timeout=300s
done

cat <<EOF

Pronto! (senhas em k8s/app/secrets.env e k8s/monitoring/secrets.env)
  Admin      http://localhost:8080     Estudante  http://localhost:8082
  Motorista  http://localhost:8083     API        http://localhost:8000
  Grafana    http://localhost:3000     Prometheus http://localhost:9090
EOF

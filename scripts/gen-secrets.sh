#!/usr/bin/env bash
# Gera segredos e os JWTs (anon / service_role) assinados com o JWT_SECRET.
# Saída: .env (Compose) e k8s/*/secrets.env (Kubernetes). Ambos estão no .gitignore.
# Uso: ./scripts/gen-secrets.sh [--force]
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ -f .env && "${1:-}" != "--force" ]]; then
  echo ".env já existe (use --force para recriar)"; exit 0
fi

python3 - <<'PY'
import base64, hashlib, hmac, json, secrets, time, pathlib

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def jwt(secret, role):
    h = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    p = b64(json.dumps({"role": role, "iss": "gtporte", "iat": int(time.time()),
                        "exp": int(time.time()) + 10 * 365 * 86400}, separators=(",", ":")).encode())
    s = b64(hmac.new(secret.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
    return f"{h}.{p}.{s}"

pw = lambda n=24: secrets.token_urlsafe(n).replace("-", "x").replace("_", "y")
jwt_secret = secrets.token_hex(32)
v = {
    "POSTGRES_PASSWORD": pw(),
    "JWT_SECRET": jwt_secret,
    "ANON_KEY": jwt(jwt_secret, "anon"),
    "SERVICE_ROLE_KEY": jwt(jwt_secret, "service_role"),
    "MONITOR_PASSWORD": pw(),
    "ADMIN_EMAIL": "admin@gtporte.local",
    "ADMIN_LOGIN": "admin",
    "ADMIN_PASSWORD": pw(12) + "A1!",
    "GRAFANA_ADMIN_PASSWORD": pw(12),
}
pathlib.Path(".env").write_text(
    "# Gerado por scripts/gen-secrets.sh — NÃO versionar\n"
    + "\n".join(f"{k}={x}" for k, x in v.items())
    + "\nPUBLIC_API_URL=http://localhost:8000\nPUBLIC_URL_ADMIN=http://localhost:8080\n"
      "PUBLIC_URL_ESTUDANTE=http://localhost:8082\nPUBLIC_URL_MOTORISTA=http://localhost:8083\n"
      "REPO_URL=https://github.com/GabrielSilva00/gtporte.git\nREPO_REF=main\n"
      "ALERT_WEBHOOK_URL=http://alert-sink:8080/\nALERT_EMAIL=alertas@gtporte.local\n")
pathlib.Path("k8s/app").mkdir(parents=True, exist_ok=True)
pathlib.Path("k8s/monitoring").mkdir(parents=True, exist_ok=True)
pathlib.Path("k8s/monitoring/secrets.env").write_text("GRAFANA_ADMIN_PASSWORD=%s\n" % v["GRAFANA_ADMIN_PASSWORD"])
pathlib.Path("k8s/app/secrets.env").write_text(
    "\n".join(f"{k}={v[k]}" for k in
              ("POSTGRES_PASSWORD", "JWT_SECRET", "ANON_KEY", "SERVICE_ROLE_KEY", "MONITOR_PASSWORD",
               "ADMIN_EMAIL", "ADMIN_LOGIN", "ADMIN_PASSWORD")) + "\n")
print("OK: .env e k8s/*/secrets.env gerados")
print("Admin do app   :", v["ADMIN_LOGIN"], "/ senha em .env (ADMIN_PASSWORD)")
print("Grafana        : admin / senha em .env (GRAFANA_ADMIN_PASSWORD)")
PY
chmod 600 .env k8s/app/secrets.env k8s/monitoring/secrets.env

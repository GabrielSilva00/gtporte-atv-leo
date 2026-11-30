# GTPORTE — Infraestrutura (Docker, Kubernetes, Prometheus, Grafana)

## O que o projeto é e como foi empacotado

O GTPORTE é um conjunto de **3 SPAs** (admin na raiz, `estudante-app/`, `motorista-app/`) que falam com
**Supabase** (Postgres + Auth + Storage + RLS). Não há servidor próprio, então:

| Peça | Solução |
|---|---|
| Front-ends | 3 imagens nginx (`docker/web/Dockerfile`, build multi-stage com Node 22). Config (`SUPABASE_URL`, chave anon) é injetada **na subida do container** — uma imagem serve qualquer ambiente |
| Banco | imagem pronta `supabase/postgres` |
| API | imagens prontas `supabase/gotrue`, `postgrest/postgrest`, `supabase/storage-api` atrás de um gateway nginx (substitui o Kong) |
| Migrations / 1º admin | job `migrator` aplica `supabase/migrations/*.sql` em ordem, de forma idempotente, e cria o admin |
| Instrumentação | `exporter-gtporte` (Python): métricas de negócio lidas do Postgres por um papel somente-leitura + probes HTTP de todos os componentes |

## 1) Docker Compose

```bash
./scripts/gen-secrets.sh        
docker compose up -d --build    
./scripts/smoke-test.sh           
```

| Serviço | URL |
|---|---|
| Painel admin | http://localhost:8080 — login `admin`, senha em `.env` (`ADMIN_PASSWORD`) |
| App estudante / motorista | http://localhost:8082 / http://localhost:8083 |
| API (gateway) | http://localhost:8000 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 — `admin` / `GRAFANA_ADMIN_PASSWORD` do `.env` |
| cAdvisor | http://localhost:8088 |

## 2) Kubernetes (kind, 1 control-plane + 2 workers)

```bash
./scripts/kind-up.sh    
kubectl -n gtporte get all
kubectl -n monitoring get all
```

## 3) Prometheus

- Containers: cAdvisor (Compose) / kubelet-cAdvisor via API server (K8s) → `container_*`.
- Projeto: `gtporte_estudantes{status_documental}`, `gtporte_alocacoes_ativas{situacao}`, `gtporte_rotas{status}`,
  `gtporte_veiculos`, `gtporte_motoristas`, `gtporte_documentos`, `gtporte_presencas_hoje`,
  `gtporte_probe_success{target}`, `gtporte_probe_duration_seconds{target}`.
- Banco, nginx e host: `pg_*`, `nginx_*`, `node_*`.
- Regras de apoio em `compose/monitoring/prometheus/rules.yml` (aba *Alerts*).

## 4) Grafana — dashboard e alertas

Os JSON/YAML são gerados por `tools/generate.py`.

- Dashboard **GTPORTE — Visão geral**: saúde geral, disponibilidade/latência por componente, CPU/memória/rede por
  container ou pod, reinícios, nginx, PostgreSQL e painéis de negócio.
- Alertas (pasta *GTPORTE*): componente fora do ar, PostgreSQL indisponível, latência alta, CPU alta, container
  reiniciando, fila de espera de alocação alta, documentos pendentes acumulando.
- Notificação: *contact point* **webhook** (`ALERT_WEBHOOK_URL`, por padrão o `alert-sink`, que registra o payload
  em log) e **e-mail** para alertas `critical` (`ALERT_EMAIL`; exige configurar SMTP do Grafana).
  Para Slack/Teams/Telegram, troque o tipo do receiver em `tools/generate.py`.

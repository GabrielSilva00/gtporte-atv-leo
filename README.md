# GTPORTE — Infraestrutura (Docker, Kubernetes, Prometheus, Grafana)

Provisionamento automático do projeto [`GabrielSilva00/gtporte`](https://github.com/GabrielSilva00/gtporte)
**sem alterar uma linha dele**: os Dockerfiles baixam o código direto do GitHub no build
(`ADD <repo>#<ref>`), e toda a instrumentação é feita por componentes externos.

```
                     navegador
      ┌───────────────┼──────────────────────────┐
      ▼               ▼                          ▼
 web-admin:8080  web-estudante:8082        web-motorista:8083      (nginx + SPA React/Vite)
      └───────────────┬──────────────────────────┘
                      ▼  VITE_SUPABASE_URL
               gateway:8000  (nginx)      /auth/v1  /rest/v1  /storage/v1
                ┌─────┼───────────┐
                ▼     ▼           ▼
              auth   rest      storage          ← Supabase self-hosted (GoTrue, PostgREST, Storage)
                └─────┼───────────┘
                      ▼
                  db (supabase/postgres 15)   ← migrator aplica supabase/migrations/*.sql + 1º admin

 Observabilidade
  cAdvisor / kubelet ─┐  métricas de container (CPU, memória, rede, reinícios)
  node-exporter ──────┤  host
  postgres-exporter ──┤  banco
  nginx-exporter ×4 ──┤  front-ends e gateway
  exporter-gtporte ───┤  NEGÓCIO (estudantes, rotas, alocações…) + probes de cada componente
  kube-state-metrics ─┘  (só K8s) réplicas, restarts, fases
            └────► Prometheus :9090 ────► Grafana :3000 (dashboard + alertas → webhook/e-mail)
```

## O que o projeto é e como foi empacotado

O GTPORTE é um conjunto de **3 SPAs** (admin na raiz, `estudante-app/`, `motorista-app/`) que falam com
**Supabase** (Postgres + Auth + Storage + RLS). Não há servidor próprio, então:

| Peça | Solução |
|---|---|
| Front-ends | 3 imagens nginx (`docker/web/Dockerfile`, build multi-stage com Node 22). Config (`SUPABASE_URL`, chave anon) é injetada **na subida do container** — uma imagem serve qualquer ambiente |
| Banco | imagem pronta `supabase/postgres` |
| API | imagens prontas `supabase/gotrue`, `postgrest/postgrest`, `supabase/storage-api` atrás de um gateway nginx (substitui o Kong) |
| Migrations / 1º admin | job `migrator` aplica `supabase/migrations/*.sql` em ordem, de forma idempotente, e cria o admin (README do projeto, passo 3) |
| Instrumentação | `exporter-gtporte` (Python): métricas de negócio lidas do Postgres por um papel somente-leitura + probes HTTP de todos os componentes |

## 1) Docker Compose

```bash
./scripts/gen-secrets.sh          # cria .env (senhas, JWT_SECRET, ANON_KEY, SERVICE_ROLE_KEY)
docker compose up -d --build      # ou: make up
./scripts/smoke-test.sh           # teste fim a fim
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
./scripts/kind-up.sh      # cria cluster, builda e carrega imagens, aplica `kubectl apply -k k8s`
kubectl -n gtporte get all
kubectl -n monitoring get all
```

Estrutura (`k8s/`): `app/` (namespace `gtporte`: StatefulSet do Postgres com PVC, Deployments com probes,
requests/limits, 2 réplicas dos front-ends/gateway/PostgREST, HPA, Job de migração, Secrets/ConfigMaps via
kustomize) e `monitoring/` (namespace `monitoring`: Prometheus com RBAC e service discovery, kube-state-metrics,
node-exporter, Grafana provisionado, receptor de webhook). Os mesmos endereços/portas do Compose são expostos no
host pelos NodePorts (`k8s/kind-config.yaml`). Em outro cluster, ajuste `gtporte-config` em `k8s/app/kustomization.yaml`
(URLs públicas) e publique as imagens (o CI as envia ao GHCR).

## 3) Prometheus

- Containers: cAdvisor (Compose) / kubelet-cAdvisor via API server (K8s) → `container_*`.
- Projeto: `gtporte_estudantes{status_documental}`, `gtporte_alocacoes_ativas{situacao}`, `gtporte_rotas{status}`,
  `gtporte_veiculos`, `gtporte_motoristas`, `gtporte_documentos`, `gtporte_presencas_hoje`,
  `gtporte_probe_success{target}`, `gtporte_probe_duration_seconds{target}`.
- Banco, nginx e host: `pg_*`, `nginx_*`, `node_*`.
- Regras de apoio em `compose/monitoring/prometheus/rules.yml` (aba *Alerts*).

## 4) Grafana — dashboard e alertas

Tudo provisionado por arquivo (nada manual). Os JSON/YAML são gerados por `tools/generate.py`.

- Dashboard **GTPORTE — Visão geral**: saúde geral, disponibilidade/latência por componente, CPU/memória/rede por
  container ou pod, reinícios, nginx, PostgreSQL e painéis de negócio.
- Alertas (pasta *GTPORTE*): componente fora do ar, PostgreSQL indisponível, latência alta, CPU alta, container
  reiniciando, fila de espera de alocação alta, documentos pendentes acumulando.
- Notificação: *contact point* **webhook** (`ALERT_WEBHOOK_URL`, por padrão o `alert-sink`, que registra o payload
  em log) e **e-mail** para alertas `critical` (`ALERT_EMAIL`; exige configurar SMTP do Grafana).
  Para Slack/Teams/Telegram, troque o tipo do receiver em `tools/generate.py`.

Demonstrar um alerta disparando:

```bash
./scripts/demo-alert.sh compose stop      # (ou k8s) derruba o web-estudante
docker compose logs -f alert-sink         # webhook recebido em ~3-4 min
./scripts/demo-alert.sh compose start
```

## 5) Evidências (prints)

```bash
pip install playwright && playwright install chromium
./scripts/evidence.sh compose     # ou k8s → pasta evidencias/<modo>/
```

Gera os prints (dashboard, regras de alerta, contact points, targets e alerts do Prometheus, telas dos apps) e
saídas de `docker compose ps` / `kubectl get all`, `kubectl top`, logs do migrator, etc.
**O workflow do GitHub Actions faz isso automaticamente** e publica o resultado como artefato
(*Actions → run → Artifacts → evidencias-compose / evidencias-k8s*), incluindo o alerta disparando.

## Evidências já geradas (pasta `evidencias/`)

Geradas automaticamente pelo CI, em alta resolução (2x):

| Pasta | Conteúdo |
|---|---|
| `evidencias/compose/` | `docker compose ps`, imagens, smoke test, dashboard do Grafana, regras de alerta, contact points, targets/alerts do Prometheus, telas dos 3 apps |
| `evidencias/k8s/` | `kubectl get all` (nós, pods, services, deployments, HPA), `kubectl top`, logs do migrator, mesmos prints do Grafana/Prometheus/apps |
| `evidencias/compose-alerta/`, `evidencias/k8s-alerta/` | com o `web-estudante` derrubado: alerta **firing** no Grafana e payload recebido pelo webhook |

## 6) CI/CD (`.github/workflows/ci.yml`)

1. **validate**: arquivos gerados em dia, sintaxe, hadolint, `docker compose config`, `promtool`, kustomize + kubeconform.
2. **publish-images** (push na `main`): imagens para `ghcr.io/<owner>/gtporte-*`.
3. **e2e-compose** e **e2e-k8s**: sobem tudo (Compose / kind), rodam o smoke test, geram prints e derrubam um
   componente para provar o alerta.

## Limitações conhecidas

- **Realtime** do Supabase e a **Edge Function** `enviar-push` não estão na stack: o app funciona, mas sem
  atualização em tempo real e sem Web Push. O gateway devolve 404 em `/realtime/v1/`.
- As métricas do nginx vêm do `stub_status` (conexões e requisições, sem códigos HTTP por rota).
- Dados de demonstração: a migration `0004_seed.sql` do projeto é aplicada junto com as demais.
- Tags das imagens de terceiros estão fixadas; se alguma tiver sido descontinuada, ajuste em
  `docker-compose.yml` e `k8s/**`.
- O `estudante-app` não faz parte do CI do projeto original; se o `tsc` dele falhar no build, o erro aparece no
  `docker build` da imagem `web-estudante`.

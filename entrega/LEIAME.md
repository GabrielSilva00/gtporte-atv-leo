# Entrega — prints e evidências

| Item pedido | Arquivos |
|---|---|
| Dashboard do Grafana | `01` (Docker Compose), `02` (Kubernetes) |
| Visualização do cluster Kubernetes e deployment | `03` nós e namespaces, `04` pods/deployments/services do app, `05` monitoramento, `06` uso de recursos |
| Docker Compose | `07` containers em execução |
| Prometheus coletando métricas | `08` (Kubernetes), `09` (Docker Compose) |
| Alertas do Grafana | `10` regras, `11` contact points, `12` alerta disparado, `13` alerta no Prometheus, `14` payload recebido pelo webhook |

Código de provisionamento: este repositório (Dockerfiles, `docker-compose.yml`, `k8s/`, `compose/monitoring`, `.github/workflows/ci.yml`).
Os arquivos brutos gerados pelo CI continuam em `evidencias/`.

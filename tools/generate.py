#!/usr/bin/env python3
"""Gera dashboards e regras de alerta do Grafana (Compose e Kubernetes) e
sincroniza arquivos compartilhados para dentro de k8s/ (o kustomize não lê
arquivos fora do diretório raiz do overlay).

Uso: python3 tools/generate.py
"""
import json
import pathlib
import shutil
import textwrap

ROOT = pathlib.Path(__file__).resolve().parent.parent
DS = {"type": "prometheus", "uid": "prometheus"}

# --------------------------------------------------------------------------
# Seletores por ambiente
# --------------------------------------------------------------------------
ENVS = {
    "compose": {
        "title": "GTPORTE — Visão geral (Docker Compose)",
        "uid": "gtporte-compose",
        "group": "service",
        "sel": 'container_label_com_docker_compose_service!=""',
        "cpu": 'sum by (service) (label_replace(rate(container_cpu_usage_seconds_total{container_label_com_docker_compose_service!=""}[2m]), "service", "$1", "container_label_com_docker_compose_service", "(.*)"))',
        "mem": 'sum by (service) (label_replace(container_memory_working_set_bytes{container_label_com_docker_compose_service!=""}, "service", "$1", "container_label_com_docker_compose_service", "(.*)"))',
        "rx": 'sum by (service) (label_replace(rate(container_network_receive_bytes_total{container_label_com_docker_compose_service!=""}[2m]), "service", "$1", "container_label_com_docker_compose_service", "(.*)"))',
        "tx": 'sum by (service) (label_replace(rate(container_network_transmit_bytes_total{container_label_com_docker_compose_service!=""}[2m]), "service", "$1", "container_label_com_docker_compose_service", "(.*)"))',
        "running": 'count(container_last_seen{container_label_com_docker_compose_service!=""})',
        "restarts": 'changes(container_start_time_seconds{container_label_com_docker_compose_service!=""}[15m])',
        "restart_legend": "{{container_label_com_docker_compose_service}}",
        "cpu_alert": 'max by (container_label_com_docker_compose_service) (rate(container_cpu_usage_seconds_total{container_label_com_docker_compose_service!=""}[5m]))',
        "restart_alert": 'max by (container_label_com_docker_compose_service) (changes(container_start_time_seconds{container_label_com_docker_compose_service!=""}[15m]))',
        "restart_threshold": 2,
    },
    "k8s": {
        "title": "GTPORTE — Visão geral (Kubernetes)",
        "uid": "gtporte-k8s",
        "group": "pod",
        "sel": 'namespace="gtporte",container!="",container!="POD"',
        "cpu": 'sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="gtporte",container!="",container!="POD"}[2m]))',
        "mem": 'sum by (pod) (container_memory_working_set_bytes{namespace="gtporte",container!="",container!="POD"})',
        "rx": 'sum by (pod) (rate(container_network_receive_bytes_total{namespace="gtporte"}[2m]))',
        "tx": 'sum by (pod) (rate(container_network_transmit_bytes_total{namespace="gtporte"}[2m]))',
        "running": 'sum(kube_pod_status_phase{namespace="gtporte",phase="Running"})',
        "restarts": 'increase(kube_pod_container_status_restarts_total{namespace="gtporte"}[15m])',
        "restart_legend": "{{pod}}/{{container}}",
        "cpu_alert": 'max by (pod) (rate(container_cpu_usage_seconds_total{namespace="gtporte",container!="",container!="POD"}[5m]))',
        "restart_alert": 'max by (pod) (increase(kube_pod_container_status_restarts_total{namespace="gtporte"}[15m]))',
        "restart_threshold": 2,
    },
}


# --------------------------------------------------------------------------
# Construção de painéis
# --------------------------------------------------------------------------
class Board:
    def __init__(self, env):
        self.env, self.panels, self.id = env, [], 0
        self.y = 0

    def _base(self, title, kind, x, y, w, h, targets, unit=None, desc=None):
        self.id += 1
        p = {"id": self.id, "title": title, "type": kind, "datasource": DS,
             "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": targets,
             "fieldConfig": {"defaults": {}, "overrides": []}, "options": {}}
        if unit:
            p["fieldConfig"]["defaults"]["unit"] = unit
        if desc:
            p["description"] = desc
        return p

    @staticmethod
    def t(expr, legend="", instant=False):
        return {"refId": "A", "expr": expr, "legendFormat": legend, "instant": instant,
                "datasource": DS}

    def row(self, title):
        self.id += 1
        self.panels.append({"id": self.id, "type": "row", "title": title, "collapsed": False,
                            "gridPos": {"x": 0, "y": self.y, "w": 24, "h": 1}, "panels": []})
        self.y += 1

    def stat(self, title, expr, x, w=4, unit=None, thresholds=None, mappings=None, desc=None):
        p = self._base(title, "stat", x, self.y, w, 4, [self.t(expr, instant=True)], unit, desc)
        d = p["fieldConfig"]["defaults"]
        d["thresholds"] = {"mode": "absolute", "steps": thresholds or [{"color": "green", "value": None}]}
        if mappings:
            d["mappings"] = mappings
        p["options"] = {"reduceOptions": {"calcs": ["lastNotNull"]}, "colorMode": "background",
                        "graphMode": "none", "textMode": "value"}
        self.panels.append(p)

    def ts(self, title, exprs, x, w=12, h=8, unit=None, legend=None, stack=False, desc=None, ymax=None):
        targets = []
        for i, e in enumerate(exprs):
            tt = self.t(e, legend[i] if legend else "")
            tt["refId"] = chr(65 + i)
            targets.append(tt)
        p = self._base(title, "timeseries", x, self.y, w, h, targets, unit, desc)
        p["fieldConfig"]["defaults"]["custom"] = {"lineWidth": 2, "fillOpacity": 15 if stack else 8,
                                                  "stacking": {"mode": "normal" if stack else "none"}}
        if ymax is not None:
            p["fieldConfig"]["defaults"]["max"] = ymax
        p["options"] = {"legend": {"displayMode": "table", "placement": "bottom", "calcs": ["lastNotNull", "max"]},
                        "tooltip": {"mode": "multi", "sort": "desc"}}
        self.panels.append(p)

    def bars(self, title, expr, legend, x, w=6, h=7, desc=None):
        p = self._base(title, "bargauge", x, self.y, w, h, [self.t(expr, legend, instant=True)], None, desc)
        p["options"] = {"reduceOptions": {"calcs": ["lastNotNull"]}, "orientation": "horizontal",
                        "displayMode": "gradient", "showUnfilled": True}
        p["fieldConfig"]["defaults"]["min"] = 0
        self.panels.append(p)

    def next(self, h):
        self.y += h

    def dashboard(self):
        return {
            "uid": self.env["uid"], "title": self.env["title"], "tags": ["gtporte"],
            "timezone": "browser", "schemaVersion": 39, "version": 1, "refresh": "10s",
            "time": {"from": "now-30m", "to": "now"}, "editable": True,
            "panels": self.panels, "templating": {"list": []}, "annotations": {"list": []},
        }


def build(name):
    e = ENVS[name]
    b = Board(e)
    up_map = [{"type": "value", "options": {"0": {"text": "FORA", "color": "red"}, "1": {"text": "OK", "color": "green"}}}]
    red_green = [{"color": "red", "value": None}, {"color": "green", "value": 1}]

    b.row("Saúde geral")
    b.stat("Componentes no ar", "sum(gtporte_probe_success) / count(gtporte_probe_success)", 0, unit="percentunit",
           thresholds=[{"color": "red", "value": None}, {"color": "orange", "value": 0.85}, {"color": "green", "value": 1}],
           desc="Fração dos probes sintéticos (front-ends, gateway, auth, rest, storage) respondendo")
    b.stat("PostgreSQL", "min(pg_up)", 4, thresholds=red_green, mappings=up_map)
    b.stat("Containers rodando", e["running"], 8)
    b.stat("Conexões no banco", "sum(pg_stat_activity_count)", 12,
           thresholds=[{"color": "green", "value": None}, {"color": "orange", "value": 60}, {"color": "red", "value": 90}])
    b.stat("Estudantes ativos", "sum(gtporte_estudantes_ativos)", 16)
    b.stat("Alocações em fila", 'sum(gtporte_alocacoes_ativas{situacao="fila_espera"}) or vector(0)', 20,
           thresholds=[{"color": "green", "value": None}, {"color": "orange", "value": 20}, {"color": "red", "value": 50}])
    b.next(4)

    b.row("Disponibilidade e latência (checagens sintéticas)")
    b.ts("Disponibilidade por componente", ["gtporte_probe_success"], 0, legend=["{{target}}"], ymax=1.1)
    b.ts("Latência por componente", ["gtporte_probe_duration_seconds"], 12, unit="s", legend=["{{target}}"])
    b.next(8)

    g = e["group"]
    b.row("Containers")
    b.ts("CPU por " + g, [e["cpu"]], 0, unit="percentunit", legend=["{{%s}}" % g], stack=True)
    b.ts("Memória por " + g, [e["mem"]], 12, unit="bytes", legend=["{{%s}}" % g], stack=True)
    b.next(8)
    b.ts("Rede — recebido", [e["rx"]], 0, unit="Bps", legend=["{{%s}}" % g])
    b.ts("Rede — enviado", [e["tx"]], 12, unit="Bps", legend=["{{%s}}" % g])
    b.next(8)
    b.ts("Reinícios (últimos 15 min)", [e["restarts"]], 0, legend=[e["restart_legend"]],
         desc="Compose: mudanças no start time; Kubernetes: aumento do contador de restarts")

    b.ts("Requisições/s — nginx (front-ends e gateway)", ["rate(nginx_http_requests_total[1m])"], 12, unit="reqps",
         legend=["{{instance}}"])
    b.next(8)
    b.ts("Conexões ativas — nginx", ["nginx_connections_active"], 0, legend=["{{instance}}"])
    b.ts("Host — CPU e memória usada", [
        '1 - avg(rate(node_cpu_seconds_total{mode="idle"}[2m]))',
        "1 - sum(node_memory_MemAvailable_bytes) / sum(node_memory_MemTotal_bytes)"],
        12, unit="percentunit", legend=["CPU", "Memória"], ymax=1)
    b.next(8)

    b.row("PostgreSQL")
    b.ts("Conexões por estado", ["sum by (state) (pg_stat_activity_count)"], 0, legend=["{{state}}"], stack=True)
    b.ts("Transações/s (commit / rollback)", [
        'sum(rate(pg_stat_database_xact_commit{datname="postgres"}[2m]))',
        'sum(rate(pg_stat_database_xact_rollback{datname="postgres"}[2m]))'], 12, legend=["commit", "rollback"])
    b.next(8)
    b.ts("Tamanho do banco", ['pg_database_size_bytes{datname="postgres"}'], 0, unit="bytes", legend=["postgres"])
    b.ts("Cache hit ratio", ['sum(pg_stat_database_blks_hit{datname="postgres"}) / (sum(pg_stat_database_blks_hit{datname="postgres"}) + sum(pg_stat_database_blks_read{datname="postgres"}))'],
         12, unit="percentunit", legend=["hit ratio"], ymax=1)
    b.next(8)

    b.row("Negócio — transporte acadêmico")
    b.bars("Estudantes por status documental", "gtporte_estudantes", "{{status_documental}}", 0)
    b.bars("Alocações ativas", "gtporte_alocacoes_ativas", "{{situacao}}", 6)
    b.bars("Rotas por status", "gtporte_rotas", "{{status}}", 12)
    b.bars("Documentos por status", "gtporte_documentos", "{{status}}", 18)
    b.next(7)
    b.bars("Veículos por status", "gtporte_veiculos", "{{status}}", 0)
    b.bars("Motoristas por status", "gtporte_motoristas", "{{status}}", 6)
    b.bars("Presenças hoje", "gtporte_presencas_hoje", "{{trecho}}", 12)
    b.stat("Feedbacks recebidos", "sum(gtporte_feedbacks)", 18, w=6)
    b.next(7)
    return b.dashboard()


# --------------------------------------------------------------------------
# Alertas do Grafana (provisionamento por arquivo)
# --------------------------------------------------------------------------
def rule(uid, title, expr, op, threshold, for_, severity, summary, nodata="OK"):
    return textwrap.dedent(f"""\
      - uid: {uid}
        title: "{title}"
        condition: C
        for: {for_}
        noDataState: {nodata}
        execErrState: Error
        annotations:
          summary: "{summary}"
        labels:
          severity: {severity}
        data:
          - refId: A
            relativeTimeRange: {{from: 600, to: 0}}
            datasourceUid: prometheus
            model: {{refId: A, expr: '{expr}', instant: true, intervalMs: 1000, maxDataPoints: 43200}}
          - refId: B
            datasourceUid: __expr__
            model: {{refId: B, type: reduce, expression: A, reducer: last, datasource: {{type: __expr__, uid: __expr__}}}}
          - refId: C
            datasourceUid: __expr__
            model:
              refId: C
              type: threshold
              expression: B
              datasource: {{type: __expr__, uid: __expr__}}
              conditions:
                - evaluator: {{type: {op}, params: [{threshold}]}}
    """)


def alerting(name):
    e = ENVS[name]
    rules = [
        rule("gtp-component-down", "Componente GTPORTE fora do ar", "gtporte_probe_success", "lt", 1, "2m", "critical",
             "O componente {{ $labels.target }} não responde ao probe há mais de 2 minutos", nodata="Alerting"),
        rule("gtp-postgres-down", "PostgreSQL indisponível", "pg_up", "lt", 1, "1m", "critical",
             "O exporter não consegue consultar o PostgreSQL", nodata="Alerting"),
        rule("gtp-slow-probe", "Latência alta em componente", "gtporte_probe_duration_seconds", "gt", 1, "5m", "warning",
             "{{ $labels.target }} está levando mais de 1s para responder"),
        rule("gtp-cpu-high", "CPU alta em container", e["cpu_alert"], "gt", 0.8, "10m", "warning",
             "Container usando mais de 80% de um núcleo por 10 minutos"),
        rule("gtp-restarts", "Container reiniciando", e["restart_alert"], "gt", e["restart_threshold"], "0s", "critical",
             "Mais de %d reinícios nos últimos 15 minutos" % e["restart_threshold"]),
        rule("gtp-queue-high", "Fila de espera de alocação alta",
             'sum(gtporte_alocacoes_ativas{situacao=\"fila_espera\"})', "gt", 50, "10m", "warning",
             "Mais de 50 estudantes na fila de espera: falta vaga nas rotas"),
        rule("gtp-docs-pending", "Documentos pendentes acumulando",
             'sum(gtporte_documentos{status=\"pendente\"})', "gt", 200, "1h", "warning",
             "Mais de 200 documentos aguardando análise da secretaria"),
    ]
    body = "".join(textwrap.indent(r, "      ") for r in rules)
    return f"""apiVersion: 1

contactPoints:
  - orgId: 1
    name: gtporte-webhook
    receivers:
      - uid: gtp-webhook
        type: webhook
        settings:
          url: ${{ALERT_WEBHOOK_URL}}
          httpMethod: POST
  - orgId: 1
    name: gtporte-email
    receivers:
      - uid: gtp-email
        type: email
        settings:
          addresses: ${{ALERT_EMAIL}}

policies:
  - orgId: 1
    receiver: gtporte-webhook
    group_by: ["alertname", "target"]
    group_wait: 10s
    group_interval: 1m
    repeat_interval: 4h
    routes:
      # todo alerta vai para o webhook...
      - receiver: gtporte-webhook
        continue: true
      # ...e os críticos também por e-mail (exige SMTP configurado no Grafana)
      - receiver: gtporte-email
        object_matchers:
          - ["severity", "=", "critical"]

groups:
  - orgId: 1
    name: gtporte
    folder: GTPORTE
    interval: 1m
    rules:
{body}"""


DATASOURCE = """apiVersion: 1
datasources:
  - name: Prometheus
    uid: prometheus
    type: prometheus
    access: proxy
    url: %s
    isDefault: true
    jsonData:
      timeInterval: 10s
"""
DASH_PROVIDER = """apiVersion: 1
providers:
  - name: gtporte
    orgId: 1
    folder: GTPORTE
    type: file
    disableDeletion: false
    allowUiUpdates: true
    options:
      path: /var/lib/grafana/dashboards
"""


def write(path, content):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content, indent=2, ensure_ascii=False) + "\n")


def main():
    # Compose
    gp = "compose/monitoring/grafana"
    write(f"{gp}/provisioning/datasources/prometheus.yaml", DATASOURCE % "http://prometheus:9090")
    write(f"{gp}/provisioning/dashboards/gtporte.yaml", DASH_PROVIDER)
    write(f"{gp}/provisioning/alerting/gtporte.yaml", alerting("compose"))
    write(f"{gp}/dashboards/gtporte-compose.json", build("compose"))
    # Kubernetes (arquivos viram ConfigMaps via kustomize)
    kf = "k8s/monitoring/files"
    write(f"{kf}/grafana-datasource.yaml", DATASOURCE % "http://prometheus.monitoring.svc:9090")
    write(f"{kf}/grafana-dashboard-provider.yaml", DASH_PROVIDER)
    write(f"{kf}/grafana-alerting.yaml", alerting("k8s"))
    write(f"{kf}/gtporte-k8s.json", build("k8s"))
    # Arquivos compartilhados com o k8s
    for src, dst in [("docker/gateway/nginx.conf", "k8s/app/files/gateway-nginx.conf"),
                     ("docker/db/roles.sql", "k8s/app/files/99-roles.sql"),
                     ("docker/db/jwt.sql", "k8s/app/files/99-jwt.sql"),
                     ("compose/monitoring/prometheus/rules.yml", "k8s/monitoring/files/rules.yml")]:
        (ROOT / dst).parent.mkdir(parents=True, exist_ok=True)
        if (ROOT / src).exists():
            shutil.copyfile(ROOT / src, ROOT / dst)
    print("gerado")


if __name__ == "__main__":
    main()

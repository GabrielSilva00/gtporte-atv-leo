"""Exporter Prometheus do GTPORTE.

Como o front-end é uma SPA estática (Supabase como back-end), a instrumentação
do "projeto" é feita por este serviço externo, sem alterar o código original:

  * métricas de negócio, lidas do Postgres (estudantes, rotas, veículos,
    motoristas, alocações, documentos, presença do dia);
  * checagens sintéticas (probes HTTP) dos componentes: front-ends, gateway,
    auth, rest e storage, com disponibilidade e latência.

Variáveis de ambiente:
  DATABASE_URL    postgresql://gtporte_monitor:senha@db:5432/postgres
  PROBE_TARGETS   nome=url,nome=url,...
  PORT            porta HTTP (padrão 9200)
  SCRAPE_TIMEOUT  segundos (padrão 5)
"""
import logging
import os
import time
import urllib.error
import urllib.request

import psycopg
from prometheus_client import REGISTRY, start_http_server
from prometheus_client.core import GaugeMetricFamily

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("gtporte-exporter")

DATABASE_URL = os.environ["DATABASE_URL"]
TIMEOUT = float(os.getenv("SCRAPE_TIMEOUT", "5"))
PORT = int(os.getenv("PORT", "9200"))


def parse_targets(raw: str) -> dict:
    out = {}
    for item in filter(None, (p.strip() for p in raw.split(","))):
        name, _, url = item.partition("=")
        if name and url:
            out[name.strip()] = url.strip()
    return out


TARGETS = parse_targets(os.getenv("PROBE_TARGETS", ""))

# (métrica, ajuda, coluna-label, SQL que retorna (label, valor))
GROUPED = [
    ("gtporte_estudantes", "Estudantes por status documental",
     "status_documental",
     "select status_documental::text, count(*) from public.estudante group by 1"),
    ("gtporte_estudantes_ativos", "Estudantes ativos", None,
     "select count(*) from public.estudante where ativo"),
    ("gtporte_rotas", "Rotas por status", "status",
     "select status::text, count(*) from public.rota group by 1"),
    ("gtporte_veiculos", "Veículos por status", "status",
     "select status::text, count(*) from public.veiculo group by 1"),
    ("gtporte_motoristas", "Motoristas por status", "status",
     "select status::text, count(*) from public.motorista group by 1"),
    ("gtporte_alocacoes_ativas", "Alocações ativas por situação", "situacao",
     "select situacao::text, count(*) from public.alocacao_estudante where ativa group by 1"),
    ("gtporte_documentos", "Documentos por status", "status",
     "select status::text, count(*) from public.documento group by 1"),
    ("gtporte_presencas_hoje", "Presenças registradas hoje", "trecho",
     "select 'ida', count(*) filter (where confirmou_ida) from public.presenca where data = current_date "
     "union all select 'volta', count(*) filter (where confirmou_volta) from public.presenca where data = current_date"),
    ("gtporte_feedbacks", "Feedbacks recebidos", None,
     "select count(*) from public.feedback"),
]


def probe(url: str):
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:  # noqa: S310 (URLs vêm da configuração)
            ok = 200 <= resp.status < 400
    except urllib.error.HTTPError as e:
        # 401/404 ainda provam que o serviço responde (ex.: /rest/v1/ sem apikey)
        ok = e.code in (401, 403, 404)
    except Exception:
        ok = False
    return ok, time.perf_counter() - start


class GtporteCollector:
    def collect(self):
        # ---- probes -------------------------------------------------------
        up = GaugeMetricFamily("gtporte_probe_success", "1 se o componente respondeu", labels=["target"])
        dur = GaugeMetricFamily("gtporte_probe_duration_seconds", "Latência do probe", labels=["target"])
        for name, url in TARGETS.items():
            ok, secs = probe(url)
            up.add_metric([name], 1.0 if ok else 0.0)
            dur.add_metric([name], secs)
        yield up
        yield dur

        # ---- negócio ------------------------------------------------------
        qerr = GaugeMetricFamily("gtporte_exporter_query_errors", "Consultas que falharam neste scrape", labels=["metric"])
        db_ok = 0.0
        families = []
        try:
            with psycopg.connect(DATABASE_URL, connect_timeout=int(TIMEOUT), autocommit=True) as conn:
                conn.execute("set statement_timeout = 4000")
                db_ok = 1.0
                for name, help_, label, sql in GROUPED:
                    try:
                        rows = conn.execute(sql).fetchall()
                        if label:
                            fam = GaugeMetricFamily(name, help_, labels=[label])
                            for key, val in rows:
                                fam.add_metric([str(key)], float(val))
                        else:
                            fam = GaugeMetricFamily(name, help_)
                            fam.add_metric([], float(rows[0][0]))
                        families.append(fam)
                        qerr.add_metric([name], 0.0)
                    except Exception as exc:  # coluna/tabela ausente em outra versão do schema
                        log.warning("consulta %s falhou: %s", name, exc)
                        qerr.add_metric([name], 1.0)
        except Exception as exc:
            log.error("sem conexão com o banco: %s", exc)
        yield from families
        yield qerr
        g = GaugeMetricFamily("gtporte_exporter_db_up", "1 se o exporter conectou no banco")
        g.add_metric([], db_ok)
        yield g


if __name__ == "__main__":
    REGISTRY.register(GtporteCollector())
    start_http_server(PORT)
    log.info("gtporte-exporter ouvindo em :%s (targets=%s)", PORT, list(TARGETS))
    while True:
        time.sleep(3600)

#!/usr/bin/env python3
"""Gera os prints de evidência (Grafana, Prometheus e os front-ends) com Playwright.

Uso:
  pip install playwright && playwright install chromium
  GRAFANA_ADMIN_PASSWORD=... python3 scripts/capture_evidence.py --env compose|k8s --out evidencias/compose
"""
import argparse
import os
import pathlib
import time

from playwright.sync_api import sync_playwright


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["compose", "k8s"], required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--skip-apps", action="store_true", help="não fotografa os front-ends (útil quando um está parado de propósito)")
    ap.add_argument("--wait", type=int, default=45, help="segundos para o dashboard acumular dados")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pwd = os.environ["GRAFANA_ADMIN_PASSWORD"]
    uid = "gtporte-compose" if a.env == "compose" else "gtporte-k8s"
    g = "http://localhost:3000"

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1800, "height": 3350}, locale="pt-BR",
                              device_scale_factor=2)  # prints em alta resolução
        pg = ctx.new_page()

        # --- Grafana: login
        pg.goto(f"{g}/login")
        pg.fill("input[name=user]", "admin")
        pg.fill("input[name=password]", pwd)
        pg.keyboard.press("Enter")
        pg.wait_for_url(lambda u: "/login" not in u, timeout=30000)

        # --- Dashboard principal
        time.sleep(a.wait)
        pg.goto(f"{g}/d/{uid}?orgId=1&from=now-15m&to=now&kiosk")
        time.sleep(12)
        pg.screenshot(path=str(out / "01-grafana-dashboard.png"))

        # --- Alertas e pontos de contato
        pg.set_viewport_size({"width": 1600, "height": 1000})
        for name, path in [("02-grafana-alert-rules", "/alerting/list"),
                           ("03-grafana-contact-points", "/alerting/notifications"),
                           ("04-grafana-notification-policies", "/alerting/routes")]:
            pg.goto(g + path)
            time.sleep(5)
            pg.screenshot(path=str(out / f"{name}.png"))

        # --- Prometheus
        for name, path in [("05-prometheus-targets", "/targets"),
                           ("06-prometheus-alerts", "/alerts"),
                           ("07-prometheus-metricas-negocio", "/graph?g0.expr=gtporte_alocacoes_ativas&g0.tab=0&g0.range_input=15m")]:
            pg.goto("http://localhost:9090" + path)
            time.sleep(4)
            pg.screenshot(path=str(out / f"{name}.png"), full_page=True)

        # --- Front-ends
        for name, url in [("08-app-admin", "http://localhost:8080"),
                          ("09-app-estudante", "http://localhost:8082"),
                          ("10-app-motorista", "http://localhost:8083")]:
            if a.skip_apps:
                break
            pg.goto(url)
            time.sleep(4)
            pg.screenshot(path=str(out / f"{name}.png"))
        b.close()
    print("prints salvos em", out)


if __name__ == "__main__":
    main()

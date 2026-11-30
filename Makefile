.PHONY: secrets generate build up down logs smoke k8s-up k8s-down evidence-compose evidence-k8s

secrets:
	./scripts/gen-secrets.sh

generate:
	python3 tools/generate.py

build:
	./scripts/build-images.sh

# ---- Docker Compose ----
up: secrets generate
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=100

smoke:
	./scripts/smoke-test.sh

evidence-compose:
	./scripts/evidence.sh compose

# ---- Kubernetes (kind) ----
k8s-up:
	./scripts/kind-up.sh

k8s-down:
	kind delete cluster --name gtporte

evidence-k8s:
	./scripts/evidence.sh k8s

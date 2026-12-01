# EndpointAD Lab – lệnh gộp (Linux/macOS/WSL). Windows PowerShell: scripts/ead.ps1 <lệnh>
PY ?= python
.PHONY: help venv demo-artifact up down logs check check-py check-api check-web reproduce validate send-logs fetch-data build-data train report import

help:
	@echo "venv | demo-artifact | up | down | logs | check | reproduce | validate RUN=<run_id> | send-logs"
	@echo "fetch-data | build-data | train | report RUN=<run_id> | import FILE=<run_id>.tar.gz"

venv:
	$(PY) -m venv .venv && .venv/bin/pip install -r pipeline/requirements.txt -r pipeline/requirements-train.txt -r pipeline/requirements-data.txt -r ml-service/requirements.txt pytest ruff

demo-artifact:
	$(PY) -m pipeline.demo --out artifacts

up:
	docker compose up -d --build && docker compose ps

down:
	docker compose down

logs:
	docker compose logs -f api ml

check: check-py check-api check-web

check-py:
	ruff check pipeline tools ml-service && $(PY) -m pytest

check-api:
	cd api && mvn -q -B verify

check-web:
	cd web && npm ci && npm run lint && npm run test -- --run && npm run build

reproduce:
	$(PY) -m pipeline.data build --config configs/bench.yaml && $(PY) -m pipeline.models run --config configs/exp.yaml && $(PY) -m pipeline.models export --config configs/exp.yaml --out artifacts

validate:
	$(PY) tools/validate_artifact.py artifacts/$(RUN) && $(PY) tools/verify_metrics.py artifacts/$(RUN)

send-logs:
	$(PY) tools/log_sender.py --track W --generate 300 --rate 20

fetch-data:
	$(PY) scripts/fetch_datasets.py

build-data:
	$(PY) -m pipeline.data build --config configs/bench.yaml

train:
	$(PY) -m pipeline.models run --config configs/exp.yaml && $(PY) -m pipeline.models export --config configs/exp.yaml --out artifacts

report:
	$(PY) tools/model_report.py artifacts/$(RUN)

import:
	$(PY) scripts/import_artifact.py $(FILE)

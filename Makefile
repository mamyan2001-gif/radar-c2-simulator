.PHONY: help install test serve docker-up docker-down lint

help:
	@echo "Radar C2 — portfolio commands"
	@echo "  make install     Install Python dependencies"
	@echo "  make test        Run unit + API tests"
	@echo "  make serve       Start web dashboard (localhost:8080)"
	@echo "  make docker-up   Build and run via Docker Compose"
	@echo "  make docker-down Stop Docker Compose"

install:
	cd backend && pip install -r requirements.txt -r requirements-dev.txt

test:
	cd backend && PYTHONPATH=. pytest tests/ -q

serve:
	cd backend && PYTHONPATH=. python main.py serve --host 127.0.0.1 --port 8080

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

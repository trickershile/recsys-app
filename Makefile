.PHONY: help up down logs restart api worker ui test latency verify check

help:
	@echo "Comandos disponibles:"
	@echo "  make up      - levanta RabbitMQ + API + Worker + Streamlit"
	@echo "  make down    - baja el stack"
	@echo "  make logs    - logs de todos los servicios"
	@echo "  make api     - API en local (http://127.0.0.1:8014)"
	@echo "  make worker  - worker en local"
	@echo "  make ui      - Streamlit en local (http://localhost:8501)"
	@echo "  make test    - pruebas del núcleo"
	@echo "  make latency - prueba de carga + verificación híbrida"
	@echo "  make verify  - verificación híbrida (API_URL, por defecto :8014)"
	@echo "  make check   - compila todos los módulos"

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

restart:
	docker compose restart

api:
	python -m uvicorn api:app --host 127.0.0.1 --port 8014 --workers 2 --no-access-log

worker:
	python worker.py

ui:
	streamlit run app.py --server.port 8501

test:
	python -m unittest discover -s tests -v

latency:
	python tests/latency_check.py

verify:
	curl -s $${API_URL:-http://127.0.0.1:8014}/verify/hybrid

check:
	python -m compileall -q api.py app.py worker.py recsys_core tests

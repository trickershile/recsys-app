.PHONY: help up down logs restart api worker ui test latency verify check qa report docker-qa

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
	@echo "  make qa      - QA de 10 pasos con evidencia en reports/"
	@echo "  make report  - QA rápida (sin ráfaga) y resumen del reporte"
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
	python -c "import os,requests; b=os.getenv('API_URL','http://127.0.0.1:8014').rstrip('/'); r=requests.get(b+'/verify/hybrid',timeout=5); print(r.json()); raise SystemExit(0 if r.ok else 1)"

qa:
	python tests/qa_10_steps.py

report:
	python tests/qa_10_steps.py --skip-load
	@echo "Evidencia: reports/qa_10_steps.json y reports/qa_10_steps.md"

check:
	python -m compileall -q api.py worker.py app.py recsys_core tests aws

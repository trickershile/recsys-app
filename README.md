# Shopify AI Storefront — RecSys híbrido

Demo end-to-end de recomendación: **Streamlit → FastAPI + PyTorch → RabbitMQ → Worker**.
Incluye un laboratorio donde puedes inspeccionar los pesos reales del modelo, elegir
optimizador/loss/learning rate y reentrenar la red **en caliente** sin reiniciar servicios.

La versión 3.0 añade la capa empresarial: **dashboard ejecutivo**, **modelo prescriptivo**,
**servicios AIaaS con fallback local**, **APIs REST versionadas** y **QA de 10 pasos** con
evidencia reproducible. La política `VocLabPolicy3` se mantiene: sin endpoints administrados
en SageMaker; el artefacto se sirve en local/contenedor.

## Entregables

| # | Entregable | Dónde verlo |
|---|---|---|
| 1 | Dashboard interactivo | Pestaña **📊 Dashboard ejecutivo** y `POST/GET /v1/dashboard` |
| 2 | Testeo de 10 pasos | `python tests/qa_10_steps.py` → `reports/qa_10_steps.{json,md}` |
| 3 | Informe de mejora | Evidencias en `reports/` + métricas del dashboard |
| 4 | Predictivo / prescriptivo | P(compra) de PyTorch + `recsys_core/prescriptive.py` |
| 5 | AIaaS | `recsys_core/aiaas.py` (opt-in, con fallback obligatorio) |
| 6 | APIs REST | `/v1/recommend`, `/v1/prescribe`, `/v1/events`, `/v1/bus/stats` |
| 7 | Bus de mensajes | RabbitMQ durable + [`docs/MIDDLEWARE_BUS.md`](docs/MIDDLEWARE_BUS.md) |

## Arquitectura

```mermaid
flowchart LR
    S3[(S3: train/test/catalogo)] --> SM[SageMaker Training Job]
    SM -->|model.tar.gz| M[(model/model.pth)]
    UI[Streamlit :8501] -->|POST /recommend| API[FastAPI :8014]
    UI -->|POST /v1/dashboard| API
    UI -->|POST /events| API
    API -->|publish durable| MQ[(RabbitMQ :5672)]
    MQ --> W[worker.py · inferencia]
    API --> M
    W --> M
    API -. opt-in .-> AI[AIaaS externo]
    AI -. fallback local .-> API
```

La capa cloud (S3 + SageMaker) está en `aws/`: prepara/sube los CSV, lanza el
Training Job con `train_pytorch.py` y descarga el artefacto base. Por la política
académica `VocLabPolicy3` no se despliegan endpoints administrados: el `model.pth`
se descarga y se sirve en local/contenedor.

### Cambios principales respecto a la versión inicial

| Área | Antes | Ahora |
|---|---|---|
| Modelo | 3 copias de `HybridRecommenderNet` | `recsys_core/model.py`, una sola fuente de verdad |
| Inferencia | Pesos recargados en cada render | `load_model` con caché LRU + `.eval()` + `inference_mode()` |
| RabbitMQ | 1 conexión TCP por evento | Cliente persistente con lock, reintento y reconexión |
| Entrenamiento | `time.sleep(0.05)` por época en la UI | Entrenamiento vectorizado en la API (train/val, batch, optimizador configurable) |
| Frontend | `st.rerun()` en cada botón y POST en cada render | Callbacks + `st.cache_data` por vector de features, diálogos, filtros y carrito |
| Observabilidad | `/health` básico | `/health`, `/model/info`, `/queue/stats`, fingerprint de pesos |
| DevOps | `requirements.txt` sin Streamlit/pandas/requests | Dependencias completas, Dockerfile, compose con healthchecks y volúmenes |
| Cloud | Sin entregables AWS | `aws/` con preparación/subida a S3, Training Job de SageMaker, métricas y descarga de `model.tar.gz` |
| Negocio | Solo ranking de productos | Dashboard ejecutivo con GMV, embudo, uplift, p-value y ROI simulados de forma determinista |
| Prescripción | Sin siguiente mejor acción | `recsys_core/prescriptive.py`: cierre, bundle, descuento, recompra o nutrición |
| AIaaS | Sin integración externa | Adaptador opt-in con timeout, estado, métricas y fallback local obligatorio |
| APIs | Rutas monolíticas | Rutas `/v1/...` compatibles con las existentes |
| Calidad | Verificación manual | QA de 10 pasos con evidencia JSON/Markdown |

## Ejecución

### Opción A: Docker (recomendado)

```bash
cp .env.example .env        # opcional
docker compose up --build
```

- Tienda: <http://localhost:8501>
- API / Swagger: <http://localhost:8000/docs> en Docker (`http://127.0.0.1:8014/docs` en local)
- RabbitMQ Management: <http://localhost:15672> (`guest` / `guest`)

### Opción B: local (automático o manual)

Automático en 1 comando:

```powershell
.\start_demo.ps1   # Windows PowerShell
./start_demo.sh    # Linux / macOS
```

Manual paso a paso:

```bash
python -m venv .venv && .\.venv\Scripts\activate   # Windows (en Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
docker compose up -d rabbitmq                       # solo el broker
python -m uvicorn api:app --port 8014               # terminal 1
$env:API_URL='http://127.0.0.1:8014'                # PowerShell; en bash: export API_URL=...
python worker.py                                    # terminal 2
streamlit run app.py                                # terminal 3
```

## Uso de la demo

1. Elige un perfil en la barra lateral. El ranking cambia porque cambian afinidades y ticket.
2. Haz clic en **👁️ Ver** o **🛒** en cualquier producto: se publica un evento en
   `recsys_events`, el worker lo consume y el siguiente ranking ya incluye esas features.
3. Abre **🔍 Detalle** para ver el vector exacto de 5 features enviado a la red.
4. En **🧠 Laboratorio de la red**:
   - inspecciona pesos, bias, mapa de calor y feature importance;
   - selecciona optimizador (Adam/AdamW/SGD/RMSprop), loss (BCE/MSE), lr, épocas,
     batch y semilla;
   - entrena y **aplica los pesos al modelo en vivo** (o guárdalos en `model.pth`);
   - mueve el slider de umbral para ver cómo cambia la decisión sin reentrenar;
   - restaura los pesos originales con un clic.
5. En **📡 Pipeline & eventos** comprueba el check `hybrid_ok`, el SLO y el contrato
   request/response.
6. Abre **🎓 Guía y presentación**: incluye instrucciones, un guion de 3 minutos,
   la explicación de las dos rutas (síncrona/asíncrona), glosario y solución de problemas.
   El panel **🧭 Tu recorrido por la demo** se actualiza solo con tus interacciones.
   La interfaz usa columnas fluidas y se apila en pantallas estrechas.
7. Abre **📊 Dashboard ejecutivo**: traduce P(compra) en siguiente mejor acción, GMV,
   embudo, uplift, p-value, ROI, salud del bus, estado AIaaS y evidencia de QA.
   Las cifras de negocio están etiquetadas como simulación determinista.
8. Genera la evidencia de calidad con `python tests/qa_10_steps.py` (o `make qa`) y
   vuelve al dashboard para ver el resultado de los 10 pasos.

## API

| Método | Endpoint | Descripción |
|---|---|---|
| GET | `/health` | Estado, fingerprint, uptime, cola y artefacto |
| GET | `/queue/stats` | Mensajes y consumidores de `recsys_events` |
| POST | `/recommend` | Ranking con probabilidades e importancias |
| POST | `/v1/recommend` | Alias versionado de `/recommend` para consumo empresarial |
| POST | `/v1/prescribe` | Ranking + siguiente mejor acción; `include_aiaas` es opt-in |
| POST | `/v1/dashboard` | Dashboard completo para una sesión y su vector de features |
| GET | `/v1/dashboard` | Dashboard con candidatos cold-start (`user_id` opcional) |
| POST | `/events` | Publica un evento durable en RabbitMQ |
| POST | `/v1/events` | Alias versionado del publicador durable |
| GET | `/v1/bus/stats` | Estado del bus para integraciones |
| GET | `/v1/aiaas/status` | Estado del adaptador AIaaS; `probe=true` comprueba el proveedor |
| GET | `/model/info` | Arquitectura, todos los pesos, importancias y config de entrenamiento |
| POST | `/model/train` | Entrena en caliente; devuelve historial train/val y métricas |
| POST | `/model/reset` | Recarga pesos desde `model/model.pth` |
| GET | `/metrics` | p50/p95/p99, RPS y cumplimiento del SLO |
| GET | `/verify/hybrid` | Verificación end-to-end del pipeline híbrido |
| POST | `/worker/stats` | Heartbeat del worker (uso interno) |

Ejemplo de prescripción:

```bash
curl -X POST ${API_URL:-http://127.0.0.1:8014}/v1/prescribe \
  -H 'Content-Type: application/json' \
  -d '{"user_id":"USR-1042","threshold":0.5,"include_aiaas":false,"candidates":[{"product_id":"SKU-001","user_category_affinity":0.92,"past_views_product":2,"past_cart_adds":1,"product_popularity":0.86,"price_ratio_user_avg":1.06}]}'
```

Ejemplo de entrenamiento:

```bash
curl -X POST ${API_URL:-http://127.0.0.1:8014}/model/train \
  -H 'Content-Type: application/json' \
  -d '{"epochs":30,"learning_rate":0.005,"optimizer":"AdamW","loss":"BCE","batch_size":32,"apply_weights":true,"persist":false}'
```

## Latencia y alta disponibilidad

- **SLO:** p95 < 200 ms en `POST /recommend`. Mídelo con `make latency` (300 peticiones,
  12 hilos concurrentes) o consulta `GET /metrics` (p50/p95/p99/RPS en ventana deslizante).
- **Optimizaciones:** `torch.set_num_threads(1)` (evita oversubscripción en batches pequeños),
  inferencia `inference_mode` vectorizada, importancias cacheadas por mtime, endpoints de
  lectura `async def`, sesión HTTP reutilizable en Streamlit y caché por vector de features.
- **HA:** API con `--workers 2`, dos consumidores del worker, healthchecks + `restart: unless-stopped`.
  Si se entrena en un worker, se guarda `model.pth` y el resto recarga los pesos por mtime
  (`load_model_hot`). Si la API cae, Streamlit degrada a inferencia local con el mismo modelo.
- **Cold-start automático:** si el `user_id` no es reconocido o la sesión no tiene
  vistas/agregados al carrito, la UI usa el perfil `USR-9999` (afinidades neutras `0.35`)
  y candidatos con `views/cart = 0` antes de inferir. El KPI y el caption muestran
  `cold-start`; al registrar la primera interacción se retoma el perfil seleccionado.
  Si además la API no responde, el indicador marca `cold-start + local`.
- **Verificación:** `GET /verify/hybrid` comprueba topología, pesos, broker, consumidor,
  inferencia del worker y el SLO de latencia; devuelve `hybrid_ok`. En la UI está en la pestaña
  *Pipeline & eventos*. El estado del worker se comparte entre procesos mediante
  `model/worker_stats.json` (escritura atómica + bloqueo entre procesos): cada consumidor
  mantiene su contador y el total expuesto es la suma, de modo que dos workers no se pisan.

**Medición real (300 peticiones, 12 hilos, 2 workers de API):** p50 5.41 ms · p95 8.52 ms ·
p99 9.69 ms · 0 errores · ~2031 RPS; p95 del servidor 3.34 ms. `hybrid_ok: true` con los 8 checks en verde.
Hot-reload verificado: los 2 workers pasaron de `f7d504e4f588` a `2760b7d02816` y volvieron
al artefacto original sin divergencia de fingerprints.

## Variables de entorno

| Variable | Default | Uso |
|---|---|---|
| `MODEL_PATH` | `model/model.pth` | Artefacto de pesos |
| `DATA_PATH` | `train.csv` | Dataset opcional para entrenar (si no existe se genera sintético) |
| `API_URL` | `http://127.0.0.1:8014` | URL que usan Streamlit y el worker |
| `RABBITMQ_HOST` / `RABBITMQ_PORT` | `127.0.0.1` / `5672` | Broker |
| `QUEUE_NAME` | `recsys_events` | Cola durable |
| `WORKER_STATS_PATH` | `model/worker_stats.json` | Estado compartido del worker entre procesos |
| `AIAAS_ENABLED` | `0` | Activa el adaptador AIaaS (opt-in) |
| `AIAAS_BASE_URL` | vacío | URL del proveedor; sin ella se usa el fallback local |
| `AIAAS_API_KEY` | vacío | Token Bearer opcional |
| `AIAAS_TIMEOUT_SECONDS` | `1.5` | Timeout del proveedor antes de degradar |
| `AIAAS_SERVICE_MODEL` | `recsys-prescriptive-v1` | Identificador enviado en `X-AIaaS-Model` |

## Verificación

```bash
make check
python -m unittest discover -s tests -v # o: make test
python tests/latency_check.py            # p95 < 200 ms + hybrid_ok
python tests/qa_10_steps.py              # QA de 10 pasos -> reports/
# Opcional, carga con Locust (requiere pip install locust):
# locust -f tests/locustfile.py --headless -u 20 -r 5 --run-time 30s --host http://127.0.0.1:8014
make verify
make qa                                  # atajo de la QA completa
make report                              # QA rápida sin ráfaga
curl ${API_URL:-http://127.0.0.1:8014}/health
```

La QA requiere API y RabbitMQ en marcha para los pasos 7–8. Si usas
`--skip-load`, el paso 3 reutiliza el p95 acumulado de `/metrics`. Los reportes
`reports/qa_10_steps.json` y `.md` incluyen fingerprint, duración y evidencia
por paso; el dashboard ejecutivo los muestra automáticamente.

Documentación de la entrega:

- [`docs/QA_10_PASOS.md`](docs/QA_10_PASOS.md) — criterios y evidencia del testing.
- [`docs/MIDDLEWARE_BUS.md`](docs/MIDDLEWARE_BUS.md) — garantías RabbitMQ y mapeo a Kafka.

Si el puerto 8000 queda ocupado por un socket huérfano de una sesión anterior,
no es necesario liberarlo: basta con arrancar la API en otro puerto y exportar
`API_URL` con ese mismo valor en **API, worker, Streamlit y tests**. En este
workspace la API activa está en `8014`. Para evitar bloqueos de OneDrive sobre
el archivo de telemetría, se puede definir `WORKER_STATS_PATH` apuntando a una
ruta local fuera de OneDrive.

### Nota para proyectos dentro de OneDrive

Los archivos de OneDrive son *reparse points* y BuildKit no los acepta como contexto
(`invalid file request model/model.pth`). Si `docker compose build` falla con ese error:

1. marca la carpeta como *«Siempre mantener en este dispositivo»* en OneDrive, o
2. copia el proyecto a una ruta local (por ejemplo `%TEMP%\recsys-app`) y ejecuta
   `docker compose up --build` desde allí. El `.dockerignore` ya excluye el artefacto
   `PaxHeaders.X` que deja la descompresión.

### Extender el modelo

`worker.py` y `api.py` comparten el mismo `HybridRecommenderNet`. Si cambias la
arquitectura, modifica **solo** `recsys_core/model.py` y vuelve a entrenar/guardar el artefacto.

# Shopify AI Storefront — RecSys híbrido

Demo end-to-end de recomendación: **Streamlit → FastAPI + PyTorch → RabbitMQ → Worker**.
Incluye un laboratorio donde puedes inspeccionar los pesos reales del modelo, elegir
optimizador/loss/learning rate y reentrenar la red **en caliente** sin reiniciar servicios.

## Arquitectura

```mermaid
flowchart LR
    S3[(S3: train/test/catalogo)] --> SM[SageMaker Training Job]
    SM -->|model.tar.gz| M[(model/model.pth)]
    UI[Streamlit :8501] -->|POST /recommend| API[FastAPI :8014]
    UI -->|POST /events| API
    API -->|publish durable| MQ[(RabbitMQ :5672)]
    MQ --> W[worker.py · inferencia]
    API --> M
    W --> M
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

## Ejecución

### Opción A: Docker (recomendado)

```bash
cp .env.example .env        # opcional
docker compose up --build
```

- Tienda: <http://localhost:8501>
- API / Swagger: <http://localhost:8014/docs> (o el puerto que indique `API_URL`)
- RabbitMQ Management: <http://localhost:15672> (`guest` / `guest`)

### Opción B: local

```bash
python -m venv .venv && .\.venv\Scripts\activate   # Windows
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

## API

| Método | Endpoint | Descripción |
|---|---|---|
| GET | `/health` | Estado, fingerprint, uptime, cola y artefacto |
| GET | `/queue/stats` | Mensajes y consumidores de `recsys_events` |
| POST | `/recommend` | Ranking con probabilidades e importancias |
| POST | `/events` | Publica un evento durable en RabbitMQ |
| GET | `/model/info` | Arquitectura, todos los pesos, importancias y config de entrenamiento |
| POST | `/model/train` | Entrena en caliente; devuelve historial train/val y métricas |
| POST | `/model/reset` | Recarga pesos desde `model/model.pth` |
| GET | `/metrics` | p50/p95/p99, RPS y cumplimiento del SLO |
| GET | `/verify/hybrid` | Verificación end-to-end del pipeline híbrido |
| POST | `/worker/stats` | Heartbeat del worker (uso interno) |

Ejemplo:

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
  *Pipeline & eventos*. El estado del worker se comparte entre workers de API mediante
  `model/worker_stats.json` (escritura atómica), para que el heartbeat no se pierda entre procesos.

**Medición real (300 peticiones, 12 hilos, 2 workers de API):** p50 8.2 ms · p95 12.9 ms ·
p99 14.6 ms · 0 errores · ~1360 RPS. `hybrid_ok: true` con los 8 checks en verde.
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

## Verificación

```bash
make check
python -m unittest discover -s tests -v # o: make test
python tests/latency_check.py            # p95 < 200 ms + hybrid_ok
make verify
curl ${API_URL:-http://127.0.0.1:8014}/health
```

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

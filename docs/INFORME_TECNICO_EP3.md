# ITY1102 | EVALUACIÓN PARCIAL N.º 3 (INTEGRADO EP1–EP3)

## DESPLIEGUE Y OPTIMIZACIÓN DE SISTEMA IA EMPRESARIAL

**Consolidación EP1–EP3: Sistema de Recomendación Híbrida para E-Commerce Shopify**

*(AWS SageMaker, FastAPI, RabbitMQ, PyTorch y Dashboard Prescriptivo)*

| Campo | Detalle |
| ----- | ----- |
| **Asignatura** | ITY1102 - Arquitectura de Sistemas de Inteligencia Artificial |
| **Caso** | Caso 1 - Retail Tecnológico sobre Shopify (100.000 MAU, 50.000 SKUs) |
| **Grupo** | 4 |
| **Integrantes** | Victor Manuel Garay Soto, Benjamín Retamales, Sebastian Gallardo |
| **Fecha** | Noviembre – Diciembre de 2026 |
| **Continuidad** | EP1 (Análisis y ADRs) $\rightarrow$ EP2 (C4, Costos y HA) $\rightarrow$ EP3 (Despliegue, QA y Evidencias) |

> **Síntesis Ejecutiva de Integración (EP1 + EP2 + EP3):**
>
> Este documento consolida el análisis empresarial y requisitos (EP1), la arquitectura C4, dimensionamiento y controles de seguridad/HA (EP2) junto con la implementación productiva real del proyecto (EP3): entrenamiento en AWS SageMaker (Accuracy $91{,}77\%$, F1 $90{,}13\%$), API REST FastAPI ($p_{95}\ 8{,}42\text{ ms}$ en validación base / $8{,}70\text{ ms}$ servidor en Docker Compose), bus RabbitMQ durable, dashboard interactivo Streamlit, suite QA de 10 pasos (`10/10 PASS`) y pruebas de carga concurrente.

## 1. Contexto empresarial, requisitos y alcance (EP1 $\rightarrow$ EP3)

Conforme al levantamiento de EP1, la organización corresponde a una empresa mediana del rubro retail tecnológico que opera sobre Shopify con $100.000$ usuarios activos mensuales, un catálogo aproximado de $50.000$ productos, dos años de historial ($\sim 500.000$ transacciones) y eventos de clickstream. La meta de negocio es elevar la tasa de conversión desde $1{,}5\%$ hasta $3{,}5\%$ mediante recomendaciones personalizadas, cumpliendo restricciones estrictas: picos de $10.000$ usuarios concurrentes, latencia inferior a $200\text{ ms}$, disponibilidad de $99{,}5\%$, presupuesto máximo de $\text{USD } 3.000/\text{mes}$ y un equipo técnico reducido de dos desarrolladores.

Sobre esa base, EP2 especificó los bloques C4, el dimensionamiento cloud, la separación entre ruta síncrona y asíncrona, y el plan de validación. Finalmente, EP3 materializa la solución operativa en Python/PyTorch, AWS SageMaker, FastAPI, RabbitMQ y Streamlit.

### Trazabilidad de requisitos EP1/EP2 hacia verificación real en EP3

| Código (EP1) | Requisito y criterio (EP1 / EP2) | Implementación y evidencia real verificada (EP3) |
| ----- | ----- | ----- |
| **RF1–RF2 / RNF8** | Captura de eventos (vistas, clics, carrito) e integración desacoplada. | `POST /v1/events` + cola durable RabbitMQ (`recsys_events`) + 2 workers con `ACK`. |
| **RF3–RF5 / RNF9** | Almacenamiento S3, preparación de datos y entrenamiento periódico en SageMaker. | Módulo `aws/` + Training Job SageMaker real (Accuracy $91{,}77\%$, F1 $90{,}13\%$). |
| **RF6–RF9** | Generación de ranking, soporte cold-start y API REST de consulta. | `POST /v1/recommend` y `/v1/prescribe` con perfil neutro `USR-9999`. |
| **RF10–RF12 / RNF6** | Registro de resultados, versionamiento y observabilidad integral. | Huella SHA-256 `f7d504e4f588`, `/metrics`, `/verify/hybrid` y Dashboard Ejecutivo. |
| **RNF1 / RNF3** | Latencia $< 200\text{ ms}$ bajo carga concurrente (escenario objetivo 10k usuarios). | $p_{95}$ cliente $8{,}42\text{--}9{,}22\text{ ms}$, $1.674\text{--}1.989\text{ RPS}$, $0\%$ errores (12 hilos, 300 req); $8{,}70\text{ ms}$ servidor ($729{,}0\text{ RPS}$) en Docker local. |
| **RNF2 / RNF7** | Disponibilidad $99{,}5\%$, fallback de negocio, reintentos y rollback. | 2 workers API + 2 workers MQ, `aiaas.py` fallback local, UI local fallback y `/model/reset`. |
| **RNF4–RNF5** | Seguridad, mínimo privilegio, secretos protegidos y validación de entradas. | Pydantic v2 (HTTP `422`), variables `.env`/Secrets Manager, TLS/ALB y HMAC-SHA256. |
| **RNF10** | Operación dentro del presupuesto ($< \text{USD } 3.000/\text{mes}$; EP2 estimó $\text{USD } 1.930/\text{mes}$). | Arquitectura híbrida EP3 (SageMaker Training + contenedor EC2/ECS) optimizada a $\sim \$35\text{ USD/mes}$. |

### Declaración de uso de Inteligencia Artificial (EP1–EP3)

En cumplimiento con la normativa académica de Duoc UC, se declara el uso de herramientas de Inteligencia Artificial generativa (ChatGPT/Google Gemini) como apoyo metodológico en EP1, EP2 y EP3 para organizar la estructura técnica, mejorar la redacción, contrastar decisiones arquitectónicas y acelerar scripts de pruebas automatizadas. Los integrantes del Grupo 4 diseñaron, ejecutaron en AWS SageMaker y entorno local/Docker, verificaron y validaron íntegramente el código, los costos y todas las evidencias presentadas.

## 2. Arquitectura C4 (EP2 $\rightarrow$ EP3) y decisiones clave (EP1)

La arquitectura diseñada en los tres niveles C4 de EP2 (Contexto, Contenedores y Componentes de la API) se implementó manteniendo el desacoplamiento total entre la tienda, la inferencia síncrona de baja latencia, el entrenamiento offline en AWS SageMaker y la ingesta asíncrona por bus de mensajes.

### Vista consolidada de Contenedores y Flujos (C4 Nivel 2 + Implementación EP3)

```
ARQUITECTURA DISTRIBUIDA INTEGRADA: AWS SAGEMAKER + FASTAPI + RABBITMQ + STREAMLIT

[1. ENTRENAMIENTO OFFLINE AWS (EP1/EP2/EP3)]
S3 (duoc-ity1102-grupo7-recsys: train/test) ──▶ SageMaker Training Job (ml.m5.large)
                                                      │
                                                      ▼ model.tar.gz (model.pth + metrics)
                                            (download_artifact.py)
                                                      │
[2. SERVING SÍNCRONO ONLINE (C4 Nivel 3 p95 < 10 ms)]  ▼
Cliente/Shopify ──▶ ALB/TLS ──▶ FastAPI (:8000 / :8014, 2 workers) ◀──▶ PyTorch LRU Cache (model.pth f7d504e4f588)
Streamlit (:8501) ══POST /v1/recommend══▶ FastAPI (:8000 / :8014)

[3. INGESTA ASÍNCRONA EVENT-DRIVEN]
FastAPI ══POST /v1/events══▶ (cola durable recsys_events, delivery_mode=2) ──▶ RabbitMQ (:5672)
                                                                                    │
Telemetría Atómica (worker_stats.json) ◀══heartbeat══ Worker PyTorch (worker.py x2) ◀══QoS prefetch=1══┘

Observabilidad: /health  |  /metrics (p50/p95/p99, RPS)  |  /verify/hybrid (8/8 checks)  |  CloudWatch / X-Ray
```

### Evolución de las Decisiones Arquitectónicas (ADRs de EP1 y Patrones de EP2)

| ADR / Patrón | Diseño planteado en EP1 / EP2 | Materialización en EP3 |
| ----- | ----- | ----- |
| **ADR-01 Baja latencia** | Evitar entrenamiento o cálculo pesado por petición; responder $< 200\text{ ms}$ con fallback. | Caché LRU en `load_model_hot()`, `torch.inference_mode()` y 1 hilo CPU ($p_{95}\ 8{,}42\text{ ms}$). |
| **ADR-02 PyTorch** | Seleccionar PyTorch sobre TensorFlow como framework del modelo híbrido. | `HybridRecommenderNet` único en `recsys_core/model.py` (API, worker, UI y SageMaker). |
| **ADR-03 Contenedores** | Despliegue en contenedores (ECS Fargate en EP2) sin complejidad de Kubernetes. | `Dockerfile` slim + `docker-compose.yml` (RabbitMQ, API 2 workers, 2 workers MQ, Streamlit). |
| **Patrón Event-Driven** | Desacoplar webhooks/eventos mediante cola con reintentos y recuperación. | `RabbitMQClient` persistente + cola durable + `basic_ack`/`nack` + guía de paso a Kafka. |

## 3. Modelo de IA, interpretabilidad y toma de decisiones

El modelo implementado en `recsys_core/model.py` unifica en una sola fuente de verdad la red neuronal que antes estaba duplicada entre API, worker y UI. Evalúa 5 señales de usuario y producto para predecir $P(\text{compra})$ en tiempo real.

### Especificación técnica del modelo PyTorch y endpoints de servicio

| Dimensión | Especificación implementada | Aporte operativo y empresarial |
| ----- | ----- | ----- |
| **Tipo y Topología** | MLP Feed-Forward: $\text{Linear}(5 \rightarrow 32) + \text{ReLU} + \text{Dropout}(0.2) \rightarrow \text{Linear}(32 \rightarrow 16) + \text{ReLU} \rightarrow \text{Linear}(16 \rightarrow 1) + \text{Sigmoid}$ | $737$ parámetros entrenables; inferencia por lotes vectorizada en $< 0{,}3\text{ ms}$. |
| **Features (5)** | `user_category_affinity`, `past_views_product`, `past_cart_adds`, `product_popularity`, `price_ratio_user_avg` | En cold-start (`USR-9999`) asigna afinidad neutra $0{,}35$ y vistas/carrito $= 0$ sin fallar. |
| **Entrenamiento** | SageMaker: $\text{batch}=64$, $\text{epochs}=25$, $\text{lr}=0{,}001$ \| Local: Adam, $\text{batch}=32$, $\text{epochs}=30$, $\text{lr}=0{,}01$ | Hot-reload por `mtime` entre procesos; huella base `f7d504e4f588` ($4.871\text{ B}$). |
| **Endpoints Modelo** | `POST /v1/recommend`, `POST /v1/prescribe`, `GET /model/info`, `POST /model/train`, `POST /model/reset` | Consumo REST estándar + laboratorio interactivo para reentrenar en caliente. |

### Interpretabilidad real (XAI) del artefacto base `f7d504e4f588`

| Feature | Peso real | Significado en el negocio (Caso 1 Shopify) |
| ----- | ----- | ----- |
| `user_category_affinity` | $30{,}33\%$ | Afinidad del usuario con la categoría del producto (factor dominante de pertinencia). |
| `past_cart_adds` | $27{,}57\%$ | Adiciones previas al carrito (señal más fuerte de intención inmediata de compra). |
| `product_popularity` | $16{,}44\%$ | Popularidad global del ítem en catálogo (respalda recomendaciones en arranque en frío). |
| `price_ratio_user_avg` | $14{,}56\%$ | Razón precio del SKU / ticket promedio del cliente (elasticidad al precio). |
| `past_views_product` | $11{,}10\%$ | Visualizaciones recientes del SKU en la sesión (interés exploratorio). |

### Capa prescriptiva (`recsys_core/prescriptive.py`) y Dashboard Ejecutivo

| Acción (Prioridad) | Condición de activación | Desc. / Lift | Decisión comercial automatizada |
| ----- | ----- | ----- | ----- |
| **CIERRE_ASISTIDO (5)** | $\text{cart} > 0 \text{ y } P \ge 0{,}45$ | $0\% / +18\%$ | Refuerza stock, envío y garantía sin erosionar margen. |
| **BUNDLE (4)** | $P \ge 0{,}65$ (sin carrito) | $5\% / +22\%$ | Propone producto complementario (`BUNDLE_MAP`) para subir ticket. |
| **DESCUENTO (3)** | $0{,}45 \le P < 0{,}65$ | $10\% / +15\%$ | Cupón acotado por tiempo limitado o envío gratis. |
| **RECOMPRA (2)** | $P \ge 0{,}30 \text{ o } \text{views} \ge 2 \text{ o } \text{aff} \ge 0{,}8$ | $0\% / +9\%$ | Activa recordatorio personalizado o recompra programada. |
| **NUTRIR (1)** | $P < 0{,}30$ sin señal fuerte | $0\% / +4\%$ | Muestra comparativas y prueba social antes de descontar. |

> **Dashboard Ejecutivo (`/v1/dashboard`):** Simulación determinista alineada a la meta $1{,}5\% \rightarrow 3{,}5\%$ de EP1, proyectando un GMV de $\$19.756.878\text{ CLP}$, uplift de $+57{,}82\%$ y embudo de 5 etapas monótono ($p\text{-value} < 0{,}0001$).

## 4. Plataforma AIaaS, AWS SageMaker e infraestructura

El módulo `aws/` implementa el ciclo cloud definido en EP1 y EP2: preparación de splits CSV (`prepare_data.py`), carga a Amazon S3 (`upload_data.py`), script de entrenamiento compatible con SageMaker Deep Learning Containers (`train_pytorch.py`), lanzamiento vía `boto3` (`launch_training.py`) y descarga del artefacto (`download_artifact.py`).

### Ejecución real del Training Job en AWS SageMaker (JupyterLab)

| Parámetro del Job en AWS | Valor real ejecutado (CloudWatch / JupyterLab) |
| ----- | ----- |
| **Job Name y Estado** | `pytorch-training-2026-11-25-16-00-48-410` — Estado: `Completed` (`16:00:48` $\rightarrow$ `16:04:39`) |
| **Instancia y Contenedor** | `ml.m5.large` (2 vCPUs, 0 GPUs, `algo-1`) — `sagemaker_pytorch_container` (Python 3.10) |
| **S3 y Canales de Entrada** | `s3://duoc-ity1102-grupo7-recsys/.../sourcedir.tar.gz` \| `/opt/ml/input/data/:{train,test}` |
| **Comando e Hiperparámetros** | `/opt/conda/bin/python3.10 train_pytorch.py --batch-size 64 --epochs 25 --lr 0.001` |
| **Métricas Reportadas** | Accuracy: $0{,}9177$ ($91{,}77\%$) \| Precision: $0{,}8677$ ($86{,}77\%$) \| Recall: $0{,}9377$ ($93{,}77\%$) \| F1: $0{,}9013$ ($90{,}13\%$) |

### Resolución ante política `VocLabPolicy3` (AWS Academy) y adaptador AIaaS

* **De diseño EP2 a restricción real en AWS Academy:** En EP2 se diseñó inferencia administrada continua; sin embargo, en AWS Academy Learner Lab la política `VocLabPolicy3` restringe `sagemaker:CreateEndpoint` para evitar cargos permanentes.
* **Solución implementada:** Se ejecuta el entrenamiento elástico en SageMaker Training Jobs y se descarga `model.tar.gz` para servirlo en contenedores Docker con FastAPI. Asimismo, `recsys_core/aiaas.py` (`/v1/aiaas/status`) provee invocación remota opt-in con fallback local obligatorio y timeout de $1{,}5\text{ s}$.

### Infraestructura mínima operativa y contenedorización (EP2 $\rightarrow$ Dockerfile real EP3)

El `Dockerfile` implementado materializa las buenas prácticas propuestas en EP2: imagen base `python:3.12-slim`, variables `PYTHONDONTWRITEBYTECODE=1` y `PYTHONUNBUFFERED=1`, instalación del wheel CPU de PyTorch (evita $\sim 2\text{ GB}$ de CUDA), ejecución con usuario sin privilegios `appuser` y puertos expuestos `8000` (API) y `8501` (UI). `docker-compose.yml` orquesta los servicios: `rabbitmq:3-management` (healthcheck AMQP), `api` (Uvicorn `--workers 2`), `worker-1` / `worker-2` (consumidores paralelos) y `ui` (Streamlit), compartiendo el volumen `model_data:/app/model` con política `restart: unless-stopped`.

## 5. Integración de servicios distribuidos, seguridad y continuidad

La integración entre los componentes distribuidos consolida los flujos REST síncronos, el bus de mensajería asíncrono, los controles de seguridad planteados en EP2 y la estrategia de continuidad operacional (RPO/RTO/fallback).

### APIs REST (OpenAPI/Swagger) y middleware RabbitMQ vs Kafka

* **Contratos REST versionados (`/docs`):** `/health`, `/recommend`, `/v1/recommend`, `/v1/prescribe`, `/v1/events`, `/v1/dashboard`, `/v1/bus/stats`, `/v1/aiaas/status`, `/model/info`, `/model/train`, `/metrics` y `/verify/hybrid`, validados con Pydantic v2.
* **Bus RabbitMQ (`recsys_core/queue.py` + `worker.py`):** Conexión persistente thread-safe con reconexión, cola `recsys_events` con `durable=True`, mensajes con `delivery_mode=2`, `basic_qos(prefetch_count=1)`, `basic_ack` tras inferencia y `basic_nack(requeue=True)` ante error; heartbeat atómico en `worker_stats.json`.
* **Evolución a Kafka (`docs/MIDDLEWARE_BUS.md`):** El contrato desacoplado permite migrar a Apache Kafka o AWS MSK para particionado por `user_id`, retención configurable y *event replay* cuando el tráfico supere los $25.000\text{ eventos/s}$.

### Diagrama de secuencia e interoperabilidad end-to-end

```
DIAGRAMA DE SECUENCIA: FLUJO SÍNCRONO, ASÍNCRONO Y VERIFICACIÓN HÍBRIDA

UI Streamlit (:8501)         FastAPI (:8000/:8014)     PyTorch Engine         RabbitMQ (:5672)         Worker (x2)
        │                           │                        │                        │                     │
        │── 1. POST /v1/recommend ─▶│                        │                        │                     │
        │                           │── 2. Batch Inference ─▶│                        │                     │
        │◀─ 3. 200 OK (Ranking+XAI)─│       (< 9 ms)         │                        │                     │
        │                           │                        │                        │                     │
        │── 4. POST /v1/events ────▶│                        │                        │                     │
        │                           │── 5. publish(mode=2) ─▶│───────────────────────▶│                     │
        │◀─ 6. 200 OK ('queued') ───│                        │                        │── 7. Consume(QoS=1)▶│
        │                           │                        │                        │                     │── 8. Inferencia
        │                           │                        │                        │◀── 9. basic_ack ────│    (worker_stats.json)
```

### Controles de seguridad (EP2 $\rightarrow$ EP3) y continuidad operacional (RPO/RTO/Fallback)

| Control / Escenario | Especificación de EP2 $\rightarrow$ Implementación y operación en EP3 |
| ----- | ----- |
| **Autenticación y Red (TLS)** | HMAC-SHA256 en webhooks Shopify, API Keys, terminación TLS 1.3 en ALB con ACM, WAF y AMQPS cifrado en RabbitMQ. |
| **Validación y Rate Limiting** | Pydantic v2 rechaza payloads anómalos con HTTP `422`; control de ráfagas en ALB/WAF y timeouts de $1{,}5\text{--}3\text{ s}$. |
| **Secretos y Mínimo Privilegio** | Variables `.env` / AWS Secrets Manager, roles IAM separados (ingesta vs SageMaker) y ejecución en contenedor como `appuser`. |
| **Falla API / AIaaS / Worker** | 2 workers API + 2 workers MQ; si falla AIaaS opera fallback local; si cae API, Streamlit degrada a inferencia local. |
| **Rollback y RPO/RTO** | `POST /model/reset` restaura `model.pth` sin reiniciar; versionado S3 y backup/PITR ($\text{RPO} < 24\text{ h}$ en EP2). |

## 6. Dimensionamiento, análisis de costos (EP2 $\rightarrow$ EP3) y optimización

El Caso 1 definió en EP1 un límite comercial de $\text{USD } 3.000/\text{mes}$. En EP2 se estimó una arquitectura productiva completa en AWS de $\text{USD } 1.930/\text{mes}$ (margen de $\text{USD } 1.070$). Al implementar EP3 bajo restricciones académicas y optimizar la inferencia en CPU, se contrastaron las alternativas reales de despliegue para $10\text{ millones}$ de invocaciones mensuales.

### Comparativa de presupuestos y alternativas de despliegue en AWS

| Escenario / Etapa | Componentes y configuración | Costo mensual est. | Evaluación técnica y financiera |
| ----- | ----- | ----- | ----- |
| **Presupuesto Caso 1 (EP1)** | Tope comercial para 100k MAU y picos de 10k concurrentes. | Límite $\$3.000\text{ USD}$ | Restricción base de negocio para viabilidad del proyecto. |
| **Arquitectura Cloud Full (EP2)** | ECS Fargate (4 tareas, $\$420$) + ALB/WAF ($\$180$) + DynamoDB ($\$300$) + SageMaker ($\$160$) + API GW/SQS/Lambda ($\$150$) + S3 ($\$100$) + CloudWatch/X-Ray ($\$250$) + Red/KMS ($\$220$) + Margen ($\$150$). | $\$1.930\text{ USD}$ | Cumple bajo $\$3.000\text{ USD}$ con $\$1.070$ de margen para tráfico masivo Multi-AZ. |
| **SageMaker Endpoint EP3** | $2 \times \text{ml.m5.xlarge}$ Multi-AZ administrado 24/7. | $\sim \$334\text{--}\$350\text{ USD}$ | Bloqueado por `VocLabPolicy3`; sobreaprovisionado para inferencia MLP. |
| **SageMaker Serverless EP3** | $2048\text{ MB}$ RAM, facturación por milisegundo activo. | $\sim \$45\text{--}\$60\text{ USD}$ | Escala a cero, pero introduce cold-start de $2\text{--}4\text{ s}$ (viola $\text{SLO} < 200\text{ ms}$). |
| **EP3 Contenedor EC2/ECS + Training Job (Adoptada)** | $1 \times \text{t3.medium}$ (Docker FastAPI + RabbitMQ + UI) + ALB + SageMaker Training Job bajo demanda. | $\sim \$35\text{ USD/mes}$ | Óptima: sin cold-start, $p_{95}\ 8{,}42\text{ ms}$, compatible con laboratorio ($\sim 90\%$ ahorro vs Endpoint). |

### Estrategia de escalabilidad y oportunidades de optimización continua

* **Escalabilidad horizontal (EP2** $\rightarrow$ **EP3):** La API escala agregando réplicas detrás del ALB (métrica objetivo CPU $60\text{--}65\%$ o latencia $< 20\text{ ms}$) y los consumidores RabbitMQ escalan según profundidad de cola (`/queue/stats` o KEDA) manteniendo `prefetch_count=1`.
* **Optimización 1 — Cuantización INT8 y ONNX Runtime:** Exportar `HybridRecommenderNet` a ONNX y aplicar cuantización post-entrenamiento para reducir el tamaño de `model.pth` ($4{,}8\text{ KB} \rightarrow \sim 1{,}2\text{ KB}$) y acelerar inferencia por debajo de $0{,}1\text{ ms}$.
* **Optimización 2 — Migración a Apache Kafka / AWS MSK:** Habilitar retención persistente y *replay* de eventos históricos para reentrenamiento continuo.
* **Optimización 3 — Feature Store y Trazas Distribuidas:** Centralizar afinidades en tiempo real con Redis/DynamoDB (Feature Store) e instrumentar OpenTelemetry hacia AWS X-Ray para trazabilidad completa por `event_id`.

## 7. Testing, cumplimiento del plan EP2 y suite de 10 pasos

El plan mínimo de validación pre-producción definido en EP2 (carga, resiliencia, eventos, seguridad y recuperación) se automatizó en tres capas ejecutables: pruebas unitarias (`tests/test_core.py`), pruebas de carga (`tests/latency_check.py` y `tests/locustfile.py`) y la suite de 10 pasos de QA (`tests/qa_10_steps.py`).

### Resultados ejecutados de la suite QA de 10 pasos (`10/10 PASS` en $0{,}46\text{ s}$ — 2026-11-30)

| Paso | Caso de prueba | Evidencia verificada en ejecución real (`reports/qa_10_steps.md`) | Estado | Tiempo |
| ----- | ----- | ----- | ----- | ----- |
| **01** | Artefacto y Topología | `model.pth` ($4.871\text{ B}$), $737$ params, capas `[[32,5], [16,32], [1,16]]`, huella `f7d504e4f588` | **PASS** | $31{,}3\text{ ms}$ |
| **02** | Contrato Features | 6 candidatos de catálogo, 5 features acotadas, cold-start `USR-9999` OK (HTTP `200`) | **PASS** | $29{,}3\text{ ms}$ |
| **03** | SLO de Latencia | $300\text{ req} / 12\text{ hilos}$: $p_{95}$ cliente $8{,}42\text{ ms}$, $p_{50}\ 5{,}52\text{ ms}$, $1.989{,}73\text{ RPS}$, $0$ errores | **PASS** | $163{,}6\text{ ms}$ |
| **04** | API v1 Recommend | Ranking descendente estricto, `SKU-001` top $P=0{,}9965$, inferencia $0{,}281\text{ ms}$ | **PASS** | $1{,}4\text{ ms}$ |
| **05** | Validación Pydantic | Payloads inválidos (vacío, afinidad $1.5$, threshold $1.5$) rechazados con `[422, 422, 422]` | **PASS** | $5{,}8\text{ ms}$ |
| **06** | Capa Prescriptiva | Reglas deterministas: `SKU-001=CIERRE_ASISTIDO`, `SKU-006=NUTRIR` | **PASS** | $1{,}5\text{ ms}$ |
| **07** | Bus RabbitMQ & ACK | 2 consumidores activos, evento `qa-d6ff557f53` encolado y procesado ($0 \rightarrow 1$, `confirmado=True`) | **PASS** | $219{,}4\text{ ms}$ |
| **08** | Verificación Híbrida | `/verify/hybrid` retorna `hybrid_ok=True` con los 8 checks en verde | **PASS** | $2{,}2\text{ ms}$ |
| **09** | AIaaS Fallback | Modo `local-fallback` y fuente `local-fallback` activos sin degradación de servicio | **PASS** | $2{,}5\text{ ms}$ |
| **10** | Dashboard Determinista | GMV $\$19.756.878$, uplift $57{,}82\%$, $p\text{-value} < 0{,}0001$, embudo monótono, `determinista=True` | **PASS** | $7{,}8\text{ ms}$ |

### Re-ejecución verificada en entorno contenedorizado Docker Compose (2026-12-01)

Adicionalmente, se ejecutó la validación completa sobre el stack multi-contenedor de Docker Compose (`rabbitmq-recsys`, `recsys-api`, `worker-1`, `worker-2` y `recsys-streamlit`), obteniendo **`10/10` pasos PASS en** $0{,}47\text{ s}$:

* **Artefacto y topología:** huella `f7d504e4f588` (`[[32, 5], [16, 32], [1, 16]]`, $737$ parámetros).
* **Bus RabbitMQ y ACK:** 2 consumidores activos, evento `qa-cce1636e72` encolado y procesado ($1 \rightarrow 2$, `evento_confirmado=True`).
* **Verificación híbrida end-to-end:** `hybrid_ok=True` con `8/8` checks en verde.
* **Reportes exportados:** sincronizados desde `/app/reports/` hacia `./reports/qa_10_steps.json` y `./reports/qa_10_steps.md`.

### Pruebas unitarias (`tests/test_core.py`) y trazabilidad con el plan de validación EP2

* **Pruebas unitarias (`pytest tests/test_core.py`):** `8/8 PASS` en $1{,}89\text{ s}$ (integridad de catálogo, vector de 5 features, cold-start neutro $0{,}35$, inferencia por lotes, suma unitaria de importancias, invariancia SHA-256 y telemetría atómica concurrente).
* **Cobertura del plan EP2:** Carga (cubierta en Paso 3 + Locust), Resiliencia (Paso 9 + degradación local UI), Eventos (Paso 7 + ACK/NACK), Seguridad (Paso 5 validación `422` + secretos fuera de imagen) y Recuperación (`POST /model/reset`).

## 8. Pruebas de carga, métricas del modelo y matriz de cumplimiento

### Pruebas de rendimiento y carga concurrente (`latency_check.py` y Locust)

| Métrica de rendimiento | Medición real observada | SLO objetivo (EP1–EP3) | Evaluación |
| ----- | ----- | ----- | ----- |
| **Throughput (RPS)** | $1.674{,}3\text{--}1.989{,}7\text{ RPS}$ ($729{,}0\text{ RPS}$ en contenedor Docker local) | $> 500\text{ RPS}$ en ráfaga concurrente | **SUPERADO** |
| **Latencia** $p_{50}$ **(Mediana)** | $5{,}52\text{--}6{,}86\text{ ms}$ ($4{,}06\text{ ms}$ servidor / $11{,}53\text{ ms}$ cliente Docker) | $< 50\text{ ms}$ para navegación fluida | **CUMPLIDO** |
| **Latencia** $p_{95}$ | $8{,}42\text{--}9{,}22\text{ ms}$ ($8{,}70\text{ ms}$ servidor / $22{,}00\text{ ms}$ cliente Docker) | $p_{95} < 200\text{ ms}$ (SLO contractual) | **CUMPLIDO (**$95\%$ **holgura)** |
| **Latencia** $p_{99}$ | $10{,}05\text{--}10{,}64\text{ ms}$ ($174{,}00\text{ ms}$ servidor / $183{,}18\text{ ms}$ cliente Docker) | $< 200\text{ ms}$ (criterio $P_{99}$ de EP2) | **CUMPLIDO** |
| **Tasa de errores** | $0{,}00\%$ ($0\text{ fallos} / 300\text{ req}$) | $0\%$ errores HTTP `5xx` bajo carga | **ÓPTIMO** |

El repositorio incluye `tests/locustfile.py` simulando usuarios concurrentes sobre `/v1/recommend`, `/v1/prescribe`, `/v1/events`, `/health` y `/metrics`.

### Métricas de clasificación del modelo: AWS SageMaker vs validación local

| Entorno de entrenamiento | Configuración / Hiperparámetros | Accuracy | Precision | Recall | F1-Score |
| ----- | ----- | ----- | ----- | ----- | ----- |
| **AWS SageMaker Training Job** (`ml.m5.large`, JupyterLab) | $\text{batch}=64$, $\text{epochs}=25$, $\text{lr}=0{,}001$ | $91{,}77\%$ | $86{,}77\%$ | $93{,}77\%$ | $90{,}13\%$ |
| **Validación Local Base** (`aws/data/metrics.json`, 200 test) | Adam, $\text{batch}=32$, $\text{epochs}=30$, $\text{lr}=0{,}01$ | $73{,}00\%$ | $74{,}38\%$ | $90{,}15\%$ | $81{,}51\%$ |

### Matriz resumida de cumplimiento de indicadores EP3

| Indicador | Evidencia verificada en el proyecto y en este informe |
| ----- | ----- |
| **IE1, IE2** | Modelo PyTorch desplegado con endpoints `/v1/recommend` y `/v1/prescribe`, XAI real y capa prescriptiva. |
| **IE4, IE5** | Training Job en AWS SageMaker (Accuracy $91{,}77\%$), resolución `VocLabPolicy3`, costos $\sim \$35/\text{mes}$ y stack operativo. |
| **IE7** | APIs REST OpenAPI `/docs`, bus RabbitMQ durable con `ACK`/`NACK`, seguridad TLS/HMAC/Pydantic y `/verify/hybrid` `8/8`. |
| **IE10** | `8/8` unitarias, `10/10` QA pasos, carga $1.674\text{--}1.989\text{ RPS}$ con $p_{95}\ 8{,}42\text{ ms}$, validación Docker Compose, Locust y roadmap de optimización. |

## 9. Apartado de evidencias de ejecución y referencias

Se consolidan las evidencias reales de entrenamiento en AWS SageMaker (JupyterLab) junto con las capturas del sistema operativo y las pruebas automatizadas ejecutadas en entorno contenedorizado:

### Evidencia Real N.º 1: Log de entrenamiento en AWS SageMaker (JupyterLab)

```
2026-11-25 16:00:48 Starting    Starting the training job (pytorch-training-2026-11-25-16-00-48-410)
2026-11-25 16:01:40 Downloading Downloading input data (S3: duoc-ity1102-grupo7-recsys) | Instancia: ml.m5.large (2 vCPU)
2026-11-25 16:04:06 Invoking    Invoking script: /opt/conda/bin/python3.10 train_pytorch.py --batch-size 64 --epochs 25 --lr 0.001
2026-11-25 16:04:16 sagemaker-training-toolkit INFO Reporting training SUCCESS (exit code 0)
2026-11-25 16:04:22 Uploading   METRICAS_MODELO -> Accuracy: 0.9177 | Precision: 0.8677 | Recall: 0.9377 | F1-Score: 0.9013
2026-11-25 16:04:39 Completed   Training job completed
```

### Evidencia N.º 2: Streamlit Storefront (`:8501`)

* Interfaz web interactiva (`http://localhost:8501`) mostrando el ranking en vivo, latencia de inferencia, estado del pipeline (`FastAPI: online`, `PyTorch: cargado`, `RabbitMQ: online`), perfil cold-start automático (`USR-9999`) y huella del modelo (`f7d504e4f588`).

### Evidencia N.º 3: Swagger UI & APIs REST (`:8014` / `:8000`)

* Documentación interactiva OpenAPI (`/docs`) con validación de esquemas Pydantic v2 (respuestas `200` y `422`) para los contratos `/recommend`, `/v1/recommend`, `/v1/prescribe` y `/verify/hybrid`.

### Evidencia N.º 4: Suite automatizada QA 10 pasos (`10/10 PASS` — Docker Compose)

* Ejecución de `docker compose exec api python tests/qa_10_steps.py` (`10/10 pasos OK en 0.47 s`, huella `f7d504e4f588`, evento `qa-cce1636e72` confirmado $1 \rightarrow 2$, `hybrid_ok=True` con `8/8` checks) y exportación de reportes a `./reports/qa_10_steps.{json,md}`.

### Evidencia N.º 5: Prueba de carga concurrente y verificación híbrida (`latency_check.py`)

* Ejecución contra `http://127.0.0.1:8000`: `300` peticiones concurrentes, `0` errores, `729.0 RPS`, $p_{50}$ servidor $4{,}061\text{ ms}$ (cliente $11{,}53\text{ ms}$), $p_{95}$ servidor $8{,}698\text{ ms}$ (cliente $22{,}00\text{ ms} < 200\text{ ms}$ SLO), publicación en RabbitMQ (`200 queued`) y `8/8` checks híbridos en `True` (`RESULTADO: OK`).

### Evidencia N.º 6: Prueba de humo de API REST, entrenamiento en caliente y rollback (`smoke_api.py`)

* Validación de `/health` (`f7d504e4f588`), `/model/info` ($737$ parámetros), `/recommend` ($2{,}115\text{ ms}$), entrenamiento en caliente `/model/train` ($\text{epoch } 5$, $\text{train\_acc}=0{,}7917$, $\text{val\_acc}=0{,}7833$) y restauración con `/model/reset` (`f7d504e4f588`).

### Evidencia N.º 7: Despliegue multi-contenedor con Docker Compose (`docker compose ps`)

* Stack operativo levantado con `docker compose up --build -d`: `rabbitmq-recsys` (`healthy`), `recsys-api` (`healthy` en `:8000`), `recsys-app-master-worker-1`, `recsys-app-master-worker-2` y `recsys-streamlit` (`healthy` en `:8501`).

## Referencias (formato APA 7)

* Amazon Web Services. (2025). *Amazon SageMaker Developer Guide: Model training and deployment*. AWS Documentation. https://docs.aws.amazon.com/sagemaker/
* Amazon Web Services. (s. f.). *REL 13: How do you plan for disaster recovery (DR)?* AWS Well-Architected Framework. https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-13.html
* Brown, S. (s. f.). *The C4 model for visualising software architecture*. https://c4model.com/
* Paszke, A., Gross, S., Massa, F., Lerer, A., Bradbury, J., Chanan, G., ... & Chintala, S. (2019). PyTorch: An imperative style, high-performance deep learning library. *Advances in Neural Information Processing Systems*, 32, 8024–8035.
* Shopify. (s. f.). *Verify webhook deliveries & GraphQL Admin API*. Shopify Developer Documentation. https://shopify.dev/docs/apps/build/webhooks/verify-deliveries
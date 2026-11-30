# Middleware y bus de mensajes

Documento operativo del bus que conecta la API con la inferencia asíncrona. El bus principal de la demo es **RabbitMQ**; Kafka se documenta como alternativa de sustitución cuando el volumen, la retención o el replay lo justifiquen.

---

## 1. Por qué existe el bus

El usuario no debe esperar al procesamiento pesado. La demo separa dos caminos:

```mermaid
flowchart LR
    UI[Streamlit] -->|POST /recommend| API[FastAPI]
    API -->|respuesta síncrona| UI
    UI -->|POST /events| API
    API -->|delivery_mode=2| Q[(recsys_events durable)]
    Q --> W1[worker.py #1]
    Q --> W2[worker.py #2]
    W1 -->|ACK / NACK| Q
    W2 -->|ACK / NACK| Q
    W1 -->|heartbeat atómico| T[(worker_stats.json)]
    W2 -->|heartbeat atómico| T
    API -->|lee estado| T
```

- **Síncrono:** Streamlit → FastAPI → PyTorch → top 3 + P(compra) + importancias.
- **Asíncrono:** Streamlit → FastAPI → RabbitMQ → worker PyTorch → ACK/NACK → telemetría.

El evento no bloquea la respuesta al cliente y queda disponible para auditoría, reproceso o análisis posterior.

---

## 2. Componentes

| Componente | Archivo | Responsabilidad |
|---|---|---|
| Publicador | `recsys_core/queue.py` | Conexión persistente, lock, reintento, publicación durable y estadísticas |
| Cola | RabbitMQ | Almacenamiento durable de eventos `recsys_events` |
| Consumidor | `worker.py` | Inferencia por evento, ACK/NACK, heartbeat y reconexión |
| API | `api.py` | `POST /events` y `/v1/events`, `GET /queue/stats` y `/v1/bus/stats` |
| Telemetría | `recsys_core/telemetry.py` | Escritura atómica de `worker_stats.json` con reintentos |
| Orquestación | `docker-compose.yml` | Healthchecks, `restart: unless-stopped`, 2 consumidores |

---

## 3. Garantías actuales

| Garantía | Implementación | Límite conocido |
|---|---|---|
| Cola durable | `queue_declare(durable=True)` | No sobrevive a la pérdida del volumen de RabbitMQ |
| Mensaje persistente | `delivery_mode=2` | La persistencia depende del disco del broker |
| Confirmación de consumo | `basic_ack` tras inferencia y heartbeat | ACK posterior al procesamiento, no *exactly-once* |
| Reintento en fallo | `basic_nack(requeue=True)` | Un mensaje inválido puede reencolarse indefinidamente |
| Distribución entre consumidores | `basic_qos(prefetch_count=1)` + 2 workers | No hay particionado por usuario |
| Reconexión | Bucle del worker cada 3 s; cliente con reintentos | El evento puede esperar en cola mientras el broker vuelve |
| Trazabilidad | `event_id`, `timestamp`, `user_id`, `product_id`, `event_type` | Sin trazas distribuidas todavía |
| Idempotencia | No implementada en la demo | Un reintento puede reprocesar el mismo evento |

### Ciclo de vida de un mensaje

1. La UI o un cliente llama `POST /events` (o `/v1/events`).
2. Pydantic valida el payload: 5 features exactas, usuario, producto y tipo de evento.
3. El publicador obtiene o reutiliza una conexión y publica con `delivery_mode=2`.
4. RabbitMQ responde; la API devuelve `{"status": "queued", "queue": "recsys_events", ...}`.
5. Un worker libre consume el mensaje con `prefetch_count=1`.
6. El worker carga el modelo (hot-reload por mtime), calcula P(compra) y escribe el heartbeat.
7. Si todo va bien, `basic_ack`. Si falla, `basic_nack(requeue=True)`.
8. `/verify/hybrid` confirma que el worker procesó al menos un evento y que el consumidor está conectado.

---

## 4. Contrato del evento

```json
{
  "event_id": "a1b2c3d4",
  "timestamp": 1760000000.0,
  "user_id": "USR-1042",
  "product_id": "SKU-001",
  "event_type": "view",
  "features": [0.92, 2, 1, 0.86, 1.06]
}
```

| Campo | Tipo | Regla |
|---|---|---|
| `event_id` | string | Opcional; se recomienda enviarlo para trazabilidad |
| `timestamp` | float | Opcional; epoch en segundos |
| `user_id` | string | Obligatorio |
| `product_id` | string | Obligatorio |
| `event_type` | string | `view`, `add_to_cart`, etc. |
| `features` | float[5] | Orden fijo: afinidad, vistas, carrito, popularidad, ratio de precio |

La respuesta de publicación es:

```json
{"status": "queued", "queue": "recsys_events", "attempt": 1, "event_id": "a1b2c3d4"}
```

Si el broker no responde tras los reintentos, la API devuelve `503` con el detalle y la UI marca el evento como `ERROR` sin perder la interacción local.

---

## 5. Operación y observabilidad

### Endpoints

| Método | Ruta | Uso |
|---|---|---|
| POST | `/events` | Publicar evento (ruta original) |
| POST | `/v1/events` | Alias versionado |
| GET | `/queue/stats` | Mensajes y consumidores (ruta original) |
| GET | `/v1/bus/stats` | Estado para integraciones |
| GET | `/verify/hybrid` | Checks del pipeline completo |
| GET | `/health` | Estado general + cola |

### Healthchecks

- RabbitMQ: `rabbitmq-diagnostics -q ping`.
- API: healthcheck HTTP contra `/health`.
- Worker: depende de `rabbitmq` y `api` con `condition: service_healthy`.
- Reinicio: `restart: unless-stopped` en todos los servicios.

### Señales de alerta

| Señal | Interpretación | Acción |
|---|---|---|
| `available: false` | Broker o credenciales caídas | Revisar contenedor y `RABBITMQ_HOST/PORT` |
| `consumers: 0` | No hay worker conectado | Reiniciar worker y revisar logs |
| `messages` crece sin bajar | Consumidores lentos o caídos | Escalar workers; revisar inferencia |
| `hybrid_ok: false` | Falta algún check | Abrir `/verify/hybrid` y revisar el check fallido |
| NACK repetido | Evento inválido o error de modelo | Revisar `features` y logs del worker |

---

## 6. Alta disponibilidad

- 2 workers de API (`uvicorn --workers 2`) comparten el estado del worker mediante `worker_stats.json`.
- 2 consumidores RabbitMQ compiten por la misma cola durable.
- `prefetch_count=1` evita que un consumidor acapare mensajes.
- La telemetría usa temporales únicos por proceso/hilo y reintentos ante bloqueos de archivo.
- Si la API cae, Streamlit degrada a inferencia local; si el broker cae, la UI conserva la interacción y marca el evento como error.

**Limitación:** la demo no implementa *exactly-once*. Un NACK con requeue puede reprocesar un evento. Para producción se recomienda un `event_id` idempotente y una tabla de deduplicación.

---

## 7. Sustitución por Kafka

Kafka es una alternativa razonable si se necesita **retención larga, replay, particionado por usuario o múltiples consumidores independientes**. No se implementa un segundo broker en la demo para no duplicar complejidad operativa.

### Mapeo conceptual

| RabbitMQ (demo) | Kafka (producción) |
|---|---|
| Cola `recsys_events` | Tema `recsys.events` con N particiones |
| Un mensaje por evento | Una clave `user_id` para preservar orden por usuario |
| Consumidor `worker.py` | Consumer group `recsys-inference` |
| ACK manual tras procesar | Commit de offset tras procesar |
| NACK + requeue | Reintento con tema de retry / DLQ |
| `delivery_mode=2` | `acks=all` + `enable.idempotence=true` |
| `prefetch_count=1` | `max.poll.records` acotado |
| `/queue/stats` | Métricas de lag por partición |

### Esquema de sustitución

```mermaid
flowchart LR
    P[Productor API] -->|key=user_id, acks=all| K[(Kafka: recsys.events)]
    K --> C1[Consumer group: recsys-inference]
    K --> C2[Consumer group: analytics]
    K --> C3[Consumer group: audit]
    C1 -->|commit offset| K
```

### Reglas de migración

1. Mantener el contrato del evento y el orden de las 5 features.
2. Usar `user_id` como clave para conservar el orden por usuario.
3. Configurar `acks=all` e idempotencia del productor.
4. Confirmar el offset **después** de la inferencia y del heartbeat.
5. Implementar retry con backoff y DLQ; no reencolar infinitamente.
6. Medir *consumer lag* y alertar si crece de forma sostenida.
7. Conservar el fallback local de Streamlit durante la transición.

### Cuándo quedarse con RabbitMQ

- Volumen moderado y necesidad de colas de trabajo.
- Simplicidad operativa y enrutamiento por cola.
- Demo académica o piloto con pocos consumidores.

### Cuándo migrar a Kafka

- Necesidad de replay histórico o auditoría de varios días.
- Múltiples equipos consumiendo el mismo flujo.
- Particionado por usuario y alto throughput sostenido.
- Integración con un ecosistema de datos ya basado en Kafka.

---

## 8. Runbook rápido

```bash
# Levantar solo el broker
docker compose up -d --wait rabbitmq

# Ver estado
docker compose ps
docker compose logs -f rabbitmq

# Estado desde la API
curl http://127.0.0.1:8014/v1/bus/stats
curl http://127.0.0.1:8014/verify/hybrid

# Publicar un evento de prueba
curl -X POST http://127.0.0.1:8014/v1/events \
  -H "Content-Type: application/json" \
  -d '{"event_id":"manual-1","user_id":"USR-1042","product_id":"SKU-001","event_type":"view","features":[0.92,2,1,0.86,1.06]}'

# Consumidores locales
python worker.py
```

### Variables de entorno

| Variable | Default | Uso |
|---|---|---|
| `RABBITMQ_HOST` | `127.0.0.1` | Host del broker |
| `RABBITMQ_PORT` | `5672` | Puerto AMQP |
| `QUEUE_NAME` | `recsys_events` | Cola durable |
| `RABBITMQ_USER` / `RABBITMQ_PASS` | `guest` / `guest` | Credenciales de Docker |
| `WORKER_STATS_PATH` | `model/worker_stats.json` | Heartbeat compartido |

---

## 9. Mejoras recomendadas

| Prioridad | Mejora | Beneficio |
|---|---|---|
| Alta | DLX/DLQ y límite de reintentos | Evita bucles por mensajes inválidos |
| Alta | Deduplicación por `event_id` | Acerca el consumo a *exactly-once* |
| Media | Métricas de lag y alertas | Detecta consumidores lentos |
| Media | Trazas OpenTelemetry | Correlación API → cola → worker |
| Media | Backoff exponencial en reconexión | Menos presión sobre el broker |
| Baja | Particionado por `user_id` | Orden por usuario si se migra a Kafka |

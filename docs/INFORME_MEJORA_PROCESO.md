# Informe de mejora del proceso empresarial

**Sistema:** Shopify AI Storefront — RecSys híbrido (FastAPI + PyTorch + RabbitMQ + Streamlit)  
**Versión:** 3.0.0  
**Ámbito:** recomendación predictiva, prescripción de acciones, operación del bus de eventos y aseguramiento de calidad.  
**Naturaleza de las cifras de negocio:** la demo no tiene ventas reales; GMV, uplift, ROI y embudo son una **simulación determinista** derivada del fingerprint del modelo y de la mezcla de prescripciones. Las cifras de latencia y QA sí provienen de ejecuciones reales del stack.

---

## 1. Resumen ejecutivo

La versión inicial demostraba que una red neuronal podía ordenar productos, pero no cerraba el ciclo empresarial: no había una vista de negocio, ni una capa que tradujera probabilidades en acciones, ni evidencia repetible de calidad. La versión 3.0 incorpora siete entregables sobre el mismo núcleo:

| # | Entregable | Resultado |
|---|---|---|
| 1 | Dashboard interactivo | Pestaña **📊 Dashboard ejecutivo** + `POST/GET /v1/dashboard` |
| 2 | Testeo de 10 pasos | `tests/qa_10_steps.py` con evidencia JSON/Markdown en `reports/` |
| 3 | Informe de mejora | Este documento + métricas expuestas en el dashboard |
| 4 | Modelo predictivo/prescriptivo | P(compra) de PyTorch + política determinista de siguiente mejor acción |
| 5 | AIaaS | Adaptador opt-in `recsys_core/aiaas.py` con fallback local obligatorio |
| 6 | APIs REST | Rutas versionadas `/v1/...` compatibles con las rutas previas |
| 7 | Bus de mensajes | RabbitMQ durable con ACK/NACK, HA y guía de sustitución por Kafka |

**Resultado operativo:** el flujo síncrono sigue respondiendo en milisegundos y el flujo asíncrono conserva la trazabilidad del evento. El SLO `p95 < 200 ms` en `/recommend` se mantiene, y la calidad ya no depende de una inspección manual: se ejecuta y se adjunta como evidencia.

---

## 2. Situación inicial y problema de proceso

| Dimensión | Situación inicial | Consecuencia |
|---|---|---|
| Código del modelo | Tres copias de la red en API, worker y UI | Riesgo de divergencia de pesos y resultados |
| Inferencia | Carga de pesos repetida en cada render / evento | Latencia innecesaria y desperdicio de CPU |
| Mensajería | Conexión AMQP nueva por evento | Coste de handshake y fragilidad ante cortes |
| Observabilidad | `/health` básico | Difícil demostrar qué falló y cuándo |
| Calidad | Verificación manual de la demo | Poca repetibilidad y evidencia dispersa |
| Negocio | Solo ranking de productos | Sin traducción a acciones, GMV ni embudo |
| Integración | Endpoints monolíticos sin versión | Difícil consumir desde otros equipos |
| Servicios externos | Sin estrategia de dependencia | Riesgo de bloquear la demo por un proveedor |

El proceso no fallaba solo por tecnología: fallaba porque **no existía un circuito cerrado entre predicción, acción, operación y evidencia**.

---

## 3. Mejora aplicada (PDCA)

### 3.1 Planificar

Se definieron criterios de aceptación verificables:

- SLO: `POST /recommend` con p95 < 200 ms, 300 peticiones, 12 hilos, 0 errores.
- Disponibilidad: 2 workers de API, 2 consumidores RabbitMQ, healthchecks y `restart: unless-stopped`.
- Consistencia: un único `model.pth`, fingerprint compartido y hot-reload por mtime.
- Degradación: la UI debe seguir recomendando si la API o el broker fallan.
- Negocio: toda probabilidad debe poder convertirse en una acción explicable.
- Calidad: 10 pasos ejecutables con reporte reproducible.

### 3.2 Hacer

| Mejora | Implementación | Efecto |
|---|---|---|
| Fuente única de verdad | `recsys_core/model.py` | API, worker y UI usan la misma arquitectura y pesos |
| Caché de artefacto | `load_model` + `load_model_hot` por mtime | Menos lecturas de disco y hot-reload sin reinicio |
| Cliente RabbitMQ persistente | `recsys_core/queue.py` | Una conexión reutilizable con lock y reconexión |
| Telemetría concurrente segura | `recsys_core/telemetry.py` | Escritura atómica y reintentos; sin perder heartbeats entre workers |
| Cold-start automático | `recsys_core/data.py` + `app.py` | La demo nunca queda sin recomendaciones |
| Capa prescriptiva | `recsys_core/prescriptive.py` | Convierte P(compra) en cierre, bundle, descuento, recompra o nutrición |
| Simulación de negocio | `recsys_core/business.py` | GMV, embudo, uplift, p-value y ROI deterministas |
| AIaaS opt-in | `recsys_core/aiaas.py` | Integración externa sin sacrificar disponibilidad |
| APIs versionadas | `api.py` | Consumo empresarial con `/v1/recommend`, `/v1/prescribe`, `/v1/dashboard` |
| QA de 10 pasos | `tests/qa_10_steps.py` | Evidencia JSON/Markdown para auditoría |
| Dashboard ejecutivo | `app.py` | Lectura de negocio, prescripción, bus, SLO y QA en una sola vista |

### 3.3 Verificar

La verificación se apoya en tres capas:

1. **Pruebas unitarias** (`tests/test_core.py`): catálogo, features, cold-start, inferencia, fingerprint, telemetría concurrente.
2. **Prueba de carga** (`tests/latency_check.py`): 300 peticiones, 12 hilos, p95 y `hybrid_ok`.
3. **QA de 10 pasos** (`tests/qa_10_steps.py`): contrato de API, Pydantic, prescripción, bus, AIaaS, dashboard y evidencia.

Comandos:

```bash
python -m unittest discover -s tests -v
python tests/latency_check.py
python tests/qa_10_steps.py
# atajos
make test
make latency
make qa
```

### 3.4 Actuar

- Si falla el artefacto o la topología, se restaura con `POST /model/reset`.
- Si falla el bus, la UI marca el evento como `ERROR` y el dashboard muestra `RabbitMQ offline`.
- Si falla AIaaS, el adaptador devuelve la prescripción local y lo registra como `fallback`.
- Si falla la API, Streamlit infiere en local y el dashboard se calcula con los mismos módulos.
- Si un paso de QA falla, el reporte indica el paso exacto, la duración y la evidencia recolectada.

---

## 4. Métricas y KPIs

### 4.1 Operación y SLO

| KPI | Objetivo | Evidencia |
|---|---|---|
| p95 de `/recommend` | < 200 ms | `GET /metrics`, `tests/latency_check.py` |
| Errores en carga | 0 | 300 peticiones / 12 hilos |
| Disponibilidad de API | 2 workers + restart | `docker-compose.yml`, healthchecks |
| Consumidores del bus | 2 | `GET /v1/bus/stats`, `/verify/hybrid` |
| Checks híbridos | 8/8 | `GET /verify/hybrid` → `hybrid_ok` |
| Fingerprint consistente | Único y visible | `/health`, `/model/info`, `/v1/dashboard` |
| Degradación local | Siempre disponible | `local_recommendations`, `local_dashboard` |

**Última medición registrada del stack local:** 300 peticiones, 12 hilos, 0 errores; p95 cliente 8.52 ms y p95 servidor 3.34 ms; `hybrid_ok: true` con 8/8 checks. El QA de 10 pasos vuelve a medir y deja la evidencia actualizada en `reports/qa_10_steps.json`.

La telemetría de los consumidores se corrigió para agregar contadores **por worker**: antes el último consumidor en escribir imponía su contador local y el total podía retroceder; ahora la suma es monótona y el paso 7 además confirma el `event_id` procesado.

### 4.2 Modelo y calidad

| Métrica | Uso |
|---|---|
| P(compra) | Ordena el ranking y alimenta la prescripción |
| Importancia normalizada de features | Explica la decisión y detecta deriva |
| Fingerprint | Garantiza que API, worker y UI ven el mismo artefacto |
| Accuracy/loss de validación | Se obtiene al entrenar en caliente |
| `precision_at_3` simulado | Probabilidad media del top 3 en el escenario de negocio |
| Cobertura del catálogo | Porcentaje de productos evaluados |

### 4.3 Negocio (simulación determinista)

| KPI | Fórmula / criterio |
|---|---|
| Conversión base | 4.2 % (control) |
| Uplift relativo | `15 % + 55 % × P(compra) media del top 3 + 18 % × share de intención alta` |
| GMV | `compras × AOV` |
| Ingreso incremental | `GMV tratamiento − GMV control` |
| ROI | `ingreso incremental / (sesiones × 150 CLP)` |
| p-value | Prueba bilateral de dos proporciones (aprox. normal) |
| Embudo | Sesiones → vistas → carrito → checkout → compras, monótono |
| Acciones | Cierre asistido, bundle, descuento, recompra o nutrición |

Las cifras son **reproducibles**: dependen del fingerprint del modelo y del vector de features, no del azar del render. Los supuestos se muestran en el dashboard y en `business["assumptions"]`.

### 4.4 Prescripción

| Acción | Cuándo se activa | Descuento | Lift esperado |
|---|---|---|---|
| Cierre asistido | Carrito abierto y P ≥ 0.45 | 0 % | 18 % |
| Bundle inteligente | P ≥ 0.65 sin carrito | 5 % | 22 % |
| Descuento táctico | 0.45 ≤ P < 0.65 | 10 % | 15 % |
| Recompra / recordatorio | P ≥ 0.30 o señal de interés | 0 % | 9 % |
| Nutrición de demanda | Señal débil | 0 % | 4 % |

Cada prescripción devuelve producto, banda de intención, acción, mensaje, bundle sugerido, impacto incremental y fuente (`local`, `local-fallback` o `aiaas`).

---

## 5. Aseguramiento de calidad

El proceso de 10 pasos se detalla en [`QA_10_PASOS.md`](QA_10_PASOS.md). En resumen:

1. Artefacto y topología del modelo.
2. Contrato de 5 features y cold-start.
3. SLO de latencia p95 < 200 ms.
4. API v1 de recomendación.
5. Validación Pydantic de payloads inválidos.
6. Capa prescriptiva v1.
7. Bus RabbitMQ y ACK del worker.
8. Verificación híbrida end-to-end.
9. AIaaS con fallback local.
10. Dashboard ejecutivo determinista.

**Criterio de aprobación:** 10/10 pasos en `PASS`, 0 errores HTTP inesperados y `hybrid_ok: true`. El reporte Markdown se adjunta como evidencia y el dashboard muestra el último resultado.

### Matriz de riesgos

| Riesgo | Impacto | Mitigación actual | Siguiente paso |
|---|---|---|---|
| Deriva de pesos entre procesos | Alto | Fingerprint + hot-reload por mtime | Alerta si los fingerprints difieren |
| Broker caído | Alto | UI degradada, evento marcado, reintento | DLQ + alerta operativa |
| Mensaje envenenado | Medio | NACK con requeue | DLX/DLQ y límite de reintentos |
| Proveedor AIaaS lento | Medio | Timeout + fallback local | Circuit breaker y métricas por proveedor |
| Cifras de negocio mal interpretadas | Medio | Etiqueta `simulated`, supuestos visibles | Conectar ventas reales y test A/B |
| Latencia bajo entrenamiento concurrente | Medio | Entrenamiento acotado y locks | Cola de trabajos de entrenamiento |
| Dependencia de OneDrive/Docker | Bajo | `.dockerignore`, ruta local recomendada | CI en runner limpio |

---

## 6. Gobierno, ética y explicabilidad

- **Explicabilidad:** cada tarjeta muestra P(compra), razón textual e importancias; el laboratorio expone los pesos.
- **Determinismo:** la prescripción y la simulación no usan azar por render.
- **Privacidad:** la demo usa perfiles sintéticos; no procesa datos personales reales.
- **Transparencia:** el dashboard etiqueta las cifras como simuladas y publica sus supuestos.
- **Control humano:** las acciones prescriptivas son sugerencias; no ejecutan compras ni descuentos automáticamente.
- **Auditoría:** QA, fingerprint, latencias y estado del bus quedan en artefactos versionables.

---

## 7. Roadmap

| Horizonte | Iniciativa | Resultado esperado |
|---|---|---|
| Corto plazo | DLQ/DLX y límite de reintentos en RabbitMQ | Evitar bucles por mensajes inválidos |
| Corto plazo | Circuit breaker para AIaaS | Menos latencia ante proveedor degradado |
| Mediano plazo | Persistencia de eventos y features reales | Medición de uplift con datos productivos |
| Mediano plazo | Test A/B y asignación de experimentos | Validación causal del uplift |
| Mediano plazo | Trazas OpenTelemetry y alertas | Observabilidad extremo a extremo |
| Largo plazo | Kafka si crece el volumen o se requiere replay | Mayor partición y retención |
| Largo plazo | Feature store y reentrenamiento programado | Menor deriva y ciclo MLOps completo |

---

## 8. Criterios de aceptación de la entrega

- [x] Dashboard interactivo con KPIs, embudo, prescripciones, AIaaS, bus y QA.
- [x] QA de 10 pasos ejecutable con reporte JSON/Markdown.
- [x] Informe de mejora con métricas, riesgos y roadmap.
- [x] Capa predictiva (P(compra)) y prescriptiva (siguiente mejor acción).
- [x] Integración AIaaS opt-in con fallback local.
- [x] APIs REST versionadas `/v1/...` sin romper rutas existentes.
- [x] Bus RabbitMQ durable, HA y guía de sustitución por Kafka.
- [x] SLO p95 < 200 ms y verificación híbrida reproducibles.
- [x] Degradación local en Streamlit y cold-start automático.

---

## 9. Referencias internas

- [`README.md`](../README.md) — ejecución, endpoints y variables.
- [`QA_10_PASOS.md`](QA_10_PASOS.md) — detalle del testing.
- [`MIDDLEWARE_BUS.md`](MIDDLEWARE_BUS.md) — RabbitMQ, garantías y Kafka.
- `reports/qa_10_steps.json` y `reports/qa_10_steps.md` — última evidencia.

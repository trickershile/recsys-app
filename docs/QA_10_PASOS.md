# QA de 10 pasos — RecSys híbrido

Proceso ejecutable que valida los siete entregables sobre el stack real. No es una lista de verificación manual: cada paso devuelve evidencia y el resultado se escribe en `reports/qa_10_steps.json` y `reports/qa_10_steps.md`.

---

## 1. Cómo ejecutar

### Requisitos

1. API en marcha (`api.py`) en `http://127.0.0.1:8014` o el valor de `API_URL`.
2. RabbitMQ en marcha con al menos un consumidor (`worker.py`) para los pasos 7 y 8.
3. Modelo `model/model.pth` disponible.
4. Dependencias del proyecto instaladas.

### Comandos

```bash
# QA completa (incluye ráfaga de latencia)
python tests/qa_10_steps.py

# Sin ráfaga de latencia (usa /metrics acumulado)
python tests/qa_10_steps.py --skip-load

# Contra otra API y con otra carpeta de evidencia
python tests/qa_10_steps.py --base-url http://127.0.0.1:8014 --output-dir reports

# Atajo
make qa
```

Parámetros:

| Parámetro | Default | Uso |
|---|---|---|
| `--base-url` | `API_URL` o `:8014` | URL de la API |
| `--output-dir` | `reports/` | Carpeta de reportes |
| `--skip-load` | desactivado | Omite la ráfaga de latencia |
| `--requests` | `120` | Peticiones de la ráfaga |
| `--workers` | `12` | Hilos concurrentes |

El script devuelve código `0` solo si los 10 pasos pasan. Cualquier excepción se captura y se reporta como `FAIL` con la evidencia disponible; nunca aborta el resto de la suite.

---

## 2. Los 10 pasos

### Paso 1 — Artefacto y topología del modelo

- **Objetivo:** confirmar que la API tiene el modelo cargado y la arquitectura esperada.
- **Evidencia:** `GET /health`, `GET /model/info`.
- **Criterio de aceptación:**
  - `status == "ok"` y `model_loaded == true`.
  - `artifact.exists == true` y `size_bytes > 0`.
  - Fingerprint no vacío.
  - Capas `[[32, 5], [16, 32], [1, 16]]`.
- **Falla típica:** `model.pth` ausente o arquitectura modificada sin reentrenar.

### Paso 2 — Contrato de 5 features y cold-start

- **Objetivo:** garantizar que el vector que envía la UI es el que espera la red.
- **Evidencia:** `build_cold_start_candidates()`, `POST /recommend`.
- **Criterio de aceptación:**
  - Cada candidato tiene `product_id` + las 5 features exactas.
  - Afinidad y popularidad en `[0, 1]`; ratio de precio `> 0`; vistas/carrito `>= 0`.
  - La API acepta los candidatos y devuelve `count == len(CATALOGO)`.
- **Falla típica:** renombrar o reordenar features en un solo módulo.

### Paso 3 — SLO de latencia p95 < 200 ms

- **Objetivo:** verificar el objetivo de servicio con concurrencia real.
- **Evidencia:** ráfaga de `--requests` peticiones con `--workers` hilos contra `POST /v1/recommend`, más `GET /metrics`.
- **Criterio de aceptación:**
  - `errors == 0`.
  - p95 cliente `< 200 ms`.
  - `slo_met` del servidor consistente.
- **Falla típica:** entrenamiento concurrente, CPU saturada o API con un solo worker.
- **Nota:** `--skip-load` usa el p95 acumulado de `/metrics`; úsalo solo para una comprobación rápida.

### Paso 4 — API v1 de recomendación

- **Objetivo:** validar el contrato empresarial versionado.
- **Evidencia:** `POST /v1/recommend`.
- **Criterio de aceptación:**
  - HTTP 200 y `count` correcto.
  - Probabilidades ordenadas de mayor a menor y en `[0, 1]`.
  - Fingerprint presente.
  - Importancias con las 5 features.
- **Falla típica:** respuesta sin versionar o ranking desordenado.

### Paso 5 — Validación Pydantic de payloads

- **Objetivo:** comprobar que la API rechaza entradas inválidas antes de inferir.
- **Evidencia:** tres llamadas inválidas a `POST /v1/recommend`.
- **Criterio de aceptación:** HTTP 422 para:
  - lista de candidatos vacía;
  - afinidad fuera de `[0, 1]`;
  - umbral fuera de `[0, 1]`.
- **Falla típica:** modelos Pydantic sin `Field(ge/le)` o endpoints que aceptan `*args`.

### Paso 6 — Capa prescriptiva v1

- **Objetivo:** validar que P(compra) se traduce en acciones auditables.
- **Evidencia:** `POST /v1/prescribe`.
- **Criterio de aceptación:**
  - Una prescripción por candidato.
  - Acción dentro de `ACTION_CATALOG`.
  - Mensaje y resumen presentes.
  - `expected_incremental_clp > 0`.
- **Falla típica:** producto fuera de catálogo o acción no soportada.

### Paso 7 — Bus RabbitMQ y ACK del worker

- **Objetivo:** demostrar que el evento se publica, se consume y se confirma.
- **Evidencia:** `GET /v1/bus/stats`, `POST /v1/events`, `GET /verify/hybrid` antes/después.
- **Criterio de aceptación:**
  - `available == true` y `consumers >= 1`.
  - Respuesta `{"status": "queued"}`.
  - `events_processed` del worker aumenta tras publicar.
- **Falla típica:** broker apagado, worker desconectado o cola mal declarada.

### Paso 8 — Verificación híbrida end-to-end

- **Objetivo:** confirmar los 8 checks del sistema completo.
- **Evidencia:** `GET /verify/hybrid`.
- **Criterio de aceptación:**
  - `hybrid_ok == true`.
  - Todos los checks en `true`.
  - Latencia p95 `< 200 ms`.
- **Falla típica:** worker sin eventos procesados o broker sin consumidores.

### Paso 9 — AIaaS con fallback local

- **Objetivo:** validar la integración externa sin comprometer la disponibilidad.
- **Evidencia:** `GET /v1/aiaas/status` y `POST /v1/prescribe` con `include_aiaas: true`.
- **Criterio de aceptación:**
  - Modo `aiaas`, `local-fallback` o `degraded-fallback`.
  - Prescripción con acción válida.
  - Fuente `aiaas`, `local-fallback` o `local`.
- **Falla típica:** proveedor configurado pero inaccesible sin fallback; el adaptador debe degradar, no romper.

### Paso 10 — Dashboard ejecutivo determinista

- **Objetivo:** validar que el dashboard agrega negocio, calidad, bus y AIaaS de forma reproducible.
- **Evidencia:** dos llamadas a `POST /v1/dashboard` y una a `GET /v1/dashboard`.
- **Criterio de aceptación:**
  - GMV e ingreso incremental positivos.
  - Embudo de 5 etapas monótono.
  - Serie diaria con `period_days` elementos.
  - Prescripciones, `quality`, `bus` y `aiaas` presentes.
  - Dos llamadas idénticas devuelven el mismo GMV y fingerprint.
  - `GET /v1/dashboard` responde 200.
- **Falla típica:** simulación dependiente de aleatoriedad del render o endpoint que falla sin sesión.

---

## 3. Artefactos de evidencia

### `reports/qa_10_steps.json`

```json
{
  "schema_version": 1,
  "generated_at": "2026-11-30 12:00:00",
  "base_url": "http://127.0.0.1:8014",
  "model_fingerprint": "f7d504e4f588",
  "duration_seconds": 12.4,
  "summary": {"total": 10, "passed": 10, "failed": 0, "all_ok": true},
  "steps": [
    {
      "id": 1,
      "name": "Artefacto y topología del modelo",
      "status": "PASS",
      "duration_ms": 12.3,
      "detail": "fingerprint f7d504e4f588 · ...",
      "evidence": {}
    }
  ]
}
```

### `reports/qa_10_steps.md`

Tabla resumen y evidencia JSON por paso, apta para adjuntar en la entrega o revisar en un pull request.

### Integración con el dashboard

La pestaña **📊 Dashboard ejecutivo** lee `reports/qa_10_steps.json` y muestra:

- pasos aprobados sobre el total;
- resultado global;
- duración y fingerprint;
- tabla con estado y detalle de cada paso.

Si el archivo no existe, muestra la instrucción para generarlo. La UI nunca falla por ausencia de evidencia.

---

## 4. Interpretación de resultados

| Resultado | Significado | Acción |
|---|---|---|
| 10/10 PASS | Entrega lista | Adjuntar reportes y presentar |
| Falla 1–2 | Modelo o contrato | Revisar artefacto/features y reejecutar |
| Falla 3 | SLO | Revisar carga de CPU, workers y entrenamiento concurrente |
| Falla 5 | Validación | Revisar modelos Pydantic |
| Falla 7–8 | Bus o worker | Levantar RabbitMQ, worker y reintentar |
| Falla 9 | AIaaS | Verificar `AIAAS_ENABLED`, URL, timeout o aceptar fallback |
| Falla 10 | Dashboard | Revisar `simulate_business` y `/v1/dashboard` |

---

## 5. Integración continua sugerida

```yaml
# Pseudocódigo de pipeline
steps:
  - run: pip install -r requirements.txt
  - run: python -m unittest discover -s tests -v
  - run: docker compose up -d --wait rabbitmq
  - run: python -m uvicorn api:app --port 8014 --workers 2 &
  - run: python worker.py &
  - run: python tests/qa_10_steps.py --skip-load
  - uses: actions/upload-artifact@v4
    with:
      name: qa-evidence
      path: reports/
```

Para un runner limpio se recomienda `--skip-load` en el *smoke* de cada commit y la ráfaga completa en la rama principal o antes de una entrega.

---

## 6. Limitaciones conocidas

- La ráfaga de latencia mide el cliente y el servidor; no sustituye una prueba de carga distribuida.
- La simulación de negocio es determinista y académica, no una medición causal de uplift.
- El bus no implementa *exactly-once* ni DLQ en la demo.
- AIaaS se prueba en modo fallback si no hay proveedor configurado; el contrato HTTP está documentado en `recsys_core/aiaas.py`.
- La evidencia corresponde al entorno donde se ejecuta; incluye siempre `base_url` y fingerprint.

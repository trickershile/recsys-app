# QA de 10 pasos — RecSys híbrido

- **Generado:** 2026-12-01 20:34:23
- **API:** `http://api:8000`
- **Fingerprint:** `f7d504e4f588`
- **Duración:** 0.47 s
- **Resultado:** 10/10 pasos OK (APROBADO)

| # | Paso | Estado | Duración | Detalle |
|---|---|---|---|---|
| 1 | Artefacto y topología del modelo | **PASS** | 11.06 ms | fingerprint f7d504e4f588 · [[32, 5], [16, 32], [1, 16]] |
| 2 | Contrato de 5 features y cold-start | **PASS** | 5.11 ms | 6 candidatos · 5 features · contrato OK |
| 3 | SLO de latencia p95 < 200 ms | **PASS** | 198.39 ms | 120 req / 12 hilos · p95 28.86 ms · 0 errores |
| 4 | API v1 de recomendación | **PASS** | 2.25 ms | 2 recomendaciones · top P=0.996 |
| 5 | Validación Pydantic de payloads | **PASS** | 6.9 ms | payloads inválidos -> [422, 422, 422] |
| 6 | Capa prescriptiva v1 | **PASS** | 2.59 ms | 2 prescripciones · SKU-001=CIERRE_ASISTIDO, SKU-006=NUTRIR |
| 7 | Bus RabbitMQ y ACK del worker | **PASS** | 217.45 ms | consumidores 2 · evento qa-cce1636e72 en cola · procesados 1->2 · evento_confirmado=True |
| 8 | Verificación híbrida end-to-end | **PASS** | 4.23 ms | hybrid_ok=True · 8/8 checks |
| 9 | AIaaS con fallback local | **PASS** | 6.28 ms | modo local-fallback · fuente local-fallback |
| 10 | Dashboard ejecutivo determinista | **PASS** | 14.76 ms | GMV $19.756.877 · uplift 57.82% · p-value < 0.0001 · determinista=True |

## Evidencia por paso

### 1. Artefacto y topología del modelo — PASS

fingerprint f7d504e4f588 · [[32, 5], [16, 32], [1, 16]]

```json
{
  "artifact": {
    "path": "/app/model/model.pth",
    "exists": true,
    "size_bytes": 4871,
    "modified_at": "2026-12-01 01:19:43"
  },
  "layers": [
    [
      32,
      5
    ],
    [
      16,
      32
    ],
    [
      1,
      16
    ]
  ],
  "total_params": 737,
  "available_optimizers": [
    "Adam",
    "AdamW",
    "SGD",
    "RMSprop"
  ]
}
```

### 2. Contrato de 5 features y cold-start — PASS

6 candidatos · 5 features · contrato OK

```json
{
  "candidates": 6,
  "feature_keys": [
    "user_category_affinity",
    "past_views_product",
    "past_cart_adds",
    "product_popularity",
    "price_ratio_user_avg"
  ],
  "min_affinity": 0.35,
  "max_price_ratio": 2.3,
  "api_status": 200
}
```

### 3. SLO de latencia p95 < 200 ms — PASS

120 req / 12 hilos · p95 28.86 ms · 0 errores

```json
{
  "requests": 120,
  "workers": 12,
  "errors": 0,
  "rps": 726.18,
  "p50_client_ms": 13.52,
  "p95_client_ms": 28.86,
  "p99_client_ms": 32.58,
  "server_metrics": {
    "target_p95_ms": 200,
    "slo_met": true,
    "requests": 396,
    "errors": 0,
    "window_seconds": 60,
    "rps_60s": 1.28,
    "p50_ms": 4.025,
    "p95_ms": 11.032,
    "p99_ms": 16.09,
    "max_ms": 16.75,
    "uptime_seconds": 1467.7
  },
  "slo_target_ms": 200
}
```

### 4. API v1 de recomendación — PASS

2 recomendaciones · top P=0.996

```json
{
  "status_code": 200,
  "recommendations": [
    {
      "product_id": "SKU-001",
      "purchase_probability": 0.9964829683303833,
      "recommended": true
    },
    {
      "product_id": "SKU-006",
      "purchase_probability": 0.2334810495376587,
      "recommended": false
    }
  ],
  "feature_importances": {
    "user_category_affinity": 0.30329999327659607,
    "past_views_product": 0.11100000143051147,
    "past_cart_adds": 0.27570000290870667,
    "product_popularity": 0.16439999639987946,
    "price_ratio_user_avg": 0.14560000598430634
  },
  "model_fingerprint": "f7d504e4f588",
  "inference_ms": 0.334
}
```

### 5. Validación Pydantic de payloads — PASS

payloads inválidos -> [422, 422, 422]

```json
{
  "empty_candidates": 422,
  "affinity_out_of_range": 422,
  "threshold_out_of_range": 422,
  "expected": 422
}
```

### 6. Capa prescriptiva v1 — PASS

2 prescripciones · SKU-001=CIERRE_ASISTIDO, SKU-006=NUTRIR

```json
{
  "prescriptions": [
    {
      "product_id": "SKU-001",
      "product_name": "Zapatillas Running Carbon",
      "purchase_probability": 0.9965,
      "intent": "alta",
      "action": "CIERRE_ASISTIDO",
      "action_label": "Cierre asistido",
      "priority": 5,
      "discount_pct": 0,
      "expected_lift_pct": 18.0,
      "expected_incremental_clp": 12375,
      "bundle_with": "SKU-006",
      "bundle_name": "Botella Térmica Acero 1L",
      "message": "El cliente ya tiene 1 unidad(es) en el carrito. Refuerza stock, envío y garantía para cerrar sin erosionar margen.",
      "price_clp": 68990,
      "price_label": "$68.990",
      "source": "local"
    },
    {
      "product_id": "SKU-006",
      "product_name": "Botella Térmica Acero 1L",
      "purchase_probability": 0.2335,
      "intent": "fría",
      "action": "NUTRIR",
      "action_label": "Nutrición de demanda",
      "priority": 1,
      "discount_pct": 0,
      "expected_lift_pct": 4.0,
      "expected_incremental_clp": 187,
      "bundle_with": null,
      "bundle_name": null,
      "message": "Señal débil: muestra beneficios, comparativas y prueba social antes de ofrecer un descuento.",
      "price_clp": 19990,
      "price_label": "$19.990",
      "source": "local"
    }
  ],
  "summary": {
    "total": 2,
    "by_action": {
      "CIERRE_ASISTIDO": 1,
      "NUTRIR": 1
    },
    "expected_incremental_clp": 12562,
    "avg_expected_lift_pct": 11.0,
    "high_intent": 1
  },
  "aiaas": {
    "configured": false,
    "enabled": false,
    "base_url": null,
    "service_model": "recsys-prescriptive-v1",
    "reachable": null,
    "mode": "local-fallback",
    "reason": "AIAAS_ENABLED=0 o AIAAS_BASE_URL vacío; se usa la política prescriptiva local.",
    "timeout_seconds": 1.5,
    "last_probe_at": null,
    "stats": {
      "calls": 0,
      "successes": 0,
      "fallbacks": 0,
      "last_error": null,
      "last_latency_ms": null,
      "last_call_at": null,
      "last_source": null
    }
  }
}
```

### 7. Bus RabbitMQ y ACK del worker — PASS

consumidores 2 · evento qa-cce1636e72 en cola · procesados 1->2 · evento_confirmado=True

```json
{
  "bus_before": {
    "available": true,
    "queue": "recsys_events",
    "messages": 0,
    "consumers": 2
  },
  "bus_after": {
    "available": true,
    "queue": "recsys_events",
    "messages": 0,
    "consumers": 2
  },
  "publish_status": 200,
  "publish_body": {
    "status": "queued",
    "queue": "recsys_events",
    "attempt": 1,
    "event_id": "qa-cce1636e72"
  },
  "event_id": "qa-cce1636e72",
  "processed_before": 1,
  "processed_after": 2,
  "last_event_id": "qa-cce1636e72",
  "event_confirmed": true,
  "ack_wait_seconds": 0.2
}
```

### 8. Verificación híbrida end-to-end — PASS

hybrid_ok=True · 8/8 checks

```json
{
  "hybrid_ok": true,
  "checks": {
    "modelo_pytorch_cargado": true,
    "topologia_5_32_16_1": true,
    "importancias_normalizadas": true,
    "broker_rabbitmq_activo": true,
    "consumidor_conectado": true,
    "worker_ejecuto_inferencia": true,
    "ruta_async_verificada": true,
    "latencia_p95_menor_200ms": true
  },
  "latency": {
    "requests": 409,
    "errors": 0,
    "window_seconds": 60,
    "rps_60s": 1.5,
    "p50_ms": 2.876,
    "p95_ms": 10.785,
    "p99_ms": 16.09,
    "max_ms": 16.75
  },
  "worker": {
    "events_processed": 2,
    "last_probability": 0.9964829683303833,
    "last_latency_ms": 42.179,
    "last_event_at": "2026-12-01 20:34:23",
    "last_event_id": "qa-cce1636e72",
    "worker_count": 2,
    "updated_at": 1796157263.2785704,
    "worker_id": "1@1bf00423efc5"
  },
  "queue": {
    "available": true,
    "queue": "recsys_events",
    "messages": 0,
    "consumers": 2
  }
}
```

### 9. AIaaS con fallback local — PASS

modo local-fallback · fuente local-fallback

```json
{
  "status": {
    "configured": false,
    "enabled": false,
    "base_url": null,
    "service_model": "recsys-prescriptive-v1",
    "reachable": null,
    "mode": "local-fallback",
    "reason": "AIAAS_ENABLED=0 o AIAAS_BASE_URL vacío; se usa la política prescriptiva local.",
    "timeout_seconds": 1.5,
    "last_probe_at": null,
    "stats": {
      "calls": 0,
      "successes": 0,
      "fallbacks": 0,
      "last_error": null,
      "last_latency_ms": null,
      "last_call_at": null,
      "last_source": null
    }
  },
  "response_source": "local-fallback",
  "top_prescription": {
    "product_id": "SKU-001",
    "product_name": "Zapatillas Running Carbon",
    "purchase_probability": 0.9965,
    "intent": "alta",
    "action": "CIERRE_ASISTIDO",
    "action_label": "Cierre asistido",
    "priority": 5,
    "discount_pct": 0,
    "expected_lift_pct": 18.0,
    "expected_incremental_clp": 12375,
    "bundle_with": "SKU-006",
    "bundle_name": "Botella Térmica Acero 1L",
    "message": "El cliente ya tiene 1 unidad(es) en el carrito. Refuerza stock, envío y garantía para cerrar sin erosionar margen.",
    "price_clp": 68990,
    "price_label": "$68.990",
    "source": "local-fallback",
    "provider": "local"
  }
}
```

### 10. Dashboard ejecutivo determinista — PASS

GMV $19.756.877 · uplift 57.82% · p-value < 0.0001 · determinista=True

```json
{
  "business": {
    "simulated": true,
    "sessions": 5000,
    "period_days": 14,
    "gmv_clp": 19756877,
    "gmv_label": "$19.756.877",
    "baseline_gmv_clp": 12534575,
    "incremental_revenue_clp": 7222302,
    "incremental_revenue_label": "$7.222.302",
    "aov_clp": 59688,
    "aov_label": "$59.688",
    "baseline_cvr": 0.042,
    "treatment_cvr": 0.0663,
    "conversion_rate": 6.63,
    "baseline_conversion_rate": 4.2,
    "relative_lift_pct": 57.82,
    "incremental_purchases": 121,
    "purchases": 331,
    "baseline_purchases": 210,
    "p_value": 0.0,
    "p_value_label": "< 0.0001",
    "statistically_significant": true,
    "roi": 9.63,
    "investment_clp": 750000,
    "precision_at_3": 0.615,
    "coverage_pct": 33.33,
    "funnel": [
      {
        "stage": "Sesiones",
        "count": 5000
      },
      {
        "stage": "Vistas de producto",
        "count": 3200
      },
      {
        "stage": "Agregados al carrito",
        "count": 794
      },
      {
        "stage": "Checkout iniciado",
        "count": 461
      },
      {
        "stage": "Compras",
        "count": 331
      }
    ],
    "daily": [
      {
        "day": "D1",
        "sessions": 297,
        "purchases": 20,
        "revenue_clp": 1172301,
        "cumulative_clp": 1172301
      },
      {
        "day": "D2",
        "sessions": 388,
        "purchases": 26,
        "revenue_clp": 1533691,
        "cumulative_clp": 2705992
      },
      {
        "day": "D3",
        "sessions": 295,
        "purchases": 20,
        "revenue_clp": 1164511,
        "cumulative_clp": 3870503
      },
      {
        "day": "D4",
        "sessions": 388,
        "purchases": 26,
        "revenue_clp": 1531613,
        "cumulative_clp": 5402116
      },
      {
        "day": "D5",
        "sessions": 351,
        "purchases": 23,
        "revenue_clp": 1388828,
        "cumulative_clp": 6790944
      },
      {
        "day": "D6",
        "sessions": 409,
        "purchases": 27,
        "revenue_clp": 1616475,
        "cumulative_clp": 8407419
      },
      {
        "day": "D7",
        "sessions": 293,
        "purchases": 19,
        "revenue_clp": 1158029,
        "cumulative_clp": 9565448
      },
      {
        "day": "D8",
        "sessions": 398,
        "purchases": 26,
        "revenue_clp": 1571165,
        "cumulative_clp": 11136613
      },
      {
        "day": "D9",
        "sessions": 368,
        "purchases": 24,
        "revenue_clp": 1452851,
        "cumulative_clp": 12589464
      },
      {
        "day": "D10",
        "sessions": 324,
        "purchases": 21,
        "revenue_clp": 1278639,
        "cumulative_clp": 13868103
      },
      {
        "day": "D11",
        "sessions": 335,
        "purchases": 22,
        "revenue_clp": 1324058,
        "cumulative_clp": 15192161
      },
      {
        "day": "D12",
        "sessions": 380,
        "purchases": 25,
        "revenue_clp": 1499628,
        "cumulative_clp": 16691789
      },
      {
        "day": "D13",
        "sessions": 372,
        "purchases": 25,
        "revenue_clp": 1469316,
        "cumulative_clp": 18161105
      },
      {
        "day": "D14",
        "sessions": 402,
        "purchases": 27,
        "revenue_clp": 1595772,
        "cumulative_clp": 19756877
      }
    ],
    "assumptions": [
      "5000 sesiones simuladas durante 14 días.",
      "Conversión base 4.2% (control).",
      "Uplift relativo = 15% + 55% × P(compra) media del top 3 + 18% × share de intención alta.",
      "Costo de operación/modelo: 150 CLP por sesión.",
      "Cifras reproducibles: dependen del fingerprint del modelo, no del azar del render."
    ]
  },
  "prescription_summary": {
    "total": 2,
    "by_action": {
      "CIERRE_ASISTIDO": 1,
      "NUTRIR": 1
    },
    "expected_incremental_clp": 12562,
    "avg_expected_lift_pct": 11.0,
    "high_intent": 1
  },
  "quality": {
    "hybrid_ok": true,
    "checks": {
      "modelo_pytorch_cargado": true,
      "topologia_5_32_16_1": true,
      "importancias_normalizadas": true,
      "broker_rabbitmq_activo": true,
      "consumidor_conectado": true,
      "worker_ejecuto_inferencia": true,
      "ruta_async_verificada": true,
      "latencia_p95_menor_200ms": true
    },
    "slo_met": true,
    "p95_ms": 10.785,
    "p99_ms": 16.09,
    "latency": {
      "requests": 412,
      "errors": 0,
      "window_seconds": 60,
      "rps_60s": 1.55,
      "p50_ms": 2.849,
      "p95_ms": 10.785,
      "p99_ms": 16.09,
      "max_ms": 16.75
    },
    "fingerprint": "f7d504e4f588"
  },
  "bus": {
    "available": true,
    "queue": "recsys_events",
    "messages": 0,
    "consumers": 2
  },
  "aiaas": {
    "configured": false,
    "enabled": false,
    "base_url": null,
    "service_model": "recsys-prescriptive-v1",
    "reachable": null,
    "mode": "local-fallback",
    "reason": "AIAAS_ENABLED=0 o AIAAS_BASE_URL vacío; se usa la política prescriptiva local.",
    "timeout_seconds": 1.5,
    "last_probe_at": null,
    "stats": {
      "calls": 1,
      "successes": 0,
      "fallbacks": 1,
      "last_error": null,
      "last_latency_ms": null,
      "last_call_at": "2026-12-01 20:34:23",
      "last_source": "local-fallback"
    }
  },
  "deterministic": true,
  "default_get_status": 200,
  "default_user": "USR-9999"
}
```

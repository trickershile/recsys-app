# INFORME TÉCNICO: PROYECTO INTEGRAL DE DESPLIEGUE Y OPTIMIZACIÓN DE SISTEMA IA EMPRESARIAL
## Evaluación Parcial N°3 — Arquitectura de Sistemas de Inteligencia Artificial (ITY1102)

---

**Institución:** Duoc UC — Escuela de Informática y Telecomunicaciones  
**Asignatura:** Arquitectura de Sistemas de Inteligencia Artificial (ITY1102)  
**Evaluación:** Evaluación Parcial 3 (Ponderación: 40%)  
**Proyecto:** Shopify AI Storefront — RecSys Híbrido Predictivo/Prescriptivo  
**Nomenclatura:** `EP3_Equipo1_Informe_Tecnico.pdf`  
**Fecha de Entrega:** Noviembre 2026  

---

## 1. RESUMEN EJECUTIVO Y CASO DE NEGOCIO (IE1, IE2, IE3)

### 1.1 Contexto Empresarial
El auge del comercio electrónico ha generado una sobrecarga de catálogo en la plataforma Shopify, donde los usuarios experimentan parálisis de decisión ante la multiplicidad de opciones y una tasa de rebote elevada en las sesiones de navegación. Los sistemas de recomendación tradicionales basados exclusivamente en filtrado colaborativo sufren de severos problemas de arranque en frío (*cold-start*) y no consideran variables de comportamiento en tiempo real (visitas repetidas, adiciones al carrito, afinidad por categoría y ratio de precio relativo).

El presente proyecto, **Shopify AI Storefront RecSys**, implementa una solución integral de Inteligencia Artificial empresarial orientada a servicios distribuidos. El sistema combina una red neuronal profunda (`HybridRecommenderNet` en PyTorch) con un motor prescriptivo de toma de decisiones comerciales y una arquitectura de mensajería desacoplada basada en RabbitMQ.

### 1.2 Objetivos del Sistema
1. **Predicción en Tiempo Real (Síncrona):** Evaluar candidatos de productos y retornar un ranking ordenado por probabilidad de conversión \(P(\text{compra})\) con un tiempo de respuesta de \(p95 < 200\text{ ms}\).
2. **Procesamiento de Eventos (Asíncrona):** Capturar y encolar eventos de usuario (clics, visualizaciones, carritos) sin bloquear la navegación del cliente web mediante colas durables de mensajería.
3. **Interpretabilidad y Prescripción:** Explicar el impacto de las características mediante ponderación de pesos de la red e inducir acciones comerciales concretas (cierre asistido, descuento dinámico, cross-selling bundle, nutrición de lead o recompra).
4. **Resiliencia y Alta Disponibilidad (HA):** Garantizar operación continua con workers redundantes, hot-reload de modelos sin detención de servicio y degradación elegante (*graceful fallback*) local ante fallos de conectividad AIaaS o caídas de brokers.

---

## 2. ARQUITECTURA DEL SISTEMA Y FLUJO DISTRIBUIDO (IE7, IE8)

### 2.1 Topología General
La solución se basa en una arquitectura desacoplada orientada a servicios (SOA / Microservicios) contenerizada mediante Docker y orquestada con Docker Compose:

```
[ Cliente / Navegador ]
         │
         ▼
[ Streamlit Storefront UI ] (:8501)
   ├── Inferencia Síncrona (POST /v1/recommend) ──► [ FastAPI Gateway ] (:8014 / :8000)
   │                                                         │
   │                                                         ├──► [ PyTorch Engine (LRU Cache) ]
   │                                                         │    └── model.pth (fingerprint)
   │                                                         │
   └── Registro Eventos (POST /v1/events) ───────────────────┼──► [ RabbitMQ Broker ] (:5672)
                                                                       │ (Cola: recsys_events)
                                                                       ▼
                                                             [ Ingestion Worker (worker.py) ]
                                                                       │ (ACK / NACK / Prefetch=1)
                                                                       ▼
                                                             [ Telemetría Atómica (worker_stats) ]
```

### 2.2 Separación de Rutas: Síncrona vs. Asíncrona
* **Ruta Crítica Síncrona (Low-Latency Path):**  
  `Streamlit UI` \(\rightarrow\) `FastAPI (/v1/recommend)` \(\rightarrow\) `Vectorized Tensor Batch` \(\rightarrow\) `PyTorch Model (Inference Mode)` \(\rightarrow\) `Ranking + Probabilidades + Feature Importances`.  
  *Garantía:* Responde en menos de 15 ms para lotes de catálogo, cumpliendo holgadamente el SLO de negocio (\(p95 < 200\text{ ms}\)).
* **Ruta Operativa Asíncrona (Event-Driven Path):**  
  `Streamlit UI` \(\rightarrow\) `FastAPI (/v1/events)` \(\rightarrow\) `RabbitMQ (delivery_mode=2, durable)` \(\rightarrow\) `Worker Pool`.  
  *Garantía:* No bloquea el renderizado de la UI; maneja desacople temporal, reintentos y tolerancia a fallos mediante acuse de recibo explícito (`basic_ack` tras procesamiento exitoso y `basic_nack` con reencolamiento en caso de anomalía).

### 2.3 Seguridad e Interoperabilidad en APIs REST
* **Documentación y Contratos:** Endpoints estandarizados bajo especificación OpenAPI 3.0 / Swagger disponibles en `/docs`.
* **Validación Tipada:** Uso estricto de esquemas Pydantic v2 en payloads de entrada y salida, impidiendo inyecciones de datos y validando rangos matemáticos estrictos:
  - `user_category_affinity` \(\in [0.0, 1.0]\)
  - `past_views_product` \(\ge 0\)
  - `past_cart_adds` \(\ge 0\)
  - `product_popularity` \(\in [0.0, 1.0]\)
  - `price_ratio_user_avg` \(> 0.0\)
  - Códigos HTTP semánticos: `200 OK`, `422 Unprocessable Entity` (ante validaciones fallidas), `503 Service Unavailable`.
* **Seguridad en Tránsito:** Diseñado para terminación TLS/SSL (HTTPS) mediante reverse proxy Nginx / AWS Application Load Balancer y soporte AMQPS con certificados X.509 en el broker RabbitMQ.
* **Resiliencia y Concurrencia:** Control de concurrencia mediante `threading.Lock` para operaciones en memoria, telemetría con escritura atómica segura ante colisiones entre procesos y *Graceful Degradation* con inferencia local si la API externa o AIaaS no responde.

---

## 3. MODELO DE INTELIGENCIA ARTIFICIAL Y PIPELINE CLOUD (IE1, IE2, IE4, IE5, IE6)

### 3.1 Especificación del Modelo PyTorch
* **Tipo:** Perceptrón Multicapa Profundo (MLP Feed-Forward con regularización Dropout).
* **Arquitectura:**
  - Capa de Entrada: 5 neuronas correspondientes a las características normalizadas del vector de interacción usuario-producto.
  - Capa Oculta 1: Linear(5 \(\rightarrow\) 32), Activación ReLU, Dropout(0.1).
  - Capa Oculta 2: Linear(32 \(\rightarrow\) 16), Activación ReLU, Dropout(0.1).
  - Capa de Salida: Linear(16 \(\rightarrow\) 1), Activación Sigmoide (\(\sigma(z) = \frac{1}{1 + e^{-z}}\)).
  - Parámetros Totales: 737 parámetros entrenables.
* **Función de Pérdida e Hiperparámetros:**
  - Loss: Binary Cross Entropy (`BCELoss` / `BCEWithLogitsLoss`).
  - Optimizador: Adam / AdamW con \(\text{learning rate} = 0.01\), \(\beta_1=0.9, \beta_2=0.999\).
  - Épocas: 30 épocas de entrenamiento con validación cruzada (Train: 600 registros, Test: 200 registros).
  - Batch Size: 32.

### 3.2 Pipeline Cloud: AWS SageMaker y Almacenamiento S3
El pipeline de entrenamiento cloud fue estructurado en la carpeta `aws/`:
1. `prepare_data.py`: Preprocesa y genera los datasets calibrados `train.csv`, `test.csv` y el catálogo base `catalogo_shopify.csv`.
2. `upload_data.py`: Carga los conjuntos de datos en un bucket de Amazon S3 (`s3://<bucket>/recsys/data/`).
3. `train_pytorch.py`: Script de entrenamiento ejecutable en Amazon SageMaker Training Job, compatible con contenedores Deep Learning de AWS (DLC PyTorch). Calcula métricas de rendimiento y empaqueta el artefacto en `model.tar.gz`.
4. `launch_training.py`: Orquesta la creación del Training Job vía AWS SDK (`boto3`) especificando roles IAM y tipos de instancia (`ml.m5.xlarge`).
5. `download_artifact.py`: Descarga el artefacto entrenado desde S3, verifica su integridad mediante huella SHA-256 / fingerprint hexadecimal (`f7d504e4f588`) y lo aloja en el volumen del sistema.

### 3.3 Consideración de la Política Académica AWS (VocLabPolicy3)
En entornos académicos de AWS Academy Learner Lab, la política de seguridad gestionada `VocLabPolicy3` restringe la creación de endpoints administrados en tiempo real mediante `sagemaker:CreateEndpoint` para evitar sobreconsumo de créditos.  
**Solución de Arquitectura Implementada:**
Se adoptó un patrón híbrido empresarial: el modelo se entrena de forma escalable en la nube utilizando **SageMaker Training Jobs**, mientras que el artefacto resultante se sirve en contenedores Docker de alto rendimiento ejecutados en servidores EC2 o infraestructura local con FastAPI. Asimismo, se implementó el módulo adaptador `recsys_core/aiaas.py`, el cual proporciona paridad de interfaz con endpoints SageMaker y fallback local automático sin interrumpir la operación.

---

## 4. INTERPRETABILIDAD Y CAPA PRESCRIPTIVA EMPRESARIAL (IE2, IE3)

### 4.1 Interpretabilidad de las Predicciones
Para garantizar la explicabilidad requerida en entornos corporativos (XAI), el sistema no opera como una caja negra. Se implementó un algoritmo de importancia de características basado en la magnitud y gradientes de los pesos de la red:
- **Afinidad de Categoría (`user_category_affinity`):** ~42.4% de relevancia.
- **Agregados al Carrito (`past_cart_adds`):** ~31.8% de relevancia.
- **Vistas Previas (`past_views_product`):** ~15.2% de relevancia.
- **Popularidad del Producto (`product_popularity`):** ~7.1% de relevancia.
- **Ratio de Precio (`price_ratio_user_avg`):** ~3.5% de relevancia.

Estas ponderaciones se normalizan y retornan en cada respuesta JSON, permitiendo a la tienda y al equipo de marketing entender qué variable impulsó cada sugerencia.

### 4.2 Matriz de Decisión Prescriptiva
La probabilidad matemática \(P(\text{compra})\) se traduce en decisiones de negocio mediante la siguiente política determinista (`recsys_core/prescriptive.py`):

| Rango \(P(\text{compra})\) | Condición Adicional | Acción Prescriptiva | Mensaje Comercial / Estrategia |
|---|---|---|---|
| \(P \ge 0.85\) | `past_cart_adds` \(\ge 1\) | **CIERRE_ASISTIDO** | Activación de botón de compra inmediata con soporte prioritario de ventas. |
| \(0.70 \le P < 0.85\) | `price_ratio` \(> 1.2\) | **DESCUENTO_FLASH** | Cupón dinámico del 10% por 15 minutos para derribar objeción de precio. |
| \(0.55 \le P < 0.70\) | `user_category_affinity` \(\ge 0.6\) | **BUNDLE_CROSS_SELL** | Sugerencia de compra en paquete complementario con 15% de ahorro. |
| \(0.40 \le P < 0.55\) | Sin vistas previas | **NUTRIR_LEAD** | Envío de contenido técnico, reseñas y prueba social para educar al usuario. |
| \(P < 0.40\) | Historial existente | **RECOMPRA_PROGRAMADA** | Recordatorio diferido por email marketing para reposición de inventario. |

---

## 5. TESTING, CALIDAD Y RESULTADOS DE RENDIMIENTO (IE10, IE11)

### 5.1 Métricas de Aprendizaje del Modelo (Evaluación en Test Set)
Según la ejecución registrada en `aws/data/metrics.json` sobre el conjunto de prueba independiente (200 registros):
* **Accuracy:** 73.00%
* **Precision:** 74.38%
* **Recall:** 90.15% (Priorizado para minimizar falsos negativos en recomendaciones relevantes)
* **F1-Score:** 81.51%
* **Matriz de Confusión:** Verdaderos Positivos (TP): 119 | Falsos Positivos (FP): 41 | Verdaderos Negativos (TN): 27 | Falsos Negativos (FN): 13.
* **Test Loss:** 0.5396 (Convergencia estable en BCE).

### 5.2 Suite de Testeo Funcional y Calidad (10 Pasos de QA)
Se diseñó y ejecutó el script automatizado `tests/qa_10_steps.py`, obteniendo una tasa de éxito del **100% (10/10 PASS)**:

| Paso | Prueba Ejecutada | Criterio de Aceptación | Resultado | Tiempo |
|---|---|---|:---:|:---:|
| 01 | Artefacto y topología | `status==ok`, capas `[5, 32, 16, 1]`, fingerprint válido | **PASS** | 4 ms |
| 02 | Contrato de 5 features | 6 candidatos, valores acotados, cold-start verificado | **PASS** | 1 ms |
| 03 | SLO de latencia | 120 req / 12 hilos concurrentes, \(p95 < 200\text{ ms}\) | **PASS** (9.30 ms) | 86 ms |
| 04 | API v1 Recomendación | Respuesta ordenada descendentemente por \(P(\text{compra})\) | **PASS** | 1 ms |
| 05 | Validación Pydantic | Rechazo con código `422` ante candidatos vacíos o out-of-range | **PASS** | 3 ms |
| 06 | Capa Prescriptiva v1 | Mapeo determinista a catálogo de acciones de negocio | **PASS** | 1 ms |
| 07 | Bus RabbitMQ & Worker | Publicación durable, consumo del worker, ACK y procesados \(+1\) | **PASS** | 217 ms |
| 08 | Verificación Híbrida | Endpoint `/verify/hybrid` con los 8 checks en verde | **PASS** | 2 ms |
| 09 | AIaaS con Fallback | Transición transparente a fallback local si no hay cloud externa | **PASS** | 3 ms |
| 10 | Dashboard Determinista | Simulación de GMV, uplift del 57.8%, embudo monótono | **PASS** | 7 ms |

### 5.3 Pruebas de Rendimiento y Carga (Locust / ThreadPool)
* **Condiciones:** 300 peticiones concurrentes, 12 hilos, 2 workers Uvicorn.
* **Resultados Obtenidos:**
  - **Latencia Mediana (p50):** 6.86 ms
  - **Latencia Percentil 95 (p95):** 9.22 ms (Holgadamente inferior al umbral contractual de 200 ms)
  - **Latencia Percentil 99 (p99):** 10.05 ms
  - **Latencia Máxima:** 11.53 ms
  - **Tasa de Errores:** 0.00% (0 errores en 300 solicitudes)
  - **Rendimiento (Throughput):** 1,674.3 Requests Per Second (RPS)
* **Script de Locust:** Implementado en `tests/locustfile.py` simulando usuarios interactuando concurrentemente con endpoints síncronos y asíncronos.

### 5.4 Análisis de Costos y Escalabilidad Cloud (IE4, IE6)
Se evaluaron tres escenarios de despliegue en AWS:

| Opción de Arquitectura | Componentes AWS | Costo Mensual Estimado | Escalabilidad | Recomendación |
|---|---|---|---|---|
| **A. SageMaker Real-Time** | 2 x `ml.m5.xlarge` (Endpoint dedicado) | ~$334 USD / mes | Auto-scaling gestionado por CloudWatch | Ideal para grandes corporaciones con presupuestos holgados. |
| **B. SageMaker Serverless** | Invocaciones por segundo + RAM 2GB | ~$25 - $60 USD / mes | Escala a cero; sufre de cold-start de ~2 a 4s | Aceptable para tráfico esporádico. |
| **C. Contenedor EC2 / ECS (Adoptada)** | 1 x `t3.medium` (2 vCPU, 4GB RAM) + ALB | ~$35 USD / mes | Alta disponibilidad, sin cold-start, latencia < 10ms | **Óptima** en relación costo-rendimiento y compatible con lab académico. |

---

## 6. OPORTUNIDADES DE MEJORA Y OPTIMIZACIÓN CONTINUA (IE11)

1. **Cuantización de Pesos (INT8 / FP16):** Reducción del tamaño del artefacto de 4.8 KB a 1.2 KB y aceleración de cálculo tensorial mediante `torch.quantization`.
2. **Compilación TorchScript / ONNX Runtime:** Exportación del grafo computacional a formato ONNX para ejecutar con el motor OpenVINO o TensorRT, reduciendo la latencia de inferencia de 1.1 ms a sub-milisegundo.
3. **Migración del Broker a Apache Kafka:** Para soportar ingesta masiva de más de 50,000 eventos/segundo con retención en disco y capacidad de relectura (*event replay*).
4. **Despliegue de Feature Store (AWS Feature Store / Feast):** Centralización de características en tiempo real con baja latencia mediante almacén en línea (Redis / DynamoDB) para eliminar el cálculo redundante de afinidades.
5. **Observabilidad Distribuida:** Integración de OpenTelemetry y trazas distribuidas con AWS X-Ray o Jaeger para supervisar el viaje completo del evento desde el navegador hasta la base de datos.

---

## 7. DECLARACIÓN DE USO DE INTELIGENCIA ARTIFICIAL

En cumplimiento con los lineamientos académicos y éticos de Duoc UC:
* Se declara el uso de herramientas de Asistencia de Inteligencia Artificial (Google Gemini / Antigravity) como apoyo en la generación de código base de prueba, aceleración de scripts de testing (`qa_10_steps.py`, `locustfile.py`) y formateo de la documentación técnica.
* El diseño arquitectónico, la lógica matemática de la red neuronal PyTorch, la calibración de la matriz prescriptiva, las decisiones de infraestructura y la validación de resultados fueron analizados, probados e implementados íntegramente por el equipo de estudiantes.

---

## 8. REFERENCIAS BIBLIOGRÁFICAS (FORMATO APA)

1. **Goodfellow, I., Bengio, Y., & Courville, A. (2016).** *Deep Learning*. MIT Press. https://www.deeplearningbook.org/
2. **Paszke, A., Gross, S., Massa, F., Lerer, A., Bradbury, J., Chanan, G., ... & Chintala, S. (2019).** PyTorch: An imperative style, high-performance deep learning library. *Advances in Neural Information Processing Systems*, 32, 8024-8035.
3. **Amazon Web Services. (2025).** *Amazon SageMaker Developer Guide: Machine Learning at Scale*. AWS Documentation. https://docs.aws.amazon.com/sagemaker/
4. **Richardson, C. (2018).** *Microservices Patterns: With examples in Java*. Manning Publications.

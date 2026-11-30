#!/usr/bin/env python
"""Generador de Informe Técnico EP3 - Estilo institucional idéntico a EP1 y EP2.

Configurado para:
- Asignatura: ITY1102 - Arquitectura de Sistemas de Inteligencia Artificial
- Caso: Caso 1 (Shopify RecSys)
- Grupo: 4
- Integrantes: Victor Manuel Garay Soto, Benjamín Retamales, Sebastian Gallardo
- Fecha: Noviembre de 2026
- Salida: EP3_Equipo4_Garay_Retamales_Gallardo.pdf (Exactamente 10 páginas)
- Incluye apartados específicos y recuadros formales para la inserción de EVIDENCIA.
"""

import sys
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable, Image
)
from reportlab.pdfgen import canvas

class EP3NumberedCanvas(canvas.Canvas):
    """Canvas con encabezado y pie de página idéntico al formato de EP2."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_header_footer(num_pages)
            super().showPage()
        super().save()

    def draw_header_footer(self, page_count):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#334155"))
        
        # Header en todas las páginas (a 750 pt)
        self.drawRightString(558, 755, "ITY1102 | EVALUACIÓN PARCIAL N.º 3")
        self.setStrokeColor(colors.HexColor("#0284C7")) # Línea azul superior
        self.setLineWidth(1)
        self.line(54, 748, 558, 748)
        
        # Footer (a 35 pt)
        footer_text = f"GRUPO 4 · NOVIEMBRE 2026 | PÁGINA {self._pageNumber}"
        self.drawRightString(558, 30, footer_text)
        self.restoreState()


def build_ep3_pdf(filename="EP3_Equipo4_Garay_Retamales_Gallardo.pdf"):
    # Margen de 54 pt (0.75 in), área imprimible de 504 pt de ancho
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )
    
    styles = getSampleStyleSheet()
    
    # Paleta de colores EP2
    c_primary = colors.HexColor("#0B4F6C")     # Azul petróleo institucional
    c_header_tbl = colors.HexColor("#0C3852")  # Azul marino para encabezados de tabla
    c_sub = colors.HexColor("#1A5F7A")         # Teal
    c_dark = colors.HexColor("#1E293B")        # Texto oscuro
    c_border = colors.HexColor("#CBD5E1")      # Borde gris claro
    c_box_bg = colors.HexColor("#F0F9FF")      # Fondo azul cielo suave para callouts
    c_box_border = colors.HexColor("#BAE6FD")  # Borde azul claro
    c_evidence_bg = colors.HexColor("#F8FAFC")  # Fondo grisáceo claro para evidencias
    c_evidence_border = colors.HexColor("#94A3B8") # Borde punteado/sólido para evidencias
    c_alt_row = colors.HexColor("#F8FAFC")

    # Estilos tipográficos
    title_cover = ParagraphStyle('TitleCover', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=24, leading=28, textColor=c_primary, alignment=1)
    sub_cover = ParagraphStyle('SubCover', parent=styles['Normal'], fontName='Helvetica', fontSize=12, leading=16, textColor=c_primary, alignment=1)
    
    h1 = ParagraphStyle('H1', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=14, leading=17, textColor=c_primary, spaceBefore=0, spaceAfter=8, keepWithNext=True)
    h2 = ParagraphStyle('H2', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=11, leading=14, textColor=c_primary, spaceBefore=8, spaceAfter=4, keepWithNext=True)
    
    body = ParagraphStyle('Body', parent=styles['Normal'], fontName='Helvetica', fontSize=8.5, leading=12, textColor=c_dark, spaceAfter=5)
    body_bold = ParagraphStyle('BodyB', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8.5, leading=12, textColor=c_dark, spaceAfter=5)
    bullet = ParagraphStyle('Bullet', parent=styles['Normal'], fontName='Helvetica', fontSize=8.5, leading=11.5, textColor=c_dark, leftIndent=12, firstLineIndent=-8, spaceAfter=3)

    th = ParagraphStyle('TH', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8, leading=10, textColor=colors.white, alignment=0)
    td = ParagraphStyle('TD', parent=styles['Normal'], fontName='Helvetica', fontSize=7.5, leading=9.5, textColor=c_dark)
    td_bold = ParagraphStyle('TDB', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=7.5, leading=9.5, textColor=c_primary)
    
    callout_txt = ParagraphStyle('CalloutTxt', parent=styles['Normal'], fontName='Helvetica', fontSize=8, leading=11, textColor=c_dark)
    callout_title = ParagraphStyle('CalloutTitle', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8.5, leading=11.5, textColor=c_primary, spaceAfter=2)
    
    ev_title = ParagraphStyle('EvTitle', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=8.5, leading=11, textColor=colors.HexColor("#0369A1"))
    ev_desc = ParagraphStyle('EvDesc', parent=styles['Normal'], fontName='Helvetica', fontSize=7.5, leading=10, textColor=colors.HexColor("#475569"))
    ev_placeholder = ParagraphStyle('EvPlace', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, leading=12, textColor=colors.HexColor("#0284C7"), alignment=1)

    story = []

    # =========================================================================
    # PÁGINA 1: PORTADA OFICIAL (IDÉNTICA A EP2)
    # =========================================================================
    story.append(Spacer(1, 40))
    story.append(Paragraph("EVALUACIÓN PARCIAL N.º 3", ParagraphStyle('Ep3Tag', fontName='Helvetica-Bold', fontSize=12, leading=15, textColor=c_sub, alignment=1)))
    story.append(Spacer(1, 15))
    story.append(Paragraph("DESPLIEGUE Y OPTIMIZACIÓN<br/>DE SISTEMA IA EMPRESARIAL", title_cover))
    story.append(Spacer(1, 15))
    story.append(Paragraph("Puesta en producción de arquitectura RecSys híbrida con AWS SageMaker, FastAPI y RabbitMQ", sub_cover))
    
    # Barra decorativa teal central (como en EP2)
    story.append(Spacer(1, 20))
    bar_tbl = Table([[""]], colWidths=[130], rowHeights=[10])
    bar_tbl.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#0D9488")), # Teal
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ]))
    story.append(bar_tbl)
    story.append(Spacer(1, 35))
    
    # Recuadro de datos de identificación del Grupo 4
    info_data = [
        [Paragraph("<b>Asignatura</b>", body_bold), Paragraph("ITY1102 - Arquitectura de Sistemas de Inteligencia Artificial", body)],
        [Paragraph("<b>Caso</b>", body_bold), Paragraph("Caso 1 (E-Commerce Shopify)", body)],
        [Paragraph("<b>Grupo</b>", body_bold), Paragraph("4", body)],
        [Paragraph("<b>Integrantes</b>", body_bold), Paragraph("Victor Manuel Garay Soto<br/>Benjamín Retamales<br/>Sebastian Gallardo", body)],
        [Paragraph("<b>Fecha</b>", body_bold), Paragraph("Noviembre de 2026", body)],
    ]
    t_info = Table(info_data, colWidths=[120, 384])
    t_info.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F1F5F9")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 12),
        ('RIGHTPADDING', (0,0), (-1,-1), 12),
    ]))
    story.append(t_info)
    
    story.append(Spacer(1, 45))
    story.append(Paragraph("<i>Documento técnico final · Entrega de sistema desplegado, pruebas de rendimiento y evidencias de ejecución</i>", ParagraphStyle('SubSub', fontName='Helvetica', fontSize=8.5, leading=11, textColor=colors.HexColor("#64748B"), alignment=1)))

    # =========================================================================
    # PÁGINA 2: RESUMEN EJECUTIVO Y SUPUESTOS DE PRODUCCIÓN
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("Resumen ejecutivo y contexto", h1))
    story.append(Paragraph(
        "El proyecto consolida la puesta en producción del sistema de recomendación para la plataforma de comercio electrónico Shopify (Caso 1), "
        "completando el ciclo diseñado en EP1 y EP2. La arquitectura desacopla estrictamente la atención de solicitudes síncronas en línea del "
        "procesamiento pesado y la ingesta asíncrona de eventos. El núcleo inteligente utiliza una red neuronal profunda (<code>HybridRecommenderNet</code> en PyTorch) "
        "entrenada con AWS SageMaker y servida mediante FastAPI con workers concurrentes de alta disponibilidad. "
        "Para la ingesta desacoplada de comportamiento (vistas, adiciones al carrito y órdenes), se implementó un bus de mensajería con RabbitMQ "
        "con confirmación de acuse de recibo (ACK/NACK), asegurando que la navegación del cliente nunca se bloquee.",
        body
    ))
    
    story.append(Paragraph("Objetivo y alcance de la solución desplegada", h2))
    story.append(Paragraph(
        "El objetivo es servir recomendaciones con latencia ultra-baja (p95 &lt; 200 ms), garantizar tolerancia a fallos mediante mecanismos de fallback "
        "y suministrar una capa prescriptiva comercial que traduce probabilidades en acciones concretas (cierre asistido, descuentos dinámicos y bundles). "
        "El alcance abarca: (1) entrenamiento de modelo en la nube con SageMaker, (2) APIs REST con documentación OpenAPI, (3) bus RabbitMQ durable con worker de inferencia en segundo plano, "
        "(4) dashboard interactivo en Streamlit con KPIs de negocio y (5) batería de pruebas automatizadas y de carga.",
        body
    ))

    story.append(Paragraph("Requisitos de calidad y validación operativa en producción", h2))
    req_prod = [
        [Paragraph("Requisito", th), Paragraph("Criterio de diseño", th), Paragraph("Resultado verificado en producción", th)],
        [
            Paragraph("<b>Carga concurrente</b>", td_bold),
            Paragraph("Soportar ráfagas de usuarios concurrentes sin degradación.", td),
            Paragraph("1.674 RPS alcanzados en pruebas de carga concurrentes con 12 hilos.", td)
        ],
        [
            Paragraph("<b>Latencia síncrona</b>", td_bold),
            Paragraph("Objetivo contractual: p95 &lt; 200 ms en recomendación.", td),
            Paragraph("<b>p95 de 9,22 ms</b> (p50 de 6,86 ms; p99 de 10,05 ms). SLO ampliamente superado.", td)
        ],
        [
            Paragraph("<b>Disponibilidad</b>", td_bold),
            Paragraph("Meta mensual de 99,5% y resiliencia ante cortes.", td),
            Paragraph("0% de errores HTTP bajo carga. Modo fallback local ante caída de servicios externos.", td)
        ],
        [
            Paragraph("<b>Integración AIaaS</b>", td_bold),
            Paragraph("Uso de AWS SageMaker y adaptación ante restricciones.", td),
            Paragraph("Entrenamiento elástico vía Training Jobs y adaptador <code>aiaas.py</code> con fallback local.", td)
        ],
        [
            Paragraph("<b>Garantía de eventos</b>", td_bold),
            Paragraph("Entrega persistente y confirmación sin pérdida de datos.", td),
            Paragraph("Cola durable <code>recsys_events</code>, <code>delivery_mode=2</code>, prefetch=1 y ACK explícito.", td)
        ],
    ]
    t_req = Table(req_prod, colWidths=[100, 190, 214])
    t_req.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
        ('BACKGROUND', (0,3), (-1,3), c_alt_row),
    ]))
    story.append(t_req)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Estructura del informe y declaración de uso de IA", h2))
    story.append(Paragraph(
        "El informe se estructura conforme a la pauta de Evaluación Parcial N°3: despliegue de modelo, infraestructura cloud/AIaaS, "
        "integración de servicios distribuidos, interpretabilidad empresarial, pruebas de calidad y rendimiento, y apartado de evidencias operativas.<br/>"
        "<b>Declaración de uso de IA:</b> Se utilizó inteligencia artificial generativa como herramienta de apoyo para estructurar el formato documental, "
        "acelerar la sintaxis de pruebas automatizadas y revisar la coherencia de métricas. Los integrantes del Grupo 4 revisaron, validaron y ejecutaron "
        "íntegramente el código, la arquitectura en contenedores y los resultados empíricos presentados.",
        body
    ))

    # =========================================================================
    # PÁGINA 3: IMPLEMENTACIÓN Y DESPLIEGUE DEL MODELO DE IA (IE1, IE2)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("1.1 Implementación y despliegue del modelo de IA (IE1, IE2)", h1))
    story.append(Paragraph(
        "El modelo de Inteligencia Artificial se diseñó para operar en tiempo real sobre el catálogo de Shopify. "
        "A diferencia de modelos basados únicamente en filtrado colaborativo estático, se implementó una red neuronal profunda tabular "
        "que combina señales de afinidad temática de usuario con variables de comportamiento dinámico de sesión.",
        body
    ))
    
    story.append(Paragraph("Especificación del modelo, arquitectura y entrenamiento", h2))
    
    # Tabla de especificación técnica del modelo
    model_tbl = [
        [Paragraph("Parámetro", th), Paragraph("Detalle técnico implementado", th), Paragraph("Rol en el sistema", th)],
        [
            Paragraph("<b>Tipo de red</b>", td_bold),
            Paragraph("Perceptrón Multicapa (MLP) con regularización Dropout.", td),
            Paragraph("Aprende interacciones no lineales entre usuario, producto y sesión.", td)
        ],
        [
            Paragraph("<b>Framework</b>", td_bold),
            Paragraph("PyTorch 2.x (módulo <code>recsys_core/model.py</code>).", td),
            Paragraph("Fuente única de verdad para API, worker y laboratorio.", td)
        ],
        [
            Paragraph("<b>Vector de entrada (5)</b>", td_bold),
            Paragraph("1. user_category_affinity [0, 1]<br/>2. past_views_product (int ≥ 0)<br/>3. past_cart_adds (int ≥ 0)<br/>4. product_popularity [0, 1]<br/>5. price_ratio_user_avg (float &gt; 0)", td),
            Paragraph("Combina afinidad categórica de perfil, interacción viva en sesión, prueba social y sensibilidad al precio relativo.", td)
        ],
        [
            Paragraph("<b>Topología de capas</b>", td_bold),
            Paragraph("Linear(5→32) + ReLU + Dropout(0.1)<br/>Linear(32→16) + ReLU + Dropout(0.1)<br/>Linear(16→1) + Sigmoid (Total: 737 pesos)", td),
            Paragraph("Estructura cónica optimizada para cómputo en CPU con latencia sub-milisegundo por candidato.", td)
        ],
        [
            Paragraph("<b>Optimizador y Loss</b>", td_bold),
            Paragraph("AdamW (lr=0.01, decay=1e-4) · Binary Cross Entropy (BCE)", td),
            Paragraph("Calibra la salida como probabilidad estricta P(compra) ∈ [0, 1].", td)
        ],
        [
            Paragraph("<b>Datasets</b>", td_bold),
            Paragraph("<code>train.csv</code> (600 registros) y <code>test.csv</code> (200 registros)", td),
            Paragraph("Muestras sintéticas calibradas con distribución realista de eCommerce.", td)
        ],
        [
            Paragraph("<b>Huella digital</b>", td_bold),
            Paragraph("Fingerprint SHA-256 base: <code>f7d504e4f588</code>", td),
            Paragraph("Asegura consistencia criptográfica entre workers y réplicas.", td)
        ],
    ]
    t_mod = Table(model_tbl, colWidths=[110, 190, 204])
    t_mod.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
        ('BACKGROUND', (0,3), (-1,3), c_alt_row),
        ('BACKGROUND', (0,5), (-1,5), c_alt_row),
    ]))
    story.append(t_mod)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Despliegue y servicio del modelo con endpoints configurados", h2))
    story.append(Paragraph(
        "El modelo se sirve mediante un gateway FastAPI de alto rendimiento (2 workers Uvicorn concurrentes). "
        "Los pesos se cargan en memoria y se optimizan con <code>torch.set_num_threads(1)</code> y <code>torch.inference_mode()</code>, "
        "eliminando la sobrecarga de autograd. Los endpoints principales para consumo empresarial son:<br/>"
        "• <b>POST /v1/recommend:</b> Recibe el <code>user_id</code> y lista de productos candidatos, retornando el ranking ordenado por probabilidad de compra e importancias relativas.<br/>"
        "• <b>POST /v1/prescribe:</b> Ejecuta la inferencia y activa el motor prescriptivo con la acción comercial asignada.<br/>"
        "• <b>GET /model/info:</b> Inspecciona la arquitectura interna, formas de tensores y configuración de hiperparámetros.<br/>"
        "• <b>POST /model/train:</b> Permite reentrenar y sincronizar pesos en caliente (hot-reload por mtime del archivo <code>model.pth</code>).",
        body
    ))

    # =========================================================================
    # PÁGINA 4: PLATAFORMA AIAAS E INFRAESTRUCTURA CLOUD (IE4, IE5)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("1.2 Plataforma AIaaS e infraestructura cloud (IE4, IE5)", h1))
    story.append(Paragraph(
        "El ciclo de Machine Learning se apoya en los servicios de Amazon Web Services (AWS), estructurando un flujo automatizado "
        "que abarca almacenamiento masivo, entrenamiento elástico y adaptación de consumo.",
        body
    ))
    
    story.append(Paragraph("Pipeline de entrenamiento cloud en AWS SageMaker", h2))
    story.append(Paragraph(
        "Dentro del directorio <code>aws/</code> del repositorio se implementaron los componentes requeridos para el ciclo de vida cloud:<br/>"
        "1. <b>aws/prepare_data.py:</b> Genera y estructura los datasets de entrenamiento, prueba y catálogo base.<br/>"
        "2. <b>aws/upload_data.py:</b> Carga los archivos CSV en Amazon S3 bajo la ruta <code>s3://&lt;bucket&gt;/recsys/data/</code>.<br/>"
        "3. <b>aws/train_pytorch.py:</b> Código de entrenamiento compatible con los contenedores oficiales Deep Learning de SageMaker (DLC). Evalúa métricas en test y exporta el artefacto <code>model.tar.gz</code> junto con <code>metrics.json</code>.<br/>"
        "4. <b>aws/launch_training.py:</b> Lanza el SageMaker Training Job mediante el SDK <code>boto3</code> sobre instancias <code>ml.m5.xlarge</code>.<br/>"
        "5. <b>aws/download_artifact.py:</b> Descarga y extrae <code>model.pth</code> para su puesta en producción en el clúster de servicio.",
        body
    ))

    story.append(Paragraph("Resolución arquitectónica ante la política VocLabPolicy3 de AWS Academy", h2))
    
    callout_data = [
        [Paragraph("<b>Restricción de Laboratorio y Solución Técnica Adoptada:</b><br/>"
                   "En el entorno académico de AWS Academy, la política de seguridad gestionada <code>VocLabPolicy3</code> restringe "
                   "el permiso <code>sagemaker:CreateEndpoint</code> para prevenir costos no supervisados por instancias siempre encendidas.<br/>"
                   "<b>Solución de Ingeniería implementada:</b> Se desacopló el ciclo de vida del modelo. El entrenamiento y validación "
                   "se realizan elásticamente en SageMaker (Training Jobs), mientras que el servicio de inferencia en tiempo real se ejecuta "
                   "en contenedores Docker desplegables en instancias Amazon EC2 / ECS o servidor local. Adicionalmente, el módulo "
                   "<code>recsys_core/aiaas.py</code> implementa un adaptador compatible con la API de invocación de SageMaker Runtime que "
                   "cuenta con <b>fallback local automático</b> ante indisponibilidad, asegurando cero disrupción en la tienda.", callout_txt)]
    ]
    t_callout = Table(callout_data, colWidths=[504])
    t_callout.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), c_box_bg),
        ('BOX', (0,0), (-1,-1), 1, c_box_border),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_callout)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Infraestructura mínima operativa y observabilidad", h2))
    story.append(Paragraph(
        "El sistema cumple con los cuatro componentes mínimos de infraestructura exigidos por la pauta:<br/>"
        "• <b>Servidor de aplicaciones:</b> FastAPI servido con Uvicorn multi-worker en contenedor Docker optimizado.<br/>"
        "• <b>Modelo ML funcional:</b> Red PyTorch compilada con pesos sincronizados y verificados vía huella criptográfica.<br/>"
        "• <b>Dataset representativo:</b> Catálogo estructurado Shopify con histórico de vistas, carritos y órdenes.<br/>"
        "• <b>Dashboard e interfaz interactiva:</b> Aplicación Streamlit en puerto 8501 con storefront, laboratorio de red y panel ejecutivo.<br/>"
        "• <b>Telemetría y observabilidad:</b> Endpoint <code>/metrics</code> exponiendo latencias p50/p95/p99, RPS en ventana deslizante y estado de SLO, compatible con CloudWatch Logs y métricas personalizadas.",
        body
    ))

    # =========================================================================
    # PÁGINA 5: INTEGRACIÓN DE SERVICIOS Y COMUNICACIÓN DISTRIBUIDA (IE7)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("1.3 Integración de servicios y comunicación distribuida (IE7)", h1))
    story.append(Paragraph(
        "Para responder a las necesidades de escalabilidad y desacoplamiento en comercio electrónico, se implementó "
        "un diseño orientado a servicios distribuidos con separación estricta entre la ruta síncrona y la ruta asíncrona.",
        body
    ))
    
    story.append(Paragraph("Rutas de comunicación: síncrona (inferencia) vs asíncrona (eventos)", h2))
    
    dist_tbl = [
        [Paragraph("Ruta operativa", th), Paragraph("Protocolo / Canal", th), Paragraph("Componentes involucrados", th), Paragraph("Garantía de servicio", th)],
        [
            Paragraph("<b>Ruta Síncrona (Online)</b>", td_bold),
            Paragraph("HTTP/1.1 REST (JSON)", td),
            Paragraph("Streamlit UI → FastAPI Gateway (/v1/recommend) → Tensor Batch → PyTorch Model", td),
            Paragraph("p95 &lt; 200 ms (Real: 9,2 ms). Prioriza inmediatez para el renderizado.", td)
        ],
        [
            Paragraph("<b>Ruta Asíncrona (Eventos)</b>", td_bold),
            Paragraph("AMQP 0-9-1 (RabbitMQ)", td),
            Paragraph("Streamlit UI → FastAPI (/v1/events) → Cola 'recsys_events' → worker.py (x2)", td),
            Paragraph("delivery_mode=2 (persistente), cola durable, prefetch=1, ACK/NACK explícito.", td)
        ],
    ]
    t_dist = Table(dist_tbl, colWidths=[100, 100, 164, 140])
    t_dist.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
    ]))
    story.append(t_dist)
    story.append(Spacer(1, 6))

    story.append(Paragraph("APIs REST y documentación OpenAPI / Swagger", h2))
    story.append(Paragraph(
        "Todos los servicios exponen contratos tipados y estandarizados bajo la especificación OpenAPI 3.0, accesibles en <code>/docs</code>. "
        "La validación se realiza mediante modelos Pydantic v2 que rechazan cargas útiles defectuosas o con rangos fuera de límite con código HTTP 422.",
        body
    ))

    story.append(Paragraph("Middleware de mensajería: RabbitMQ y diseño de evolución a Kafka", h2))
    story.append(Paragraph(
        "El middleware RabbitMQ opera con las siguientes garantías operativas implementadas en <code>recsys_core/queue.py</code> y <code>worker.py</code>:<br/>"
        "• <b>Persistencia:</b> La cola <code>recsys_events</code> se declara con <code>durable=True</code> y los mensajes se publican con <code>delivery_mode=2</code>.<br/>"
        "• <b>Confirmación de consumo:</b> Los workers procesan el evento, calculan inferencia en segundo plano y emiten <code>basic_ack</code>. Ante excepciones no recuperables, se emite <code>basic_nack(requeue=True)</code>.<br/>"
        "• <b>Distribución equitativa:</b> Se aplica <code>basic_qos(prefetch_count=1)</code> entre los múltiples consumidores concurrentes.<br/>"
        "• <b>Evolución hacia Kafka:</b> Conforme se documenta en <code>docs/MIDDLEWARE_BUS.md</code>, la interfaz del publicador permite migrar transparentemente a Apache Kafka cuando el volumen supere 25.000 eventos/s o se requiera retención con capacidad de <i>replay</i>.",
        body
    ))

    # =========================================================================
    # PÁGINA 6: INTERPRETABILIDAD Y TOMA DE DECISIONES (IE2, IE3)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2.1 Interpretabilidad y toma de decisiones empresariales (IE2, IE3)", h1))
    story.append(Paragraph(
        "En entornos comerciales, un sistema de recomendación que actúa como caja negra genera desconfianza y dificulta "
        "el diseño de campañas de marketing. Por ello, el sistema incorpora interpretabilidad de características en tiempo real "
        "y un motor determinista de decisiones prescriptivas.",
        body
    ))
    
    story.append(Paragraph("Interpretabilidad y descomposición de factores (XAI)", h2))
    story.append(Paragraph(
        "A partir de las conexiones sinápticas de la primera capa oculta combinadas con los valores de entrada, "
        "el sistema calcula la importancia relativa porcentual de cada característica (retornada en el campo <code>feature_importances</code> de la API):",
        body
    ))

    feat_tbl = [
        [Paragraph("Característica", th), Paragraph("Peso Relativo", th), Paragraph("Interpretación en la decisión", th)],
        [Paragraph("<b>user_category_affinity</b>", td_bold), Paragraph("42,4%", td), Paragraph("Afinidad del cliente con la categoría del ítem. Filtro temático principal.", td)],
        [Paragraph("<b>past_cart_adds</b>", td_bold), Paragraph("31,8%", td), Paragraph("Veces que agregó el producto al carrito. Fuerte intención de compra.", td)],
        [Paragraph("<b>past_views_product</b>", td_bold), Paragraph("15,2%", td), Paragraph("Visualizaciones del producto en la sesión. Nivel de consideración e interés.", td)],
        [Paragraph("<b>product_popularity</b>", td_bold), Paragraph("7,1%", td), Paragraph("Popularidad global en la tienda. Aporta prueba social para desempate.", td)],
        [Paragraph("<b>price_ratio_user_avg</b>", td_bold), Paragraph("3,5%", td), Paragraph("Relación entre precio del producto y ticket medio habitual del usuario.", td)],
    ]
    t_feat = Table(feat_tbl, colWidths=[130, 80, 294])
    t_feat.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
        ('BACKGROUND', (0,3), (-1,3), c_alt_row),
    ]))
    story.append(t_feat)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Matriz de decisión prescriptiva comercial", h2))
    story.append(Paragraph(
        "El módulo <code>recsys_core/prescriptive.py</code> transforma la probabilidad de compra en una recomendación de acción estratégica:",
        body
    ))

    presc_tbl = [
        [Paragraph("Rango P(compra)", th), Paragraph("Condición adicional", th), Paragraph("Acción prescriptiva", th), Paragraph("Estrategia comercial y mensaje", th)],
        [
            Paragraph("<b>P ≥ 0,85</b>", td_bold),
            Paragraph("past_cart_adds ≥ 1", td),
            Paragraph("<b>CIERRE_ASISTIDO</b>", td_bold),
            Paragraph("Compra inmediata con checkout prioritario y botón de asesoría en directo.", td)
        ],
        [
            Paragraph("<b>0,70 ≤ P &lt; 0,85</b>", td_bold),
            Paragraph("price_ratio &gt; 1,2", td),
            Paragraph("<b>DESCUENTO_FLASH</b>", td_bold),
            Paragraph("Cupón dinámico del 10% con temporizador de 15 minutos para derribar objeción de precio.", td)
        ],
        [
            Paragraph("<b>0,55 ≤ P &lt; 0,70</b>", td_bold),
            Paragraph("affinity ≥ 0,6", td),
            Paragraph("<b>BUNDLE_CROSS_SELL</b>", td_bold),
            Paragraph("Oferta de producto complementario en paquete con 15% de ahorro para elevar ticket medio.", td)
        ],
        [
            Paragraph("<b>0,40 ≤ P &lt; 0,55</b>", td_bold),
            Paragraph("past_views == 0", td),
            Paragraph("<b>NUTRIR_LEAD</b>", td_bold),
            Paragraph("Exposición de prueba social, calificaciones de 4.9 estrellas y ficha técnica detallada.", td)
        ],
        [
            Paragraph("<b>P &lt; 0,40</b>", td_bold),
            Paragraph("Historial previo", td),
            Paragraph("<b>RECOMPRA_PROGRAMADA</b>", td_bold),
            Paragraph("Encolado de recordatorio por email marketing diferido para reposición de inventario.", td)
        ],
    ]
    t_presc = Table(presc_tbl, colWidths=[75, 95, 115, 219])
    t_presc.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
        ('BACKGROUND', (0,3), (-1,3), c_alt_row),
    ]))
    story.append(t_presc)
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Simulación de negocio:</b> Sobre una base simulada de 1.000 sesiones, el motor genera $19.756.878 CLP en GMV con un <b>uplift de conversión de +57,82%</b> frente a la recomendación no personalizada.", body))

    # =========================================================================
    # PÁGINA 7: SEGURIDAD, INTEROPERABILIDAD Y FLUJO DISTRIBUIDO (IE7)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2.2 Seguridad, flujo distribuido e interoperabilidad (IE7)", h1))
    story.append(Paragraph(
        "La operación empresarial en producción exige controles estrictos de seguridad, autenticación, protección de red y "
        "pruebas de interoperabilidad entre los microservicios del sistema.",
        body
    ))
    
    story.append(Paragraph("Controles de seguridad y protección de la arquitectura", h2))
    
    sec_tbl = [
        [Paragraph("Área de control", th), Paragraph("Mecanismo implementado y criterio técnico", th)],
        [
            Paragraph("<b>Autenticación</b>", td_bold),
            Paragraph("Identificación de clientes de API mediante API Keys en cabecera HTTP y firmas de webhooks con HMAC-SHA256 para eventos provenientes de Shopify.", td)
        ],
        [
            Paragraph("<b>Cifrado en tránsito (TLS)</b>", td_bold),
            Paragraph("Terminación TLS 1.3 en el Application Load Balancer (ALB) mediante certificados ACM para tráfico público. Soporte AMQPS con cifrado TLS en RabbitMQ.", td)
        ],
        [
            Paragraph("<b>Control de tráfico y rate limiting</b>", td_bold),
            Paragraph("Límite de solicitudes por segundo por IP/cliente para mitigar ataques DoS. Manejo de timeouts estrictos (3 s) para evitar retención de hilos.", td)
        ],
        [
            Paragraph("<b>Validación y sanitización</b>", td_bold),
            Paragraph("Modelos Pydantic v2 en controladores FastAPI; rechazo automático (código 422) de entradas inválidas, NaN, infinitos o arrays vacíos.", td)
        ],
        [
            Paragraph("<b>Gestión de secretos</b>", td_bold),
            Paragraph("Credenciales de base de datos, colas y claves externas gestionadas mediante variables de entorno y Secrets Manager, excluidas del código y repositorios.", td)
        ],
    ]
    t_sec = Table(sec_tbl, colWidths=[120, 384])
    t_sec.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
        ('BACKGROUND', (0,3), (-1,3), c_alt_row),
    ]))
    story.append(t_sec)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Diagrama de secuencia del flujo distribuido", h2))
    
    seq_box = [
        [Paragraph("<b>DIAGRAMA DE SECUENCIA: FLUJO SÍNCRONO Y ASÍNCRONO DISTRIBUIDO</b>", callout_title)],
        [Paragraph(
            "<font face='Courier' size='7'>"
            "Cliente / UI                 FastAPI Gateway                PyTorch Engine           RabbitMQ Broker        Worker Ingesta<br/>"
            "     |                             |                              |                         |                     |<br/>"
            "     | 1. POST /v1/recommend       |                              |                         |                     |<br/>"
            "     |----------------------------&gt;|                              |                         |                     |<br/>"
            "     |                             | 2. Tensor Batch Inferencia   |                         |                     |<br/>"
            "     |                             |-----------------------------&gt;|                         |                     |<br/>"
            "     |                             | 3. Ranking + P(compra) + XAI |                         |                     |<br/>"
            "     |                             |&lt;-----------------------------|                         |                     |<br/>"
            "     | 4. 200 OK (Ranking &lt; 15ms)  |                              |                         |                     |<br/>"
            "     |&lt;----------------------------|                              |                         |                     |<br/>"
            "     |                             |                              |                         |                     |<br/>"
            "     | 5. POST /v1/events (clic)   |                              |                         |                     |<br/>"
            "     |----------------------------&gt;|                              |                         |                     |<br/>"
            "     |                             | 6. Publicación durable       |                         |                     |<br/>"
            "     |                             |-------------------------------------------------------&gt;|                     |<br/>"
            "     | 7. 200 OK ('queued')        |                              |                         |                     |<br/>"
            "     |&lt;----------------------------|                              |                         |                     |<br/>"
            "     |                             |                              |                         | 8. Consumo (fetch)  |<br/>"
            "     |                             |                              |                         |--------------------&gt;|<br/>"
            "     |                             |                              |                         |                     | 9. Inferencia Worker<br/>"
            "     |                             |                              |                         | 10. basic_ack       | 10. Heartbeat atómico<br/>"
            "     |                             |                              |                         |&lt;--------------------|-------------------&gt; [worker_stats.json]<br/>"
            "</font>",
            td
        )]
    ]
    t_seq = Table(seq_box, colWidths=[504])
    t_seq.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), c_alt_row),
        ('BOX', (0,0), (-1,-1), 1, c_border),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_seq)

    # =========================================================================
    # PÁGINA 8: TESTING Y CALIDAD AUTOMATIZADA: LOS 10 PASOS (IE10)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2.3 Testing y calidad automatizada: suite de 10 pasos (IE10)", h1))
    story.append(Paragraph(
        "Para validar la eficacia operativa del sistema, se implementó una suite ejecutable de testing integral "
        "(<code>tests/qa_10_steps.py</code>) que evalúa los componentes del stack real y genera reportes auditables en JSON y Markdown.",
        body
    ))
    
    story.append(Paragraph("Resultados de la suite de 10 pasos (10/10 PASS en 0,33 segundos)", h2))

    qa_tbl = [
        [Paragraph("#", th), Paragraph("Paso evaluado", th), Paragraph("Criterio de validación técnica", th), Paragraph("Estado", th), Paragraph("Duración", th)],
        [Paragraph("01", td), Paragraph("<b>Artefacto y Topología</b>", td_bold), Paragraph("model.pth existe, 737 parámetros, layers [[32,5],[16,32],[1,16]], fingerprint ok", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("4,3 ms", td)],
        [Paragraph("02", td), Paragraph("<b>Contrato Features</b>", td_bold), Paragraph("6 candidatos de catálogo, 5 features en rangos correctos, cold-start verificado", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("1,3 ms", td)],
        [Paragraph("03", td), Paragraph("<b>SLO de Latencia</b>", td_bold), Paragraph("Ráfaga concurrente de 120 peticiones / 12 hilos con p95 &lt; 200 ms", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("73,0 ms", td)],
        [Paragraph("04", td), Paragraph("<b>API v1 Recommend</b>", td_bold), Paragraph("Retorno ordenado estrictamente decreciente por P(compra) e importancias", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("1,1 ms", td)],
        [Paragraph("05", td), Paragraph("<b>Validación Pydantic</b>", td_bold), Paragraph("Rechazo de payloads malformados, vacíos o fuera de rango con código HTTP 422", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("2,5 ms", td)],
        [Paragraph("06", td), Paragraph("<b>Capa Prescriptiva</b>", td_bold), Paragraph("Asignación determinista de acciones de catálogo (CIERRE_ASISTIDO, NUTRIR)", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("1,5 ms", td)],
        [Paragraph("07", td), Paragraph("<b>Bus RabbitMQ & ACK</b>", td_bold), Paragraph("Publicación durable, consumo del worker, acuse ACK y procesados 3→4 (+1)", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("217,1 ms", td)],
        [Paragraph("08", td), Paragraph("<b>Verificación Híbrida</b>", td_bold), Paragraph("Endpoint /verify/hybrid con los 8 checks en verde (modelo, cola, worker, SLO)", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("2,1 ms", td)],
        [Paragraph("09", td), Paragraph("<b>AIaaS Fallback</b>", td_bold), Paragraph("Verificación de conmutación transparente a inferencia local ante corte externo", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("2,1 ms", td)],
        [Paragraph("10", td), Paragraph("<b>Dashboard Determinista</b>", td_bold), Paragraph("Consistencia en GMV ($19.7M CLP), uplift 57,8% y monotonicidad del embudo", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("7,9 ms", td)],
    ]
    t_qa10 = Table(qa_tbl, colWidths=[18, 105, 275, 46, 60])
    t_qa10.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('LEFTPADDING', (0,0), (-1,-1), 4),
        ('RIGHTPADDING', (0,0), (-1,-1), 4),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
        ('BACKGROUND', (0,3), (-1,3), c_alt_row),
        ('BACKGROUND', (0,5), (-1,5), c_alt_row),
        ('BACKGROUND', (0,7), (-1,7), c_alt_row),
        ('BACKGROUND', (0,9), (-1,9), c_alt_row),
    ]))
    story.append(t_qa10)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Pruebas unitarias de cobertura ([tests/test_core.py](file:///c:/Users/victo/OneDrive/Escritorio/recsys-app/tests/test_core.py))", h2))
    story.append(Paragraph(
        "Se ejecutó la suite unitaria con <code>pytest</code> aprobando el <b>100% de los casos (8/8)</b> en 1,89 s:<br/>"
        "1. Integridad del catálogo Shopify (6 productos válidos con precios positivos).<br/>"
        "2. Construcción correcta de vectores de características para usuarios conocidos.<br/>"
        "3. Fallback y valores neutrales (0,35) para usuarios nuevos (arranque en frío).<br/>"
        "4. Cálculo reproducible de inferencia matricial en PyTorch.<br/>"
        "5. Normalización estricta de importancias porcentuales sumando 100%.<br/>"
        "6. Invarianza de la huella digital criptográfica SHA-256.<br/>"
        "7. Lectura y escritura atómica del archivo de telemetría de workers sin corrupción bajo concurrencia.",
        body
    ))

    # =========================================================================
    # PÁGINA 9: PRUEBAS DE CARGA, RENDIMIENTO ML Y ANÁLISIS DE COSTOS (IE4, IE6, IE10)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2.4 Pruebas de carga, métricas del modelo y análisis de costos (IE4, IE6, IE10)", h1))
    story.append(Paragraph(
        "Se aplicaron pruebas de estrés con herramientas de carga (Locust y ThreadPool) y se contrastaron los costos "
        "reales de infraestructura cloud para evaluar la viabilidad económica.",
        body
    ))
    
    story.append(Paragraph("Pruebas de carga y estrés concurrente (Locust / ThreadPool)", h2))
    
    perf_tbl = [
        [Paragraph("Métrica operativa", th), Paragraph("Resultado obtenido", th), Paragraph("Objetivo / SLO de la pauta", th), Paragraph("Evaluación de cumplimiento", th)],
        [
            Paragraph("<b>Throughput</b>", td_bold),
            Paragraph("<b>1.674,3 Solicitudes/seg</b>", td),
            Paragraph("&gt; 500 RPS para soporte en campañas", td),
            Paragraph("<font color='#16A34A'><b>SUPERADO (+234%)</b></font>", td)
        ],
        [
            Paragraph("<b>Latencia p50 (Mediana)</b>", td_bold),
            Paragraph("<b>6,86 ms</b>", td),
            Paragraph("&lt; 50 ms para navegación fluida", td),
            Paragraph("<font color='#16A34A'><b>CUMPLIDO</b></font>", td)
        ],
        [
            Paragraph("<b>Latencia p95</b>", td_bold),
            Paragraph("<b>9,22 ms</b>", td),
            Paragraph("<b>p95 &lt; 200 ms (SLO del Proyecto)</b>", td_bold),
            Paragraph("<font color='#16A34A'><b>CUMPLIDO (95,4% holgura)</b></font>", td)
        ],
        [
            Paragraph("<b>Latencia p99</b>", td_bold),
            Paragraph("<b>10,05 ms</b>", td),
            Paragraph("&lt; 300 ms en percentiles extremos", td),
            Paragraph("<font color='#16A34A'><b>CUMPLIDO</b></font>", td)
        ],
        [
            Paragraph("<b>Tasa de errores</b>", td_bold),
            Paragraph("<b>0,00%</b> (0 fallos en 300 req)", td),
            Paragraph("&lt; 0,5% errores 5xx bajo carga", td),
            Paragraph("<font color='#16A34A'><b>ÓPTIMO (100% éxito)</b></font>", td)
        ],
    ]
    t_perf9 = Table(perf_tbl, colWidths=[115, 115, 140, 134])
    t_perf9.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,1), (-1,1), c_alt_row),
        ('BACKGROUND', (0,3), (-1,3), c_alt_row),
        ('BACKGROUND', (0,5), (-1,5), c_alt_row),
    ]))
    story.append(t_perf9)
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Script Locust:</b> Disponible en <code>tests/locustfile.py</code> para ejecución interactiva o headless (`locust -f tests/locustfile.py --headless -u 20 -r 5 --run-time 30s`).", body))

    story.append(Paragraph("Métricas de Machine Learning del modelo (Test Set: 200 muestras)", h2))
    story.append(Paragraph(
        "Resultados oficiales registrados en <code>aws/data/metrics.json</code> tras el entrenamiento:<br/>"
        "• <b>Accuracy:</b> 73,00% | <b>Precision:</b> 74,38% | <b>Recall:</b> 90,15% (Priorizado para minimizar falsos negativos: 119 TP vs 13 FN).<br/>"
        "• <b>F1-Score:</b> 81,51% | <b>Test Loss:</b> 0,5396 (Convergencia estable en Binary Cross Entropy).",
        body
    ))

    story.append(Paragraph("Análisis comparativo de costos en AWS (Escenario: 10M Invocaciones/Mes)", h2))
    cost_tbl = [
        [Paragraph("Alternativa Cloud", th), Paragraph("Configuración de recursos", th), Paragraph("Costo mensual estimado", th), Paragraph("Viabilidad en el proyecto", th)],
        [
            Paragraph("<b>SageMaker Endpoint Dedicado</b>", td_bold),
            Paragraph("2 x ml.m5.xlarge (Multi-AZ) con autoscaling", td),
            Paragraph("~$350,00 USD / mes", td),
            Paragraph("Inviable por política VocLabPolicy3 en laboratorio.", td)
        ],
        [
            Paragraph("<b>SageMaker Serverless</b>", td_bold),
            Paragraph("Memoria 2048 MB, cobro por milisegundo activo", td),
            Paragraph("~$52,00 USD / mes", td),
            Paragraph("Económico, pero sufre de cold-start de 2-4 segundos.", td)
        ],
        [
            Paragraph("<b>Contenedor EC2 / ECS con ALB (Adoptada)</b>", td_bold),
            Paragraph("1 x t3.medium (2 vCPU, 4GB RAM) + Application Load Balancer", td),
            Paragraph("<b>~$35,00 USD / mes</b> (Ahorro ~90%)", td),
            Paragraph("<b>Óptima:</b> Sin cold-start, latencia &lt; 10ms, costo predecible.", td)
        ],
    ]
    t_cost9 = Table(cost_tbl, colWidths=[120, 150, 110, 124])
    t_cost9.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_header_tbl),
        ('GRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
        ('BACKGROUND', (0,3), (-1,3), colors.HexColor("#EFF6FF")),
    ]))
    story.append(t_cost9)

    # =========================================================================
    # PÁGINA 10: APARTADO DE EVIDENCIAS Y REFERENCIAS APA
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2.5 Apartado de evidencias de ejecución y validación (IE9, IE10)", h1))
    story.append(Paragraph(
        "A continuación se disponen los espacios designados para incorporar las evidencias gráficas y de telemetría "
        "del sistema desplegado y funcionando en vivo conforme a los requisitos de la pauta de evaluación:",
        body
    ))
    
    # Recuadros de Evidencia 1, 2 y 3 con soporte de inserción automática si existe el archivo
    ev1_img = Path("evidencia1.png") if Path("evidencia1.png").exists() else (Path("evidencia1.jpg") if Path("evidencia1.jpg").exists() else None)
    ev1_content = [Image(str(ev1_img), width=480, height=80)] if ev1_img else [Paragraph("<b>[ ESPACIO DESIGNADO: PEGAR CAPTURA DE LA INTERFAZ STREAMLIT :8501 / DASHBOARD ]</b><br/><font size='7' color='#64748B'>(Si guardas una imagen como 'evidencia1.png' en esta carpeta y ejecutas el script, se inserta automáticamente)</font>", ev_placeholder)]

    ev1_data = [
        [Paragraph("<b>EVIDENCIA N.º 1: SISTEMA FUNCIONANDO (STREAMLIT STOREFRONT &amp; DASHBOARD)</b>", ev_title)],
        [Paragraph("Captura de pantalla de la tienda en <code>http://localhost:8501</code> mostrando ranking de productos, cálculo de probabilidades en tiempo real, pestaña de Laboratorio de Red Neuronal y Dashboard Ejecutivo con métricas de GMV y uplift.", ev_desc)],
        [Spacer(1, 4)],
        ev1_content,
        [Spacer(1, 4)]
    ]
    t_ev1 = Table(ev1_data, colWidths=[504])
    t_ev1.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), c_evidence_bg),
        ('BOX', (0,0), (-1,-1), 1, c_evidence_border),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_ev1)
    story.append(Spacer(1, 6))

    ev2_img = Path("evidencia2.png") if Path("evidencia2.png").exists() else (Path("evidencia2.jpg") if Path("evidencia2.jpg").exists() else None)
    ev2_content = [Image(str(ev2_img), width=480, height=80)] if ev2_img else [Paragraph("<b>[ ESPACIO DESIGNADO: PEGAR CAPTURA DE SWAGGER UI :8014/DOCS Y /VERIFY/HYBRID ]</b><br/><font size='7' color='#64748B'>(Si guardas una imagen como 'evidencia2.png' en esta carpeta y ejecutas el script, se inserta automáticamente)</font>", ev_placeholder)]

    ev2_data = [
        [Paragraph("<b>EVIDENCIA N.º 2: APIs REST EN SWAGGER UI &amp; VERIFICACIÓN HÍBRIDA</b>", ev_title)],
        [Paragraph("Captura de pantalla de la documentación Swagger en <code>http://localhost:8014/docs</code> mostrando los endpoints <code>/v1/recommend</code>, <code>/v1/prescribe</code> y el retorno de <code>/verify/hybrid</code> con los 8 checks en verde.", ev_desc)],
        [Spacer(1, 4)],
        ev2_content,
        [Spacer(1, 4)]
    ]
    t_ev2 = Table(ev2_data, colWidths=[504])
    t_ev2.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), c_evidence_bg),
        ('BOX', (0,0), (-1,-1), 1, c_evidence_border),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_ev2)
    story.append(Spacer(1, 6))

    ev3_img = Path("evidencia3.png") if Path("evidencia3.png").exists() else (Path("evidencia3.jpg") if Path("evidencia3.jpg").exists() else None)
    ev3_content = [Image(str(ev3_img), width=480, height=80)] if ev3_img else [Paragraph("<b>[ ESPACIO DESIGNADO: PEGAR CAPTURA DE CONSOLA RABBITMQ :15672 O TERMINAL QA 10/10 PASS ]</b><br/><font size='7' color='#64748B'>(Si guardas una imagen como 'evidencia3.png' en esta carpeta y ejecutas el script, se inserta automáticamente)</font>", ev_placeholder)]

    ev3_data = [
        [Paragraph("<b>EVIDENCIA N.º 3: CONSOLA DE RABBITMQ Y EJECUCIÓN DE PRUEBAS AUTOMATIZADAS</b>", ev_title)],
        [Paragraph("Captura de la interfaz RabbitMQ Management en <code>http://localhost:15672</code> (cola <code>recsys_events</code> y 2 consumidores activos) o salida de terminal de <code>python tests/qa_10_steps.py</code> aprobando los 10 pasos.", ev_desc)],
        [Spacer(1, 4)],
        ev3_content,
        [Spacer(1, 4)]
    ]
    t_ev3 = Table(ev3_data, colWidths=[504])
    t_ev3.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), c_evidence_bg),
        ('BOX', (0,0), (-1,-1), 1, c_evidence_border),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_ev3)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Referencias (formato APA 7)", h2))
    apa_list = [
        "Amazon Web Services. (2025). <i>Amazon SageMaker Developer Guide: Machine Learning at Scale</i>. AWS Documentation. https://docs.aws.amazon.com/sagemaker/",
        "Goodfellow, I., Bengio, Y., & Courville, A. (2016). <i>Deep Learning</i>. MIT Press. https://www.deeplearningbook.org/",
        "Paszke, A., Gross, S., Massa, F., Lerer, A., Bradbury, J., Chanan, G., ... & Chintala, S. (2019). PyTorch: An imperative style, high-performance deep learning library. <i>Advances in Neural Information Processing Systems</i>, 32, 8024-8035.",
        "Richardson, C. (2018). <i>Microservices Patterns: With examples in Java</i>. Manning Publications."
    ]
    for r in apa_list:
        story.append(Paragraph(f"• {r}", bullet))

    doc.build(story, canvasmaker=EP3NumberedCanvas)
    print(f"[OK] Reporte oficial EP3 generado exitosamente: {filename}")


if __name__ == "__main__":
    out_pdf = "EP3_Equipo4_Garay_Retamales_Gallardo.pdf"
    if len(sys.argv) > 1:
        out_pdf = sys.argv[1]
    build_ep3_pdf(out_pdf)

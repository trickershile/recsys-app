#!/usr/bin/env python
"""Generador de Informe Técnico EP3 Integrado (Continuidad EP1 + EP2 + EP3).

Unifica:
- EP1: Análisis del Caso 1 (Shopify: 100k MAU, 50k SKUs, conv 1,5%->3,5%, USD 3.000/mes),
       requerimientos RF1-RF12 / RNF1-RNF10 y ADRs 01-03.
- EP2: Arquitectura C4 (Contexto, Contenedores, Componentes), dimensionamiento ($1.930/mes),
       controles de seguridad, HA/RPO/RTO, Dockerfile y plan de validación.
- EP3: Implementación real (PyTorch, FastAPI, RabbitMQ, Streamlit, aiaas.py, prescriptive.py),
       log real del Training Job en AWS SageMaker (91,77% Accuracy), suite QA 10 pasos,
       pruebas de carga Locust/ThreadPool, costos reales y apartado de evidencias.

Salida: EP3_Equipo4_Garay_Retamales_Gallardo.pdf (Exactamente 10 páginas)
"""

import sys
from pathlib import Path
from PIL import Image as PILImage
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
)
from reportlab.pdfgen import canvas


class EP3NumberedCanvas(canvas.Canvas):
    """Canvas con encabezado y pie de página institucional idéntico a EP2."""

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

        self.drawRightString(558, 755, "ITY1102 | EVALUACIÓN PARCIAL N.º 3 (INTEGRADO EP1–EP3)")
        self.setStrokeColor(colors.HexColor("#0284C7"))
        self.setLineWidth(1)
        self.line(54, 748, 558, 748)

        footer_text = f"GRUPO 4 · NOVIEMBRE 2026 | PÁGINA {self._pageNumber}"
        self.drawRightString(558, 30, footer_text)
        self.restoreState()


def build_ep3_pdf(filename="EP3_Equipo4_Garay_Retamales_Gallardo.pdf"):
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54,
    )

    styles = getSampleStyleSheet()

    # Paleta institucional (idéntica a EP2)
    c_primary = colors.HexColor("#0B4F6C")
    c_header_tbl = colors.HexColor("#0C3852")
    c_sub = colors.HexColor("#1A5F7A")
    c_dark = colors.HexColor("#1E293B")
    c_border = colors.HexColor("#CBD5E1")
    c_box_bg = colors.HexColor("#F0F9FF")
    c_box_border = colors.HexColor("#BAE6FD")
    c_evidence_bg = colors.HexColor("#F8FAFC")
    c_evidence_border = colors.HexColor("#94A3B8")
    c_alt_row = colors.HexColor("#F8FAFC")

    # Estilos
    title_cover = ParagraphStyle(
        "TitleCover", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=23, leading=27, textColor=c_primary, alignment=1,
    )
    sub_cover = ParagraphStyle(
        "SubCover", parent=styles["Normal"], fontName="Helvetica",
        fontSize=11.5, leading=15.5, textColor=c_primary, alignment=1,
    )

    h1 = ParagraphStyle(
        "H1", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=13.5, leading=16.5, textColor=c_primary, spaceBefore=0, spaceAfter=6, keepWithNext=True,
    )
    h2 = ParagraphStyle(
        "H2", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=10.5, leading=13, textColor=c_primary, spaceBefore=7, spaceAfter=3.5, keepWithNext=True,
    )

    body = ParagraphStyle(
        "Body", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.3, leading=11.5, textColor=c_dark, spaceAfter=4,
    )
    body_bold = ParagraphStyle(
        "BodyB", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.3, leading=11.5, textColor=c_dark, spaceAfter=4,
    )
    bullet = ParagraphStyle(
        "Bullet", parent=styles["Normal"], fontName="Helvetica",
        fontSize=8.2, leading=11, textColor=c_dark, leftIndent=12, firstLineIndent=-8, spaceAfter=2.5,
    )

    th = ParagraphStyle(
        "TH", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=7.8, leading=9.5, textColor=colors.white, alignment=0,
    )
    td = ParagraphStyle(
        "TD", parent=styles["Normal"], fontName="Helvetica",
        fontSize=7.3, leading=9.2, textColor=c_dark,
    )
    td_bold = ParagraphStyle(
        "TDB", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=7.3, leading=9.2, textColor=c_primary,
    )

    callout_txt = ParagraphStyle(
        "CalloutTxt", parent=styles["Normal"], fontName="Helvetica",
        fontSize=7.8, leading=10.5, textColor=c_dark,
    )
    callout_title = ParagraphStyle(
        "CalloutTitle", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.2, leading=11, textColor=c_primary, spaceAfter=2,
    )

    ev_title = ParagraphStyle(
        "EvTitle", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.2, leading=10.5, textColor=colors.HexColor("#0369A1"),
    )
    ev_desc = ParagraphStyle(
        "EvDesc", parent=styles["Normal"], fontName="Helvetica",
        fontSize=7.2, leading=9.5, textColor=colors.HexColor("#475569"),
    )
    ev_placeholder = ParagraphStyle(
        "EvPlace", parent=styles["Normal"], fontName="Helvetica-Bold",
        fontSize=8.2, leading=10.5, textColor=colors.HexColor("#0284C7"), alignment=1,
    )

    def std_tbl_style(alt_rows=None, highlight_rows=None):
        cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), c_header_tbl),
            ("GRID", (0, 0), (-1, -1), 0.5, c_border),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
        ]
        for r in (alt_rows or []):
            cmds.append(("BACKGROUND", (0, r), (-1, r), c_alt_row))
        for r in (highlight_rows or []):
            cmds.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#EFF6FF")))
        return TableStyle(cmds)

    story = []

    # =========================================================================
    # PÁGINA 1: PORTADA OFICIAL (ESTILO EP2 + TRAZABILIDAD EP1-EP3)
    # =========================================================================
    story.append(Spacer(1, 36))
    story.append(Paragraph(
        "EVALUACIÓN PARCIAL N.º 3",
        ParagraphStyle("Ep3Tag", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=c_sub, alignment=1),
    ))
    story.append(Spacer(1, 14))
    story.append(Paragraph("DESPLIEGUE Y OPTIMIZACIÓN<br/>DE SISTEMA IA EMPRESARIAL", title_cover))
    story.append(Spacer(1, 12))
    story.append(Paragraph(
        "Consolidación EP1–EP3: Sistema de Recomendación Híbrida para E-Commerce Shopify<br/>"
        "(AWS SageMaker, FastAPI, RabbitMQ, PyTorch y Dashboard Prescriptivo)",
        sub_cover,
    ))

    story.append(Spacer(1, 18))
    bar_tbl = Table([[""]], colWidths=[130], rowHeights=[10])
    bar_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#0D9488")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(bar_tbl)
    story.append(Spacer(1, 28))

    info_data = [
        [Paragraph("<b>Asignatura</b>", body_bold), Paragraph("ITY1102 - Arquitectura de Sistemas de Inteligencia Artificial", body)],
        [Paragraph("<b>Caso</b>", body_bold), Paragraph("Caso 1 — Retail Tecnológico sobre Shopify (100.000 MAU · 50.000 SKUs)", body)],
        [Paragraph("<b>Grupo</b>", body_bold), Paragraph("4", body)],
        [Paragraph("<b>Integrantes</b>", body_bold), Paragraph("Victor Manuel Garay Soto<br/>Benjamín Retamales<br/>Sebastian Gallardo", body)],
        [Paragraph("<b>Fecha</b>", body_bold), Paragraph("Noviembre de 2026", body)],
        [Paragraph("<b>Continuidad</b>", body_bold), Paragraph("EP1 (Análisis y ADRs) → EP2 (C4, Costos y HA) → EP3 (Despliegue, QA y Evidencias)", body)],
    ]
    t_info = Table(info_data, colWidths=[115, 389])
    t_info.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(t_info)

    story.append(Spacer(1, 30))
    cover_note = Table([[Paragraph(
        "<b>Síntesis Ejecutiva de Integración (EP1 + EP2 + EP3):</b> Este documento consolida el análisis empresarial y requisitos (EP1), "
        "la arquitectura C4, dimensionamiento y controles de seguridad/HA (EP2) junto con la implementación productiva real del proyecto (EP3): "
        "entrenamiento en AWS SageMaker (<code>Accuracy 91,77% · F1 90,13%</code>), API REST FastAPI (<code>p95 8,42 ms</code>), bus RabbitMQ durable, "
        "dashboard interactivo Streamlit, suite QA de 10 pasos (<code>10/10 PASS</code>) y pruebas de carga concurrente.",
        callout_txt,
    )]], colWidths=[504])
    cover_note.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), c_box_bg),
        ("BOX", (0, 0), (-1, -1), 1, c_box_border),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(cover_note)

    # =========================================================================
    # PÁGINA 2: CONTEXTO EMPRESARIAL (EP1), REQUISITOS RF/RNF Y DECLARACIÓN IA
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("1. Contexto empresarial, requisitos y alcance (EP1 → EP3)", h1))
    story.append(Paragraph(
        "Conforme al levantamiento de <b>EP1</b>, la organización corresponde a una empresa mediana del rubro retail tecnológico "
        "que opera sobre <b>Shopify</b> con <b>100.000 usuarios activos mensuales</b>, un catálogo aproximado de <b>50.000 productos</b>, "
        "dos años de historial (~500.000 transacciones) y eventos de <i>clickstream</i>. La meta de negocio es elevar la tasa de conversión "
        "desde <b>1,5% hasta 3,5%</b> mediante recomendaciones personalizadas, cumpliendo restricciones estrictas: picos de 10.000 usuarios concurrentes, "
        "latencia inferior a 200 ms, disponibilidad de 99,5%, presupuesto máximo de <b>USD 3.000/mes</b> y un equipo técnico reducido de dos desarrolladores.",
        body,
    ))
    story.append(Paragraph(
        "Sobre esa base, <b>EP2</b> especificó los bloques C4, el dimensionamiento cloud, la separación entre ruta síncrona y asíncrona, "
        "y el plan de validación. Finalmente, <b>EP3</b> materializa la solución operativa en Python/PyTorch, AWS SageMaker, FastAPI, RabbitMQ y Streamlit.",
        body,
    ))

    story.append(Paragraph("Trazabilidad de requisitos EP1/EP2 hacia verificación real en EP3", h2))
    req_tbl = [
        [Paragraph("Código (EP1)", th), Paragraph("Requisito y criterio (EP1 / EP2)", th), Paragraph("Implementación y evidencia real verificada (EP3)", th)],
        [
            Paragraph("<b>RF1–RF2 / RNF8</b>", td_bold),
            Paragraph("Captura de eventos (vistas, clics, carrito) e integración desacoplada.", td),
            Paragraph("<code>POST /v1/events</code> + cola durable RabbitMQ (<code>recsys_events</code>) + 2 workers con ACK.", td),
        ],
        [
            Paragraph("<b>RF3–RF5 / RNF9</b>", td_bold),
            Paragraph("Almacenamiento S3, preparación de datos y entrenamiento periódico en SageMaker.", td),
            Paragraph("Módulo <code>aws/</code> + Training Job SageMaker real (<code>Accuracy 91,77% · F1 90,13%</code>).", td),
        ],
        [
            Paragraph("<b>RF6–RF9</b>", td_bold),
            Paragraph("Generación de ranking, soporte <i>cold-start</i> y API REST de consulta.", td),
            Paragraph("<code>POST /v1/recommend</code> y <code>/v1/prescribe</code> con perfil neutro <code>USR-9999</code>.", td),
        ],
        [
            Paragraph("<b>RF10–RF12 / RNF6</b>", td_bold),
            Paragraph("Registro de resultados, versionamiento y observabilidad integral.", td),
            Paragraph("Huella SHA-256 <code>f7d504e4f588</code>, <code>/metrics</code>, <code>/verify/hybrid</code> y Dashboard Ejecutivo.", td),
        ],
        [
            Paragraph("<b>RNF1 / RNF3</b>", td_bold),
            Paragraph("Latencia &lt; 200 ms bajo carga concurrente (escenario objetivo 10k usuarios).", td),
            Paragraph("<b>p95 cliente 8,42–9,22 ms</b> · <b>1.674–1.989 RPS</b> · 0% errores (12 hilos, 300 req).", td),
        ],
        [
            Paragraph("<b>RNF2 / RNF7</b>", td_bold),
            Paragraph("Disponibilidad 99,5%, fallback de negocio, reintentos y rollback.", td),
            Paragraph("2 workers API + 2 workers MQ, <code>aiaas.py</code> fallback local, UI local fallback y <code>/model/reset</code>.", td),
        ],
        [
            Paragraph("<b>RNF4–RNF5</b>", td_bold),
            Paragraph("Seguridad, mínimo privilegio, secretos protegidos y validación de entradas.", td),
            Paragraph("Pydantic v2 (HTTP <code>422</code>), variables <code>.env</code>/Secrets Manager, TLS/ALB y HMAC-SHA256.", td),
        ],
        [
            Paragraph("<b>RNF10</b>", td_bold),
            Paragraph("Operación dentro del presupuesto (&lt; USD 3.000/mes; EP2 estimó USD 1.930/mes).", td),
            Paragraph("Arquitectura híbrida EP3 (SageMaker Training + contenedor EC2/ECS) optimizada a <b>~$35 USD/mes</b>.", td),
        ],
    ]
    t_req = Table(req_tbl, colWidths=[72, 200, 232])
    t_req.setStyle(std_tbl_style(alt_rows=[1, 3, 5, 7]))
    story.append(t_req)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Declaración de uso de Inteligencia Artificial (EP1–EP3)", h2))
    story.append(Paragraph(
        "En cumplimiento con la normativa académica de Duoc UC, se declara el uso de herramientas de Inteligencia Artificial generativa "
        "(ChatGPT / Google Gemini) como apoyo metodológico en EP1, EP2 y EP3 para organizar la estructura técnica, mejorar la redacción, "
        "contrastar decisiones arquitectónicas y acelerar scripts de pruebas automatizadas. Los integrantes del Grupo 4 diseñaron, "
        "ejecutaron en AWS SageMaker y entorno local, verificaron y validaron íntegramente el código, los costos y todas las evidencias presentadas.",
        body,
    ))

    # =========================================================================
    # PÁGINA 3: EVOLUCIÓN ARQUITECTÓNICA C4 (EP2 -> EP3) Y ADRs (EP1)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("2. Arquitectura C4 (EP2 → EP3) y decisiones clave (EP1)", h1))
    story.append(Paragraph(
        "La arquitectura diseñada en los tres niveles C4 de <b>EP2</b> (Contexto, Contenedores y Componentes de la API) se implementó "
        "manteniendo el desacoplamiento total entre la tienda, la inferencia síncrona de baja latencia, el entrenamiento offline en AWS SageMaker "
        "y la ingesta asíncrona por bus de mensajes.",
        body,
    ))

    story.append(Paragraph("Vista consolidada de Contenedores y Flujos (C4 Nivel 2 + Implementación EP3)", h2))
    diag_data = [
        [Paragraph("<b>ARQUITECTURA DISTRIBUIDA INTEGRADA: AWS SAGEMAKER + FASTAPI + RABBITMQ + STREAMLIT</b>", callout_title)],
        [Paragraph(
            "<font face='Courier' size='6.8'>"
            "[1. ENTRENAMIENTO OFFLINE AWS (EP1/EP2/EP3)]<br/>"
            "  S3 (duoc-ity1102-grupo7-recsys: train/test) --&gt; SageMaker Training Job (ml.m5.large) --&gt; model.tar.gz (model.pth + metrics)<br/>"
            "                                                                                                |<br/>"
            "[2. SERVING SÍNCRONO ONLINE (C4 Nivel 3 · p95 &lt; 10 ms)]                                        v (download_artifact.py)<br/>"
            "  Cliente/Shopify --&gt; ALB/TLS --&gt; Streamlit (:8501) ==POST /v1/recommend==&gt; FastAPI (:8014, 2 workers) --&gt; PyTorch LRU Cache<br/>"
            "                                          |                                         |                      (model.pth f7d504e4f588)<br/>"
            "[3. INGESTA ASÍNCRONA EVENT-DRIVEN]       +==POST /v1/events=====================&gt; +==delivery_mode=2==&gt; RabbitMQ (:5672)<br/>"
            "                                                                                                           | (cola durable recsys_events)<br/>"
            "  Telemetría Atómica (worker_stats.json) &lt;==heartbeat== Worker PyTorch (worker.py x2) &lt;==QoS prefetch=1===+<br/>"
            "  Observabilidad: /health · /metrics (p50/p95/p99, RPS) · /verify/hybrid (8/8 checks) · CloudWatch / X-Ray"
            "</font>",
            td,
        )],
    ]
    t_diag = Table(diag_data, colWidths=[504])
    t_diag.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), c_alt_row),
        ("BOX", (0, 0), (-1, -1), 1, c_sub),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_diag)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Evolución de las Decisiones Arquitectónicas (ADRs de EP1 y Patrones de EP2)", h2))
    adr_tbl = [
        [Paragraph("ADR / Patrón", th), Paragraph("Diseño planteado en EP1 / EP2", th), Paragraph("Materialización en EP3", th)],
        [
            Paragraph("<b>ADR-01 · Baja latencia</b>", td_bold),
            Paragraph("Evitar entrenamiento o cálculo pesado por petición; responder &lt; 200 ms con fallback.", td),
            Paragraph("Caché LRU en <code>load_model_hot()</code>, <code>torch.inference_mode()</code> y 1 hilo CPU (<b>p95 8,42 ms</b>).", td),
        ],
        [
            Paragraph("<b>ADR-02 · PyTorch</b>", td_bold),
            Paragraph("Seleccionar PyTorch sobre TensorFlow como framework del modelo híbrido.", td),
            Paragraph("<code>HybridRecommenderNet</code> único en <code>recsys_core/model.py</code> (API, worker, UI y SageMaker).", td),
        ],
        [
            Paragraph("<b>ADR-03 · Contenedores</b>", td_bold),
            Paragraph("Despliegue en contenedores (ECS Fargate en EP2) sin complejidad de Kubernetes.", td),
            Paragraph("<code>Dockerfile</code> slim + <code>docker-compose.yml</code> (RabbitMQ, API 2 workers, 2 workers MQ, Streamlit).", td),
        ],
        [
            Paragraph("<b>Patrón Event-Driven</b>", td_bold),
            Paragraph("Desacoplar webhooks/eventos mediante cola con reintentos y recuperación.", td),
            Paragraph("<code>RabbitMQClient</code> persistente + cola durable + <code>basic_ack/nack</code> + guía de paso a Kafka.", td),
        ],
    ]
    t_adr = Table(adr_tbl, colWidths=[95, 195, 214])
    t_adr.setStyle(std_tbl_style(alt_rows=[1, 3]))
    story.append(t_adr)

    # =========================================================================
    # PÁGINA 4: MODELO DE IA, INTERPRETABILIDAD Y PRESCRIPCIÓN (IE1, IE2, IE3)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("3. Modelo de IA, interpretabilidad y toma de decisiones (IE1, IE2, IE3)", h1))
    story.append(Paragraph(
        "El modelo implementado en <code>recsys_core/model.py</code> unifica en una sola fuente de verdad la red neuronal que antes "
        "estaba duplicada entre API, worker y UI. Evalúa 5 señales de usuario y producto para predecir <code>P(compra)</code> en tiempo real.",
        body,
    ))

    story.append(Paragraph("Especificación técnica del modelo PyTorch y endpoints de servicio", h2))
    model_tbl = [
        [Paragraph("Dimensión", th), Paragraph("Especificación implementada", th), Paragraph("Aporte operativo y empresarial", th)],
        [
            Paragraph("<b>Tipo y Topología</b>", td_bold),
            Paragraph("MLP Feed-Forward: <code>Linear(5→32)+ReLU+Dropout(0.2) → Linear(32→16)+ReLU → Linear(16→1)+Sigmoid</code>", td),
            Paragraph("737 parámetros entrenables; inferencia por lotes vectorizada en &lt; 0,3 ms.", td),
        ],
        [
            Paragraph("<b>Features (5)</b>", td_bold),
            Paragraph("<code>user_category_affinity</code>, <code>past_views_product</code>, <code>past_cart_adds</code>, <code>product_popularity</code>, <code>price_ratio_user_avg</code>", td),
            Paragraph("En <i>cold-start</i> (<code>USR-9999</code>) asigna afinidad neutra 0,35 y vistas/carrito=0 sin fallar.", td),
        ],
        [
            Paragraph("<b>Entrenamiento</b>", td_bold),
            Paragraph("SageMaker: <code>batch=64, epochs=25, lr=0.001</code> · Local: <code>Adam, batch=32, epochs=30, lr=0.01</code>", td),
            Paragraph("Hot-reload por <code>mtime</code> entre procesos; huella base <code>f7d504e4f588</code> (4.871 B).", td),
        ],
        [
            Paragraph("<b>Endpoints Modelo</b>", td_bold),
            Paragraph("<code>POST /v1/recommend</code>, <code>POST /v1/prescribe</code>, <code>GET /model/info</code>, <code>POST /model/train</code>, <code>POST /model/reset</code>", td),
            Paragraph("Consumo REST estándar + laboratorio interactivo para reentrenar en caliente.", td),
        ],
    ]
    t_mod = Table(model_tbl, colWidths=[85, 225, 194])
    t_mod.setStyle(std_tbl_style(alt_rows=[1, 3]))
    story.append(t_mod)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Interpretabilidad real (XAI) del artefacto base f7d504e4f588", h2))
    feat_tbl = [
        [Paragraph("Feature", th), Paragraph("Peso real", th), Paragraph("Significado en el negocio (Caso 1 Shopify)", th)],
        [Paragraph("<b>user_category_affinity</b>", td_bold), Paragraph("<b>30,33%</b>", td_bold), Paragraph("Afinidad del usuario con la categoría del producto (factor dominante de pertinencia).", td)],
        [Paragraph("<b>past_cart_adds</b>", td_bold), Paragraph("<b>27,57%</b>", td_bold), Paragraph("Adiciones previas al carrito (señal más fuerte de intención inmediata de compra).", td)],
        [Paragraph("<b>product_popularity</b>", td_bold), Paragraph("<b>16,44%</b>", td_bold), Paragraph("Popularidad global del ítem en catálogo (respalda recomendaciones en arranque en frío).", td)],
        [Paragraph("<b>price_ratio_user_avg</b>", td_bold), Paragraph("<b>14,56%</b>", td_bold), Paragraph("Razón precio del SKU / ticket promedio del cliente (elasticidad al precio).", td)],
        [Paragraph("<b>past_views_product</b>", td_bold), Paragraph("<b>11,10%</b>", td_bold), Paragraph("Visualizaciones recientes del SKU en la sesión (interés exploratorio).", td)],
    ]
    t_feat = Table(feat_tbl, colWidths=[125, 65, 314])
    t_feat.setStyle(std_tbl_style(alt_rows=[1, 3, 5]))
    story.append(t_feat)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Capa prescriptiva (recsys_core/prescriptive.py) y Dashboard Ejecutivo", h2))
    presc_tbl = [
        [Paragraph("Acción (Prioridad)", th), Paragraph("Condición de activación", th), Paragraph("Desc. / Lift", th), Paragraph("Decisión comercial automatizada", th)],
        [Paragraph("<b>CIERRE_ASISTIDO</b> (5)", td_bold), Paragraph("<code>cart &gt; 0</code> y <code>P ≥ 0,45</code>", td), Paragraph("0% / +18%", td), Paragraph("Refuerza stock, envío y garantía sin erosionar margen.", td)],
        [Paragraph("<b>BUNDLE</b> (4)", td_bold), Paragraph("<code>P ≥ 0,65</code> (sin carrito)", td), Paragraph("5% / +22%", td), Paragraph("Propone producto complementario (<code>BUNDLE_MAP</code>) para subir ticket.", td)],
        [Paragraph("<b>DESCUENTO</b> (3)", td_bold), Paragraph("<code>0,45 ≤ P &lt; 0,65</code>", td), Paragraph("10% / +15%", td), Paragraph("Cupón acotado por tiempo limitado o envío gratis.", td)],
        [Paragraph("<b>RECOMPRA</b> (2)", td_bold), Paragraph("<code>P ≥ 0,30</code> o <code>views ≥ 2</code> o <code>aff ≥ 0,8</code>", td), Paragraph("0% / +9%", td), Paragraph("Activa recordatorio personalizado o recompra programada.", td)],
        [Paragraph("<b>NUTRIR</b> (1)", td_bold), Paragraph("<code>P &lt; 0,30</code> sin señal fuerte", td), Paragraph("0% / +4%", td), Paragraph("Muestra comparativas y prueba social antes de descontar.", td)],
    ]
    t_presc = Table(presc_tbl, colWidths=[112, 128, 68, 196])
    t_presc.setStyle(std_tbl_style(alt_rows=[1, 3, 5]))
    story.append(t_presc)
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "<b>Dashboard Ejecutivo (<code>/v1/dashboard</code>):</b> Simulación determinista alineada a la meta 1,5%→3,5% de EP1, "
        "proyectando un GMV de <b>$19.756.878 CLP</b>, <b>uplift de +57,82%</b> y embudo de 5 etapas monótono (<i>p-value &lt; 0,0001</i>).",
        body,
    ))

    # =========================================================================
    # PÁGINA 5: PLATAFORMA AIaaS (SAGEMAKER), DOCKERFILE E INFRAESTRUCTURA (IE4, IE5)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("4. Plataforma AIaaS, AWS SageMaker e infraestructura (IE4, IE5)", h1))
    story.append(Paragraph(
        "El módulo <code>aws/</code> implementa el ciclo cloud definido en EP1 y EP2: preparación de splits CSV (<code>prepare_data.py</code>), "
        "carga a Amazon S3 (<code>upload_data.py</code>), script de entrenamiento compatible con SageMaker Deep Learning Containers "
        "(<code>train_pytorch.py</code>), lanzamiento vía <code>boto3</code> (<code>launch_training.py</code>) y descarga del artefacto "
        "(<code>download_artifact.py</code>).",
        body,
    ))

    story.append(Paragraph("Ejecución real del Training Job en AWS SageMaker (JupyterLab)", h2))
    sm_tbl = [
        [Paragraph("Parámetro del Job en AWS", th), Paragraph("Valor real ejecutado (CloudWatch / JupyterLab)", th)],
        [Paragraph("<b>Job Name y Estado</b>", td_bold), Paragraph("<code>pytorch-training-2026-11-25-16-00-48-410</code> · Estado: <b>Completed</b> (16:00:48 → 16:04:39)", td)],
        [Paragraph("<b>Instancia y Contenedor</b>", td_bold), Paragraph("<code>ml.m5.large</code> (2 vCPUs, 0 GPUs, <code>algo-1</code>) · <code>sagemaker_pytorch_container</code> (Python 3.10)", td)],
        [Paragraph("<b>S3 y Canales de Entrada</b>", td_bold), Paragraph("<code>s3://duoc-ity1102-grupo7-recsys/.../sourcedir.tar.gz</code> · <code>/opt/ml/input/data/{train,test}</code>", td)],
        [Paragraph("<b>Comando e Hiperparámetros</b>", td_bold), Paragraph("<code>/opt/conda/bin/python3.10 train_pytorch.py --batch-size 64 --epochs 25 --lr 0.001</code>", td)],
        [Paragraph("<b>Métricas Reportadas</b>", td_bold), Paragraph("<b>Accuracy: 0.9177 (91,77%) | Precision: 0.8677 (86,77%) | Recall: 0.9377 (93,77%) | F1: 0.9013 (90,13%)</b>", td_bold)],
    ]
    t_sm = Table(sm_tbl, colWidths=[140, 364])
    t_sm.setStyle(std_tbl_style(alt_rows=[1, 3], highlight_rows=[5]))
    story.append(t_sm)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Resolución ante política VocLabPolicy3 (AWS Academy) y adaptador AIaaS", h2))
    callout_data = [
        [Paragraph(
            "<b>De diseño EP2 a restricción real en AWS Academy:</b> En EP2 se diseñó inferencia administrada continua; sin embargo, "
            "en AWS Academy Learner Lab la política <code>VocLabPolicy3</code> restringe <code>sagemaker:CreateEndpoint</code> para evitar "
            "cargos permanentes. <b>Solución implementada:</b> se ejecuta el entrenamiento elástico en <b>SageMaker Training Jobs</b> y se "
            "descarga <code>model.tar.gz</code> para servirlo en contenedores Docker con FastAPI. Asimismo, <code>recsys_core/aiaas.py</code> "
            "(<code>/v1/aiaas/status</code>) provee invocación remota opt-in con <b>fallback local obligatorio</b> y timeout de 1,5 s.",
            callout_txt,
        )]
    ]
    t_callout = Table(callout_data, colWidths=[504])
    t_callout.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), c_box_bg),
        ("BOX", (0, 0), (-1, -1), 1, c_box_border),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_callout)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Infraestructura mínima operativa y contenedorización (EP2 → Dockerfile real EP3)", h2))
    story.append(Paragraph(
        "El <code>Dockerfile</code> implementado materializa las buenas prácticas propuestas en EP2: imagen base <code>python:3.12-slim</code>, "
        "variables <code>PYTHONDONTWRITEBYTECODE=1</code> y <code>PYTHONUNBUFFERED=1</code>, instalación del wheel CPU de PyTorch (evita ~2 GB CUDA), "
        "ejecución con usuario sin privilegios <code>appuser</code> y puertos expuestos <code>8000</code> (API) y <code>8501</code> (UI). "
        "<code>docker-compose.yml</code> orquesta <b>4 servicios</b>: <code>rabbitmq:3-management</code> (healthcheck AMQP), <code>api</code> "
        "(Uvicorn <code>--workers 2</code>), <code>worker-1</code> / <code>worker-2</code> (consumidores paralelos) y <code>ui</code> (Streamlit), "
        "compartiendo el volumen <code>model_data:/app/model</code> con política <code>restart: unless-stopped</code>.",
        body,
    ))

    # =========================================================================
    # PÁGINA 6: INTEGRACIÓN DE SERVICIOS, SEGURIDAD Y CONTINUIDAD (IE7)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("5. Integración de servicios distribuidos, seguridad y continuidad (IE7)", h1))
    story.append(Paragraph(
        "La integración entre los componentes distribuidos consolida los flujos REST síncronos, el bus de mensajería asíncrono, "
        "los controles de seguridad planteados en EP2 y la estrategia de continuidad operacional (RPO/RTO/fallback).",
        body,
    ))

    story.append(Paragraph("APIs REST (OpenAPI / Swagger) y middleware RabbitMQ vs Kafka", h2))
    story.append(Paragraph(
        "• <b>Contratos REST versionados (<code>/docs</code>):</b> <code>/health</code>, <code>/recommend</code>, <code>/v1/recommend</code>, "
        "<code>/v1/prescribe</code>, <code>/v1/events</code>, <code>/v1/dashboard</code>, <code>/v1/bus/stats</code>, <code>/v1/aiaas/status</code>, "
        "<code>/model/info</code>, <code>/model/train</code>, <code>/metrics</code> y <code>/verify/hybrid</code>, validados con Pydantic v2.<br/>"
        "• <b>Bus RabbitMQ (<code>recsys_core/queue.py</code> + <code>worker.py</code>):</b> Conexión persistente thread-safe con reconexión, "
        "cola <code>recsys_events</code> con <code>durable=True</code>, mensajes con <code>delivery_mode=2</code>, <code>basic_qos(prefetch_count=1)</code>, "
        "<code>basic_ack</code> tras inferencia y <code>basic_nack(requeue=True)</code> ante error; heartbeat atómico en <code>worker_stats.json</code>.<br/>"
        "• <b>Evolución a Kafka (<code>docs/MIDDLEWARE_BUS.md</code>):</b> El contrato desacoplado permite migrar a Apache Kafka o AWS MSK para "
        "particionado por <code>user_id</code>, retención configurable y <i>event replay</i> cuando el tráfico supere los 25.000 eventos/s.",
        body,
    ))

    story.append(Paragraph("Diagrama de secuencia e interoperabilidad end-to-end", h2))
    seq_box = [
        [Paragraph("<b>DIAGRAMA DE SECUENCIA: FLUJO SÍNCRONO, ASÍNCRONO Y VERIFICACIÓN HÍBRIDA</b>", callout_title)],
        [Paragraph(
            "<font face='Courier' size='6.8'>"
            "UI Streamlit (:8501)         FastAPI (:8014)              PyTorch Engine          RabbitMQ (:5672)        Worker (x2)<br/>"
            "  |  1. POST /v1/recommend        |                             |                       |                    |<br/>"
            "  |------------------------------&gt;| 2. Batch Tensor Inference   |                       |                    |<br/>"
            "  |                               |----------------------------&gt;|                       |                    |<br/>"
            "  |  3. 200 OK (Ranking+XAI &lt;9ms) |&lt;----------------------------|                       |                    |<br/>"
            "  |&lt;------------------------------|                             |                       |                    |<br/>"
            "  |  4. POST /v1/events (view)    |                             |                       |                    |<br/>"
            "  |------------------------------&gt;| 5. publish(delivery_mode=2) |                       |                    |<br/>"
            "  |  6. 200 OK ('queued')         |----------------------------------------------------&gt;| 7. Consume (QoS=1) |<br/>"
            "  |&lt;------------------------------|                             |                       |-------------------&gt;|<br/>"
            "                                                                |   8. Inferencia + ACK |&lt;-------------------| (worker_stats.json)"
            "</font>",
            td,
        )],
    ]
    t_seq = Table(seq_box, colWidths=[504])
    t_seq.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), c_alt_row),
        ("BOX", (0, 0), (-1, -1), 1, c_border),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_seq)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Controles de seguridad (EP2 → EP3) y continuidad operacional (RPO/RTO/Fallback)", h2))
    sec_tbl = [
        [Paragraph("Control / Escenario", th), Paragraph("Especificación de EP2 → Implementación y operación en EP3", th)],
        [Paragraph("<b>Autenticación y Red (TLS)</b>", td_bold), Paragraph("HMAC-SHA256 en webhooks Shopify, API Keys, terminación TLS 1.3 en ALB con ACM, WAF y AMQPS cifrado en RabbitMQ.", td)],
        [Paragraph("<b>Validación y Rate Limiting</b>", td_bold), Paragraph("Pydantic v2 rechaza payloads anómalos con HTTP <code>422</code>; control de ráfagas en ALB/WAF y timeouts de 1,5–3 s.", td)],
        [Paragraph("<b>Secretos y Mínimo Privilegio</b>", td_bold), Paragraph("Variables <code>.env</code> / AWS Secrets Manager, roles IAM separados (ingesta vs SageMaker) y ejecución en contenedor como <code>appuser</code>.", td)],
        [Paragraph("<b>Falla API / AIaaS / Worker</b>", td_bold), Paragraph("2 workers API + 2 workers MQ; si falla AIaaS opera fallback local; si cae API, Streamlit degrada a inferencia local.", td)],
        [Paragraph("<b>Rollback y RPO/RTO</b>", td_bold), Paragraph("<code>POST /model/reset</code> restaura <code>model.pth</code> sin reiniciar; versionado S3 y backup/PITR (RPO &lt; 24 h en EP2).", td)],
    ]
    t_sec = Table(sec_tbl, colWidths=[125, 379])
    t_sec.setStyle(std_tbl_style(alt_rows=[1, 3]))
    story.append(t_sec)

    # =========================================================================
    # PÁGINA 7: DIMENSIONAMIENTO, COSTOS (EP2 vs EP3) Y OPTIMIZACIÓN (IE4, IE6, IE11)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("6. Dimensionamiento, análisis de costos (EP2 → EP3) y optimización (IE4, IE6, IE11)", h1))
    story.append(Paragraph(
        "El Caso 1 definió en EP1 un límite comercial de <b>USD 3.000/mes</b>. En EP2 se estimó una arquitectura productiva completa "
        "en AWS de <b>USD 1.930/mes</b> (margen de USD 1.070). Al implementar EP3 bajo restricciones académicas y optimizar la inferencia en CPU, "
        "se contrastaron las alternativas reales de despliegue para 10 millones de invocaciones mensuales.",
        body,
    ))

    story.append(Paragraph("Comparativa de presupuestos y alternativas de despliegue en AWS", h2))
    cost_tbl = [
        [Paragraph("Escenario / Etapa", th), Paragraph("Componentes y configuración", th), Paragraph("Costo mensual est.", th), Paragraph("Evaluación técnica y financiera", th)],
        [
            Paragraph("<b>Presupuesto Caso 1 (EP1)</b>", td_bold),
            Paragraph("Tope comercial para 100k MAU y picos de 10k concurrentes.", td),
            Paragraph("Límite <b>$3.000 USD</b>", td),
            Paragraph("Restricción base de negocio para viabilidad del proyecto.", td),
        ],
        [
            Paragraph("<b>Arquitectura Cloud Full (EP2)</b>", td_bold),
            Paragraph("ECS Fargate (4 tareas, $420) + ALB/WAF ($180) + DynamoDB ($300) + SageMaker ($160) + API GW/SQS/Lambda ($150) + S3 ($100) + CloudWatch/X-Ray ($250) + Red/KMS ($220) + Margen ($150).", td),
            Paragraph("<b>$1.930 USD</b>", td),
            Paragraph("Cumple bajo $3.000 USD con $1.070 de margen para tráfico masivo Multi-AZ.", td),
        ],
        [
            Paragraph("<b>EP3 · SageMaker Endpoint</b>", td_bold),
            Paragraph("2 x <code>ml.m5.xlarge</code> Multi-AZ administrado 24/7.", td),
            Paragraph("~$334–$350 USD", td),
            Paragraph("Bloqueado por <code>VocLabPolicy3</code>; sobreaprovisionado para inferencia MLP.", td),
        ],
        [
            Paragraph("<b>EP3 · SageMaker Serverless</b>", td_bold),
            Paragraph("2048 MB RAM, facturación por milisegundo activo.", td),
            Paragraph("~$45–$60 USD", td),
            Paragraph("Escala a cero, pero introduce <i>cold-start</i> de 2–4 s (viola SLO &lt; 200 ms).", td),
        ],
        [
            Paragraph("<b>EP3 · Contenedor EC2/ECS + Training Job (Adoptada)</b>", td_bold),
            Paragraph("1 x <code>t3.medium</code> (Docker FastAPI + RabbitMQ + UI) + ALB + SageMaker Training Job bajo demanda.", td),
            Paragraph("<b>~$35 USD / mes</b>", td_bold),
            Paragraph("<b>Óptima:</b> sin <i>cold-start</i>, <b>p95 8,42 ms</b>, compatible con laboratorio (~90% ahorro vs Endpoint).", td),
        ],
    ]
    t_cost = Table(cost_tbl, colWidths=[115, 175, 76, 138])
    t_cost.setStyle(std_tbl_style(alt_rows=[1, 3], highlight_rows=[5]))
    story.append(t_cost)
    story.append(Spacer(1, 6))

    story.append(Paragraph("Estrategia de escalabilidad y oportunidades de optimización continua (IE11)", h2))
    story.append(Paragraph(
        "• <b>Escalabilidad horizontal (EP2 → EP3):</b> La API escala agregando réplicas detrás del ALB (métrica objetivo CPU 60–65% o latencia &lt; 20 ms) "
        "y los consumidores RabbitMQ escalan según profundidad de cola (<code>/queue/stats</code> o KEDA) manteniendo <code>prefetch_count=1</code>.<br/>"
        "• <b>Optimización 1 — Cuantización INT8 y ONNX Runtime:</b> Exportar <code>HybridRecommenderNet</code> a ONNX y aplicar cuantización post-entrenamiento "
        "para reducir el tamaño de <code>model.pth</code> (4,8 KB → ~1,2 KB) y acelerar inferencia por debajo de 0,1 ms.<br/>"
        "• <b>Optimización 2 — Migración a Apache Kafka / AWS MSK:</b> Habilitar retención persistente y replay de eventos históricos para reentrenamiento continuo.<br/>"
        "• <b>Optimización 3 — Feature Store y Trazas Distribuidas:</b> Centralizar afinidades en tiempo real con Redis/DynamoDB (Feature Store) e "
        "instrumentar OpenTelemetry hacia AWS X-Ray para trazabilidad completa por <code>event_id</code>.",
        body,
    ))

    # =========================================================================
    # PÁGINA 8: TESTING, PLAN DE VALIDACIÓN EP2 Y SUITE QA 10 PASOS (IE10)
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("7. Testing, cumplimiento del plan EP2 y suite de 10 pasos (IE10)", h1))
    story.append(Paragraph(
        "El plan mínimo de validación pre-producción definido en <b>EP2</b> (carga, resiliencia, eventos, seguridad y recuperación) "
        "se automatizó en tres capas ejecutables: pruebas unitarias (<code>tests/test_core.py</code>), pruebas de carga "
        "(<code>tests/latency_check.py</code> y <code>tests/locustfile.py</code>) y la suite de <b>10 pasos de QA</b> (<code>tests/qa_10_steps.py</code>).",
        body,
    ))

    story.append(Paragraph("Resultados ejecutados de la suite QA de 10 pasos (10/10 PASS en 0,46 s · 2026-11-30)", h2))
    qa_tbl = [
        [Paragraph("#", th), Paragraph("Caso de prueba", th), Paragraph("Evidencia verificada en ejecución real (reports/qa_10_steps.md)", th), Paragraph("Estado", th), Paragraph("Tiempo", th)],
        [Paragraph("01", td), Paragraph("<b>Artefacto y Topología</b>", td_bold), Paragraph("<code>model.pth</code> (4.871 B), 737 params, capas <code>[[32,5],[16,32],[1,16]]</code>, huella <code>f7d504e4f588</code>", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("31,3 ms", td)],
        [Paragraph("02", td), Paragraph("<b>Contrato Features</b>", td_bold), Paragraph("6 candidatos de catálogo, 5 features acotadas, <i>cold-start</i> <code>USR-9999</code> OK (HTTP 200)", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("29,3 ms", td)],
        [Paragraph("03", td), Paragraph("<b>SLO de Latencia</b>", td_bold), Paragraph("300 req / 12 hilos · p95 cliente <b>8,42 ms</b> · p50 5,52 ms · <b>1.989,73 RPS</b> · 0 errores", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("163,6 ms", td)],
        [Paragraph("04", td), Paragraph("<b>API v1 Recommend</b>", td_bold), Paragraph("Ranking descendente estricto · SKU-001 top P=0,9965 · inferencia 0,281 ms", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("1,4 ms", td)],
        [Paragraph("05", td), Paragraph("<b>Validación Pydantic</b>", td_bold), Paragraph("Payloads inválidos (vacío, afinidad 1.5, threshold 1.5) rechazados con <code>[422, 422, 422]</code>", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("5,8 ms", td)],
        [Paragraph("06", td), Paragraph("<b>Capa Prescriptiva</b>", td_bold), Paragraph("Reglas deterministas: <code>SKU-001=CIERRE_ASISTIDO</code>, <code>SKU-006=NUTRIR</code>", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("1,5 ms", td)],
        [Paragraph("07", td), Paragraph("<b>Bus RabbitMQ &amp; ACK</b>", td_bold), Paragraph("2 consumidores activos · evento <code>qa-d6ff557f53</code> encolado y procesado (0→1, confirmado=True)", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("219,4 ms", td)],
        [Paragraph("08", td), Paragraph("<b>Verificación Híbrida</b>", td_bold), Paragraph("<code>/verify/hybrid</code> retorna <code>hybrid_ok=True</code> con los 8 checks en verde", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("2,2 ms", td)],
        [Paragraph("09", td), Paragraph("<b>AIaaS Fallback</b>", td_bold), Paragraph("Modo <code>local-fallback</code> y fuente <code>local-fallback</code> activos sin degradación de servicio", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("2,5 ms", td)],
        [Paragraph("10", td), Paragraph("<b>Dashboard Determinista</b>", td_bold), Paragraph("GMV <b>$19.756.878</b> · uplift <b>57,82%</b> · p-value &lt; 0,0001 · embudo monótono · determinista=True", td), Paragraph("<font color='#16A34A'><b>PASS</b></font>", td), Paragraph("7,8 ms", td)],
    ]
    t_qa10 = Table(qa_tbl, colWidths=[18, 98, 286, 44, 58])
    t_qa10.setStyle(std_tbl_style(alt_rows=[1, 3, 5, 7, 9]))
    story.append(t_qa10)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Pruebas unitarias (tests/test_core.py) y trazabilidad con el plan de validación EP2", h2))
    story.append(Paragraph(
        "• <b>Pruebas unitarias (<code>pytest tests/test_core.py</code>):</b> <b>8/8 PASS en 1,89 s</b> (integridad de catálogo, vector de 5 features, "
        "<i>cold-start</i> neutro 0,35, inferencia por lotes, suma unitaria de importancias, invariancia SHA-256 y telemetría atómica concurrente).<br/>"
        "• <b>Cobertura del plan EP2:</b> <i>Carga</i> (cubierta en Paso 3 + Locust), <i>Resiliencia</i> (Paso 9 + degradación local UI), "
        "<i>Eventos</i> (Paso 7 + ACK/NACK), <i>Seguridad</i> (Paso 5 validación 422 + secretos fuera de imagen) y <i>Recuperación</i> (<code>POST /model/reset</code>).",
        body,
    ))

    # =========================================================================
    # PÁGINA 9: PRUEBAS DE CARGA, MÉTRICAS ML Y MATRIZ FINAL DE CUMPLIMIENTO
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("8. Pruebas de carga, métricas del modelo y matriz de cumplimiento (IE10)", h1))

    story.append(Paragraph("Pruebas de rendimiento y carga concurrente (latency_check.py y Locust)", h2))
    perf_tbl = [
        [Paragraph("Métrica de rendimiento", th), Paragraph("Medición real observada", th), Paragraph("SLO objetivo (EP1–EP3)", th), Paragraph("Evaluación", th)],
        [Paragraph("<b>Throughput (RPS)</b>", td_bold), Paragraph("<b>1.674,3 – 1.989,7 RPS</b>", td), Paragraph("&gt; 500 RPS en ráfaga concurrente", td), Paragraph("<font color='#16A34A'><b>SUPERADO</b></font>", td)],
        [Paragraph("<b>Latencia p50 (Mediana)</b>", td_bold), Paragraph("<b>5,52 – 6,86 ms</b>", td), Paragraph("&lt; 50 ms para navegación fluida", td), Paragraph("<font color='#16A34A'><b>CUMPLIDO</b></font>", td)],
        [Paragraph("<b>Latencia p95</b>", td_bold), Paragraph("<b>8,42 – 9,22 ms</b>", td_bold), Paragraph("<b>p95 &lt; 200 ms (SLO contractual)</b>", td_bold), Paragraph("<font color='#16A34A'><b>CUMPLIDO (95% holgura)</b></font>", td)],
        [Paragraph("<b>Latencia p99</b>", td_bold), Paragraph("<b>10,05 – 10,64 ms</b>", td), Paragraph("&lt; 200 ms (criterio P99 de EP2)", td), Paragraph("<font color='#16A34A'><b>CUMPLIDO</b></font>", td)],
        [Paragraph("<b>Tasa de errores</b>", td_bold), Paragraph("<b>0,00%</b> (0 fallos / 300 req)", td), Paragraph("0% errores HTTP 5xx bajo carga", td), Paragraph("<font color='#16A34A'><b>ÓPTIMO</b></font>", td)],
    ]
    t_perf = Table(perf_tbl, colWidths=[118, 122, 145, 119])
    t_perf.setStyle(std_tbl_style(alt_rows=[1, 3, 5]))
    story.append(t_perf)
    story.append(Spacer(1, 3))
    story.append(Paragraph(
        "El repositorio incluye <code>tests/locustfile.py</code> simulando usuarios concurrentes sobre <code>/v1/recommend</code>, "
        "<code>/v1/prescribe</code>, <code>/v1/events</code>, <code>/health</code> y <code>/metrics</code>.",
        body,
    ))

    story.append(Paragraph("Métricas de clasificación del modelo: AWS SageMaker vs validación local", h2))
    ml_tbl = [
        [Paragraph("Entorno de entrenamiento", th), Paragraph("Configuración / Hiperparámetros", th), Paragraph("Accuracy", th), Paragraph("Precision", th), Paragraph("Recall", th), Paragraph("F1-Score", th)],
        [
            Paragraph("<b>AWS SageMaker Training Job</b><br/>(<code>ml.m5.large</code> · JupyterLab)", td_bold),
            Paragraph("batch=64, epochs=25, lr=0.001", td),
            Paragraph("<b>91,77%</b>", td_bold),
            Paragraph("<b>86,77%</b>", td_bold),
            Paragraph("<b>93,77%</b>", td_bold),
            Paragraph("<b>90,13%</b>", td_bold),
        ],
        [
            Paragraph("<b>Validación Local Base</b><br/>(<code>aws/data/metrics.json</code> · 200 test)", td),
            Paragraph("Adam, batch=32, epochs=30, lr=0.01", td),
            Paragraph("73,00%", td),
            Paragraph("74,38%", td),
            Paragraph("90,15%", td),
            Paragraph("81,51%", td),
        ],
    ]
    t_ml = Table(ml_tbl, colWidths=[150, 130, 56, 56, 56, 56])
    t_ml.setStyle(std_tbl_style(highlight_rows=[1]))
    story.append(t_ml)
    story.append(Spacer(1, 4))

    story.append(Paragraph("Matriz resumida de cumplimiento de indicadores EP3 (IE1–IE10)", h2))
    mat_tbl = [
        [Paragraph("Indicador", th), Paragraph("Evidencia verificada en el proyecto y en este informe", th)],
        [Paragraph("<b>IE1 · IE2</b>", td_bold), Paragraph("Modelo PyTorch desplegado con endpoints <code>/v1/recommend</code> y <code>/v1/prescribe</code>, XAI real y capa prescriptiva.", td)],
        [Paragraph("<b>IE4 · IE5</b>", td_bold), Paragraph("Training Job en AWS SageMaker (<code>Accuracy 91,77%</code>), resolución <code>VocLabPolicy3</code>, costos ~$35/mes y stack operativo.", td)],
        [Paragraph("<b>IE7</b>", td_bold), Paragraph("APIs REST OpenAPI <code>/docs</code>, bus RabbitMQ durable con ACK/NACK, seguridad TLS/HMAC/Pydantic y <code>/verify/hybrid</code> 8/8.", td)],
        [Paragraph("<b>IE10</b>", td_bold), Paragraph("8/8 unitarias, 10/10 QA pasos, carga 1.674–1.989 RPS con p95 8,42 ms, Locust y roadmap de optimización.", td)],
    ]
    t_mat = Table(mat_tbl, colWidths=[72, 432])
    t_mat.setStyle(std_tbl_style(alt_rows=[1, 3]))
    story.append(t_mat)

    # =========================================================================
    # PÁGINA 10: APARTADO DE EVIDENCIAS (LOG SAGEMAKER + CAPTURAS) Y REFERENCIAS APA
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("9. Apartado de evidencias de ejecución y referencias (IE9, IE10)", h1))
    story.append(Paragraph(
        "Se consolidan las evidencias reales de entrenamiento en AWS SageMaker (JupyterLab) junto con las capturas del sistema operativo:",
        body,
    ))

    sagemaker_log_box = [
        [Paragraph("<b>EVIDENCIA REAL N.º 1: LOG DE ENTRENAMIENTO EN AWS SAGEMAKER (JUPYTERLAB)</b>", ev_title)],
        [Paragraph(
            "<font face='Courier' size='6.6'>"
            "2026-11-25 16:00:48 Starting - Starting the training job (pytorch-training-2026-11-25-16-00-48-410)<br/>"
            "2026-11-25 16:01:40 Downloading - Downloading input data (S3: duoc-ity1102-grupo7-recsys) | Instancia: ml.m5.large (2 vCPU)<br/>"
            "2026-11-25 16:04:06 Invoking script: /opt/conda/bin/python3.10 train_pytorch.py --batch-size 64 --epochs 25 --lr 0.001<br/>"
            "2026-11-25 16:04:22 Uploading - METRICAS_MODELO -&gt; Accuracy: 0.9177 | Precision: 0.8677 | Recall: 0.9377 | F1-Score: 0.9013<br/>"
            "2026-11-25 16:04:16 sagemaker-training-toolkit INFO Reporting training SUCCESS (exit code 0)<br/>"
            "2026-11-25 16:04:39 Completed - Training job completed"
            "</font>",
            td,
        )],
    ]
    t_sm_log = Table(sagemaker_log_box, colWidths=[504])
    t_sm_log.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0FDF4")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#86EFAC")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(t_sm_log)
    story.append(Spacer(1, 5))

    def make_ev_card(base_name, title_txt, desc_txt, place_txt, max_w=484, max_h=120, card_w=504):
        img_path = Path(f"{base_name}.png") if Path(f"{base_name}.png").exists() else (
            Path(f"{base_name}.jpg") if Path(f"{base_name}.jpg").exists() else None
        )
        if img_path:
            with PILImage.open(img_path) as pil_img:
                iw, ih = pil_img.size
            scale = min(max_w / max(iw, 1), max_h / max(ih, 1))
            img_flow = Image(str(img_path), width=iw * scale, height=ih * scale)
            img_flow.hAlign = "CENTER"
            content_row = [img_flow]
        else:
            content_row = [Paragraph(
                f"<b>{place_txt}</b><br/><font size='6.8' color='#64748B'>(Guarda '{base_name}.png' en la raíz del proyecto y re-ejecuta generate_ep3_pdf.py)</font>",
                ev_placeholder,
            )]
        ev_data = [
            [Paragraph(f"<b>{title_txt}</b>", ev_title)],
            [Paragraph(desc_txt, ev_desc)],
            [Spacer(1, 2)],
            content_row,
            [Spacer(1, 2)],
        ]
        tbl = Table(ev_data, colWidths=[card_w])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), c_evidence_bg),
            ("BOX", (0, 0), (-1, -1), 1, c_evidence_border),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("ALIGN", (0, 3), (0, 3), "CENTER"),
        ]))
        return tbl

    card_ev1 = make_ev_card(
        "evidencia1",
        "EVIDENCIA N.º 2: STREAMLIT STOREFRONT (:8501)",
        "Ranking en vivo, latencia, estado del pipeline y huella del modelo.",
        "[ CAPTURA: STREAMLIT :8501 ]",
        max_w=234, max_h=135, card_w=248,
    )
    card_ev2 = make_ev_card(
        "evidencia2",
        "EVIDENCIA N.º 3: SWAGGER UI &amp; APIs REST (:8014)",
        "Documentación OpenAPI /docs: /recommend, /v1/prescribe y /verify/hybrid.",
        "[ CAPTURA: SWAGGER :8014/DOCS ]",
        max_w=234, max_h=135, card_w=248,
    )
    row_2col = Table([[card_ev1, "", card_ev2]], colWidths=[248, 8, 248])
    row_2col.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(row_2col)
    story.append(Spacer(1, 5))

    card_ev3 = make_ev_card(
        "evidencia3",
        "EVIDENCIA N.º 4: CONSOLA RABBITMQ Y SUITE AUTOMATIZADA QA 10 PASOS",
        "Captura de RabbitMQ Management (<code>http://localhost:15672</code>, cola <code>recsys_events</code> y 2 consumidores) o terminal con <code>10/10 PASS</code>.",
        "[ ESPACIO PARA CAPTURA: RABBITMQ :15672 O TERMINAL QA 10/10 PASS ]",
        max_w=484, max_h=115, card_w=504,
    )
    story.append(card_ev3)
    story.append(Spacer(1, 5))

    story.append(Paragraph("Referencias (formato APA 7)", h2))
    apa_list = [
        "Amazon Web Services. (2025). <i>Amazon SageMaker Developer Guide: Model training and deployment</i>. AWS Documentation. https://docs.aws.amazon.com/sagemaker/",
        "Amazon Web Services. (s. f.). <i>REL13: How do you plan for disaster recovery (DR)? AWS Well-Architected Framework</i>. https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-13.html",
        "Brown, S. (s. f.). <i>The C4 model for visualising software architecture</i>. https://c4model.com/",
        "Paszke, A., Gross, S., Massa, F., Lerer, A., Bradbury, J., Chanan, G., ... &amp; Chintala, S. (2019). PyTorch: An imperative style, high-performance deep learning library. <i>Advances in Neural Information Processing Systems</i>, 32, 8024–8035.",
        "Shopify. (s. f.). <i>Verify webhook deliveries &amp; GraphQL Admin API</i>. Shopify Developer Documentation. https://shopify.dev/docs/apps/build/webhooks/verify-deliveries",
    ]
    for r in apa_list:
        story.append(Paragraph(f"• {r}", bullet))

    doc.build(story, canvasmaker=EP3NumberedCanvas)
    print(f"[OK] Reporte oficial EP3 integrado generado exitosamente: {filename}")


if __name__ == "__main__":
    out_pdf = "EP3_Equipo4_Garay_Retamales_Gallardo.pdf"
    if len(sys.argv) > 1:
        out_pdf = sys.argv[1]
    build_ep3_pdf(out_pdf)

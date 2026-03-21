"""
Gera PDF do Guia Viral de Produção (dados do SyncEngine + Estratégia de Thumbnail).
Layout minimalista: P&B para impressão (default) ou Dark Mode style para tela.
Inclui seção final com Estratégia de Thumbnail (Prompt + Texto de Impacto) para não esquecer da capa.

Cada célula da tabela é um Paragraph explícito para preservar a ordem do texto na extração
(cópia/leitura do PDF), evitando que Narração e B-Roll se misturem.
"""

import html
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


# Caracteres que a Helvetica padrão não renderiza (saem como quadrado preto) → substituir por ASCII
_UNSAFE_FOR_PDF = str.maketrans(
    {
        "\u2010": "-",   # HYPHEN
        "\u2011": "-",   # NON-BREAKING HYPHEN
        "\u2012": "-",   # FIGURE DASH
        "\u2013": "-",   # EN DASH –
        "\u2014": "-",   # EM DASH —
        "\u2015": "-",   # HORIZONTAL BAR
        "\u2212": "-",   # MINUS SIGN −
        "\u00ad": "-",   # SOFT HYPHEN
    }
)


def _pdf_safe(s: str) -> str:
    """Normaliza texto para evitar quadrados pretos no PDF (traços/hífens Unicode → ASCII)."""
    if not s:
        return ""
    return s.translate(_UNSAFE_FOR_PDF)


def _escape_para(s: str) -> str:
    """Escapa texto para uso dentro de Paragraph (evita que <>& quebrem o XML)."""
    if not s:
        return ""
    return html.escape(_pdf_safe(s), quote=True)


# Placeholder para campo vazio: hífen ASCII para evitar quadrado preto (em dash não renderiza em algumas fontes)
_EMPTY = "-"


def _wrap(text: str, max_chars: int = 80) -> str:
    if not text or len(text) <= max_chars:
        return text or _EMPTY
    parts = []
    current = ""
    for word in text.split():
        if len(current) + len(word) + 1 > max_chars and current:
            parts.append(current)
            current = word
        else:
            current = f"{current} {word}".strip() if current else word
    if current:
        parts.append(current)
    return "\n".join(parts)


def build_production_guide_pdf(
    sync_guide: list[dict[str, Any]],
    thumbnail_concept: str = "",
    thumbnail_text: str = "",
    title: str = "Guia Viral de Produção",
    subtitle: str = "The Game do Lançamento",
    dark_mode: bool = False,
) -> bytes:
    """
    Gera PDF profissional: tabela SyncEngine (Tempo | Narração | B-Roll) + seção Estratégia de Thumbnail.
    dark_mode=False: P&B minimalista para impressão. dark_mode=True: estilo escuro para tela.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    styles = getSampleStyleSheet()
    normal = styles["Normal"]

    if dark_mode:
        bg_header = colors.HexColor("#2d2d2d")
        bg_cell = colors.HexColor("#1a1a1a")
        text_primary = colors.HexColor("#e8e8e8")
        text_secondary = colors.HexColor("#b0b0b0")
        grid_color = colors.HexColor("#404040")
    else:
        bg_header = colors.HexColor("#e8e8e8")
        bg_cell = colors.white
        text_primary = colors.HexColor("#1a1a1a")
        text_secondary = colors.HexColor("#2d2d2d")
        grid_color = colors.HexColor("#cccccc")

    heading1 = ParagraphStyle(
        name="GuideHeading1",
        parent=styles["Heading1"],
        fontSize=16,
        spaceAfter=6,
        textColor=text_primary,
    )
    heading2 = ParagraphStyle(
        name="GuideHeading2",
        parent=styles["Heading2"],
        fontSize=12,
        spaceAfter=8,
        spaceBefore=14,
        textColor=text_primary,
    )
    body = ParagraphStyle(
        name="GuideBody",
        parent=normal,
        fontSize=9,
        leading=11,
        textColor=text_secondary,
    )

    story = []

    # Título e subtítulo (normalizados para evitar quadrado preto com traços Unicode)
    story.append(Paragraph(_escape_para(title), heading1))
    story.append(Paragraph(_escape_para(subtitle), body))
    story.append(Spacer(1, 0.8 * cm))

    # Estilo para células da tabela (uma Paragraph por célula = ordem correta na extração do PDF)
    cell_style = ParagraphStyle(
        name="GuideCell",
        parent=body,
        fontSize=8,
        leading=10,
        textColor=text_secondary,
        spaceBefore=0,
        spaceAfter=0,
    )
    header_style = ParagraphStyle(
        name="GuideHeader",
        parent=body,
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=text_primary,
        spaceBefore=0,
        spaceAfter=0,
    )

    # Tabela: Tempo | Narração | Descrição da cena | B-Roll (EN)
    if sync_guide:
        table_data = [
            [
                Paragraph(_escape_para("Tempo (est.)"), header_style),
                Paragraph(_escape_para("Narração (roteiro)"), header_style),
                Paragraph(_escape_para("Descrição da cena (PT)"), header_style),
                Paragraph(_escape_para("Prompt B-Roll (EN)"), header_style),
            ]
        ]
        for row in sync_guide:
            ts = (row.get("timestamp") or _EMPTY).strip()
            nar = _wrap((row.get("narration") or _EMPTY).strip(), 55)
            desc = _wrap((row.get("scene_description") or _EMPTY).strip(), 50)
            pr = _wrap((row.get("prompt") or _EMPTY).strip(), 48)
            table_data.append([
                Paragraph(_escape_para(ts), cell_style),
                Paragraph(_escape_para(nar).replace("\n", "<br/>"), cell_style),
                Paragraph(_escape_para(desc).replace("\n", "<br/>"), cell_style),
                Paragraph(_escape_para(pr).replace("\n", "<br/>"), cell_style),
            ])

        t = Table(table_data, colWidths=[2.6 * cm, 5.2 * cm, 4.8 * cm, 5.4 * cm])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), bg_header),
                    ("TEXTCOLOR", (0, 0), (-1, 0), text_primary),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                    ("TOPPADDING", (0, 0), (-1, 0), 8),
                    ("BACKGROUND", (0, 1), (-1, -1), bg_cell),
                    ("TEXTCOLOR", (0, 1), (-1, -1), text_secondary),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 1), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.5, grid_color),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 1 * cm))

    # Seção final: Estratégia de Thumbnail (para não esquecer da capa)
    story.append(Paragraph("Estratégia de Thumbnail", heading2))
    story.append(
        Paragraph(
            "<i>Use o prompt e o texto de impacto na capa do vídeo.</i>",
            body,
        )
    )
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("<b>Prompt (conceito visual):</b>", body))
    story.append(
        Paragraph(
            _escape_para(_wrap(thumbnail_concept or _EMPTY, 90)).replace("\n", "<br/>"),
            body,
        )
    )
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("<b>Texto de impacto (overlay):</b>", body))
    story.append(
        Paragraph(
            _escape_para(thumbnail_text or _EMPTY).replace("\n", "<br/>"),
            body,
        )
    )

    doc.build(story)
    return buffer.getvalue()

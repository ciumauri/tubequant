"""
Gera PDF do Guia Viral de Produção (dados do SyncEngine + Estratégia de Thumbnail).
Layout minimalista: P&B para impressão (default) ou Dark Mode para tela.

Cada célula da tabela é um Paragraph explícito para preservar a ordem na extração/cópia do PDF.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# --- Texto / segurança PDF ---

# Helvetica embutida não cobre vários traços Unicode → quadrados pretos
_UNSAFE_FOR_PDF = str.maketrans(
    {
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2015": "-",
        "\u2212": "-",
        "\u00ad": "-",
    }
)

_EMPTY = "-"

# --- Layout ---

_PAGE_MARGIN_CM = 1.5
_COL_WIDTHS_CM = (2.4, 5.2, 4.8, 5.2)
_WRAP_NARRATION = 55
_WRAP_PROMPT = 48
_WRAP_THUMB_CONCEPT = 90


def _pdf_safe(s: str) -> str:
    if not s:
        return ""
    return s.translate(_UNSAFE_FOR_PDF)


def _escape_para(s: str) -> str:
    if not s:
        return ""
    return html.escape(_pdf_safe(s), quote=True)


def _nl_to_br(escaped: str) -> str:
    return escaped.replace("\n", "<br/>")


def _wrap_lines(text: str, max_chars: int) -> str:
    if not text or len(text) <= max_chars:
        return text or _EMPTY
    parts: list[str] = []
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


def _cell_flowable(text: str, style: ParagraphStyle, *, wrap_at: int | None = None) -> Paragraph:
    stripped = (text or "").strip()
    if wrap_at is not None:
        raw = _wrap_lines(stripped, wrap_at)
    else:
        raw = stripped or _EMPTY
    return Paragraph(_nl_to_br(_escape_para(raw)), style)


# --- Tema visual ---


@dataclass(frozen=True, slots=True)
class _PdfTheme:
    bg_header: colors.Color
    bg_cell: colors.Color
    text_primary: colors.Color
    text_secondary: colors.Color
    grid: colors.Color


def _theme(dark_mode: bool) -> _PdfTheme:
    if dark_mode:
        return _PdfTheme(
            bg_header=colors.HexColor("#2d2d2d"),
            bg_cell=colors.HexColor("#1a1a1a"),
            text_primary=colors.HexColor("#e8e8e8"),
            text_secondary=colors.HexColor("#b0b0b0"),
            grid=colors.HexColor("#404040"),
        )
    return _PdfTheme(
        bg_header=colors.HexColor("#e8e8e8"),
        bg_cell=colors.white,
        text_primary=colors.HexColor("#1a1a1a"),
        text_secondary=colors.HexColor("#2d2d2d"),
        grid=colors.HexColor("#cccccc"),
    )


@dataclass(slots=True)
class _GuideParagraphStyles:
    heading1: ParagraphStyle
    heading2: ParagraphStyle
    body: ParagraphStyle
    cell: ParagraphStyle
    header_cell: ParagraphStyle


def _build_paragraph_styles(base_styles: Any, theme: _PdfTheme) -> _GuideParagraphStyles:
    normal = base_styles["Normal"]
    return _GuideParagraphStyles(
        heading1=ParagraphStyle(
            name="GuideHeading1",
            parent=base_styles["Heading1"],
            fontSize=16,
            spaceAfter=6,
            textColor=theme.text_primary,
        ),
        heading2=ParagraphStyle(
            name="GuideHeading2",
            parent=base_styles["Heading2"],
            fontSize=12,
            spaceAfter=8,
            spaceBefore=14,
            textColor=theme.text_primary,
        ),
        body=ParagraphStyle(
            name="GuideBody",
            parent=normal,
            fontSize=9,
            leading=11,
            textColor=theme.text_secondary,
        ),
        cell=ParagraphStyle(
            name="GuideCell",
            parent=normal,
            fontSize=8,
            leading=10,
            textColor=theme.text_secondary,
            spaceBefore=0,
            spaceAfter=0,
        ),
        header_cell=ParagraphStyle(
            name="GuideHeader",
            parent=normal,
            fontName="Helvetica-Bold",
            fontSize=9,
            textColor=theme.text_primary,
            spaceBefore=0,
            spaceAfter=0,
        ),
    )


def _sync_table_rows(
    sync_guide: list[dict[str, Any]],
    ps: _GuideParagraphStyles,
) -> list[list[Paragraph]]:
    header = [
        Paragraph(_escape_para("Tempo (est.)"), ps.header_cell),
        Paragraph(_escape_para("Narração (roteiro)"), ps.header_cell),
        Paragraph(_escape_para("Imagem (EN)"), ps.header_cell),
        Paragraph(_escape_para("Vídeo IA (EN)"), ps.header_cell),
    ]
    rows: list[list[Paragraph]] = [header]
    for row in sync_guide:
        ts = (row.get("timestamp") or _EMPTY).strip()
        nar = (row.get("narration") or _EMPTY).strip()
        pr = (row.get("prompt") or _EMPTY).strip()
        vpr = (row.get("video_prompt") or _EMPTY).strip()
        rows.append(
            [
                _cell_flowable(ts, ps.cell),
                _cell_flowable(nar, ps.cell, wrap_at=_WRAP_NARRATION),
                _cell_flowable(pr, ps.cell, wrap_at=_WRAP_PROMPT),
                _cell_flowable(vpr, ps.cell, wrap_at=_WRAP_PROMPT),
            ]
        )
    return rows


def _table_style(theme: _PdfTheme) -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), theme.bg_header),
            ("TEXTCOLOR", (0, 0), (-1, 0), theme.text_primary),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("BACKGROUND", (0, 1), (-1, -1), theme.bg_cell),
            ("TEXTCOLOR", (0, 1), (-1, -1), theme.text_secondary),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.5, theme.grid),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]
    )


def _append_thumbnail_section(
    story: list[Any],
    ps: _GuideParagraphStyles,
    *,
    thumbnail_concept: str,
    thumbnail_text: str,
) -> None:
    story.append(Paragraph("Estratégia de Thumbnail", ps.heading2))
    story.append(
        Paragraph("<i>Use o prompt e o texto de impacto na capa do vídeo.</i>", ps.body)
    )
    story.append(Spacer(1, 0.5 * cm))
    story.append(Paragraph("<b>Prompt (conceito visual):</b>", ps.body))
    concept = _wrap_lines((thumbnail_concept or "").strip(), _WRAP_THUMB_CONCEPT) or _EMPTY
    story.append(Paragraph(_nl_to_br(_escape_para(concept)), ps.body))
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("<b>Texto de impacto (overlay):</b>", ps.body))
    story.append(
        Paragraph(_nl_to_br(_escape_para((thumbnail_text or "").strip() or _EMPTY)), ps.body)
    )


def build_production_guide_pdf(
    sync_guide: list[dict[str, Any]],
    thumbnail_concept: str = "",
    thumbnail_text: str = "",
    title: str = "Guia Viral de Produção",
    subtitle: str = "The Game do Lançamento",
    dark_mode: bool = False,
) -> bytes:
    """
    Monta o PDF: tabela (timestamp, narration, prompt por linha de sync_guide) + bloco Thumbnail.

    Cada item de sync_guide deve expor chaves opcionais: ``timestamp``, ``narration``, ``prompt``.
    """
    buffer = BytesIO()
    m = _PAGE_MARGIN_CM * cm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=m,
        rightMargin=m,
        topMargin=m,
        bottomMargin=m,
        title=_pdf_safe(title) or "Guia Viral de Produção",
    )
    theme = _theme(dark_mode)
    sheet = getSampleStyleSheet()
    ps = _build_paragraph_styles(sheet, theme)

    story: list[Any] = []
    story.append(Paragraph(_escape_para(title), ps.heading1))
    story.append(Paragraph(_escape_para(subtitle), ps.body))
    story.append(Spacer(1, 0.8 * cm))
    story.append(
        Paragraph(
            _escape_para(
                "Ritmo de edição (recomendado): evite cadência idêntica em todas as cenas (ex.: sempre "
                "5s ou sempre 7s entre cortes), que tende a soar repetitiva. Prefira cortes em pausas "
                "naturais ou após pontuação forte (. ! ?), variando a duração entre takes. No plano "
                "visual, alterne tipo de movimento (corte seco, zoom lento, pan). O YouTube recompensa "
                "retenção e satisfação do espectador — ritmo orgânico costuma funcionar melhor do que "
                "um metrônomo visual constante."
            ),
            ps.body,
        )
    )
    story.append(Spacer(1, 0.5 * cm))

    if sync_guide:
        col_widths = [w * cm for w in _COL_WIDTHS_CM]
        data = _sync_table_rows(sync_guide, ps)
        tbl = Table(
            data,
            colWidths=col_widths,
            repeatRows=1,
        )
        tbl.setStyle(_table_style(theme))
        story.append(tbl)
        story.append(Spacer(1, 1 * cm))

    _append_thumbnail_section(
        story,
        ps,
        thumbnail_concept=thumbnail_concept,
        thumbnail_text=thumbnail_text,
    )

    doc.build(story)
    return buffer.getvalue()

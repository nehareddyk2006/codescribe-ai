import re
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
)


DARK = colors.HexColor("#263126")
GREEN = colors.HexColor("#536B45")
TEXT = colors.HexColor("#343A34")
MUTED = colors.HexColor("#737B70")
CODE_BG = colors.HexColor("#F1F3EF")


def get_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReadmeTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=25,
        leading=31,
        textColor=DARK,
        alignment=TA_LEFT,
        spaceAfter=14,
    ))

    styles.add(ParagraphStyle(
        name="ReadmeH2",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=21,
        textColor=DARK,
        spaceBefore=16,
        spaceAfter=8,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="ReadmeH3",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=GREEN,
        spaceBefore=10,
        spaceAfter=5,
        keepWithNext=True,
    ))

    styles.add(ParagraphStyle(
        name="ReadmeBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=14,
        textColor=TEXT,
        spaceAfter=7,
        splitLongWords=1,
    ))

    styles.add(ParagraphStyle(
        name="ReadmeBullet",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        leftIndent=14,
        firstLineIndent=-9,
        textColor=TEXT,
        spaceAfter=4,
    ))

    styles.add(ParagraphStyle(
        name="ReadmeCode",
        parent=styles["Code"],
        fontName="Courier",
        fontSize=7.5,
        leading=10,
        textColor=DARK,
        backColor=CODE_BG,
        borderPadding=8,
        spaceBefore=5,
        spaceAfter=10,
        splitLongWords=1,
    ))

    return styles


def inline_markdown(text):
    """Convert a small, safe subset of Markdown to ReportLab markup."""

    text = escape(text)

    # Inline code
    text = re.sub(
        r"`([^`]+)`",
        r'<font name="Courier" color="#536B45">\1</font>',
        text,
    )

    # Bold
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)

    # Italic
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)

    # Links
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^ )]+)\)",
        r'<link href="\2" color="#536B45">\1</link>',
        text,
    )

    return text


def markdown_to_story(markdown, styles):
    story = []
    lines = markdown.replace("\r\n", "\n").split("\n")

    in_code = False
    code_lines = []
    paragraph_lines = []

    def flush_paragraph():
        if paragraph_lines:
            text = " ".join(line.strip() for line in paragraph_lines)
            story.append(Paragraph(inline_markdown(text), styles["ReadmeBody"]))
            paragraph_lines.clear()

    def flush_code():
        if code_lines:
            story.append(
                Preformatted(
                    "\n".join(code_lines),
                    styles["ReadmeCode"],
                    maxLineLength=95,
                )
            )
            code_lines.clear()

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("```") or stripped.startswith("~~~"):
            flush_paragraph()

            if in_code:
                flush_code()
                in_code = False
            else:
                in_code = True

            continue

        if in_code:
            code_lines.append(line)
            continue

        if not stripped:
            flush_paragraph()
            continue

        if stripped in ("---", "***", "___"):
            flush_paragraph()
            story.append(Spacer(1, 4))
            story.append(HRFlowable(
                width="100%",
                thickness=0.6,
                color=colors.HexColor("#DDE2D9"),
            ))
            story.append(Spacer(1, 8))
            continue

        heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading:
            flush_paragraph()
            level = len(heading.group(1))
            style = (
                styles["ReadmeTitle"] if level == 1
                else styles["ReadmeH2"] if level == 2
                else styles["ReadmeH3"]
            )
            story.append(Paragraph(
                inline_markdown(heading.group(2)),
                style,
            ))
            continue

        bullet = re.match(r"^[-*+]\s+(.+)$", stripped)
        if bullet:
            flush_paragraph()
            story.append(Paragraph(
                "• " + inline_markdown(bullet.group(1)),
                styles["ReadmeBullet"],
            ))
            continue

        numbered = re.match(r"^\d+[.)]\s+(.+)$", stripped)
        if numbered:
            flush_paragraph()
            story.append(Paragraph(
                inline_markdown(stripped),
                styles["ReadmeBullet"],
            ))
            continue

        paragraph_lines.append(stripped)

    flush_paragraph()

    if in_code:
        flush_code()

    return story


def add_footer(canvas, document):
    canvas.saveState()
    page_width, _ = A4

    canvas.setStrokeColor(colors.HexColor("#DDE2D9"))
    canvas.line(18 * mm, 14 * mm, page_width - 18 * mm, 14 * mm)

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 9 * mm, "Generated with CodeScribe AI")
    canvas.drawRightString(
        page_width - 18 * mm,
        9 * mm,
        f"Page {document.page}",
    )

    canvas.restoreState()


def create_report(analysis):
    """Create a PDF from the exact README generated by the AI analyzer."""

    if not isinstance(analysis, dict):
        raise ValueError("Invalid analysis data")

    readme = analysis.get("documentation")

    if not isinstance(readme, str) or not readme.strip():
        raise ValueError("README documentation is missing")

    styles = get_styles()
    story = markdown_to_story(readme, styles)

    if not story:
        raise ValueError("README contains no renderable content")

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=22 * mm,
        title="Repository README",
        author="CodeScribe AI",
    )

    document.build(
        story,
        onFirstPage=add_footer,
        onLaterPages=add_footer,
    )

    pdf_bytes = buffer.getvalue()
    buffer.close()

    return pdf_bytes
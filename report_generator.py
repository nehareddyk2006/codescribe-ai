import json
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)


_CHARCOAL = colors.HexColor("#303A2C")
_GREEN = colors.HexColor("#56664A")
_PALE_GREEN = colors.HexColor("#F5F7F3")
_GRID = colors.HexColor("#DDE2D9")
_TEXT = colors.HexColor("#414641")
_MUTED = colors.HexColor("#777F75")


def _mapping(value):
    return value if isinstance(value, dict) else {}


def _display(value, default="Not reported"):
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list, tuple, set)):
        if not value:
            return default
        try:
            return json.dumps(value, ensure_ascii=True, sort_keys=True, default=str)
        except (TypeError, ValueError):
            return str(value)
    return str(value)


def _items(value):
    if value is None:
        return []
    if isinstance(value, dict):
        return [value]
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


def _collection_text(value):
    values = _items(value)
    return "\n".join(_display(item) for item in values) if values else "None reported"


def _symbol_text(value):
    if not isinstance(value, dict):
        return _display(value)

    name = value.get("name")
    if not name:
        return _display(value)

    details = [str(name)]
    if "parameters" in value:
        details[-1] += f"({', '.join(map(str, _items(value['parameters'])))})"
    if value.get("class"):
        details.append(f"class: {value['class']}")
    if value.get("line") is not None:
        details.append(f"line: {value['line']}")
    return " — ".join(details)


def _paragraph(value, style):
    text = escape(_display(value)).replace("\n", "<br/>")
    return Paragraph(text, style)


def _table(rows, widths, styles, header=True):
    header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["ReportBody"],
        fontName="Helvetica-Bold",
        textColor=colors.white,
        spaceAfter=0,
    )
    body_style = styles["ReportBody"]
    table_data = [
        [
            _paragraph(cell, header_style if header and row_index == 0 else body_style)
            for cell in row
        ]
        for row_index, row in enumerate(rows)
    ]
    table = LongTable(
        table_data,
        colWidths=widths,
        repeatRows=1 if header else 0,
        splitByRow=1,
        splitInRow=1,
        hAlign="LEFT",
    )
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), _CHARCOAL),
        ("BACKGROUND", (0, 1), (-1, -1), _PALE_GREEN),
        ("GRID", (0, 0), (-1, -1), 0.4, _GRID),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return table


def get_report_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=25,
        leading=32,
        textColor=colors.HexColor("#20251F"),
        alignment=TA_LEFT,
        spaceAfter=12,
    ))
    styles.add(ParagraphStyle(
        name="SectionHeading",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=21,
        textColor=_CHARCOAL,
        spaceBefore=14,
        spaceAfter=9,
        keepWithNext=True,
    ))
    styles.add(ParagraphStyle(
        name="SubHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=14,
        textColor=_GREEN,
        spaceBefore=8,
        spaceAfter=5,
        keepWithNext=True,
    ))
    styles.add(ParagraphStyle(
        name="ReportBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=_TEXT,
        spaceAfter=5,
        splitLongWords=1,
    ))
    styles.add(ParagraphStyle(
        name="SmallNote",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=_MUTED,
    ))
    return styles


def add_page_footer(canvas, document):
    canvas.saveState()
    page_width, _ = A4
    canvas.setStrokeColor(_GRID)
    canvas.setLineWidth(0.5)
    canvas.line(40, 32, page_width - 40, 32)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(_MUTED)
    canvas.drawString(40, 20, "CodeScribe AI | Repository Analysis")
    canvas.drawRightString(page_width - 40, 20, f"Page {document.page}")
    canvas.restoreState()


def _section(content, number, title, styles):
    content.append(Paragraph(f"{number:02d}. {escape(title)}", styles["SectionHeading"]))


def _metric_rows(metrics):
    return [["Metric", "Value"], *[[label, _display(value)] for label, value in metrics]]


def create_report(analysis):
    analysis = _mapping(analysis)
    repository = _mapping(analysis.get("repository"))
    file_analysis = _mapping(analysis.get("file_analysis"))
    architecture = _mapping(analysis.get("architecture"))
    code_structure = _mapping(analysis.get("code_structure"))
    styles = get_report_styles()
    content = []

    repo_name = (
        repository.get("full_name")
        or repository.get("name")
        or "Unknown Repository"
    )
    description = repository.get("description") or "No repository description available."
    languages = _mapping(file_analysis.get("languages"))
    dependencies = _items(file_analysis.get("dependencies"))
    entry_points = _items(architecture.get("entry_points"))
    analyzed_files = _items(code_structure.get("files"))

    # 01. Cover and Repository Profile
    content.extend([
        Spacer(1, 38),
        Paragraph("CodeScribe AI", styles["ReportTitle"]),
        Paragraph("REPOSITORY ANALYSIS REPORT", styles["SubHeading"]),
        Spacer(1, 14),
        Paragraph(f"Technical documentation for {escape(str(repo_name))}", styles["ReportBody"]),
        Paragraph(f"Generated on {datetime.now().strftime('%d %B %Y, %H:%M')}", styles["SmallNote"]),
        Spacer(1, 25),
    ])
    _section(content, 1, "Cover and Repository Profile", styles)
    content.append(_paragraph(description, styles["ReportBody"]))
    content.append(_table([
        ["Property", "Value"],
        ["Repository", repo_name],
        ["GitHub URL", repository.get("url")],
        ["Primary language", repository.get("language")],
        ["Default branch", repository.get("default_branch")],
        ["Stars", repository.get("stars")],
    ], [150, 365], styles))

    # 02. Executive Summary
    _section(content, 2, "Executive Summary", styles)
    summary = (
        f"The repository {repo_name} is identified as a "
        f"{_display(architecture.get('project_type'), 'undetermined')} project. "
        f"The endpoint reports {_display(file_analysis.get('retrieved_files'))} retrieved files "
        f"from {_display(file_analysis.get('total_entries'))} repository entries and "
        f"{_display(code_structure.get('total_files_analyzed'))} structurally analyzed files. "
        f"It reports {_display(code_structure.get('total_functions'))} functions and "
        f"{_display(architecture.get('dependency_count'), str(len(dependencies)))} dependencies."
    )
    content.append(_paragraph(summary, styles["ReportBody"]))

    # 03. Technology Stack
    _section(content, 3, "Technology Stack", styles)
    content.append(_table(
        _metric_rows([
            ("Repository primary language", repository.get("language")),
            *[(f"{name} source files", count) for name, count in languages.items()],
            ("Frameworks detected", _collection_text(architecture.get("frameworks"))),
        ]),
        [210, 305],
        styles,
    ))

    # 04. Architecture Overview
    _section(content, 4, "Architecture Overview", styles)
    content.append(_table(
        _metric_rows([
            ("Project type", architecture.get("project_type")),
            ("Frameworks", _collection_text(architecture.get("frameworks"))),
            ("Entry points", len(entry_points)),
        ]),
        [210, 305],
        styles,
    ))
    if entry_points:
        content.append(Paragraph("Detected entry points", styles["SubHeading"]))
        content.append(_table(
            [["Path", "Category", "Evidence"]] + [
                [
                    item.get("path", "Not reported") if isinstance(item, dict) else item,
                    item.get("category", "Not reported") if isinstance(item, dict) else "Not reported",
                    item.get("evidence", "Not reported") if isinstance(item, dict) else "",
                ]
                for item in entry_points
            ],
            [165, 105, 245],
            styles,
        ))

    # 05. Repository Metrics
    _section(content, 5, "Repository Metrics", styles)
    content.append(_table(_metric_rows([
        ("Total repository entries", file_analysis.get("total_entries")),
        ("Filtered files", file_analysis.get("filtered_files")),
        ("Retrieved files", file_analysis.get("retrieved_files")),
        ("Source files analyzed", file_analysis.get("source_files_analyzed")),
        ("Structurally analyzed files", code_structure.get("total_files_analyzed")),
        ("Tree truncated", file_analysis.get("tree_truncated")),
        ("Functions", code_structure.get("total_functions")),
        ("Classes", code_structure.get("total_classes")),
        ("Interfaces", code_structure.get("total_interfaces")),
    ]), [250, 265], styles))

    # 06. Dependency Analysis
    _section(content, 6, "Dependency Analysis", styles)
    content.append(_paragraph(
        f"Dependencies listed in the endpoint response: {len(dependencies)}. "
        f"Architecture detector count: {_display(architecture.get('dependency_count'))}.",
        styles["ReportBody"],
    ))
    if dependencies:
        content.append(_table(
            [["#", "Dependency"]] + [
                [str(index), _display(dependency)]
                for index, dependency in enumerate(dependencies, start=1)
            ],
            [45, 470],
            styles,
        ))
    else:
        content.append(_paragraph("No dependencies were reported.", styles["ReportBody"]))

    # 07. Code Structure
    _section(content, 7, "Code Structure", styles)
    content.append(_table(_metric_rows([
        ("Files analyzed", code_structure.get("total_files_analyzed")),
        ("Functions", code_structure.get("total_functions")),
        ("Classes", code_structure.get("total_classes")),
        ("Interfaces", code_structure.get("total_interfaces")),
    ]), [250, 265], styles))

    # 08. File-Level Analysis
    _section(content, 8, "File-Level Analysis", styles)
    if analyzed_files:
        file_rows = [["Path", "Detail", "Value"]]
        for file_info in analyzed_files:
            file_info = _mapping(file_info)
            path = file_info.get("path", "Unknown file")
            rows = [
                ("Language", file_info.get("language")),
                ("Functions", "\n".join(_symbol_text(item) for item in _items(file_info.get("functions"))) or "None reported"),
                ("Classes", "\n".join(_symbol_text(item) for item in _items(file_info.get("classes"))) or "None reported"),
                ("Interfaces", "\n".join(_symbol_text(item) for item in _items(file_info.get("interfaces"))) or "None reported"),
                ("Imports", _collection_text(file_info.get("imports"))),
                ("Parse status", file_info.get("parse_status")),
                ("Syntax errors", file_info.get("has_syntax_errors")),
                ("Syntax error details", _collection_text(file_info.get("parse_errors"))),
            ]
            file_rows.extend([[path, label, _display(value)] for label, value in rows])
        content.append(_table(file_rows, [185, 105, 225], styles))
    else:
        content.append(_paragraph(
            "The endpoint response contains no structurally analyzed file details.",
            styles["ReportBody"],
        ))

    # 09. Analysis Coverage
    _section(content, 9, "Analysis Coverage", styles)
    content.append(_table(_metric_rows([
        ("Repository entries", file_analysis.get("total_entries")),
        ("Files selected by filtering", file_analysis.get("filtered_files")),
        ("Files retrieved", file_analysis.get("retrieved_files")),
        ("Source files analyzed by file analysis", file_analysis.get("source_files_analyzed")),
        ("Files with structural parser details", code_structure.get("total_files_analyzed")),
        ("Repository tree truncated", file_analysis.get("tree_truncated")),
    ]), [300, 215], styles))
    content.append(_paragraph(
        "Coverage values above are reported directly by the /analyze response; "
        "they are not estimates of unreported files.",
        styles["SmallNote"],
    ))

    # 10. Technical Observations and Limitations
    _section(content, 10, "Technical Observations and Limitations", styles)
    statuses = {}
    for file_info in analyzed_files:
        status = _mapping(file_info).get("parse_status")
        if status is not None:
            statuses[str(status)] = statuses.get(str(status), 0) + 1
    if statuses:
        content.append(Paragraph("Parser status counts", styles["SubHeading"]))
        content.append(_table(_metric_rows(statuses.items()), [250, 265], styles))

    syntax_findings = []
    for file_info in analyzed_files:
        file_info = _mapping(file_info)
        parse_errors = _items(file_info.get("parse_errors"))
        if file_info.get("has_syntax_errors") is True or parse_errors:
            details = _collection_text(parse_errors)
            if details == "None reported":
                details = "Syntax errors flagged; no details supplied."
            syntax_findings.append([
                file_info.get("path", "Unknown file"),
                file_info.get("parse_status"),
                details,
            ])
    if syntax_findings:
        content.append(Paragraph("Syntax errors reported", styles["SubHeading"]))
        content.append(_table(
            [["Path", "Parse status", "Reported details"], *syntax_findings],
            [175, 90, 250],
            styles,
        ))

    manifest_errors = _items(architecture.get("manifest_errors"))
    if manifest_errors:
        content.append(Paragraph("Manifest errors reported", styles["SubHeading"]))
        content.append(_table(
            [["#", "Reported error"]] + [
                [str(index), _display(error)]
                for index, error in enumerate(manifest_errors, start=1)
            ],
            [45, 470],
            styles,
        ))
    if not statuses and not manifest_errors:
        content.append(_paragraph(
            "No parser or manifest errors are reported in the available analysis response.",
            styles["ReportBody"],
        ))

    if file_analysis.get("tree_truncated") is True:
        content.append(_paragraph(
            "The repository tree was reported as truncated; repository-wide coverage may therefore be incomplete.",
            styles["ReportBody"],
        ))
    if not any(key in file_analysis for key in ("total_entries", "filtered_files", "retrieved_files")):
        content.append(_paragraph(
            "Coverage metrics are unavailable because the response did not include repository file counts.",
            styles["ReportBody"],
        ))

    pdf_buffer = BytesIO()
    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=45,
        bottomMargin=45,
    )
    document.build(
        content,
        onFirstPage=add_page_footer,
        onLaterPages=add_page_footer,
    )
    pdf_bytes = pdf_buffer.getvalue()
    pdf_buffer.close()
    return pdf_bytes

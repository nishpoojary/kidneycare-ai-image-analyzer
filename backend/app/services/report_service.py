
import re
import html
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    PageTemplate,
    Frame,
    Paragraph,
    Spacer,
    Image,
    Table,
    TableStyle,
    PageBreak,
    HRFlowable
)
from reportlab.platypus.tableofcontents import TableOfContents


REPORT_DIR = Path("D:/KidneyCareAI/generated_reports/pdf")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = colors.HexColor("#123B50")
TEAL = colors.HexColor("#087E8B")
LIGHT_BLUE = colors.HexColor("#EAF3F7")
LIGHT_GREY = colors.HexColor("#F3F6F8")
DARK = colors.HexColor("#253746")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#D8E1E8")


def safe_text(value):
    return escape(str(value or "")).replace("\n", "<br/>")


def valid_source_url(url):
    if not isinstance(url, str):
        return False

    parsed = urlparse(url)

    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.netloc)
    )


class KidneyReportDocTemplate(BaseDocTemplate):

    def __init__(self, filename, **kwargs):
        super().__init__(filename, **kwargs)

        frame = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            id="normal",
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0
        )

        self.addPageTemplates([
            PageTemplate(
                id="main",
                frames=frame,
                onPage=self.draw_page
            )
        ])

    def draw_page(self, canvas, doc):
        if doc.page == 1:
            return

        canvas.saveState()

        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(
            doc.leftMargin,
            A4[1] - 12 * mm,
            A4[0] - doc.rightMargin,
            A4[1] - 12 * mm
        )

        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(NAVY)
        canvas.drawString(
            doc.leftMargin,
            A4[1] - 9 * mm,
            "KIDNEYCARE AI"
        )

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(
            A4[0] - doc.rightMargin,
            A4[1] - 9 * mm,
            "CT Analysis Research Report"
        )

        canvas.setStrokeColor(BORDER)
        canvas.line(
            doc.leftMargin,
            12 * mm,
            A4[0] - doc.rightMargin,
            12 * mm
        )

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(
            doc.leftMargin,
            8 * mm,
            "Educational and research use only"
        )

        canvas.drawRightString(
            A4[0] - doc.rightMargin,
            8 * mm,
            f"Page {doc.page}"
        )

        canvas.restoreState()

    def afterFlowable(self, flowable):
        if not isinstance(flowable, Paragraph):
            return

        style_name = flowable.style.name

        if style_name not in (
            "SectionHeading",
            "SubsectionHeading"
        ):
            return

        level = 0 if style_name == "SectionHeading" else 1
        heading_text = flowable.getPlainText()

        key = f"section-{self.page}-{len(heading_text)}-{id(flowable)}"

        self.canv.bookmarkPage(key)
        self.canv.addOutlineEntry(
            heading_text,
            key,
            level=level,
            closed=False
        )

        self.notify(
            "TOCEntry",
            (level, heading_text, self.page, key)
        )


def make_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="CoverTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=29,
        leading=35,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceAfter=12
    ))

    styles.add(ParagraphStyle(
        name="CoverSubtitle",
        parent=styles["Normal"],
        fontSize=12,
        leading=18,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceAfter=12
    ))

    styles.add(ParagraphStyle(
        name="SectionHeading",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=21,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=12,
        keepWithNext=True
    ))

    styles.add(ParagraphStyle(
        name="SubsectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=TEAL,
        spaceBefore=9,
        spaceAfter=6,
        keepWithNext=True
    ))

    styles.add(ParagraphStyle(
        name="BodyProfessional",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=14,
        textColor=DARK,
        spaceAfter=8
    ))

    styles.add(ParagraphStyle(
        name="SmallNote",
        parent=styles["BodyText"],
        fontSize=8,
        leading=12,
        textColor=MUTED,
        spaceAfter=6
    ))

    styles.add(ParagraphStyle(
        name="TOCLevelOne",
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=19,
        textColor=NAVY,
        leftIndent=0,
        firstLineIndent=0,
        spaceBefore=5
    ))

    styles.add(ParagraphStyle(
        name="TOCLevelTwo",
        fontName="Helvetica",
        fontSize=9,
        leading=16,
        textColor=MUTED,
        leftIndent=15,
        firstLineIndent=0
    ))

    styles.add(ParagraphStyle(
        name="TableCell",
        parent=styles["BodyText"],
        fontSize=8.5,
        leading=12,
        textColor=DARK
    ))

    styles.add(ParagraphStyle(
        name="TableHeader",
        parent=styles["TableCell"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=12,
        textColor=colors.white
    ))

    return styles


def make_table(rows, widths, header=True):
    table = Table(
        rows,
        colWidths=widths,
        repeatRows=1 if header else 0,
        hAlign="LEFT"
    )

    commands = [
        ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]

    if header:
        commands.extend([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ])

    if len(rows) > 1:
        commands.append(
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                colors.white,
                LIGHT_GREY
            ])
        )

    table.setStyle(TableStyle(commands))
    return table


def make_image_card(heading, image_path):
    elements = [
        Paragraph(
            f"<b>{safe_text(heading)}</b>",
            ParagraphStyle(
                "ImageCaption",
                fontName="Helvetica-Bold",
                fontSize=9,
                textColor=NAVY,
                alignment=TA_CENTER,
                spaceAfter=7
            )
        )
    ]

    if image_path and Path(image_path).is_file():
        img = Image(str(image_path))
        img._restrictSize(76 * mm, 65 * mm)
        elements.append(img)
    else:
        elements.append(Paragraph(
            "Image unavailable",
            ParagraphStyle(
                "MissingImage",
                fontSize=8,
                textColor=MUTED,
                alignment=TA_CENTER
            )
        ))

    return elements


def extract_patient_information(rag):
    """
    Extract concise, complete sentences from retrieved RAG passages.

    The function does not assign sentences to symptoms, diagnosis,
    or treatment headings because retrieved chunks may not contain
    the original source headings.
    """

    passages = rag.get("medical_information", [])

    if not isinstance(passages, list):
        return []

    selected_sentences = []
    seen = set()

    ignored_phrases = (
        "home health information",
        "english español",
        "additional languages",
        "skip to main content",
        "related conditions",
        "related diagnostic tests",
        "clinical trials",
        "share this page",
        "print this page",
        "download this page",
        "sign up for",
        "subscribe to",
        "government website",
        "official website",
        "menu",
        "navigation",
        "search the site",
        "last reviewed",
        "page last updated",
    )

    for item in passages:
        if not isinstance(item, dict):
            continue

        content = str(item.get("content", ""))

        content = html.unescape(content)
        content = content.replace("\u200b", " ")
        content = content.replace("\ufeff", " ")
        content = content.replace("\xa0", " ")
        content = re.sub(r"<[^>]+>", " ", content)
        content = re.sub(r"\s+", " ", content).strip()

        sentences = re.split(
            r"(?<=[.!?])\s+",
            content
        )

        for sentence in sentences:
            sentence = sentence.strip(" -•■\t\r\n")
            sentence = re.sub(r"\s+", " ", sentence).strip()

            if len(sentence) < 45 or len(sentence) > 280:
                continue

            if not sentence[0].isupper():
                continue

            if sentence[-1] not in ".!?":
                continue

            lower_sentence = sentence.lower()

            if any(
                phrase in lower_sentence
                for phrase in ignored_phrases
            ):
                continue

            if sentence in seen:
                continue

            seen.add(sentence)
            selected_sentences.append(sentence)

            if len(selected_sentences) >= 5:
                return selected_sentences

    return selected_sentences


def generate_pdf_report(data):
    report_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_path = REPORT_DIR / f"KidneyCare_Report_{report_id}.pdf"

    doc = KidneyReportDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=20 * mm,
        bottomMargin=19 * mm,
        title="KidneyCare AI CT Analysis Research Report",
        author="KidneyCare AI"
    )

    styles = make_styles()
    story = []

    prediction = data.get("prediction", "N/A")
    confidence = data.get("confidence", 0)
    probabilities = data.get("class_probabilities", {})
    rag = data.get("rag_information") or {}

    # COVER PAGE

    story.append(Spacer(1, 35 * mm))
    story.append(Paragraph(
        "KIDNEYCARE AI",
        styles["CoverTitle"]
    ))

    story.append(HRFlowable(
        width="45%",
        thickness=2,
        color=TEAL,
        hAlign="CENTER",
        spaceBefore=5,
        spaceAfter=18
    ))

    story.append(Paragraph(
        "CT Analysis Research Report",
        styles["CoverSubtitle"]
    ))

    story.append(Spacer(1, 18 * mm))

    cover_data = [
        ["REPORT ID", report_id],
        ["DATE", datetime.now().strftime("%d %B %Y")],
        ["PREDICTED CATEGORY", safe_text(prediction)],
        ["CLASSIFIER SCORE", safe_text(f"{confidence}%")]
    ]

    cover_table = Table(
        cover_data,
        colWidths=[55 * mm, 95 * mm],
        hAlign="CENTER"
    )

    cover_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_BLUE),
        ("BACKGROUND", (1, 0), (1, -1), colors.white),
        ("TEXTCOLOR", (0, 0), (-1, -1), DARK),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("PADDING", (0, 0), (-1, -1), 11),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
    ]))

    story.append(cover_table)
    story.append(Spacer(1, 25 * mm))

    story.append(Paragraph(
        "AI-generated research output with educational medical "
        "information and image-attention visualizations.",
        styles["CoverSubtitle"]
    ))

    story.append(Spacer(1, 35 * mm))

    story.append(Paragraph(
        "NOT A MEDICAL DIAGNOSIS",
        ParagraphStyle(
            "CoverWarning",
            fontName="Helvetica-Bold",
            fontSize=10,
            textColor=TEAL,
            alignment=TA_CENTER
        )
    ))

    # TABLE OF CONTENTS

    story.append(PageBreak())

    story.append(Paragraph(
        "Table of Contents",
        ParagraphStyle(
            "TOCTitle",
            parent=styles["SectionHeading"],
            spaceBefore=0
        )
    ))

    story.append(Paragraph(
        "Sections and page references",
        styles["SmallNote"]
    ))

    story.append(Spacer(1, 8))

    toc = TableOfContents()
    toc.levelStyles = [
        styles["TOCLevelOne"],
        styles["TOCLevelTwo"]
    ]

    # Suppress excessive dotted leaders.
    toc.dotsMinLevel = 99

    story.append(toc)

    # 1. EXECUTIVE SUMMARY

    story.append(PageBreak())

    story.append(Paragraph(
        "1. Executive Summary",
        styles["SectionHeading"]
    ))

    story.append(Paragraph(
        "This report presents the output of the KidneyCare AI "
        "classification model, its Grad-CAM attention visualizations, "
        "and related educational information retrieved from the "
        "medical knowledge collection.",
        styles["BodyProfessional"]
    ))

    summary_rows = [
        ["Parameter", "Result"],
        ["Predicted category", safe_text(prediction)],
        ["Classifier score", safe_text(f"{confidence}%")],
        ["Grad-CAM layer", safe_text(data.get("gradcam_layer", "N/A"))],
        [
            "Medical information available",
            "Yes" if rag.get("information_available") else "No"
        ],
        [
            "Retrieved passages",
            str(rag.get("retrieved_passage_count", 0))
        ]
    ]

    story.append(make_table(
        summary_rows,
        [65 * mm, 98 * mm]
    ))

    story.append(Spacer(1, 10))

    story.append(Paragraph(
        "Interpretation Note",
        styles["SubsectionHeading"]
    ))

    story.append(Paragraph(
        "The predicted category is the model's output, not a confirmed "
        "clinical finding. The classifier score is not a calibrated "
        "probability or a measure of clinical certainty.",
        styles["BodyProfessional"]
    ))

    # 2. PREDICTION RESULTS

    story.append(Paragraph(
        "2. AI Prediction Results",
        styles["SectionHeading"]
    ))

    story.append(Paragraph(
        "Class Confidence Scores",
        styles["SubsectionHeading"]
    ))

    probability_rows = [
        ["Category", "Classifier score"]
    ]

    if isinstance(probabilities, dict):
        for category, score in probabilities.items():
            probability_rows.append([
                safe_text(category),
                safe_text(f"{score}%")
            ])

    if len(probability_rows) == 1:
        probability_rows.append([
            "No scores available",
            "N/A"
        ])

    story.append(make_table(
        probability_rows,
        [80 * mm, 83 * mm]
    ))

    # 3. IMAGE VISUALIZATIONS

    story.append(PageBreak())

    story.append(Paragraph(
        "3. CT Image and Grad-CAM Visualizations",
        styles["SectionHeading"]
    ))

    story.append(Paragraph(
        "The following images show the uploaded CT image and the "
        "visual explanations produced by Grad-CAM.",
        styles["BodyProfessional"]
    ))

    image_sections = [
        ("Original CT Image", data.get("original_image_path")),
        ("Grad-CAM Attention Overlay", data.get("gradcam_overlay_path")),
        ("Grad-CAM Heatmap", data.get("heatmap_path")),
        ("Highlighted Region", data.get("highlighted_region_path"))
    ]

    cards = [
        make_image_card(heading, path)
        for heading, path in image_sections
    ]

    image_rows = [
        [cards[0], cards[1]],
        [cards[2], cards[3]]
    ]

    image_table = Table(
        image_rows,
        colWidths=[81 * mm, 81 * mm],
        hAlign="CENTER"
    )

    image_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10)
    ]))

    story.append(image_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph(
        "Visualization Explanation",
        styles["SubsectionHeading"]
    ))

    story.append(Paragraph(
        safe_text(data.get(
            "explanation",
            "Grad-CAM highlights image regions that influenced "
            "the model prediction."
        )),
        styles["BodyProfessional"]
    ))

    # 4. PATIENT-FRIENDLY MEDICAL INFORMATION

    story.append(PageBreak())

    story.append(Paragraph(
        "4. Medical Information for the Patient",
        styles["SectionHeading"]
    ))

    story.append(Paragraph(
        "The following points summarize information retrieved from "
        "the medical knowledge sources for educational purposes.",
        styles["BodyProfessional"]
    ))

    patient_points = extract_patient_information(rag)

    if patient_points:
        story.append(Paragraph(
            "Key Information from Medical Sources",
            styles["SubsectionHeading"]
        ))

        for point in patient_points:
            story.append(Paragraph(
                safe_text(point),
                styles["BodyProfessional"],
                bulletText="-"
            ))
    else:
        story.append(Paragraph(
            "The retrieved medical passages did not contain enough "
            "complete sentences for a reliable patient-friendly "
            "summary. Please refer to the original medical sources "
            "listed in the next section.",
            styles["BodyProfessional"]
        ))

    story.append(Paragraph(
        "What You Should Discuss With Your Doctor",
        styles["SubsectionHeading"]
    ))

    story.append(Paragraph(
        "Ask your healthcare professional what the CT findings mean "
        "in your individual case and whether further tests, treatment "
        "or follow-up are appropriate.",
        styles["BodyProfessional"],
        bulletText="-"
    ))

    patient_note = (
        "Important: This information describes the condition in "
        "general. It does not confirm that the condition is present "
        "in the uploaded CT image. A qualified healthcare professional "
        "must interpret the scan and assess the patient's condition."
    )

    note_table = Table(
        [[Paragraph(
            safe_text(patient_note),
            styles["SmallNote"]
        )]],
        colWidths=[163 * mm]
    )

    note_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))

    story.append(note_table)

    source_names = []

    for item in rag.get("medical_information", []):
        if not isinstance(item, dict):
            continue

        source = item.get("source") or {}
        title = source.get("title")

        if title and title not in source_names:
            source_names.append(title)

    if source_names:
        story.append(Spacer(1, 8))

        story.append(Paragraph(
            "Medical information source: "
            + safe_text(", ".join(source_names)),
            styles["SmallNote"]
        ))

    # 5. REFERENCES

    story.append(PageBreak())

    story.append(Paragraph(
        "5. References and Source Links",
        styles["SectionHeading"]
    ))

    story.append(Paragraph(
        "The following sources were used by the medical information "
        "retrieval component.",
        styles["BodyProfessional"]
    ))

    sources = rag.get("sources", [])
    valid_sources = []

    if isinstance(sources, list):
        seen_urls = set()

        for source in sources:
            if not isinstance(source, dict):
                continue

            url = source.get("url")

            if valid_source_url(url) and url not in seen_urls:
                seen_urls.add(url)
                valid_sources.append(source)

    if valid_sources:
        reference_rows = [
            [
                Paragraph("Source", styles["TableHeader"]),
                Paragraph(
                    "Organization and link",
                    styles["TableHeader"]
                )
            ]
        ]

        for source in valid_sources:
            title = safe_text(
                source.get("title", "Untitled source")
            )

            organization = safe_text(
                source.get("organization", "Not specified")
            )

            url = source["url"]

            link = (
                f'<link href={quoteattr(url)} color="#087E8B">'
                f'Open original source</link>'
            )

            reference_rows.append([
                Paragraph(title, styles["TableCell"]),
                Paragraph(
                    organization + "<br/>" + link,
                    styles["TableCell"]
                )
            ])

        story.append(make_table(
            reference_rows,
            [65 * mm, 98 * mm]
        ))

    else:
        story.append(Paragraph(
            "No valid source links were available.",
            styles["BodyProfessional"]
        ))

    # 6. DISCLAIMER

    story.append(Spacer(1, 15))

    story.append(Paragraph(
        "6. Research Disclaimer",
        styles["SectionHeading"]
    ))

    story.append(Paragraph(
        "This report contains AI-generated research results and "
        "general educational information. The predicted category "
        "and classifier score are not a confirmed diagnosis or "
        "a measure of clinical certainty. Retrieved medical "
        "information does not confirm findings in the uploaded "
        "CT image. Grad-CAM visualizations indicate image regions "
        "that influenced the model and are not medical segmentation. "
        "This system is intended for educational and research use "
        "only and must not replace professional medical assessment.",
        styles["BodyProfessional"]
    ))

    doc.multiBuild(story)

    return pdf_path

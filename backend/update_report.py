from pathlib import Path
import re

path = Path("app/services/report_service.py")
source = path.read_text(encoding="utf-8-sig")

start = source.index("def extract_patient_information(rag):")
end = source.index("\ndef generate_pdf_report(data):", start)

new_function = r'''
def extract_patient_information(rag):
    passages = rag.get("medical_information", [])
    raw_text = []

    if isinstance(passages, list):
        for item in passages:
            if isinstance(item, dict):
                content = str(item.get("content", ""))
                raw_text.append(content)

    raw = " ".join(raw_text)
    raw = raw.replace("\u200b", " ")
    raw = raw.replace("\ufeff", " ")
    raw = raw.replace("■", " ")
    raw = raw.replace("â€¢", " ")
    raw = re.sub(r"\s+", " ", raw).strip()

    markers = [
        "Definition & Facts",
        "Symptoms & Causes",
        "Diagnosis",
        "Treatment",
        "Eating, Diet, & Nutrition",
        "Clinical Trials",
        "Related Conditions & Diseases",
        "Related Diagnostic Tests",
        "The Urinary Tract & How it Works",
    ]

    def get_section(start_marker, end_markers):
        match = re.search(re.escape(start_marker), raw, re.IGNORECASE)
        if not match:
            return ""

        start_position = match.end()
        end_position = len(raw)

        for marker in end_markers:
            next_match = re.search(
                re.escape(marker),
                raw[start_position:],
                re.IGNORECASE
            )
            if next_match:
                end_position = min(
                    end_position,
                    start_position + next_match.start()
                )

        return raw[start_position:end_position].strip()

    def clean_sentences(text, limit=3):
        text = re.sub(r"\s+", " ", text).strip()
        parts = re.split(r"(?<=[.!?])\s+", text)
        results = []

        for part in parts:
            sentence = part.strip(" -•■")
            sentence = re.sub(r"\s+", " ", sentence).strip()

            if len(sentence) < 30 or len(sentence) > 450:
                continue

            if sentence.lower().startswith((
                "home health information",
                "english español",
                "additional languages",
                "related conditions",
                "related diagnostic tests",
                "clinical trials",
                "definition & facts",
                "symptoms & causes",
                "eating, diet",
            )):
                continue

            if sentence not in results:
                results.append(sentence)

            if len(results) >= limit:
                break

        return " ".join(results)

    definition = get_section(
        "Definition & Facts",
        markers[1:]
    )

    symptoms_text = get_section(
        "Symptoms & Causes",
        markers[2:]
    )

    diagnosis = get_section(
        "Diagnosis",
        markers[3:]
    )

    treatment = get_section(
        "Treatment",
        markers[4:]
    )

    diet = get_section(
        "Eating, Diet, & Nutrition",
        markers[5:]
    )

    overview = clean_sentences(definition, 2)
    symptoms = clean_sentences(symptoms_text, 3)
    evaluation = clean_sentences(diagnosis, 2)

    management_text = " ".join([treatment, diet]).strip()
    management = clean_sentences(management_text, 3)

    # Fallback for sources that do not use these section headings.
    all_sentences = clean_sentences(raw, 20)

    if not overview:
        overview = next(
            (
                sentence for sentence in all_sentences.split(". ")
                if any(word in sentence.lower() for word in (
                    "kidney cyst", "kidney cancer", "kidney tumor",
                    "kidney tumour", "kidney stone", "kidneys filter"
                ))
            ),
            ""
        )

    if not symptoms:
        symptoms = next(
            (
                sentence for sentence in all_sentences.split(". ")
                if any(word in sentence.lower() for word in (
                    "symptom", "pain", "blood in urine", "fever",
                    "nausea", "vomiting"
                ))
            ),
            ""
        )

    if not evaluation:
        evaluation = next(
            (
                sentence for sentence in all_sentences.split(". ")
                if any(word in sentence.lower() for word in (
                    "diagnos", "medical history", "physical exam",
                    "imaging", "ultrasound", "biopsy"
                ))
            ),
            ""
        )

    if not management:
        management = next(
            (
                sentence for sentence in all_sentences.split(". ")
                if any(word in sentence.lower() for word in (
                    "treatment", "treated", "prevent", "medication",
                    "surgery", "monitor"
                ))
            ),
            ""
        )

    return {
        "overview": overview,
        "symptoms": symptoms,
        "evaluation": evaluation,
        "management": management
    }

'''

source = source[:start] + new_function + source[end:]

header_style = '''    styles.add(ParagraphStyle(
        name="TableHeader",
        parent=styles["TableCell"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=12,
        textColor=colors.white
    ))

'''

style_marker = "    return styles\n\n\ndef make_table"
if "name=\"TableHeader\"" not in source:
    source = source.replace(
        style_marker,
        header_style + style_marker,
        1
    )

source = source.replace(
    'Paragraph("<b>Source</b>", styles["TableCell"])',
    'Paragraph("Source", styles["TableHeader"])'
)

source = source.replace(
    'Paragraph("<b>Organization and link</b>", styles["TableCell"])',
    'Paragraph("Organization and link", styles["TableHeader"])'
)

source = source.replace(
    'bulletText="â€¢"',
    'bulletText="-"' 
)

path.write_text(source, encoding="utf-8")

print("Patient information extractor updated.")
print("Reference table header styling updated.")
print("Special character cleanup applied.")

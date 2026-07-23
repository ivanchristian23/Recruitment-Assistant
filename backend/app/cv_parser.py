import io
import re
from dataclasses import dataclass

import fitz
import pytesseract
from docx import Document
from PIL import Image


@dataclass
class ExtractedDocument:
    text: str
    pages: list[dict[str, object]]
    parser: str


def _clean(text: str) -> str:
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", text)).strip()


def _extract_pdf(content: bytes) -> ExtractedDocument:
    pdf = fitz.open(stream=content, filetype="pdf")
    pages: list[dict[str, object]] = []
    used_ocr = False
    for page_number, page in enumerate(pdf, start=1):
        text = _clean(page.get_text("text"))
        if len(text) < 40:
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image = Image.open(io.BytesIO(pixmap.tobytes("png")))
            ocr_text = _clean(pytesseract.image_to_string(image))
            if len(ocr_text) > len(text):
                text = ocr_text
                used_ocr = True
        pages.append({"page": page_number, "text": text})
    pdf.close()
    combined = "\n\n".join(
        f"--- Page {item['page']} ---\n{item['text']}" for item in pages if item["text"]
    )
    if not combined.strip():
        raise ValueError("No readable CV text found after OCR")
    return ExtractedDocument(
        text=combined,
        pages=pages,
        parser="pymupdf+tesseract-v1" if used_ocr else "pymupdf-v1",
    )


def _extract_docx(content: bytes) -> ExtractedDocument:
    document = Document(io.BytesIO(content))
    text = _clean("\n".join(paragraph.text for paragraph in document.paragraphs))
    if not text:
        raise ValueError("The DOCX file does not contain readable text")
    return ExtractedDocument(
        text=text,
        pages=[{"page": 1, "text": text}],
        parser="python-docx-v1",
    )


def extract_document(content: bytes, content_type: str, filename: str) -> ExtractedDocument:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if content_type == "application/pdf" or suffix == "pdf":
        return _extract_pdf(content)
    if (
        content_type
        == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        or suffix == "docx"
    ):
        return _extract_docx(content)
    raise ValueError("Only PDF and DOCX CVs are supported")


def extract_text(content: bytes, content_type: str, filename: str) -> str:
    return extract_document(content, content_type, filename).text


def profile_from_text(text: str) -> dict:
    lowered = text.lower()
    known_skills = [
        "python",
        "javascript",
        "typescript",
        "react",
        "next.js",
        "sql",
        "postgresql",
        "figma",
        "product design",
        "user research",
        "leadership",
        "analytics",
        "aws",
        "google cloud",
        "docker",
        "kubernetes",
        "fastapi",
        "machine learning",
    ]
    skills = [skill for skill in known_skills if skill in lowered]
    years = [int(value) for value in re.findall(r"(\d{1,2})\+?\s+years", lowered)]
    return {
        "skills": skills,
        "estimated_years_experience": max(years, default=None),
        "text_length": len(text),
        "parser": "profile-deterministic-v2",
    }

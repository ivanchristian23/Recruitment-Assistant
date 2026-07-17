import io
import re

from docx import Document
from pypdf import PdfReader


def extract_text(content: bytes, content_type: str, filename: str) -> str:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if content_type == "application/pdf" or suffix == "pdf":
        reader = PdfReader(io.BytesIO(content))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif (
        content_type
        in {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        }
        or suffix == "docx"
    ):
        document = Document(io.BytesIO(content))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    else:
        raise ValueError("Only PDF and DOCX CVs are supported")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n{3,}", "\n\n", text)).strip()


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
        "parser": "deterministic-v1",
    }

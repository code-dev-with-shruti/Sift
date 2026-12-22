import os
import tempfile
import fitz  # pymupdf
import docx
from pptx import Presentation
from app.services.ocr import get_ocr_provider
from app.core.config import OCR_MIN_CONFIDENCE


class ExtractionResult:
    def __init__(self, text: str, status: str, error: str = None, ocr_confidence: float = None):
        self.text = text
        self.status = status  # 'extracted' | 'error' | 'ocr_low_confidence'
        self.error = error
        self.ocr_confidence = ocr_confidence


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\x00", "")  # null bytes break DB writes
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return text.strip()

def extract_pdf(path: str) -> ExtractionResult:
    try:
        doc = fitz.open(path)
        full_text = []
        ocr_provider = get_ocr_provider()
        low_conf_flag = False
        lowest_confidence = None  # tracks the worst OCR confidence seen across pages

        for page in doc:
            page_text = page.get_text().strip()

            if len(page_text) < 20:  # near-empty → likely a scanned page, fall back to OCR
                pix = page.get_pixmap(dpi=200)
                temp_img_path = os.path.join(tempfile.gettempdir(), f"ocr_page_{page.number}.png")
                pix.save(temp_img_path)
                ocr_text, conf = ocr_provider.extract_text(temp_img_path)

                if os.path.exists(temp_img_path):
                    os.remove(temp_img_path)

                if lowest_confidence is None or conf < lowest_confidence:
                    lowest_confidence = conf

                if conf < OCR_MIN_CONFIDENCE:
                    low_conf_flag = True
                full_text.append(ocr_text)
            else:
                full_text.append(page_text)

        doc.close()
        combined = clean_text("\n".join(full_text))
        status = "ocr_low_confidence" if low_conf_flag else "extracted"
        return ExtractionResult(combined, status, ocr_confidence=lowest_confidence)

    except Exception as e:
        return ExtractionResult("", "error", error=str(e))


def extract_docx(path: str) -> ExtractionResult:
    try:
        doc = docx.Document(path)
        parts = [p.text for p in doc.paragraphs if p.text.strip()]

        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        parts.append(cell.text)

        combined = clean_text("\n".join(parts))
        return ExtractionResult(combined, "extracted")

    except Exception as e:
        return ExtractionResult("", "error", error=str(e))


def extract_pptx(path: str) -> ExtractionResult:
    try:
        presentation = Presentation(path)
        slides = []
        for slide_number, slide in enumerate(presentation.slides, start=1):
            slide_parts = []
            for shape in slide.shapes:
                if shape.has_text_frame and shape.text.strip():
                    slide_parts.append(shape.text)
                if shape.has_table:
                    for row in shape.table.rows:
                        cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if cells:
                            slide_parts.append(" | ".join(cells))
            if slide_parts:
                slides.append(f"Slide {slide_number}\n" + "\n".join(slide_parts))

        return ExtractionResult(clean_text("\n".join(slides)), "extracted")
    except Exception as e:
        return ExtractionResult("", "error", error=str(e))


def extract_plain_text(path: str) -> ExtractionResult:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return ExtractionResult(clean_text(content), "extracted")
    except Exception as e:
        return ExtractionResult("", "error", error=str(e))


def extract_image(path: str) -> ExtractionResult:
    try:
        ocr_provider = get_ocr_provider()
        text, confidence = ocr_provider.extract_text(path)
        cleaned = clean_text(text)

        if not cleaned:
            return ExtractionResult("", "extracted", ocr_confidence=confidence)  # no text found, still valid

        status = "ocr_low_confidence" if confidence < OCR_MIN_CONFIDENCE else "extracted"
        return ExtractionResult(cleaned, status, ocr_confidence=confidence)

    except Exception as e:
        return ExtractionResult("", "error", error=str(e))


EXTRACTOR_MAP = {
    ".pdf": extract_pdf,
    ".docx": extract_docx,
    ".pptx": extract_pptx,
    ".java": extract_plain_text,
    ".txt": extract_plain_text,
    ".md": extract_plain_text,
    ".png": extract_image,
    ".jpg": extract_image,
    ".jpeg": extract_image,
    ".webp": extract_image,
}


def extract_file(path: str, extension: str) -> ExtractionResult:
    extractor = EXTRACTOR_MAP.get(extension.lower())
    if not extractor:
        return ExtractionResult("", "error", error=f"No extractor for extension {extension}")
    return extractor(path)
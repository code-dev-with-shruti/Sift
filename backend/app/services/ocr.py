from abc import ABC, abstractmethod
from app.core.config import OCR_PROVIDER, HF_API_KEY
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

# Providing information regarding the OCR providers and giving a template where they can switch

class OCRProvider(ABC):
    @abstractmethod
    def extract_text(self, image_path: str) -> tuple[str, float]:
        """Returns (extracted_text, confidence_score between 0 and 1)"""
        pass


class TesseractOCR(OCRProvider):
    def extract_text(self, image_path: str) -> tuple[str, float]:
        import pytesseract
        from PIL import Image

        pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

        img = Image.open(image_path).convert("L")  # grayscale improves OCR accuracy
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)

        words = [w for w in data["text"] if w.strip()]
        text = " ".join(words)

        confidences = [int(c) for c in data["conf"] if c not in ("-1", -1)]
        avg_conf = (sum(confidences) / len(confidences) / 100) if confidences else 0.0

        return text.strip(), avg_conf


class PaddleOCREngine(OCRProvider):
    def extract_text(self, image_path: str) -> tuple[str, float]:
        from paddleocr import PaddleOCR

        ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        result = ocr.ocr(image_path, cls=True)

        if not result or not result[0]:
            return "", 0.0

        lines = [line[1][0] for line in result[0]]
        confidences = [line[1][1] for line in result[0]]
        text = " ".join(lines)
        avg_conf = sum(confidences) / len(confidences) if confidences else 0.0

        return text.strip(), avg_conf


class HuggingFaceOCR(OCRProvider):
    def extract_text(self, image_path: str) -> tuple[str, float]:
        import requests

        api_url = "https://api-inference.huggingface.co/models/microsoft/trocr-base-printed"
        headers = {"Authorization": f"Bearer {HF_API_KEY}"}

        with open(image_path, "rb") as f:
            response = requests.post(api_url, headers=headers, data=f.read(), timeout=30)

        if response.status_code != 200:
            return "", 0.0

        result = response.json()
        text = result[0]["generated_text"] if isinstance(result, list) and result else ""
        return text.strip(), 1.0  # HF API doesn't expose a per-call confidence score


def get_ocr_provider() -> OCRProvider:
    if OCR_PROVIDER == "tesseract":
        return TesseractOCR()
    elif OCR_PROVIDER == "paddleocr":
        return PaddleOCREngine()
    elif OCR_PROVIDER == "huggingface":
        return HuggingFaceOCR()
    else:
        raise ValueError(f"Unknown OCR_PROVIDER: {OCR_PROVIDER}")
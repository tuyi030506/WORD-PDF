import os
import tempfile
from typing import Literal

import fitz  # PyMuPDF
from PIL import Image
import pytesseract
from docx import Document
from docx.shared import Inches


OcrProvider = Literal["tesseract"]


def detect_ocr_provider() -> OcrProvider:
    # Currently only local Tesseract is supported (no external API)
    # Render deployment will ship a binary via Docker image.
    return "tesseract"


def _extract_images_from_pdf(pdf_path: str) -> list[str]:
    # Render pages to images using PyMuPDF for OCR
    img_paths: list[str] = []
    doc = fitz.open(pdf_path)
    try:
        for page_index in range(len(doc)):
            page = doc.load_page(page_index)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x scale for better OCR
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=f"_p{page_index}.png")
            pix.save(temp_file.name)
            img_paths.append(temp_file.name)
    finally:
        doc.close()
    return img_paths


def convert_pdf_to_docx_with_ocr(pdf_path: str, output_docx_path: str, lang: str = "eng", provider: OcrProvider = "tesseract") -> None:
    # Image-based OCR path: render each page to image, OCR text, then generate DOCX
    image_paths = _extract_images_from_pdf(pdf_path)
    document = Document()

    try:
        for image_path in image_paths:
            # Insert page image for visual fidelity
            document.add_picture(image_path, width=Inches(6.0))
            # Add OCR text below
            img = Image.open(image_path)
            text = pytesseract.image_to_string(img, lang=lang)
            document.add_paragraph(text.strip())
            document.add_page_break()

        document.save(output_docx_path)
    finally:
        for path in image_paths:
            try:
                os.remove(path)
            except Exception:
                pass


def render_pdf_to_docx_as_images(pdf_path: str, output_docx_path: str) -> None:
    """
    Visual lossless mode: render each PDF page as an image and insert into DOCX.
    This preserves layout at the cost of non-editable text.
    """
    image_paths = _extract_images_from_pdf(pdf_path)
    document = Document()

    try:
        for idx, image_path in enumerate(image_paths):
            document.add_picture(image_path, width=Inches(6.0))
            if idx < len(image_paths) - 1:
                document.add_page_break()

        document.save(output_docx_path)
    finally:
        for path in image_paths:
            try:
                os.remove(path)
            except Exception:
                pass



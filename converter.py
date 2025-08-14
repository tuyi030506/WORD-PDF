from pdf2docx import Converter
from typing import Optional
import shutil
import subprocess
import os


def convert_pdf_to_docx(input_pdf_path: str, output_docx_path: str, start_page: int = 0, end_page: Optional[int] = None) -> None:
    """
    Convert a PDF file to a DOCX file.

    start_page: zero-based inclusive page index to start conversion.
    end_page: zero-based inclusive page index to end conversion. None converts all pages.
    """
    converter = Converter(input_pdf_path)
    try:
        converter.convert(output_docx_path, start=start_page, end=end_page)
    finally:
        converter.close()


def has_mutool() -> bool:
    """
    Check whether MuPDF's mutool is available in PATH.
    """
    return shutil.which("mutool") is not None


def convert_pdf_to_docx_high_fidelity(input_pdf_path: str, output_docx_path: str) -> None:
    """
    Use MuPDF's mutool to convert PDF to DOCX with higher layout fidelity.
    Requires: mutool
    """
    if not has_mutool():
        raise RuntimeError("mutool is not installed or not in PATH. Install MuPDF tools to enable high-fidelity conversion.")

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_docx_path), exist_ok=True)

    # mutool convert -o out.docx in.pdf
    # Note: mutool may output warnings to stderr; we treat non-zero exit as failure
    result = subprocess.run([
        "mutool", "convert", "-o", output_docx_path, input_pdf_path
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    if result.returncode != 0 or not os.path.exists(output_docx_path):
        raise RuntimeError(f"mutool failed: code={result.returncode}, stderr={result.stderr.strip()}")



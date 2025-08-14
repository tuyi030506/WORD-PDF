import os
import tempfile
import uuid
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from starlette.background import BackgroundTask

from converter import convert_pdf_to_docx, convert_pdf_to_docx_high_fidelity, has_mutool
from ocr import convert_pdf_to_docx_with_ocr, detect_ocr_provider, render_pdf_to_docx_as_images


app = FastAPI(title="PDF to Word Converter", version="1.0.0")


def _cleanup_files(*paths: str) -> None:
    for file_path in paths:
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
        except Exception:
            # Best-effort cleanup
            pass


@app.get("/healthz", response_class=PlainTextResponse)
def healthcheck() -> str:
    return "ok"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    template_path = os.path.join(os.path.dirname(__file__), "templates", "index.html")
    try:
        with open(template_path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "<h1>PDF to Word</h1><p>Upload endpoint is <code>/convert</code></p>"


@app.post("/convert")
async def convert(
    file: UploadFile = File(...),
    ocr: bool = Form(default=False),
    lang: str = Form(default="eng"),
    high_fidelity: bool = Form(default=False),
    visual_lossless: bool = Form(default=False),
):
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="No file uploaded")

    filename_lower = file.filename.lower()
    if not filename_lower.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a .pdf file")

    # Some browsers may send octet-stream; be lenient but still check extension above
    allowed_content_types = {"application/pdf", "application/octet-stream"}
    if file.content_type not in allowed_content_types:
        raise HTTPException(status_code=415, detail=f"Unsupported content type: {file.content_type}")

    temp_dir = tempfile.gettempdir()
    input_pdf_path = os.path.join(temp_dir, f"upload_{uuid.uuid4().hex}.pdf")
    output_docx_path = os.path.join(temp_dir, f"converted_{uuid.uuid4().hex}.docx")

    # Persist the uploaded bytes to disk
    try:
        contents = await file.read()
        if not contents:
            raise HTTPException(status_code=400, detail="Uploaded file is empty")
        with open(input_pdf_path, "wb") as f:
            f.write(contents)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {exc}")
    finally:
        await file.close()

    # Convert the file
    try:
        if visual_lossless:
            render_pdf_to_docx_as_images(input_pdf_path, output_docx_path)
        elif ocr:
            provider = detect_ocr_provider()
            convert_pdf_to_docx_with_ocr(input_pdf_path, output_docx_path, lang=lang, provider=provider)
        else:
            if high_fidelity and has_mutool():
                convert_pdf_to_docx_high_fidelity(input_pdf_path, output_docx_path)
            else:
                convert_pdf_to_docx(input_pdf_path, output_docx_path)
    except Exception as exc:
        _cleanup_files(input_pdf_path)
        raise HTTPException(status_code=500, detail=f"Conversion failed: {exc}")

    # Prepare a friendly download filename
    safe_stem = os.path.splitext(os.path.basename(file.filename))[0] or "converted"
    download_name = f"{safe_stem}.docx"

    return FileResponse(
        output_docx_path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=download_name,
        background=BackgroundTask(_cleanup_files, input_pdf_path, output_docx_path),
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=False)



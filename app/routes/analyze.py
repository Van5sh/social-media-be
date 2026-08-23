from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.config import get_settings
from app.schemas.analysis import AnalyzeResponse
from app.services.analyzer import analyze_text
from app.services.extractors import ExtractionError, extract_text

router = APIRouter(prefix="/api", tags=["analysis"])


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_document(file: UploadFile = File(...)) -> AnalyzeResponse:
    settings = get_settings()
    file_bytes = await file.read()
    max_size_bytes = settings.max_file_size_mb * 1024 * 1024

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a valid file.",
        )

    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty.",
        )

    if len(file_bytes) > max_size_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {settings.max_file_size_mb} MB limit.",
        )

    try:
        extracted_text = extract_text(file_bytes=file_bytes, content_type=file.content_type or "")
    except ExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not extracted_text.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="We could not extract readable text from this file.",
        )

    analysis = analyze_text(extracted_text, settings)
    return AnalyzeResponse(
        file_name=file.filename,
        file_type=file.content_type or "application/octet-stream",
        extracted_text=extracted_text,
        analysis=analysis,
    )

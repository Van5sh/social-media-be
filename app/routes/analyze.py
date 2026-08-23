from fastapi import APIRouter, File, HTTPException, UploadFile

from app.schemas.analysis import AnalysisResponse
from app.services.analyzer import analyze_text

router = APIRouter(prefix="/api", tags=["analysis"])


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_post(file: UploadFile | None = File(default=None)):
    if file is None:
        raise HTTPException(status_code=400, detail="Please upload a file.")

    content = await file.read()
    text = content.decode("utf-8", errors="ignore").strip()

    if not text:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    return analyze_text(text, file.filename or "uploaded-file")

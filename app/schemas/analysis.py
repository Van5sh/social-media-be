from typing import List
from pydantic import BaseModel, Field


class PlatformVariant(BaseModel):
    platform: str
    tone: str
    post: str


class SentimentBreakdown(BaseModel):
    positive: float = Field(..., ge=0, le=1)
    neutral: float = Field(..., ge=0, le=1)
    negative: float = Field(..., ge=0, le=1)


class AnalysisResult(BaseModel):
    engagement_score: int = Field(..., ge=0, le=100)
    content_type: str
    summary: str
    strengths: List[str]
    improvement_opportunities: List[str]
    suggested_rewrite: str
    recommended_hashtags: List[str]
    platform_variants: List[PlatformVariant]


class AnalysisResponse(BaseModel):
    status: str = "success"
    file_name: str
    extracted_text: str
    analysis: AnalysisResult

from pydantic import BaseModel, Field


class PlatformVariant(BaseModel):
    platform: str
    tone: str
    post: str


class AnalysisResult(BaseModel):
    summary: str
    content_type: str
    engagement_score: int = Field(ge=0, le=100)
    strengths: list[str]
    improvement_opportunities: list[str]
    suggested_rewrite: str
    recommended_hashtags: list[str]
    platform_variants: list[PlatformVariant]


class AnalyzeResponse(BaseModel):
    file_name: str
    file_type: str
    extracted_text: str
    analysis: AnalysisResult

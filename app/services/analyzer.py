from __future__ import annotations

import json
import re
from collections import Counter
from urllib import error, request

from app.config import Settings
from app.schemas.analysis import AnalysisResult, PlatformVariant


CTA_PATTERNS = [
    "sign up",
    "learn more",
    "comment",
    "follow",
    "share",
    "register",
    "download",
    "join",
    "book",
    "buy now",
    "shop now",
    "tap the link",
]
EMOTIONAL_WORDS = {
    "amazing",
    "exciting",
    "love",
    "powerful",
    "discover",
    "surprising",
    "easy",
    "free",
    "new",
    "today",
    "finally",
}
CONTENT_TYPE_KEYWORDS = {
    "product announcement": ["launch", "new", "product", "release"],
    "event promotion": ["event", "webinar", "join", "register", "ticket"],
    "educational post": ["tips", "guide", "how to", "learn", "steps"],
    "brand update": ["announcement", "update", "team", "company"],
}
STOPWORDS = {
    "the", "and", "for", "that", "with", "this", "from", "your", "have", "will",
    "about", "into", "their", "there", "would", "could", "should", "were", "been",
    "them", "they", "you", "our", "are", "was", "but", "not", "all", "can",
}
PLATFORM_SPECS = [
    ("LinkedIn", "Professional and credibility-focused"),
    ("Instagram", "Punchy and creator-friendly"),
    ("X", "Concise and hook-first"),
]


class GeminiAnalysisError(Exception):
    pass


PROMPT_TEMPLATE = """Analyze the following extracted social media content.
Return strict JSON with these keys:
- summary: string
- content_type: string
- engagement_score: integer from 0 to 100
- strengths: array of short strings
- improvement_opportunities: array of short strings
- suggested_rewrite: string
- recommended_hashtags: array of hashtag strings
- platform_variants: array with 3 objects containing platform, tone, and post

Evaluate opening hook, readability, emotional appeal, call-to-action, clarity, and engagement potential.
Keep each variant tailored to the platform style.

Content:
{content}
"""


def analyze_text(text: str, settings: Settings | None = None) -> AnalysisResult:
    if settings and settings.gemini_api_key:
        try:
            return analyze_with_gemini(text, settings)
        except GeminiAnalysisError:
            pass

    return analyze_with_heuristics(text)


def analyze_with_gemini(text: str, settings: Settings) -> AnalysisResult:
    prompt = PROMPT_TEMPLATE.format(content=text[:12000])
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.4,
        },
    }
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
    )
    req = request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=30) as response:
            body = json.loads(response.read().decode("utf-8"))
    except error.URLError as exc:
        raise GeminiAnalysisError("Gemini request failed") from exc
    except json.JSONDecodeError as exc:
        raise GeminiAnalysisError("Gemini response was not valid JSON") from exc

    try:
        raw_text = body["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(raw_text)
        return normalize_analysis(parsed)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise GeminiAnalysisError("Gemini response format was invalid") from exc


def normalize_analysis(payload: dict) -> AnalysisResult:
    hashtags = [tag if str(tag).startswith("#") else f"#{tag}" for tag in payload.get("recommended_hashtags", [])]
    content_type = str(payload.get("content_type", "General Promotion")).title()
    summary = str(payload.get("summary", "Brief social media copy with limited extractable text."))[:220]
    suggested_rewrite = str(payload.get("suggested_rewrite", ""))[:1000] or "Polish the message with a stronger hook and clearer CTA."
    normalized_hashtags = hashtags[:5] or ["#SocialMedia", "#ContentMarketing"]
    platform_variants = normalize_variants(payload.get("platform_variants"), content_type, summary, normalized_hashtags)

    return AnalysisResult(
        summary=summary,
        content_type=content_type,
        engagement_score=max(0, min(100, int(payload.get("engagement_score", 65)))),
        strengths=_normalize_list(payload.get("strengths"), fallback="Clear core message to build on."),
        improvement_opportunities=_normalize_list(
            payload.get("improvement_opportunities"),
            fallback="Add a stronger hook and call to action.",
        ),
        suggested_rewrite=suggested_rewrite,
        recommended_hashtags=normalized_hashtags,
        platform_variants=platform_variants,
    )


def normalize_variants(value: object, content_type: str, summary: str, hashtags: list[str]) -> list[PlatformVariant]:
    if not isinstance(value, list):
        return build_platform_variants(content_type.lower(), summary, hashtags)

    normalized: list[PlatformVariant] = []
    for item in value[:3]:
        if not isinstance(item, dict):
            continue
        platform = str(item.get("platform", "")).strip()
        tone = str(item.get("tone", "")).strip()
        post = str(item.get("post", "")).strip()
        if platform and tone and post:
            normalized.append(PlatformVariant(platform=platform, tone=tone, post=post[:500]))

    return normalized or build_platform_variants(content_type.lower(), summary, hashtags)


def _normalize_list(value: object, fallback: str) -> list[str]:
    if not isinstance(value, list):
        return [fallback]
    cleaned = [str(item).strip() for item in value if str(item).strip()]
    return cleaned[:4] or [fallback]


def analyze_with_heuristics(text: str) -> AnalysisResult:
    cleaned = re.sub(r"\s+", " ", text).strip()
    sentences = [segment.strip() for segment in re.split(r"[.!?]+", cleaned) if segment.strip()]
    words = re.findall(r"[A-Za-z']+", cleaned.lower())

    sentence_count = max(len(sentences), 1)
    word_count = len(words)
    avg_sentence_length = word_count / sentence_count if word_count else 0
    has_cta = any(pattern in cleaned.lower() for pattern in CTA_PATTERNS)
    emotional_hits = sum(1 for word in words if word in EMOTIONAL_WORDS)
    hashtag_candidates = [word for word in words if len(word) > 4 and word not in STOPWORDS]

    score = 45
    if word_count >= 40:
        score += 10
    if word_count <= 220:
        score += 8
    if avg_sentence_length <= 18:
        score += 12
    if has_cta:
        score += 15
    if emotional_hits >= 2:
        score += 8
    if re.search(r"\d", cleaned):
        score += 5
    if "?" in text:
        score += 4
    score = max(0, min(100, score))

    strengths: list[str] = []
    improvements: list[str] = []

    if word_count >= 40:
        strengths.append("Provides enough context to understand the main message.")
    else:
        improvements.append("Add a bit more context so readers quickly understand the value.")

    if avg_sentence_length <= 18:
        strengths.append("Uses readable sentence lengths that are easier to scan.")
    else:
        improvements.append("Shorten long sentences to improve readability on mobile feeds.")

    if has_cta:
        strengths.append("Includes a clear call to action for the audience.")
    else:
        improvements.append("Add a stronger call to action so readers know what to do next.")

    if emotional_hits >= 2:
        strengths.append("Uses energetic language that can increase engagement.")
    else:
        improvements.append("Use more vivid or emotional wording to create stronger interest.")

    if not re.search(r"^[^\n.!?]{0,80}[!?:]", cleaned):
        improvements.append("Open with a stronger hook in the first sentence to stop the scroll.")
    else:
        strengths.append("Starts with a hook-like opening that can capture attention.")

    content_type = detect_content_type(cleaned.lower())
    summary = summarize(sentences)
    hashtags = build_hashtags(hashtag_candidates, content_type)
    rewrite = rewrite_content(content_type, summary, has_cta, hashtags)
    platform_variants = build_platform_variants(content_type, summary, hashtags)

    if not strengths:
        strengths.append("The content communicates a clear topic to build on.")
    if len(improvements) < 3:
        improvements.append("Break dense paragraphs into shorter chunks for social platforms.")
        improvements = list(dict.fromkeys(improvements))[:4]

    return AnalysisResult(
        summary=summary,
        content_type=content_type.title(),
        engagement_score=score,
        strengths=strengths[:4],
        improvement_opportunities=improvements[:4],
        suggested_rewrite=rewrite,
        recommended_hashtags=hashtags,
        platform_variants=platform_variants,
    )


def detect_content_type(lower_text: str) -> str:
    for label, keywords in CONTENT_TYPE_KEYWORDS.items():
        if any(keyword in lower_text for keyword in keywords):
            return label
    return "general promotion"


def summarize(sentences: list[str]) -> str:
    if not sentences:
        return "Brief social media copy with limited extractable text."
    preview = ". ".join(sentences[:2]).strip()
    if not preview.endswith("."):
        preview += "."
    return preview[:220]


def build_hashtags(candidates: list[str], content_type: str) -> list[str]:
    counts = Counter(candidates)
    tags = ["#" + word.title().replace("'", "") for word, _ in counts.most_common(4)]
    type_tag = f"#{''.join(part.title() for part in content_type.split())}"
    tags.append(type_tag)
    deduped: list[str] = []
    for tag in tags:
        if tag not in deduped:
            deduped.append(tag)
    return deduped[:5] or ["#ContentMarketing", "#SocialMedia"]


def build_platform_variants(content_type: str, summary: str, hashtags: list[str]) -> list[PlatformVariant]:
    shared_tags = " ".join(hashtags[:2])
    base_summary = summary.rstrip(".")
    return [
        PlatformVariant(
            platform="LinkedIn",
            tone="Professional and credibility-focused",
            post=f"{base_summary}. Here is why it matters and what to watch next. {shared_tags}".strip(),
        ),
        PlatformVariant(
            platform="Instagram",
            tone="Punchy and creator-friendly",
            post=f"Big update ✨ {base_summary}. Save this and share your take below. {shared_tags}".strip(),
        ),
        PlatformVariant(
            platform="X",
            tone="Concise and hook-first",
            post=f"{hook_for_content_type(content_type)} {base_summary}. {shared_tags}".strip()[:280],
        ),
    ]


def hook_for_content_type(content_type: str) -> str:
    return {
        "product announcement": "New drop:",
        "event promotion": "Worth showing up for:",
        "educational post": "Quick takeaway:",
        "brand update": "Team update:",
    }.get(content_type, "Heads up:")


def rewrite_content(content_type: str, summary: str, has_cta: bool, hashtags: list[str]) -> str:
    opener = {
        "product announcement": "Big news — something new is here.",
        "event promotion": "Want in on something valuable this week?",
        "educational post": "Here is a quick takeaway you can use today.",
        "brand update": "Here is a quick update from our team.",
        "general promotion": "Here is a cleaner, more engaging version of the post.",
    }.get(content_type, "Here is a cleaner, more engaging version of the post.")

    cta = "Learn more through the link in bio." if has_cta else "Tell us what you think in the comments."
    return f"{opener} {summary} {cta} {' '.join(hashtags[:3])}".strip()

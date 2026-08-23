# Backend

FastAPI backend for document upload, text extraction, and engagement analysis.

## Environment

Create `social-media-be/.env`:

```bash
APP_ENV=development
CORS_ORIGINS=["http://localhost:3000"]
MAX_FILE_SIZE_MB=10
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-1.5-flash
```

If `GEMINI_API_KEY` is set, the backend uses Gemini for analysis and falls back to the built-in heuristic analyzer if the API call fails.

## Development

```bash
uv run uvicorn app.main:app --reload
```

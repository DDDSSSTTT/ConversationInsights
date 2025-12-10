from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, validator
from datetime import datetime, timezone
from typing import Optional, Dict, Any
import uuid
import asyncio

from .repository import init_db, ConversationRepository
from .processor import Processor
from .rate_limiter import InboundRateLimiter

app = FastAPI(title="Conversation Insights - Prototype")

repo: Optional[ConversationRepository] = None
processor: Optional[Processor] = None
inbound_limiter = InboundRateLimiter(max_per_second=100)


class ConversationIn(BaseModel):
    id: Optional[str] = None
    text: str
    timestamp: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None
    
    @validator('text')
    def text_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError('text field is required and cannot be empty')
        return v


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Convert 422 validation errors to 400 Bad Request with custom error format."""
    errors = exc.errors()
    # Check if it's a missing required field
    for error in errors:
        if error['type'] == 'value_error.missing':
            field = error['loc'][-1]
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_schema", "details": f"Missing required field: {field}"}
            )
        elif error['type'] == 'value_error':
            field = error['loc'][-1] if error['loc'] else 'unknown'
            return JSONResponse(
                status_code=400,
                content={"error": "invalid_schema", "details": error['msg']}
            )
    # Default case
    return JSONResponse(
        status_code=400,
        content={"error": "invalid_schema", "details": "Invalid request format"}
    )


@app.on_event("startup")
async def startup():
    global repo, processor
    await init_db("data/insights.db")
    repo = ConversationRepository("data/insights.db")
    await repo.connect()
    processor = Processor(repo)
    await processor.start()


@app.on_event("shutdown")
async def shutdown():
    if processor:
        await processor.stop()
    if repo:
        await repo.close()


@app.post("/api/v1/conversations", status_code=202)
async def submit_conversation(conv: ConversationIn, request: Request):
    # Check rate limit first
    allowed, retry_after = await inbound_limiter.allow_request()
    if not allowed:
        return JSONResponse(status_code=429, content={"error": "rate_limit_exceeded", "retry_after": retry_after})

    conv_id = conv.id or f"conv_{uuid.uuid4().hex[:8]}"
    ts = (conv.timestamp or datetime.now(timezone.utc)).isoformat()
    await repo.insert_conversation(conv_id, ts, conv.text, conv.metadata or {})
    await processor.enqueue(conv_id)
    return {"status": "accepted", "conversation_id": conv_id, "message": "Conversation queued for analysis"}


@app.get("/api/v1/insights")
async def get_insights(start_time: str, end_time: str, limit: int = 100, min_confidence: Optional[float] = None, sentiment: Optional[str] = None):
    try:
        start = datetime.fromisoformat(start_time)
        end = datetime.fromisoformat(end_time)
    except Exception:
        raise HTTPException(status_code=400, detail={"error": "invalid_time_format"})

    rows = await repo.query_insights(start.isoformat(), end.isoformat(), limit=limit, min_confidence=min_confidence, sentiment=sentiment)
    total = await repo.count_insights(start.isoformat(), end.isoformat(), min_confidence=min_confidence, sentiment=sentiment)
    return {
        "insights": rows,
        "metadata": {
            "total_count": total,
            "returned_count": len(rows),
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
        },
    }

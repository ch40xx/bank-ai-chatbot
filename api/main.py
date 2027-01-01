"""FastAPI HTTP interface for the bank chatbot."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from config.settings import Settings, settings
from graph.pipeline import run_pipeline


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # The default secret is public, so with it anyone could sign a token for any customer.
    if settings.jwt_secret == Settings.model_fields["jwt_secret"].default:
        raise RuntimeError("Set JWT_SECRET in .env to a long random value before starting the API.")
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Bank Internal-Knowledge Chatbot",
    description="Tier-aware, grounded banking Q&A",
    version="0.1.0",
)


class ChatRequest(BaseModel):
    query: str


class ChatResponse(BaseModel):
    response: str
    session_id: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    authorization: str | None = Header(default=None),
):
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]

    result = run_pipeline(body.query, token=token)

    if result.get("error_status") == 401:
        raise HTTPException(status_code=401, detail=result.get("final_response"))

    session_id = None
    auth = result.get("auth")
    if auth:
        session_id = auth.session_id

    return ChatResponse(
        response=result.get("final_response", ""),
        session_id=session_id,
    )

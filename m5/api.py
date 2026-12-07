"""M5 FastAPI endpoints. The experimental agent and evidence artifacts are upstreams."""
from contextlib import asynccontextmanager, suppress
import hashlib
import hmac
import logging
from threading import Lock
from time import time
from typing import Annotated, Literal
from urllib.error import URLError
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
import psycopg
from pydantic import BaseModel, Field, model_validator

from m2_agent.errors import AgentError
from .config import API, WEB, agent_debug, agent_mode, agent_model, settings
from .services import AgentService, AUTOMATION, annotate, health, trace_rows
from .store import Store
from .transaction_index import TransactionIndex

ENV = settings()
store = Store(ENV["M5_DATABASE_PASSWORD"])
transaction_index = TransactionIndex(store)
agent = AgentService(store, mode=agent_mode(ENV), debug=agent_debug(ENV), model_name=agent_model(ENV),
                     transaction_index=transaction_index)
review_lock = Lock()


@asynccontextmanager
async def lifespan(_):
    with suppress(psycopg.Error):
        store.initialize()
    try:
        transaction_index.sync()
    except (psycopg.Error, AgentError, OSError, KeyError, TypeError, ValueError) as error:
        logging.getLogger(__name__).warning("Transaction index import failed (%s)", type(error).__name__)
    yield
    agent.close()


app = FastAPI(title="Ledger Desk local API", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def same_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin not in {None, WEB, API}:
        return JSONResponse({"detail": "Origin not allowed"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(psycopg.Error)
async def database_unavailable(_, __):
    return JSONResponse({"detail": "PostgreSQL is unavailable"}, status_code=503)


def owner(request: Request, response: Response):
    try:
        return UUID(request.cookies.get("m5_customer", ""))
    except ValueError:
        id_ = uuid4()
        response.set_cookie("m5_customer", str(id_), httponly=True, samesite="strict", max_age=31536000)
        return id_


def digest(expiry):
    return hmac.new(ENV["M5_SESSION_KEY"].encode(), expiry.encode(), hashlib.sha256).hexdigest()


def admin(request: Request):
    content = request.cookies.get("m5_admin", "").split(".")
    if len(content) != 2 or not content[0].isascii() or not content[0].isdigit() or len(content[0]) > 12:
        raise HTTPException(401, "Local administrator sign-in required")
    expiry, signature = content
    if int(expiry) < time() or not hmac.compare_digest(digest(expiry).encode(), signature.encode()):
        raise HTTPException(401, "Local administrator sign-in required")


class ConversationInput(BaseModel):
    language: Literal["en", "fa"] = "en"


class TurnInput(BaseModel):
    id: UUID
    question: Annotated[str, Field(min_length=1, max_length=1200)]
    locale: Literal["en", "fa"] = "en"


class Login(BaseModel):
    username: Annotated[str, Field(min_length=1, max_length=80)]
    password: Annotated[str, Field(min_length=1, max_length=180)]


Score = Annotated[int, Field(ge=0, le=5, strict=True)]


class Review(BaseModel):
    factual: Score
    complete: Score
    clarity: Score
    grounding: Score
    critical: bool
    comments: Annotated[str, Field(max_length=4000)] = ""

    @model_validator(mode="after")
    def critical_comment(self):
        if self.critical and not self.comments.strip():
            raise ValueError("Explain a critical error in Reviewer comments")
        return self


def found(record):
    if record is None:
        raise HTTPException(404, "Record not found")
    return record


@app.get("/api/conversations")
def conversations(page: Annotated[int, Query(ge=0, le=1000)] = 0, owner_id=Depends(owner)):
    return store.list(owner_id, offset=page * 50)


@app.post("/api/conversations", status_code=201)
def create_conversation(request: ConversationInput, owner_id=Depends(owner)):
    return store.create(uuid4(), owner_id, request.language)


@app.get("/api/conversations/{conversation}")
def conversation_detail(conversation: UUID, owner_id=Depends(owner)):
    return found(store.detail(conversation, owner_id))


@app.post("/api/conversations/{conversation}/turns", status_code=202)
def send(conversation: UUID, body: TurnInput, owner_id=Depends(owner)):
    question = body.question.strip()
    if not question:
        raise HTTPException(422, "Enter a message")
    row, new = store.create_turn(conversation, owner_id, body.id, question, body.locale)
    if not row:
        raise HTTPException(404, "Conversation or matching message not found")
    if new:
        agent.start(body.id, question, conversation=conversation, owner=owner_id)
    return row


@app.post("/api/admin/login")
def login(body: Login, response: Response):
    username_ok = hmac.compare_digest(body.username.encode(), ENV["M5_ADMIN_USERNAME"].encode())
    password_ok = hmac.compare_digest(body.password.encode(), ENV["M5_ADMIN_PASSWORD"].encode())
    if not (username_ok and password_ok):
        raise HTTPException(401, "Incorrect local username or password")
    expiry = str(int(time()) + 8 * 3600)
    response.set_cookie("m5_admin", f"{expiry}.{digest(expiry)}", httponly=True, samesite="strict", max_age=8 * 3600)
    return {"authenticated": True}


@app.post("/api/admin/logout")
def logout(response: Response):
    response.delete_cookie("m5_admin", samesite="strict")
    return {"authenticated": False}


@app.get("/api/admin/session", dependencies=[Depends(admin)])
def session():
    return {"authenticated": True}


def automation():
    return {key: AUTOMATION[key] for key in ("run_id", "overall", "by_register", "dataset")}


@app.get("/api/admin/overview", dependencies=[Depends(admin)])
def overview():
    return {**store.overview(), "automated": automation()}


@app.get("/api/admin/conversations", dependencies=[Depends(admin)])
def admin_conversations(query: Annotated[str, Query(max_length=150)] = "",
                        status: Literal["", "new", "pending", "answered", "clarification", "partial", "abstained",
                                        "error", "timeout"] = "",
                        page: Annotated[int, Query(ge=0, le=1000)] = 0):
    return store.list(search=query.strip(), status=status, offset=page * 50)


@app.get("/api/admin/conversations/{conversation}", dependencies=[Depends(admin)])
def admin_conversation(conversation: UUID):
    return found(store.detail(conversation))


@app.get("/api/admin/transactions", dependencies=[Depends(admin)])
def admin_transactions():
    return transaction_index.catalog()


TraceId = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]


@app.get("/api/admin/traces", dependencies=[Depends(admin)])
def traces(cursor: Annotated[str | None, Query(max_length=2048)] = None,
           source: Literal["legacy", "m61", "m62", "m7", "m71"] | None = None):
    try:
        return trace_rows(cursor=cursor, mode=source or agent.mode)
    except (OSError, KeyError, ValueError, RuntimeError):
        raise HTTPException(503, "Local Langfuse is unavailable") from None


@app.get("/api/admin/traces/{trace}", dependencies=[Depends(admin)])
def trace_detail(trace: TraceId):
    try:
        payload = trace_rows(trace=trace)
    except (OSError, KeyError, ValueError, RuntimeError):
        raise HTTPException(503, "Local Langfuse is unavailable") from None
    return found(payload if payload["observations"] else None)


@app.get("/api/admin/evaluation", dependencies=[Depends(admin)])
def evaluation():
    return {"automated": automation(), "cases": store.evaluations()}


@app.get("/api/admin/evaluation/{case}", dependencies=[Depends(admin)])
def evaluation_case(case: str):
    return found(store.case(case))


@app.put("/api/admin/evaluation/{case}/review", dependencies=[Depends(admin)])
def human_review(case: str, review: Review):
    with review_lock:
        expected = found(store.case(case))
        scores = review.model_dump(include={"factual", "complete", "clarity", "grounding"})
        saved = store.save_review(case, scores, review.critical, review.comments.strip())
        try:
            count = annotate(expected, saved)
        except (URLError, OSError, KeyError, RuntimeError, ValueError):
            return {"sync_state": "pending", "annotations": 0}
        store.review_synced(case)
        return {"sync_state": "synced", "annotations": count}


@app.get("/api/admin/health", dependencies=[Depends(admin)])
def system_health():
    return {"services": health(store)}

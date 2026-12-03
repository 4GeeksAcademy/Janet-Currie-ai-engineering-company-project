"""Signed-in door to the knowledge helper. The search and the writing live in data/pipelines."""

from __future__ import annotations

import logging
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.auth.security import get_current_user
from app.agent.guard_events import record_event
from app.agent.harness import keep_passages, release_answer, screen_question
from app.agent.quota import (
    BUSY_MESSAGE,
    UNAVAILABLE_MESSAGE,
    QuotaUnavailable,
    bind_actor,
    current_actor,
    quota,
    unbind_actor,
)
from pipelines.rag import (
    EmptyQueryError,
    GenerationUnavailableError,
    RetrievalUnavailableError,
    generate_answer,
    retrieve,
)
from process.rag import QUESTION_MAX_CHARS, ConfigurationError, EmbeddingError, load_settings

logger = logging.getLogger("healthcore.knowledge")

router = APIRouter(
    prefix="/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(get_current_user)],
)


class KnowledgeQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=QUESTION_MAX_CHARS)

    @field_validator("question")
    @classmethod
    def question_has_words(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Question is required")
        return cleaned


class KnowledgeAnswer(BaseModel):
    answer: str


def guarded_query(question: str) -> str:
    """Search and write only after the Compliance harness accepts the turn."""

    decision = screen_question(question)
    if decision.action != "allow":
        record_event(
            run_id="",
            guard=decision.guard,
            reason_code=decision.reason_code,
            action=decision.action,
            category=decision.category,
            actor_id=current_actor() if current_actor().isdigit() else "",
            component="knowledge_helper",
            result=decision.action,
        )
        return decision.answer
    settings = load_settings(require_models=True, require_score=True)
    passages = retrieve(question, k=settings.k, min_score=settings.min_score)
    kept, reason = keep_passages(passages)
    if reason:
        record_event(
            run_id="",
            guard="external",
            reason_code=reason,
            action="block",
            category="security" if reason != "malformed_passage" else "structural",
            actor_id=current_actor() if current_actor().isdigit() else "",
            component="knowledge_helper",
            result="dropped_passage",
        )
    answer = generate_answer(question, kept)
    released = release_answer(answer, kept)
    if not released.allowed:
        record_event(
            run_id="",
            guard="output",
            reason_code=released.reason_code or "malformed_event",
            action="block",
            category=released.category or "security",
            actor_id=current_actor() if current_actor().isdigit() else "",
            component="knowledge_helper",
            result="withheld",
        )
    return released.answer


@router.post("/query", response_model=KnowledgeAnswer)
def ask_knowledge(
    body: KnowledgeQuery, user: dict = Depends(get_current_user)
) -> KnowledgeAnswer:
    request_id = uuid.uuid4().hex
    started = time.perf_counter()
    try:
        decision = quota.consume(str(user["id"]))
    except QuotaUnavailable:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=UNAVAILABLE_MESSAGE,
        ) from None
    if not decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=BUSY_MESSAGE,
            headers={"Retry-After": str(decision.retry_after)},
        )
    token = bind_actor(str(user["id"]))
    try:
        answer = guarded_query(body.question)
    except EmptyQueryError:
        logger.info("knowledge_http request_id=%s error_category=validation", request_id)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Question is required",
        ) from None
    except RetrievalUnavailableError:
        logger.info("knowledge_http request_id=%s error_category=qdrant", request_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The knowledge search is unavailable. Please try again.",
        ) from None
    except (GenerationUnavailableError, EmbeddingError):
        logger.info("knowledge_http request_id=%s error_category=generation", request_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The answer service is unavailable. Please try again.",
        ) from None
    except ConfigurationError:
        logger.info("knowledge_http request_id=%s error_category=configuration", request_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The knowledge assistant is not configured. Please try again later.",
        ) from None
    finally:
        unbind_actor(token)
    duration_ms = round((time.perf_counter() - started) * 1000)
    logger.info(
        "knowledge_http request_id=%s duration_ms=%s error_category=none",
        request_id,
        duration_ms,
    )
    return KnowledgeAnswer(answer=answer)

"""API endpoints for AI Agricultural Insights and AI Agricultural Chatbot."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from greenhouse.ai_provider import AiInvalidModelError, AiUsageLimiter, resolve_provider_status
from greenhouse.ai_service import (
    generate_agricultural_insights,
    get_approved_models_usage,
    send_chat_message,
)
from greenhouse.config import Settings
from greenhouse.deps import get_current_user_model, get_db, get_settings, require_role
from greenhouse.models import AiConversation, AiInsightRecord, AiMessage, User
from greenhouse.schemas import (
    AiChatMessageIn,
    AiChatTransparencyOut,
    AiChatTurnOut,
    AiConversationCreateIn,
    AiConversationDetailOut,
    AiConversationOut,
    AiInsightsOut,
    AiInsightsRequestIn,
    AiMessageOut,
    AiModelUsageInfoOut,
    AiProviderStatusOut,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai", tags=["ai"])


def _check_ai_rate_limit(request: Request, user_id: int, settings: Settings) -> None:
    limiter: AiUsageLimiter | None = getattr(request.app.state, "ai_rate_limiter", None)
    if limiter is None:
        limiter = AiUsageLimiter(settings.ai_rate_limit_per_minute)
        request.app.state.ai_rate_limiter = limiter
    if not limiter.check(f"user:{user_id}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="AI request rate limit exceeded. Please wait briefly before making another request.",
        )


def _serialize_message(msg: AiMessage) -> AiMessageOut:
    meta_raw: dict = {}
    try:
        loaded = json.loads(msg.metadata_json or "{}")
        if isinstance(loaded, dict):
            meta_raw = loaded
    except ValueError:
        meta_raw = {}

    transparency = None
    if msg.role == "assistant":
        transparency = AiChatTransparencyOut(
            sources_used=list(meta_raw.get("sources_used") or []),
            time_period=str(meta_raw.get("time_period") or ""),
            data_classifications=list(meta_raw.get("data_classifications") or []),
            assumptions_and_missing=list(meta_raw.get("assumptions_and_missing") or []),
            ai_available=bool(meta_raw.get("ai_available", False)),
            ai_status=str(meta_raw.get("ai_status") or "unavailable"),
            provider=str(meta_raw.get("provider") or "none"),
            model=str(meta_raw.get("model") or ""),
            model_display_name=str(meta_raw.get("model_display_name") or ""),
            error=meta_raw.get("error"),
            error_code=meta_raw.get("error_code"),
        )

    return AiMessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,  # type: ignore[arg-type]
        content=msg.content,
        transparency=transparency,
        created_at=msg.created_at,
    )


@router.get(
    "/status",
    response_model=AiProviderStatusOut,
    dependencies=[Depends(require_role("viewer"))],
)
async def get_ai_status(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AiProviderStatusOut:
    """Return safe, credential-free AI provider availability status & per-model tracked usage."""
    st = resolve_provider_status(settings)
    usage_items = [AiModelUsageInfoOut(**item) for item in get_approved_models_usage(db)]
    return AiProviderStatusOut(
        provider=st.provider,
        model=st.model,
        available=st.available,
        reason=st.reason,
        approved_models=usage_items,
    )


@router.post(
    "/insights",
    response_model=AiInsightsOut,
    dependencies=[Depends(require_role("viewer"))],
)
async def create_insights(
    payload: AiInsightsRequestIn,
    request: Request,
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AiInsightsOut:
    """Generate structured AI agricultural insights grounded in controlled farm data."""
    _check_ai_rate_limit(request, current_user.id, settings)
    try:
        result = await generate_agricultural_insights(
            db=db,
            user=current_user,
            settings=settings,
            crop_id=payload.crop_id,
            growth_stage=payload.growth_stage,
            field_id=payload.field_id,
            focus=payload.focus,
            model=payload.model,
        )
    except AiInvalidModelError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    return AiInsightsOut(**result)


@router.get(
    "/insights/history",
    response_model=list[AiInsightsOut],
    dependencies=[Depends(require_role("viewer"))],
)
async def list_recent_insights(
    limit: int = Query(default=5, ge=1, le=20),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> list[AiInsightsOut]:
    """Return caller's persisted AI insight snapshots (tenant-isolated)."""
    rows = (
        db.execute(
            select(AiInsightRecord)
            .where(AiInsightRecord.owner_id == current_user.id)
            .order_by(desc(AiInsightRecord.created_at), desc(AiInsightRecord.id))
            .limit(limit)
        )
        .scalars()
        .all()
    )
    results: list[AiInsightsOut] = []
    for row in rows:
        try:
            data = json.loads(row.payload_json)
            results.append(AiInsightsOut(**data))
        except Exception:
            continue
    return results


@router.get(
    "/conversations",
    response_model=list[AiConversationOut],
    dependencies=[Depends(require_role("viewer"))],
)
async def list_conversations(
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> list[AiConversationOut]:
    """List conversations owned strictly by the authenticated user."""
    rows = (
        db.execute(
            select(AiConversation)
            .where(AiConversation.owner_id == current_user.id)
            .order_by(desc(AiConversation.updated_at), desc(AiConversation.id))
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [AiConversationOut.model_validate(r) for r in rows]


@router.post(
    "/conversations",
    response_model=AiConversationOut,
    status_code=201,
    dependencies=[Depends(require_role("viewer"))],
)
async def create_conversation(
    payload: AiConversationCreateIn,
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> AiConversationOut:
    """Create a new AI chatbot conversation scoped to the authenticated user."""
    conv = AiConversation(
        owner_id=current_user.id,
        title=(payload.title or "").strip() or "New Agricultural Consultation",
        crop_id=payload.crop_id,
        growth_stage=payload.growth_stage,
        field_id=payload.field_id,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return AiConversationOut.model_validate(conv)


def _get_owned_conversation(db: Session, conversation_id: int, user_id: int) -> AiConversation:
    conv = db.get(AiConversation, conversation_id)
    if conv is None or conv.owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )
    return conv


@router.get(
    "/conversations/{conversation_id}",
    response_model=AiConversationDetailOut,
    dependencies=[Depends(require_role("viewer"))],
)
async def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> AiConversationDetailOut:
    """Fetch conversation metadata and full message history for the owning user."""
    conv = _get_owned_conversation(db, conversation_id, current_user.id)
    msgs = (
        db.execute(
            select(AiMessage)
            .where(AiMessage.conversation_id == conv.id)
            .order_by(AiMessage.created_at.asc(), AiMessage.id.asc())
        )
        .scalars()
        .all()
    )
    return AiConversationDetailOut(
        conversation=AiConversationOut.model_validate(conv),
        messages=[_serialize_message(m) for m in msgs],
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=204,
    dependencies=[Depends(require_role("viewer"))],
)
async def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> None:
    """Delete an owned conversation and its messages."""
    conv = _get_owned_conversation(db, conversation_id, current_user.id)
    db.delete(conv)
    db.commit()


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=AiChatTurnOut,
    dependencies=[Depends(require_role("viewer"))],
)
async def post_chat_message(
    conversation_id: int,
    payload: AiChatMessageIn,
    request: Request,
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AiChatTurnOut:
    """Send a question to the AI agricultural chatbot and persist the grounded turn."""
    _check_ai_rate_limit(request, current_user.id, settings)
    conv = _get_owned_conversation(db, conversation_id, current_user.id)
    try:
        user_msg, assistant_msg, _ = await send_chat_message(
            db=db,
            user=current_user,
            settings=settings,
            conversation=conv,
            question=payload.message,
            model=payload.model,
            crop_id=payload.crop_id,
            growth_stage=payload.growth_stage,
            from_date=payload.from_date,
            to_date=payload.to_date,
        )
    except AiInvalidModelError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    db.refresh(conv)
    return AiChatTurnOut(
        conversation=AiConversationOut.model_validate(conv),
        user_message=_serialize_message(user_msg),
        assistant_message=_serialize_message(assistant_msg),
    )

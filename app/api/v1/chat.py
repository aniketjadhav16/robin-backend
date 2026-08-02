import uuid

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.rate_limit import limiter
from app.core.supabase_auth import AuthenticatedUser
from app.schemas.chat import ChatConversationOut, ChatMessageCreate, ChatMessageOut
from app.services import chat_service, profile_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/conversations", response_model=list[ChatConversationOut])
async def list_conversations(
    user: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await chat_service.list_conversations(db, user.id)


@router.get("/conversations/{conversation_id}/messages", response_model=list[ChatMessageOut])
async def list_messages(
    conversation_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await chat_service.list_conversation_messages(db, user.id, conversation_id)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await chat_service.delete_conversation(db, user.id, conversation_id)


@router.post("/messages")
@limiter.limit("20/minute")
async def send_message(
    request: Request,
    data: ChatMessageCreate,
    conversation_id: uuid.UUID | None = None,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await profile_service.get_or_create_profile(db, user.id)
    monthly_income = float(profile.monthly_income) if profile.monthly_income else None
    return StreamingResponse(
        chat_service.stream_reply(
            db, user.id, profile.currency, monthly_income, conversation_id, data.message
        ),
        media_type="text/event-stream",
    )

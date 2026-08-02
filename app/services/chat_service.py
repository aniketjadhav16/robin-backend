import json
import uuid
from collections.abc import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import ensure_found
from app.integrations import groq_client
from app.models.chat import ChatConversation, ChatMessage
from app.models.goal import SavingsGoal
from app.models.transaction import Transaction
from app.services import analytics_service, budget_service
from app.utils.currency_utils import format_amount


async def _build_financial_context(
    db: AsyncSession, user_id: uuid.UUID, currency: str, monthly_income: float | None
) -> str:
    """Compact summary grounding the assistant -- never the full transaction table."""
    summary = await analytics_service.get_monthly_summary(db, user_id)
    if monthly_income:
        current_balance = monthly_income - summary.total_expense
        balance_lines = (
            f"Monthly income: {format_amount(monthly_income, currency)}\n"
            f"Spent this month: {format_amount(summary.total_expense, currency)}\n"
            f"Current balance: {format_amount(current_balance, currency)}\n\n"
        )
    else:
        balance_lines = "Monthly income: not set by the user yet\n\n"

    recent_result = await db.execute(
        select(Transaction)
        .where(Transaction.user_id == user_id, Transaction.deleted_at.is_(None))
        .order_by(Transaction.date.desc())
        .limit(10)
    )
    recent_lines = [
        f"- {t.date.date()} {t.merchant_name or t.description or 'transaction'}: "
        f"{format_amount(float(t.amount), t.currency)} ({t.type})"
        for t in recent_result.scalars().all()
    ]

    goals_result = await db.execute(
        select(SavingsGoal).where(SavingsGoal.user_id == user_id, SavingsGoal.status == "active")
    )
    goal_lines = [
        f"- {g.name}: {format_amount(float(g.current_amount), currency)} of "
        f"{format_amount(float(g.target_amount), currency)}"
        for g in goals_result.scalars().all()
    ]

    budget_progress = await budget_service.list_budget_progress(db, user_id)
    budget_lines = [
        f"- {bp.category_name}: {format_amount(bp.spent, currency)} of "
        f"{format_amount(float(bp.budget.amount_limit), currency)} ({bp.used_pct:.0f}% used)"
        for bp in budget_progress
    ]

    return (
        balance_lines +
        "Recent transactions:\n" + ("\n".join(recent_lines) or "none") + "\n\n"
        "Active budgets:\n" + ("\n".join(budget_lines) or "none") + "\n\n"
        "Active savings goals:\n" + ("\n".join(goal_lines) or "none")
    )


async def get_or_create_conversation(
    db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID | None
) -> ChatConversation:
    if conversation_id:
        result = await db.execute(
            select(ChatConversation).where(
                ChatConversation.id == conversation_id, ChatConversation.user_id == user_id
            )
        )
        return ensure_found(result.scalar_one_or_none())

    conversation = ChatConversation(user_id=user_id)
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


async def list_conversations(db: AsyncSession, user_id: uuid.UUID) -> list[ChatConversation]:
    result = await db.execute(
        select(ChatConversation)
        .where(ChatConversation.user_id == user_id)
        .order_by(ChatConversation.created_at.desc())
    )
    return list(result.scalars().all())


async def list_conversation_messages(
    db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> list[ChatMessage]:
    await get_or_create_conversation(db, user_id, conversation_id)  # 404s if not owned
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return list(result.scalars().all())


async def delete_conversation(db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID) -> None:
    conversation = await get_or_create_conversation(db, user_id, conversation_id)  # 404s if not owned
    await db.delete(conversation)  # cascades to chat_messages at the DB level
    await db.commit()


async def stream_reply(
    db: AsyncSession,
    user_id: uuid.UUID,
    currency: str,
    monthly_income: float | None,
    conversation_id: uuid.UUID | None,
    user_message: str,
) -> AsyncIterator[str]:
    """Server-Sent Events stream: a `conversation` event with the conversation id,
    `token` events with reply chunks, then a `done` event. Persists the user
    message immediately and the full assistant reply once streaming completes.
    """
    conversation = await get_or_create_conversation(db, user_id, conversation_id)

    db.add(ChatMessage(conversation_id=conversation.id, role="user", content=user_message))
    await db.commit()

    history_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at.asc())
        .limit(20)
    )
    history = [{"role": m.role, "content": m.content} for m in history_result.scalars().all()]

    context = await _build_financial_context(db, user_id, currency, monthly_income)

    yield f"data: {json.dumps({'type': 'conversation', 'id': str(conversation.id)})}\n\n"

    full_reply = ""
    async for chunk in groq_client.stream_chat_reply(context, history):
        full_reply += chunk
        yield f"data: {json.dumps({'type': 'token', 'text': chunk})}\n\n"

    db.add(ChatMessage(conversation_id=conversation.id, role="assistant", content=full_reply))
    await db.commit()

    yield f"data: {json.dumps({'type': 'done'})}\n\n"

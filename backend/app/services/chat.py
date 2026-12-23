import json
import datetime
from app.db.schemas import SessionLocal, ChatSession, ConversationMessage
from app.services.graph import agent
from app.services.agent_state import AgentState
from app.services.guardrails import shorten

HISTORY_LIMIT = 6      # how many recent messages the Planner gets to see
HISTORY_CHARS = 500    # trim long assistant replies so prompts stay small


def get_or_create_session(db, user_id: str, session_key: str) -> ChatSession:
    row = db.query(ChatSession).filter_by(user_id=user_id, session_id=session_key).first()
    if not row:
        row = ChatSession(user_id=user_id, session_id=session_key)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def history_text(row: ConversationMessage) -> str:
    """What the Planner sees of a message. Answers about files can quote them, so only file names are kept."""
    results = json.loads(row.results_json) if row.role == "assistant" and row.results_json else None
    if results:
        return "Showed these files: " + ", ".join(result["filename"] for result in results)
    return row.content


def load_history(db, chat_session: ChatSession) -> list[dict]:
    rows = (
        db.query(ConversationMessage)
        .filter_by(session_id=chat_session.id)
        .order_by(ConversationMessage.id.desc())
        .limit(HISTORY_LIMIT)
        .all()
    )
    rows.reverse()  # newest-first query, so flip back to oldest-first
    return [{"role": r.role, "content": shorten(history_text(r), HISTORY_CHARS)} for r in rows]


def load_last_results(db, chat_session: ChatSession):
    row = (
        db.query(ConversationMessage)
        .filter(
            ConversationMessage.session_id == chat_session.id,
            ConversationMessage.results_json.isnot(None),
        )
        .order_by(ConversationMessage.id.desc())
        .first()
    )
    return json.loads(row.results_json) if row else None


def save_message(db, chat_session: ChatSession, role: str, content: str, results=None):
    db.add(ConversationMessage(
        session_id=chat_session.id,
        role=role,
        content=content,
        results_json=json.dumps(results, default=str) if results is not None else None,
    ))
    chat_session.last_interaction_at = datetime.datetime.utcnow()
    db.commit()


def run_chat(user_id: str, session_key: str, message: str) -> dict:
    db = SessionLocal()
    try:
        chat_session = get_or_create_session(db, user_id, session_key)
        history = load_history(db, chat_session)
        last_results = load_last_results(db, chat_session)

        state: AgentState = {
            "user_id": user_id,
            "session_id": session_key,
            "user_message": message,
            "conversation_history": history,
            "intent": None,
            "search_results": last_results,   # previous results, so follow-ups work
            "final_answer": None,
        }
        out = agent.invoke(state)

        save_message(db, chat_session, "user", message)
        save_message(db, chat_session, "assistant", out["final_answer"],
                     results=out.get("search_results"))

        return {
            "session_id": session_key,
            "intent": out["intent"],
            "answer": out["final_answer"],
            "results": out.get("search_results"),
        }
    finally:
        db.close()
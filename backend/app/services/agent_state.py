from typing import TypedDict, Optional
class AgentState(TypedDict):
    user_id: str
    session_id: str
    user_message: str
    conversation_history: list[dict]
    intent: Optional[str]
    search_results: Optional[list[dict]] 
    final_answer: Optional[str]
    ''' Putting optional means either it can be None or can be the datatype. 
    Like Optional[list[dict]] for example can be:
    [
        {"title": "FastAPI"},
        {"title": "SQLAlchemy"}
    ]
    or "None"
    '''
# Agent state helps to make the decisions on its own.
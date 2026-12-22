from app.services.llm import get_llm_provider
from app.services.agent_state import AgentState
from app.services.query_scope import extract_folder_scope, is_file_discovery_query
VALID_INTENTS = ["new_search","follow_up","general"]

def build_planner_prompt(user_message:str,conversation_history:list[dict])->str:
    lines = []
    for msg in conversation_history:
        lines.append(f"{msg['role']}:{msg['content']}")
    history_text = "\n".join(lines) if lines else "No prior conversation history."
    return f"""You classify the user's latest message into exactly one label.
    Labels:
    - new_search: the user wants to FIND or LOCATE a file or document by describing it.
    Examples: "where is my resume", "find my TCS NQT registration", "amazon recruitment", "show me invoices from 2025".
    - follow_up: the user refers to files shown earlier, by position or pronoun, such as "open the second one", "summarize that fully", "give me the first one in detail".
    Treat these as follow_up even if you are unsure any files were shown. Another step handles that case.
    - general: greetings, thanks, or questions about what you can do.
    Examples: "hi", "thanks", "what can you do?".

    Conversation so far:
    {history_text}

    Latest user message: {user_message}

    Answer with ONLY one label: new_search, follow_up, or general."""

# Example usage is this: 
'''[
    {"role": "user", "content": "find my amazon files"},
    {"role": "assistant", "content": "found 5 files matching..."}
]'''


def planner_node(state:AgentState)->AgentState:
    if extract_folder_scope(state["user_message"]) or is_file_discovery_query(
        state["user_message"]
    ):
        state["intent"] = "new_search"
        return state

    prompt = build_planner_prompt(state["user_message"],state["conversation_history"])
    llm_provider = get_llm_provider()
    raw_response = llm_provider.generate(prompt)
    cleaned = raw_response.strip().lower().replace("-", "_").replace(" ", "_")
    intent = "general"  # safe fallback
    for valid_intent in VALID_INTENTS:   # must be ["new_search", "follow_up", "general"]
        if valid_intent in cleaned:
            intent = valid_intent
            break

    state["intent"] = intent
    return state

if __name__ == "__main__":
    test_state = AgentState(
        session_id="test_session",
        user_message="find my amazon resume?",
        conversation_history=[],
        intent=None,
        search_results=None,
        final_answer=None
    )

    result_state = planner_node(test_state)
    print(f"Intent classified as : {result_state['intent']}")

    followup_state = AgentState(
        session_id="test_session",
        user_message="open the second one",
        conversation_history=[{"role":"user","content":"find my amazon resume?"},{"role":"assistant","content":"Here are the search results for your query."}],
        intent=None,
        search_results=None,
        final_answer=None
    )

    result_state2 = planner_node(followup_state)
    print(f"Intent classified as : {result_state2['intent']}")
   
from app.services.search import search
from app.services.agent_state import AgentState

def retriever_node(state: AgentState) -> AgentState:
    query = state["user_message"]
    results = search(query)
    state["search_results"] = results

    if not results:
        state["final_answer"] = "No relevant information found."
    else:
        lines = [f"-{r['filename']}" for r in results]
        if any("summary" in r for r in results):
            lines = [f"-{r['filename']}:{r.get('summary','')}" for r in results]
        state["final_answer"] = "Found these files:\n" + "\n".join(lines)

    return state

if __name__ == "__main__":
    test_state: AgentState = {
        "session_id": "test_session",
        "user_message": "find my amazon files",
        "conversation_history": [],
        "intent":"new_search",
        "search_results": None,
        "final_answer": None
    }
    result = retriever_node(test_state)
    print(result["final_answer"])
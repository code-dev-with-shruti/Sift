from langgraph.graph import StateGraph, END
from app.services.agent_state import AgentState
from app.services.planner import planner_node
from app.services.retriever import retriever_node
from app.services.action import action_node
from app.services.general import general_node


def route_by_intent(state: AgentState) -> str:
    intent = (state["intent"] or "").replace("-", "_")
    if intent == "new_search":
        return "retriever"
    if intent == "follow_up":
        return "action"
    return "general"

def build_agent():
    graph = StateGraph(AgentState)

    graph.add_node("planner", planner_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("action", action_node)
    graph.add_node("general", general_node)

    graph.set_entry_point("planner")
    graph.add_conditional_edges(
        "planner",
        route_by_intent,
        {"retriever": "retriever", "action": "action", "general": "general"},
    )

    graph.add_edge("retriever", END)
    graph.add_edge("action", END)
    graph.add_edge("general", END)

    return graph.compile()


agent = build_agent()


if __name__ == "__main__":
    import sys

    user_id = sys.argv[1]  # Supabase user ID

    # Turn 1: a new search
    state1: AgentState = {
        "user_id": user_id, "session_id": "demo", "user_message": "amazon recruitment",
        "conversation_history": [], "intent": None,
        "search_results": None, "final_answer": None,
    }
    out1 = agent.invoke(state1)
    print("INTENT:", out1["intent"])
    print(out1["final_answer"])
    print("=" * 40)

    # Turn 2: a follow-up. We carry the history AND the previous results forward by hand for now.
    history = [
        {"role": "user", "content": "amazon recruitment"},
        {"role": "assistant", "content": out1["final_answer"]},
    ]
    state2: AgentState = {
        "user_id": user_id, "session_id": "demo", "user_message": "give me a detailed summary of the first one",
        "conversation_history": history, "intent": None,
        "search_results": out1["search_results"], "final_answer": None,
    }
    out2 = agent.invoke(state2)
    print("INTENT:", out2["intent"])
    print(out2["final_answer"])
    print("=" * 40)

    # Turn 3: small talk
    state3: AgentState = {
        "user_id": user_id, "session_id": "demo", "user_message": "hi, what can you do?",
        "conversation_history": [], "intent": None,
        "search_results": None, "final_answer": None,
    }
    out3 = agent.invoke(state3)
    print("INTENT:", out3["intent"])
    print(out3["final_answer"])
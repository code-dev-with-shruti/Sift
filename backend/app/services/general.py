from app.services.llm import get_llm_provider
from app.services.agent_state import AgentState


def general_node(state: AgentState) -> AgentState:
    prompt = f"""You are Sift, an assistant that finds files on the user's computer by meaning.
The user said: "{state['user_message']}"

Reply in 1-2 short sentences. If they greet you or ask what you can do, explain that they can
describe a file in plain English (for example "find my TCS NQT registration") and you will search for it.
Do not make up any files."""

    state["final_answer"] = get_llm_provider().generate(prompt).strip()
    return state
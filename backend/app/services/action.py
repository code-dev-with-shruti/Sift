import re
from app.services.llm import get_llm_provider, summarize_file_full
from app.services.search import get_full_file_content, is_kept_private
from app.services.agent_state import AgentState
from app.services.confidential import NOTICE
from app.services.guardrails import shorten

MAX_FULL_CONTENT_CHARS = 30000  # keeps very long PDFs under the LLM's limits


def build_file_identification_prompt(user_message: str, last_results: list[dict]) -> str:
    lines = [f"{i}. {r['filename']}" for i, r in enumerate(last_results, start=1)]
    file_list_text = "\n".join(lines)

    return f"""The user was previously shown this numbered list of files:
{file_list_text}

The user now says: "{user_message}"

Which file number are they referring to? Respond with ONLY the number.
If it is unclear, respond with 0."""


def build_action_type_prompt(user_message: str) -> str:
    return f"""The user said: "{user_message}"

What do they want done with the file? Choose exactly one:
- show (they just want to see or open the file, or its short info)
- full_summary (they want a detailed or full summary of the document)

Respond with ONLY the single label, nothing else."""


def action_node(state: AgentState) -> AgentState:
    last_results = state.get("search_results") or []

    if not last_results:
        state["final_answer"] = "I don't have any previous results to refer to. Try searching first."
        return state

    llm = get_llm_provider()

    # Step 1: which file?
    raw_number = llm.generate(build_file_identification_prompt(state["user_message"], last_results))
    match = re.search(r"\d+", raw_number)
    file_index = int(match.group()) - 1 if match else -1

    if not (0 <= file_index < len(last_results)):
        state["final_answer"] = "I couldn't tell which file you meant. Could you say the number or name?"
        return state

    chosen = last_results[file_index]
    if chosen.get("source") == "drive":
        state["final_answer"] = (
            f"{chosen['filename']}\nOpen in Drive: {chosen['path']}\n\n"
            "Full summaries aren't available for Drive files yet."
        )
        return state

    if is_kept_private(state["user_id"], chosen["file_id"]):
        state["final_answer"] = f"{chosen['filename']}\nPath: {chosen['path']}\n\n{NOTICE}. You can still open it."
        return state

    # Step 2: what do they want done with it?
    raw_action = llm.generate(build_action_type_prompt(state["user_message"])).strip().lower()
    action_type = "full_summary" if "full_summary" in raw_action else "show"

    # Step 3: do it
    if action_type == "full_summary":
        full_content = get_full_file_content(state["user_id"], chosen["file_id"])
        if not full_content:
            state["final_answer"] = f"{chosen['filename']} has no extracted text to summarize."
            return state
        summary = summarize_file_full(chosen["filename"], shorten(full_content, MAX_FULL_CONTENT_CHARS))
        state["final_answer"] = f"{chosen['filename']}\nPath: {chosen['path']}\n\nFull summary:\n{summary}"
    else:
        short = chosen.get("summary") or chosen.get("snippet", "")
        state["final_answer"] = f"{chosen['filename']}\nPath: {chosen['path']}\nSummary: {short}"

    return state


if __name__ == "__main__":
    fake_results = [
        {"file_id": 1177, "filename": "Registration_for_Hiremi_Internship_Recruitment_Drive_2025_Graduating.pdf",
         "path": "C:\\Downloads\\Hiremi.pdf", "summary": "Hiremi is a recruiting firm."},
        {"file_id": 1116, "filename": "Registration_for_Amazon_WoW_Unconventional_Tech_for_2025_&_2026.pdf",
         "path": "C:\\Downloads\\Amazon.pdf", "summary": "Amazon WoW program registration."},
    ]

    for msg in ["open the second one", "give me a detailed summary of the first one"]:
        test_state: AgentState = {
            "user_id": "test", "session_id": "test", "user_message": msg, "conversation_history": [],
            "intent": "follow_up", "search_results": fake_results, "final_answer": None,
        }
        print(action_node(test_state)["final_answer"])
        print("-----")
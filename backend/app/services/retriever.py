import re

from app.services.search import search
from app.services.search import count_java_files_in_folder
from app.services.agent_state import AgentState
from app.services.query_scope import extract_folder_scope

def retriever_node(state: AgentState) -> AgentState:
    query = state["user_message"]
    folder_scope = extract_folder_scope(query)
    results = search(state["user_id"], query, folder_name=folder_scope)
    state["search_results"] = results

    if (
        folder_scope
        and folder_scope.casefold() == "java"
        and re.search(r"\b(?:how many|number of|count)\b", query, re.IGNORECASE)
    ):
        counts = count_java_files_in_folder(state["user_id"], folder_scope)
        if counts["total"] == 0:
            state["final_answer"] = (
                f"I couldn't find indexed Java source files in the {folder_scope} folder. "
                "Check that the folder is selected and run indexing."
            )
        elif counts["indexed"] < counts["total"]:
            state["final_answer"] = (
                f"I found {counts['indexed']} indexed Java source files out of "
                f"{counts['total']} known in the {folder_scope} folder. "
                "That is a file count, not a verified count of problems solved."
            )
        else:
            state["final_answer"] = (
                f"I found {counts['total']} Java source files in the {folder_scope} folder. "
                "Sift can count files, but it doesn't currently track whether each problem is solved."
            )
        return state

    if not results:
        if folder_scope:
            state["final_answer"] = (
                f"I couldn't find a matching file in the {folder_scope} folder. "
                "Check that the folder is selected, contains supported file types, and has been indexed."
            )
        else:
            state["final_answer"] = "No relevant information found."
    else:
        lines = [f"-{r['filename']}" for r in results]
        if any("summary" in r for r in results):
            lines = [f"-{r['filename']}:{r.get('summary','')}" for r in results]
        state["final_answer"] = "Found these files:\n" + "\n".join(lines)

    return state

if __name__ == "__main__":
    import sys
    test_state: AgentState = {
        "user_id": sys.argv[1],  # Supabase user ID
        "session_id": "test_session",
        "user_message": "find my amazon files",
        "conversation_history": [],
        "intent":"new_search",
        "search_results": None,
        "final_answer": None
    }
    result = retriever_node(test_state)
    print(result["final_answer"])
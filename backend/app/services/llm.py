from abc import ABC, abstractmethod
from app.core.config import LLM_PROVIDER, GROQ_API_KEY, GROQ_MODEL_NAME, OLLAMA_MODEL_NAME
from app.services.guardrails import mask
from groq import Groq

class LLMProvider(ABC):
    @abstractmethod
    def generate(self, prompt:str)->str: # it will just basically pass the prompt to the model and receive/return the response back to the user
        pass

class GroqLLM(LLMProvider):
    def generate(self, prompt: str) -> str:
        client = Groq(api_key=GROQ_API_KEY)
        response = client.chat.completions.create(
            model = GROQ_MODEL_NAME,
            messages = [{"role":"user","content":prompt}]
        )
        return response.choices[0].message.content

class GuardedLLM(LLMProvider):
    """The one way to reach an AI model: private details are masked in what goes out and what comes back.

    If masking fails, the error is raised before anything is sent.
    """

    def __init__(self, model: LLMProvider):
        self._model = model

    def generate(self, prompt: str) -> str:
        safe_prompt, found = mask(prompt)
        if found:  # counts only, never the values
            print("[guardrails] masked before sending: " + ", ".join(f"{n} {label}" for label, n in found.items()))
        answer, _ = mask(self._model.generate(safe_prompt) or "")
        return answer

def get_llm_provider() -> LLMProvider:
        if LLM_PROVIDER == "groq":
            return GuardedLLM(GroqLLM())
        elif LLM_PROVIDER == "ollama":
            raise NotImplementedError("Ollama support coming soon")
        else:
            raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER}")

def build_summary_prompt(filename: str,content:str) -> str:
        return f'''Act as an AI Summarizer Assistant which helps in summarizing a file for search results to make things easier for the user.
        Filename: {filename}
        Content:
        {content}
        Write a concise 1-2 sentence summary of the file content above. The summary should be in a way that it can be used for search results. Do not include any extra information or context. Only provide the summary.'''

def summarize_file(filename: str, content:str)->str:
    llm_provider = get_llm_provider()
    prompt = build_summary_prompt(filename, content)
    summary = llm_provider.generate(prompt)
    return summary

def build_full_summary_prompt(filename:str, full_content:str)->str:
     return f''' You are an AI assistant creating a detailed summary of a document.
Filename:{filename}
Full Content:
{full_content}
Write a thorough summary (4-6 sentences) covering the key points, purpose, and any important details of this document.'''

def summarize_file_full(filename:str, full_content:str)->str:
    llm_provider = get_llm_provider()
    prompt = build_full_summary_prompt(filename, full_content)
    return llm_provider.generate(prompt)

if __name__ == "__main__":
    test_summary = summarize_file("resume.pdf", "John Doe, Software Engineer with 5 years experience in Python and React.")
    print(test_summary)
    test_summary2 = summarize_file("Research Paper.pdf", "This research paper discusses the impact of climate change on marine biodiversity, highlighting the decline in coral reefs and fish populations due to rising ocean temperatures and acidification. The drastic change in climate is not only impacting the marine life but also the glacier melting which results in flood causing devasting effects on human life as well as animals.")
    print(test_summary2)
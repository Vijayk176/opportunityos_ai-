"""Optional local LLM (Ollama). Free and offline once a model is pulled; never required.

The project works fully WITHOUT an LLM (extractive answers). When LLM_PROVIDER=ollama the LLM only
REWRITES what the retrieved passages say, must cite them as [1], [2] ..., and its output is checked:
an answer without valid citations is thrown away and the extractive answer is shown instead.
"""
import json
import urllib.error
import urllib.request
from typing import Protocol

from app.core.config import get_settings

SYSTEM_PROMPT = (
    "You answer questions about an opportunity using ONLY the numbered sources given. "
    "Cite every claim with the source number in square brackets, like [1]. "
    "If the sources do not contain the answer, reply with exactly: NOT_FOUND. "
    "Do not use outside knowledge. Keep the answer under 120 words."
)


class LLMError(Exception):
    pass


class LLMProvider(Protocol):
    name: str

    def complete(self, system: str, user: str) -> str: ...


class OllamaProvider:
    def __init__(self, url: str, model: str, timeout: float = 90) -> None:
        self.url, self.model, self.timeout = url.rstrip("/"), model, timeout
        self.name = f"ollama/{model}"

    def complete(self, system: str, user: str) -> str:
        body = json.dumps({"model": self.model, "stream": False, "options": {"temperature": 0},
                           "messages": [{"role": "system", "content": system},
                                        {"role": "user", "content": user}]}).encode()
        request = urllib.request.Request(f"{self.url}/api/chat", data=body,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:  # noqa: S310 (local URL from settings)
                return json.loads(response.read())["message"]["content"].strip()
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
            raise LLMError(f"Ollama did not answer ({type(exc).__name__}). Is 'ollama serve' running?") from exc


def get_llm() -> LLMProvider | None:
    settings = get_settings()
    if settings.llm_provider == "ollama":
        return OllamaProvider(settings.ollama_url, settings.ollama_model)
    return None

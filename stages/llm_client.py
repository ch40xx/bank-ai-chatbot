"""LLM client abstraction for Ollama and Groq."""

from __future__ import annotations

from abc import ABC, abstractmethod

from config.settings import settings


class LLMClient(ABC):
    @abstractmethod
    def complete(self, prompt: str, temperature: float = 0) -> str:
        ...


class OpenAICompatibleClient(LLMClient):
    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        from openai import OpenAI

        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = model

    def complete(self, prompt: str, temperature: float = 0) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
        )
        return response.choices[0].message.content or ""


def get_llm_client() -> LLMClient:
    if settings.llm_provider == "groq":
        return OpenAICompatibleClient(
            base_url="https://api.groq.com/openai/v1",
            api_key=settings.groq_api_key,
            model=settings.groq_model,
        )
    return OpenAICompatibleClient(
        base_url=settings.ollama_base_url,
        api_key="ollama",
        model=settings.ollama_model,
    )

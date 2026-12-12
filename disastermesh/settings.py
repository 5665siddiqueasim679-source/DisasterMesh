"""Runtime settings for the selected LangChain chat-model integration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

from dotenv import load_dotenv

Provider = Literal["groq", "gemini", "ollama"]


@dataclass(frozen=True)
class Settings:
    provider: Provider
    model: str
    ollama_base_url: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        provider = os.getenv("DISASTERMESH_PROVIDER", "groq").strip().lower()
        if provider not in {"groq", "gemini", "ollama"}:
            raise ValueError(
                "DISASTERMESH_PROVIDER must be one of: groq, gemini, ollama"
            )
        defaults = {
            "groq": "openai/gpt-oss-120b",
            "gemini": "gemini-2.5-flash",
            "ollama": "llama3.1",
        }
        return cls(
            provider=provider,  # type: ignore[arg-type]
            model=os.getenv("DISASTERMESH_MODEL", defaults[provider]),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL"),
        )


def build_chat_model(settings: Settings | None = None):
    """Create the configured LangChain chat model, failing clearly if unconfigured."""
    settings = settings or Settings.from_env()
    if settings.provider == "groq":
        if not os.getenv("GROQ_API_KEY"):
            raise RuntimeError("GROQ_API_KEY is required for the Groq provider")
        from langchain_groq import ChatGroq

        return ChatGroq(model=settings.model, temperature=0)
    if settings.provider == "gemini":
        if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
            raise RuntimeError(
                "GOOGLE_API_KEY or GEMINI_API_KEY is required for Gemini"
            )
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(model=settings.model, temperature=0)

    from langchain_ollama import ChatOllama

    options = {"model": settings.model, "temperature": 0}
    if settings.ollama_base_url:
        options["base_url"] = settings.ollama_base_url
    return ChatOllama(**options)

"""
llm.py - Factoria de modelos de lenguaje (LLM).

Configura y devuelve el modelo de lenguaje a utilizar en los agentes.
Soporta OpenAI y Anthropic como providers, seleccionable via variable de entorno.

Uso:
    from src.llm import get_llm
    llm = get_llm()  # Lee LLM_PROVIDER de .env
    llm = get_llm(provider="openai", model="gpt-4o")
"""

from __future__ import annotations

import os
from typing import Optional

from dotenv import load_dotenv

load_dotenv()


def get_llm(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: float = 0.0,
):
    """
    Crea y devuelve una instancia de LLM configurada.

    Args:
        provider: "openai" o "anthropic". Si es None, lee LLM_PROVIDER de .env.
        model: Nombre del modelo. Si es None, usa el default del provider.
        temperature: Temperatura del modelo (0.0 = determinista).

    Returns:
        Instancia de LangChain ChatModel compatible con .invoke() y .with_structured_output().

    Raises:
        ValueError: Si el provider no es soportado o falta la API key.
    """
    provider = provider or os.getenv("LLM_PROVIDER", "openai")
    provider = provider.lower().strip()

    if provider == "openai":
        return _get_openai_llm(model, temperature)
    elif provider == "anthropic":
        return _get_anthropic_llm(model, temperature)
    else:
        raise ValueError(
            f"Provider no soportado: '{provider}'. "
            f"Opciones validas: 'openai', 'anthropic'"
        )


def _get_openai_llm(model: Optional[str], temperature: float):
    """Crea un LLM de OpenAI."""
    from langchain_openai import ChatOpenAI

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "Falta OPENAI_API_KEY en .env. "
            "Obtenla en https://platform.openai.com/api-keys"
        )

    return ChatOpenAI(
        model=model or "gpt-4o-mini",
        temperature=temperature,
        api_key=api_key,
    )


def _get_anthropic_llm(model: Optional[str], temperature: float):
    """Crea un LLM de Anthropic."""
    from langchain_anthropic import ChatAnthropic

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError(
            "Falta ANTHROPIC_API_KEY en .env. "
            "Obtenla en https://console.anthropic.com/"
        )

    return ChatAnthropic(
        model=model or "claude-3-5-sonnet-20241022",
        temperature=temperature,
        api_key=api_key,
    )

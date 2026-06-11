"""
agents/utils.py - Funciones auxiliares compartidas entre agentes.

Utilidades de formateo y calculo que todos los agentes necesitan.
Mantener aqui evita duplicacion y mantiene los modulos de agentes limpios.
"""

from __future__ import annotations

from typing import Optional


def fmt_usd(amount: float) -> str:
    """Formatea un monto como USD legible."""
    return f"${amount:,.2f}"


def pct(part: float, whole: float) -> str:
    """Calcula y formatea un porcentaje."""
    if whole == 0:
        return "0.0%"
    return f"{(part / whole) * 100:.1f}%"


def find_cheaper_model(current_model: str) -> Optional[str]:
    """
    Encuentra un modelo mas barato disponible en el catalogo.

    Mapping de migracion:
        gpt-4o           -> gpt-4o-mini
        claude-3.5-sonnet -> claude-3-haiku
        gpt-4o-mini      -> llama-3-8b
        claude-3-haiku   -> llama-3-8b
    """
    model_tiers = [
        ("gpt-4o", "gpt-4o-mini"),
        ("claude-3.5-sonnet", "claude-3-haiku"),
        ("gpt-4o-mini", "llama-3-8b"),
        ("claude-3-haiku", "llama-3-8b"),
    ]
    for expensive, cheap in model_tiers:
        if current_model == expensive:
            return cheap
    return None


def estimate_latency_impact(old_model: str, new_model: str) -> float:
    """
    Estima el cambio de latencia al cambiar de modelo (en ms).

    Returns:
        Positivo = aumento de latencia, negativo = reduccion.
    """
    model_latency_factor = {
        "gpt-4o": 1.0,
        "gpt-4o-mini": 0.4,
        "claude-3.5-sonnet": 1.1,
        "claude-3-haiku": 0.3,
        "llama-3-8b": 0.2,
    }
    old_factor = model_latency_factor.get(old_model, 1.0)
    new_factor = model_latency_factor.get(new_model, 0.5)
    return (new_factor - old_factor) * 500  # Base de 500ms

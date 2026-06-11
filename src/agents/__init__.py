"""
agents/__init__.py - Package public API.

Re-exporta las funciones de entrada de cada agente para mantener
compatibilidad con imports existentes:

    from src.agents import run_slasher, run_dev_advocate, run_auditor
"""

from src.agents.auditor import run_auditor
from src.agents.advocate import run_dev_advocate
from src.agents.prompts import (
    AUDITOR_SYSTEM_PROMPT,
    DEV_ADVOCATE_SYSTEM_PROMPT,
    SLASHER_SYSTEM_PROMPT,
)
from src.agents.slasher import run_slasher
from src.agents.utils import (
    estimate_latency_impact,
    find_cheaper_model,
    fmt_usd,
    pct,
)

__all__ = [
    # Agent entry points
    "run_slasher",
    "run_dev_advocate",
    "run_auditor",
    # Prompts
    "SLASHER_SYSTEM_PROMPT",
    "DEV_ADVOCATE_SYSTEM_PROMPT",
    "AUDITOR_SYSTEM_PROMPT",
    # Utilities
    "fmt_usd",
    "pct",
    "find_cheaper_model",
    "estimate_latency_impact",
]

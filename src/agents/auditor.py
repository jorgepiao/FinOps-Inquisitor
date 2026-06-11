"""
agents/auditor.py - Agente "The Auditor/Juez" usando LLM.

Rol: Emite veredicto final estructurado via modelo de lenguaje.
El LLM recibe la propuesta del Slasher, la defensa del Dev Advocate,
y opcionalmente el input humano, y genera un Verdict final con acciones.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.agents.prompts import AUDITOR_SYSTEM_PROMPT
from src.llm import get_llm
from src.schema import (
    BenchmarkReport,
    ConflictLevel,
    DebateMessage,
    MitigationAction,
    Severity,
    Verdict,
)


# ---------------------------------------------------------------------------
# Estructura de salida esperada del LLM
# ---------------------------------------------------------------------------

class AuditorActionOutput(BaseModel):
    """Accion individual en el veredicto final."""
    target_node: str = Field(description="Nodo afectado")
    action_type: str = Field(
        description="enable_caching, degrade_model, rate_limit, shutdown, no_action"
    )
    description: str = Field(description="Descripcion de la accion")
    estimated_savings_usd: float = Field(ge=0.0, description="Ahorro en USD")
    risk_level: str = Field(description="low, medium, high, critical")


class AuditorOutput(BaseModel):
    """Salida estructurada completa del agente Auditor."""
    decision: str = Field(
        description="apply_slasher_proposal, uphold_dev_defense, hybrid_resolution, escalate_to_management"
    )
    justification: str = Field(description="Justificacion detallada de la decision")
    mitigation_actions: List[AuditorActionOutput] = Field(
        description="Acciones finales a ejecutar"
    )
    total_estimated_savings_usd: float = Field(
        ge=0.0, description="Ahorro total estimado"
    )
    conflict_level: str = Field(
        description="convergent, mild, o high"
    )
    human_intervention_required: bool = Field(
        description="Si se requirio intervencion humana"
    )


# ---------------------------------------------------------------------------
# Funcion principal del agente
# ---------------------------------------------------------------------------

def run_auditor(
    slasher_verdict: Verdict,
    dev_defense: str,
    report: BenchmarkReport,
    policies: Dict[str, Any],
    human_input: Optional[str] = None,
    debate_history: Optional[List[Dict[str, Any]]] = None,
) -> tuple[Verdict, DebateMessage]:
    """
    Ejecuta el agente Auditor usando un LLM para emitir el veredicto final.

    El LLM recibe:
      - El system prompt del Auditor
      - La propuesta del Slasher
      - La defensa del Dev Advocate
      - El input humano (si existe)
      - Las metricas y politicas

    El LLM responde con el veredicto final estructurado.

    Returns:
        Tupla de (Verdict final, DebateMessage para el historial)
    """
    # Construir el contexto para el LLM
    user_message = _build_user_message(
        slasher_verdict, dev_defense, report, policies, human_input
    )

    # Obtener LLM y generar respuesta estructurada
    llm = get_llm()
    structured_llm = llm.with_structured_output(AuditorOutput)

    messages = [
        SystemMessage(content=AUDITOR_SYSTEM_PROMPT),
        HumanMessage(content=user_message),
    ]

    try:
        response: AuditorOutput = structured_llm.invoke(messages)
    except Exception as e:
        print(f"  [Auditor] Error del LLM: {e}")
        return _empty_response()

    # Convertir acciones del LLM a MitigationAction
    final_actions = []
    for action in response.mitigation_actions:
        try:
            severity = Severity(action.risk_level.lower())
        except ValueError:
            severity = Severity.MEDIUM

        final_actions.append({
            "target_node": action.target_node,
            "action_type": action.action_type,
            "description": action.description,
            "estimated_savings_usd": action.estimated_savings_usd,
            "risk_level": severity,
        })

    # Mapear conflict_level string a enum
    conflict_map = {
        "convergent": ConflictLevel.CONVERGENT,
        "mild": ConflictLevel.MILD_DIVERGENCE,
        "high": ConflictLevel.HIGH_DIVERGENCE,
    }
    conflict = conflict_map.get(
        response.conflict_level.lower(), ConflictLevel.MILD_DIVERGENCE
    )

    verdict = Verdict(
        decision=response.decision,
        justification=response.justification,
        mitigation_actions=final_actions,
        total_estimated_savings_usd=response.total_estimated_savings_usd,
        conflict_level=conflict,
        human_intervention_required=response.human_intervention_required,
    )

    msg = DebateMessage(
        role="auditor",
        content=response.justification,
        metadata={
            "decision": response.decision,
            "conflict_level": response.conflict_level,
            "actions_accepted": len(final_actions),
            "total_savings_usd": response.total_estimated_savings_usd,
            "llm_generated": True,
        },
    )

    return verdict, msg


def _build_user_message(
    slasher_verdict: Verdict,
    dev_defense: str,
    report: BenchmarkReport,
    policies: Dict[str, Any],
    human_input: Optional[str],
) -> str:
    """Construye el mensaje del usuario con todos los datos para el LLM."""
    budget_limit = policies.get("budget_limit_usd", 1000.0)
    target_savings = policies.get("cost_reduction_directives", {}).get(
        "target_savings_pct", 40
    )
    critical_nodes = policies.get("quality_constraints", {}).get(
        "critical_nodes", []
    )

    # Formatear acciones del Slasher
    actions_text = ""
    for i, action in enumerate(slasher_verdict.mitigation_actions, 1):
        actions_text += f"""
  {i}. Nodo: {action.target_node}
     Tipo: {action.action_type}
     Descripcion: {action.description}
     Ahorro: ${action.estimated_savings_usd:.2f}
     Riesgo: {action.risk_level.value}
"""

    # Input humano
    human_section = ""
    if human_input:
        human_section = f"""
INPUT DEL HUMANO:
{human_input}

El input del humano tiene peso decisivo. Integralo en tu veredicto.
Si el humano rechaza una accion sobre un nodo critico, respeta esa decision.
"""

    return f"""
VEREDICTO FINAL - EVALUACION COMPLETA
======================================

PROPUESTA DEL SLASHER:
{actions_text}

DEFENSA DEL DEV ADVOCATE:
{dev_defense}

METRICAS DEL SISTEMA:
- Coste actual: ${report.total_cost_usd:.2f}
- Presupuesto: ${budget_limit:.2f}
- Utilizacion: {report.budget_utilization_pct:.1f}%
- Objetivo de ahorro: {target_savings}%
- Nodos criticos: {', '.join(critical_nodes) if critical_nodes else 'Ninguno'}
{human_section}
INSTRUCCIONES:
Evalua ambas posturas y emite tu veredicto final.
- Si aceptas la propuesta del Slasher, incluye todas las acciones en tu respuesta.
- Si rechazas alguna accion (especialmente en nodos criticos), pon "no_action" y explicar por que.
- Si hay conflicto alto, emite "hybrid_resolution".
- Si el humano dio input, integralo en la decision.
- Siempre cuantifica el ahorro total en USD.
"""


def _empty_response() -> tuple[Verdict, DebateMessage]:
    """Respuesta vacia cuando hay un error."""
    verdict = Verdict(
        decision="uphold_dev_defense",
        justification="No se pudo emitir veredicto (error del LLM).",
        mitigation_actions=[],
        total_estimated_savings_usd=0.0,
        conflict_level=ConflictLevel.CONVERGENT,
    )
    msg = DebateMessage(
        role="auditor",
        content="Error: LLM no respondio correctamente.",
    )
    return verdict, msg

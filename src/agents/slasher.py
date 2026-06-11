"""
agents/slasher.py - Agente "The Slasher" usando LLM.

Rol: Analisis de logs + Propuesta de recorte agresivo via modelo de lenguaje.
El LLM recibe el reporte de metricas y genera un Verdict estructurado
con acciones de mitigacion y ahorros estimados.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.agents.prompts import SLASHER_SYSTEM_PROMPT
from src.llm import get_llm
from src.schema import (
    BenchmarkReport,
    ConflictLevel,
    DebateMessage,
    Severity,
    Verdict,
)


# ---------------------------------------------------------------------------
# Estructura de salida esperada del LLM
# ---------------------------------------------------------------------------

class SlasherActionOutput(BaseModel):
    """Accion individual de mitigacion generada por el LLM."""
    target_node: str = Field(description="ID del nodo afectado")
    action_type: str = Field(
        description="Tipo: enable_caching, degrade_model, rate_limit, shutdown"
    )
    description: str = Field(description="Descripcion concreta de la accion")
    estimated_savings_usd: float = Field(ge=0.0, description="Ahorro estimado en USD")
    risk_level: str = Field(description="low, medium, high, critical")


class SlasherOutput(BaseModel):
    """Salida estructurada completa del agente Slasher."""
    justification: str = Field(
        description="Analisis justificativo de las ineficiencias encontradas"
    )
    actions: List[SlasherActionOutput] = Field(
        description="Lista de acciones de mitigacion propuestas"
    )
    total_estimated_savings_usd: float = Field(
        ge=0.0, description="Ahorro total estimado en USD"
    )


# ---------------------------------------------------------------------------
# Funcion principal del agente
# ---------------------------------------------------------------------------

def run_slasher(
    logs: List[Dict[str, Any]],
    report: BenchmarkReport,
    policies: Dict[str, Any],
) -> tuple[Verdict, DebateMessage]:
    """
    Ejecuta el agente Slasher usando un LLM para generar la propuesta.

    El LLM recibe:
      - El system prompt del Slasher
      - Los datos del reporte de metricas
      - Las politicas corporativas (presupuesto, nodos criticos)

    El LLM responde con un JSON estructurado que se convierte en Verdict.

    Returns:
        Tupla de (Verdict propuesto, DebateMessage para el historial)
    """
    if not report.node_metrics:
        return _empty_response()

    # Construir el contexto para el LLM
    user_message = _build_user_message(report, policies)

    # Obtener LLM y generar respuesta estructurada
    llm = get_llm()
    structured_llm = llm.with_structured_output(SlasherOutput)

    messages = [
        SystemMessage(content=SLASHER_SYSTEM_PROMPT),
        HumanMessage(content=user_message),
    ]

    try:
        response: SlasherOutput = structured_llm.invoke(messages)
    except Exception as e:
        print(f"  [Slasher] Error del LLM: {e}")
        return _empty_response()

    # Convertir respuesta del LLM a schemas del dominio
    actions = []
    for action in response.actions:
        try:
            severity = Severity(action.risk_level.lower())
        except ValueError:
            severity = Severity.MEDIUM

        actions.append({
            "target_node": action.target_node,
            "action_type": action.action_type,
            "description": action.description,
            "estimated_savings_usd": action.estimated_savings_usd,
            "risk_level": severity,
        })

    verdict = Verdict(
        decision="apply_slasher_proposal",
        justification=response.justification,
        mitigation_actions=actions,
        total_estimated_savings_usd=response.total_estimated_savings_usd,
        conflict_level=ConflictLevel.HIGH_DIVERGENCE,
    )

    msg = DebateMessage(
        role="slasher",
        content=response.justification,
        metadata={
            "actions_proposed": len(actions),
            "total_savings_usd": response.total_estimated_savings_usd,
            "llm_generated": True,
        },
    )

    return verdict, msg


def _build_user_message(report: BenchmarkReport, policies: Dict[str, Any]) -> str:
    """Construye el mensaje del usuario con todos los datos para el LLM."""
    budget_limit = policies.get("budget_limit_usd", 1000.0)
    target_savings = policies.get("cost_reduction_directives", {}).get(
        "target_savings_pct", 40
    )
    critical_nodes = policies.get("quality_constraints", {}).get(
        "critical_nodes", []
    )

    # Formatear metricas por nodo
    nodes_text = ""
    for m in report.node_metrics:
        nodes_text += f"""
NODO: {m.node_id}
  - Modelo: {m.model_used}
  - Llamadas: {m.call_count}
  - Tokens entrada: {m.total_input_tokens:,}
  - Tokens salida: {m.total_output_tokens:,}
  - Latencia total: {m.total_latency_ms:,.0f}ms
  - Cache hit ratio: {m.cache_hit_ratio*100:.1f}%
  - Coste estimado: ${m.estimated_cost_usd:.2f}
  - Throughput: {m.tokens_per_second:.0f} tokens/seg
"""

    return f"""
REPORTE DE CONSUMO DE APIs DE IA
================================

RESUMEN:
- Coste total actual: ${report.total_cost_usd:.2f}
- Presupuesto mensual: ${budget_limit:.2f}
- Utilizacion: {report.budget_utilization_pct:.1f}%
- Objetivo de ahorro: {target_savings}%
- Nodo menos eficiente: {report.least_efficient_node}

NODOS CRITICOS (no se deben apagar ni degradar severamente):
{', '.join(critical_nodes) if critical_nodes else 'Ninguno definido'}

METRICAS POR NODO:
{nodes_text}

INSTRUCCIONES:
Analiza estas metricas y genera propuestas de mitigacion para reducir costes.
Puedes proponer: enable_caching, degrade_model, rate_limit, shutdown.
Para cada nodo ineficiente, genera al menos una accion.
El ahorro estimado debe ser realista basado en las metricas.
"""


def _empty_response() -> tuple[Verdict, DebateMessage]:
    """Respuesta vacia cuando no hay datos suficientes."""
    verdict = Verdict(
        decision="uphold_dev_defense",
        justification="No hay datos suficientes para generar propuesta de recortes.",
        mitigation_actions=[],
        total_estimated_savings_usd=0.0,
        conflict_level=ConflictLevel.CONVERGENT,
    )
    msg = DebateMessage(
        role="slasher",
        content="Sin datos de metricas disponibles.",
    )
    return verdict, msg

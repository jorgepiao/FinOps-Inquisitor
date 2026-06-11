"""
agents/advocate.py - Agente "The Dev Advocate" usando LLM.

Rol: Defensa tecnica contra recortes destructivos via modelo de lenguaje.
El LLM recibe la propuesta del Slasher y las metricas reales, y genera
una defensa tecnica estructurada con risk flags y defense points.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from src.agents.prompts import DEV_ADVOCATE_SYSTEM_PROMPT
from src.llm import get_llm
from src.schema import BenchmarkReport, DebateMessage, Verdict


# ---------------------------------------------------------------------------
# Estructura de salida esperada del LLM
# ---------------------------------------------------------------------------

class RiskFlag(BaseModel):
    """Alerta de riesgo detectada en la propuesta del Slasher."""
    node_id: str = Field(description="Nodo afectado")
    severity: str = Field(description="CRITICAL, WARNING, o INFO")
    message: str = Field(description="Descripcion del riesgo con metricas")


class DefensePoint(BaseModel):
    """Punto tecnico aceptable en la propuesta del Slasher."""
    node_id: str = Field(description="Nodo afectado")
    message: str = Field(description="Descripcion del punto aceptable")


class AdvocateOutput(BaseModel):
    """Salida estructurada completa del agente Dev Advocate."""
    risk_flags: List[RiskFlag] = Field(
        description="Alertas de riesgo detectadas"
    )
    defense_points: List[DefensePoint] = Field(
        description="Puntos tecnicos aceptables"
    )
    verdict: str = Field(
        description="ACCEPTABLE, CRITICAL_RISK, o WARNING"
    )
    summary: str = Field(
        description="Resumen del analisis tecnico"
    )


# ---------------------------------------------------------------------------
# Funcion principal del agente
# ---------------------------------------------------------------------------

def run_dev_advocate(
    slasher_verdict: Verdict,
    report: BenchmarkReport,
    policies: Dict[str, Any],
) -> tuple[str, DebateMessage]:
    """
    Ejecuta el agente Dev Advocate usando un LLM para evaluar la propuesta.

    El LLM recibe:
      - El system prompt del Dev Advocate
      - La propuesta del Slasher (acciones y justificacion)
      - Las metricas reales del sistema
      - Las politicas (nodos criticos, umbral de latencia)

    El LLM responde con risk_flags, defense_points y un veredicto.

    Returns:
        Tupla de (texto de defensa, DebateMessage para el historial)
    """
    # Construir el contexto para el LLM
    user_message = _build_user_message(slasher_verdict, report, policies)

    # Obtener LLM y generar respuesta estructurada
    llm = get_llm()
    structured_llm = llm.with_structured_output(AdvocateOutput)

    messages = [
        SystemMessage(content=DEV_ADVOCATE_SYSTEM_PROMPT),
        HumanMessage(content=user_message),
    ]

    try:
        response: AdvocateOutput = structured_llm.invoke(messages)
    except Exception as e:
        print(f"  [Dev Advocate] Error del LLM: {e}")
        return _empty_response()

    # Formatear la defensa como texto legible
    defense_text = _format_defense(response)

    msg = DebateMessage(
        role="advocate",
        content=defense_text,
        metadata={
            "risk_flags_count": len(response.risk_flags),
            "defense_points_count": len(response.defense_points),
            "verdict": response.verdict,
            "llm_generated": True,
        },
    )

    return defense_text, msg


def _format_defense(response: AdvocateOutput) -> str:
    """Formatea la respuesta del LLM como texto legible."""
    lines = ["ANALISIS TECNICO DE LA PROPUESTA DEL SLASHER:\n"]

    if response.risk_flags:
        lines.append(f"[!] ALERTAS CRITICAS ({len(response.risk_flags)}):")
        for flag in response.risk_flags:
            lines.append(f"  [{flag.severity}] {flag.node_id}: {flag.message}")
        lines.append("")

    if response.defense_points:
        lines.append(f"[OK] PUNTOS ACEPTABLES ({len(response.defense_points)}):")
        for point in response.defense_points:
            lines.append(f"  [+] {point.node_id}: {point.message}")
        lines.append("")

    lines.append(f"VEREDICTO DEL DEV ADVOCATE: {response.verdict}")
    lines.append(f"\nRESUMEN: {response.summary}")

    return "\n".join(lines)


def _empty_response() -> tuple[str, DebateMessage]:
    """Respuesta vacia cuando hay un error."""
    text = "No se pudo evaluar la propuesta del Slasher (error del LLM)."
    msg = DebateMessage(role="advocate", content=text)
    return text, msg


def _build_user_message(
    slasher_verdict: Verdict,
    report: BenchmarkReport,
    policies: Dict[str, Any],
) -> str:
    """Construye el mensaje del usuario con todos los datos para el LLM."""
    critical_nodes = policies.get("quality_constraints", {}).get(
        "critical_nodes", []
    )
    max_latency = policies.get("quality_constraints", {}).get(
        "max_acceptable_latency_ms", 2000
    )
    min_uptime = policies.get("quality_constraints", {}).get(
        "min_uptime_required_pct", 99.5
    )

    # Formatear acciones del Slasher
    actions_text = ""
    for i, action in enumerate(slasher_verdict.mitigation_actions, 1):
        actions_text += f"""
  {i}. Nodo: {action.target_node}
     Tipo: {action.action_type}
     Descripcion: {action.description}
     Ahorro estimado: ${action.estimated_savings_usd:.2f}
     Riesgo: {action.risk_level.value}
"""

    # Formatear metricas relevantes
    metrics_text = ""
    for m in report.node_metrics:
        metrics_text += f"""
  - {m.node_id}: {m.model_used} | {m.call_count} llamadas
    Cache: {m.cache_hit_ratio*100:.1f}% | Latencia: {m.total_latency_ms/m.call_count:.0f}ms/call
    Coste: ${m.estimated_cost_usd:.2f}
"""

    return f"""
PROPUESTA DEL SLASHER PARA EVALUAR
===================================

ACCIONES PROPUESTAS:
{actions_text}

METRICAS ACTUALES DEL SISTEMA:
{metrics_text}

POLITICAS CORPORATIVAS:
- Nodos criticos (no degradar severamente): {', '.join(critical_nodes) if critical_nodes else 'Ninguno'}
- Latencia maxima aceptable: {max_latency}ms
- Uptime minimo requerido: {min_uptime}%

INSTRUCCIONES:
Evalua cada accion propuesta por el Slasher. Para cada una, determina:
1. Si afecta un nodo critico -> es un RIESGO CRITICO
2. Si incrementa latencia por encima de {max_latency}ms -> es ADVERTENCIA
3. Si es viable sin comprometer calidad -> es ACEPTABLE

Cita metricas especificas para respaldar cada punto.
"""

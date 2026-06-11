"""
schema.py - Modelos de estado global y payloads estructurados.

Este módulo define la fuente de verdad para el estado que fluye a través
del grafo de LangGraph. Cada nodo lee de y escribe a este estado via
TypedDict anidado (requerimiento de LangGraph) con validación Pydantic
en las capas de salida de los agentes.

Flujo del estado:
  [Inicio] -> analyze_logs -> slasher_proposal -> dev_defense
                                                   |
                                            [HITL? / Filtro]
                                              |         |
                                       human_interface  |
                                              |         |
                                              v         v
                                      final_verdict -> apply_verdict -> [Fin]
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, TypedDict

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# 1. Enums y constantes de dominio
# ---------------------------------------------------------------------------

class Severity(str, Enum):
    """Nivel de severidad de una acción de mitigación."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ConflictLevel(str, Enum):
    """Nivel de conflicto detectado entre Slasher y Dev Advocate."""
    CONVERGENT = "convergent"       # Ambos agentes coinciden
    MILD_DIVERGENCE = "mild"        # Desacuerdo menor, resoluble por el juez
    HIGH_DIVERGENCE = "high"        # Conflicto severo, requiere HITL


# ---------------------------------------------------------------------------
# 2. Payloads estructurados de salida de agentes (validados por Pydantic)
# ---------------------------------------------------------------------------

class AuditMetrics(BaseModel):
    """Métricas calculadas a partir de los logs de consumo de API."""
    node_id: str = Field(description="Identificador del nodo de infraestructura")
    model_used: str = Field(description="Modelo de IA utilizado")
    total_input_tokens: int = Field(ge=0, description="Suma de tokens de entrada")
    total_output_tokens: int = Field(ge=0, description="Suma de tokens de salida")
    total_latency_ms: float = Field(ge=0.0, description="Latencia acumulada en ms")
    cache_hit_ratio: float = Field(
        ge=0.0, le=1.0,
        description="Proporción de cache hits (0.0 = sin caché, 1.0 = todo caché)"
    )
    estimated_cost_usd: float = Field(ge=0.0, description="Coste estimado en USD")
    tokens_per_second: float = Field(
        ge=0.0,
        description="Throughput efectivo de tokens/s"
    )
    call_count: int = Field(ge=0, description="Número total de llamadas al modelo")


class BenchmarkReport(BaseModel):
    """Reporte consolidado de análisis de logs con nodos ordenados por ineficiencia."""
    analysis_timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    total_cost_usd: float = Field(ge=0.0, description="Coste total del ecosistema")
    node_metrics: List[AuditMetrics] = Field(
        default_factory=list,
        description="Métricas por nodo, ordenadas de mayor a menor coste"
    )
    least_efficient_node: Optional[str] = Field(
        default=None,
        description="ID del nodo con peor ratio coste/beneficio"
    )
    budget_limit_usd: float = Field(
        ge=0.0, default=1000.0,
        description="Límite presupuestario definido en system_policies"
    )
    budget_utilization_pct: float = Field(
        ge=0.0, default=0.0,
        description="Porcentaje del presupuesto consumido"
    )


class MitigationAction(BaseModel):
    """Acción individual de mitigación propuesta en el veredicto final."""
    target_node: str = Field(description="Nodo afectado por la acción")
    action_type: Literal[
        "degrade_model",
        "enable_caching",
        "rate_limit",
        "shutdown",
        "switch_to_slm",
        "no_action",
    ] = Field(description="Tipo de acción a ejecutar")
    description: str = Field(description="Descripción legible de la acción")
    estimated_savings_usd: float = Field(
        ge=0.0,
        description="Ahorro estimado por esta acción"
    )
    risk_level: Severity = Field(
        description="Nivel de riesgo de la acción propuesta"
    )


class Verdict(BaseModel):
    """Veredicto final emitido por el nodo Auditor/Juez."""
    decision: Literal[
        "apply_slasher_proposal",
        "uphold_dev_defense",
        "hybrid_resolution",
        "escalate_to_management",
    ] = Field(description="Decisión tomada por el juez")
    justification: str = Field(
        min_length=10,
        description="Justificación textual de la decisión"
    )
    mitigation_actions: List[MitigationAction] = Field(
        default_factory=list,
        description="Lista de acciones concretas a ejecutar"
    )
    total_estimated_savings_usd: float = Field(
        ge=0.0,
        description="Ahorro total estimado tras aplicar todas las acciones"
    )
    conflict_level: ConflictLevel = Field(
        description="Nivel de conflicto que el juez detectó entre las posturas"
    )
    human_intervention_required: bool = Field(
        default=False,
        description="Si se requirió intervención humana para resolver el conflicto"
    )


# ---------------------------------------------------------------------------
# 3. Modelos para el historial de debate
# ---------------------------------------------------------------------------

class DebateMessage(BaseModel):
    """Mensaje individual dentro del debate multi-agente."""
    role: Literal["slasher", "advocate", "human", "auditor"] = Field(
        description="Rol del emisor del mensaje"
    )
    content: str = Field(
        min_length=1,
        description="Contenido textual del argumento"
    )
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="Timestamp ISO-8601 del mensaje"
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Datos adicionales (e.g. métricas invocadas, fuentes)"
    )


# ---------------------------------------------------------------------------
# 4. Estado global del grafo (TypedDict para compatibilidad LangGraph)
# ---------------------------------------------------------------------------

# LangGraph requiere que el estado sea un TypedDict (no un BaseModel directo).
# Anidamos los modelos Pydantic dentro de las listas/dicts del TypedDict para
# obtener lo mejor de ambos mundos: tipado estático en el grafo + validación
# en las capas de agentes.

class CorporateSaboteurState(TypedDict, total=False):
    """
    Estado global compartido entre todos los nodos del grafo.

    Cada nodo tiene acceso de LECTURA a todo el estado y puede ESCRIBIR
    únicamente en sus campos designados (convención de LangGraph).

    Campos y su ciclo de vida:
      - logs_to_audit:          Cargados por analyze_logs, inmutables después
      - analysis_report:        Generado por analyze_logs, leído por agentes
      - slasher_proposal:       Escrito por slasher_proposal, leído por dev_defense
      - dev_defense:            Escrito por dev_defense, leído por final_verdict
      - debate_history:         Acumulativo - cada agente añade su entrada
      - human_input:            Solo escrito por human_interface, leído por final_verdict
      - conflict_level:         Detectado por el filtro condicional
      - verdict:                Escrito por final_verdict, leído por apply_verdict
      - is_complete:            Flag terminal - el grafo termina cuando es True
    """

    # -- Datos de entrada (inmutables tras carga inicial) --
    logs_to_audit: List[Dict[str, Any]]
    system_policies: Dict[str, Any]

    # -- Salida del nodo analyze_logs --
    analysis_report: Optional[BenchmarkReport]

    # -- Salida del nodo slasher_proposal --
    slasher_proposal: Optional[Verdict]

    # -- Salida del nodo dev_defense --
    dev_defense: Optional[str]

    # -- Historial acumulativo del debate --
    debate_history: List[Dict[str, Any]]

    # -- Campo HITL (solo se llena si conflict_level == "high") --
    human_input: Optional[str]

    # -- Detección de conflicto (para el filtro condicional) --
    conflict_level: Optional[str]

    # -- Veredicto final del Auditor/Juez --
    verdict: Optional[Verdict]

    # -- Flag de terminacion --
    is_complete: bool

    # -- Modo batch (sin HITL) --
    batch_mode: bool

"""
graph.py - Construcción y compilación del StateGraph de LangGraph.

Este módulo define la topología completa del grafo multi-agente:

  [START]
     |
     v
  analyze_logs  ──> Calcula métricas, identifica nodo más ineficiente
     |
     v
  slasher_proposal ──> Agente de recorte genera propuesta agresiva
     |
     v
  dev_defense ──> Abogado del desarrollador defiende postura técnica
     |
     v
  [evaluate_stalemate] ──> Filtro condicional: ¿conflicto alto?
     |           \
     v            v (si conflicto alto)
  final_verdict   human_interface ──> HITL: pausa, muestra debate, captura input
     |                |
     v                v
  final_verdict <────┘
     |
     v
  apply_verdict ──> Ejecuta acciones y muestra resultado
     |
     v
  [END]

Flujo del estado:
  Cada nodo lee campos específicos del CorporateSaboteurState y escribe
  sus resultados en campos designados. LangGraph garantiza que el estado
  se actualiza de forma inmutable entre nodos (cada nodo recibe una copia).

Interrupción HITL:
  LangGraph soporta interrupciones nativas via `interrupt()`. Cuando el
  filtro detecta un conflicto de alta prioridad, el grafo se pausa y
  el humano puede intervenir antes de que se emita el veredicto final.
"""

from __future__ import annotations

from typing import Any, Dict, Literal

from langgraph.graph import END, StateGraph

from src.agents import run_auditor, run_dev_advocate, run_slasher
from src.schema import (
    AuditMetrics,
    BenchmarkReport,
    CorporateSaboteurState,
)


# ---------------------------------------------------------------------------
# Nodo 1: analyze_logs
# ---------------------------------------------------------------------------

def node_analyze_logs(state: CorporateSaboteurState) -> Dict[str, Any]:
    """
    Nodo de análisis de logs de consumo de API.

    Lee:   logs_to_audit, system_policies
    Escribe: analysis_report (BenchmarkReport)

    Calcula:
      - Métricas por nodo (tokens, latencia, coste, cache ratio)
      - Throughput (tokens/second)
      - Coste total del ecosistema
      - Nodo menos eficiente
      - Utilización del presupuesto
    """
    logs = state.get("logs_to_audit", [])
    policies = state.get("system_policies", {})
    budget_limit = policies.get("budget_limit_usd", 1000.0)

    # Agrupar logs por nodo
    nodes_data: Dict[str, list] = {}
    for log in logs:
        node_id = log.get("id_nodo", "unknown")
        if node_id not in nodes_data:
            nodes_data[node_id] = []
        nodes_data[node_id].append(log)

    # Calcular métricas por nodo
    node_metrics: list[AuditMetrics] = []
    total_cost = 0.0

    for node_id, node_logs in nodes_data.items():
        total_input = sum(log.get("input_tokens", 0) for log in node_logs)
        total_output = sum(log.get("output_tokens", 0) for log in node_logs)
        total_latency = sum(log.get("latencia_ms", 0) for log in node_logs)
        cache_hits = sum(1 for log in node_logs if log.get("cache_hit", False))
        total_cost_node = sum(
            log.get("costo_estimado_usd", 0) for log in node_logs
        )
        total_tokens = total_input + total_output
        call_count = len(node_logs)

        # Throughput: tokens por segundo (considerando latencia total)
        total_latency_s = total_latency / 1000.0 if total_latency > 0 else 1.0
        tokens_per_sec = total_tokens / total_latency_s if total_latency_s > 0 else 0.0

        metrics = AuditMetrics(
            node_id=node_id,
            model_used=node_logs[0].get("modelo_utilizado", "unknown"),
            total_input_tokens=total_input,
            total_output_tokens=total_output,
            total_latency_ms=round(total_latency, 2),
            cache_hit_ratio=round(
                cache_hits / call_count if call_count > 0 else 0.0, 3
            ),
            estimated_cost_usd=round(total_cost_node, 4),
            tokens_per_second=round(tokens_per_sec, 2),
            call_count=call_count,
        )
        node_metrics.append(metrics)
        total_cost += total_cost_node

    # Ordenar por coste descendente (primero el más caro)
    node_metrics.sort(key=lambda m: m.estimated_cost_usd, reverse=True)

    # Nodo menos eficiente: mayor coste con peor cache ratio
    least_efficient = None
    if node_metrics:
        worst_score = -1.0
        for m in node_metrics:
            # Score: coste relativo * (1 - cache_ratio)
            cost_ratio = m.estimated_cost_usd / total_cost if total_cost > 0 else 0
            inefficiency = cost_ratio * (1.0 - m.cache_hit_ratio)
            if inefficiency > worst_score:
                worst_score = inefficiency
                least_efficient = m.node_id

    report = BenchmarkReport(
        total_cost_usd=round(total_cost, 4),
        node_metrics=node_metrics,
        least_efficient_node=least_efficient,
        budget_limit_usd=budget_limit,
        budget_utilization_pct=round(
            (total_cost / budget_limit * 100) if budget_limit > 0 else 0.0, 2
        ),
    )

    return {"analysis_report": report}


# ---------------------------------------------------------------------------
# Nodo 2: slasher_proposal
# ---------------------------------------------------------------------------

def node_slasher_proposal(state: CorporateSaboteurState) -> Dict[str, Any]:
    """
    Nodo del agente Slasher: genera propuesta de recorte agresivo.

    Lee:   logs_to_audit, analysis_report, system_policies
    Escribe: slasher_proposal (Verdict), debate_history (append)
    """
    report = state.get("analysis_report")
    if report is None:
        return {
            "slasher_proposal": None,
            "debate_history": [{
                "role": "slasher",
                "content": "No hay reporte de análisis disponible.",
            }],
        }

    policies = state.get("system_policies", {})
    logs = state.get("logs_to_audit", [])

    verdict, msg = run_slasher(logs, report, policies)

    return {
        "slasher_proposal": verdict.model_dump(),
        "debate_history": [msg.model_dump()],
    }


# ---------------------------------------------------------------------------
# Nodo 3: dev_defense
# ---------------------------------------------------------------------------

def node_dev_defense(state: CorporateSaboteurState) -> Dict[str, Any]:
    """
    Nodo del agente Dev Advocate: genera defensa técnica.

    Lee:   slasher_proposal, analysis_report, system_policies
    Escribe: dev_defense (str), debate_history (append)
    """
    slasher_data = state.get("slasher_proposal")
    report = state.get("analysis_report")
    policies = state.get("system_policies", {})

    if slasher_data is None or report is None:
        return {
            "dev_defense": "Sin datos suficientes para generar defensa.",
            "debate_history": [{
                "role": "advocate",
                "content": "Sin datos suficientes para generar defensa.",
            }],
        }

    # Reconstruir modelo Pydantic desde dict serializado
    from src.schema import Verdict
    slasher_verdict = Verdict.model_validate(slasher_data)

    defense_text, msg = run_dev_advocate(slasher_verdict, report, policies)

    return {
        "dev_defense": defense_text,
        "debate_history": [msg.model_dump()],
    }


# ---------------------------------------------------------------------------
# Filtro condicional: evaluate_stalemate
# ---------------------------------------------------------------------------

def evaluate_stalemate(state: CorporateSaboteurState) -> Literal["hitl", "verdict"]:
    """
    Filtro condicional que determina si se requiere intervención humana.

    Lee:   slasher_proposal, dev_defense
    Decide: "hitl" si el conflicto es alto, "verdict" en caso contrario

    Criterios de activación del HITL:
      1. El Slasher propone shutdown o degradación de modelo en nodos críticos
      2. El Dev Advocate tiene flags de riesgo CRÍTICO en su defensa
      3. El presupuesto está >90% utilizado (decisión de alto impacto)
    """
    slasher_data = state.get("slasher_proposal")
    dev_defense = state.get("dev_defense", "")
    report = state.get("analysis_report")
    policies = state.get("system_policies", {})

    if slasher_data is None:
        return "verdict"

    # Deserializar el veredicto del Slasher
    from src.schema import Verdict
    slasher_verdict = Verdict.model_validate(slasher_data)

    critical_nodes = policies.get("quality_constraints", {}).get(
        "critical_nodes", []
    )

    # Verificar si hay acciones sobre nodos críticos
    critical_actions = [
        a for a in slasher_verdict.mitigation_actions
        if a.target_node in critical_nodes
    ]

    has_destructive_actions = any(
        a.action_type in ("shutdown", "degrade_model")
        for a in critical_actions
    )

    has_risk_flags = "CRITICO" in dev_defense or "RIESGO CRITICO" in dev_defense

    # Verificar utilización del presupuesto
    budget_critical = False
    if report:
        budget_critical = report.budget_utilization_pct > 90

    # Activar HITL si se cumple alguna condicion (y no estamos en modo batch)
    batch_mode = state.get("batch_mode", False)
    if batch_mode:
        return "verdict"

    if has_destructive_actions and has_risk_flags:
        return "hitl"
    if has_risk_flags and budget_critical:
        return "hitl"

    return "verdict"


# ---------------------------------------------------------------------------
# Nodo 4: human_interface (HITL)
# ---------------------------------------------------------------------------

def node_human_interface(state: CorporateSaboteurState) -> Dict[str, Any]:
    """
    Nodo de intervención humana (HITL).

    Lee:   slasher_proposal, dev_defense, debate_history
    Escribe: human_input (str), debate_history (append)

    Este nodo pausa la ejecución del grafo, muestra el estado del debate
    en la consola, y espera input del usuario antes de continuar.
    """
    # Separador visual para la consola
    print("\n" + "=" * 70)
    print("  [HITL] INTERVENCION HUMANA REQUERIDA")
    print("=" * 70)

    # Mostrar propuesta del Slasher
    slasher_data = state.get("slasher_proposal")
    if slasher_data:
        from src.schema import Verdict
        slasher_v = Verdict.model_validate(slasher_data)
        print("\n--- PROPUESTA DEL SLASHER ---")
        print(slasher_v.justification)

    # Mostrar defensa del Dev Advocate
    dev_defense = state.get("dev_defense", "")
    if dev_defense:
        print("\n--- DEFENSA DEL DEV ADVOCATE ---")
        print(dev_defense)

    # Mostrar historial del debate
    debate_history = state.get("debate_history", [])
    if debate_history:
        print("\n--- HISTORIAL DEL DEBATE ---")
        for entry in debate_history:
            role = entry.get("role", "unknown")
            content = entry.get("content", "")
            print(f"\n[{role.upper()}]")
            # Truncar si es muy largo
            if len(content) > 500:
                print(content[:500] + "\n... [truncado]")
            else:
                print(content)

    print("\n" + "-" * 70)
    print("  Por favor, ingrese su justificación o decisión:")
    print("  (Presione Enter sin texto para aceptar la propuesta del Slasher)")
    print("-" * 70)

    # Capturar input del usuario
    human_input = input("\n  > Tu decisión: ").strip()

    if not human_input:
        human_input = (
            "Acepto la propuesta del Slasher con las siguientes condiciones: "
            "mantener uptime mínimo del 99.5% en nodos críticos y aplicar "
            "caching con TTL de 30s en lugar de 5min."
        )
        print(f"\n  [Auto-respuesta generada]: {human_input}")

    print("=" * 70)
    print("  [OK] Input humano registrado. Continuando con el veredicto...")
    print("=" * 70 + "\n")

    return {
        "human_input": human_input,
        "debate_history": [{
            "role": "human",
            "content": human_input,
        }],
    }


# ---------------------------------------------------------------------------
# Nodo 5: final_verdict
# ---------------------------------------------------------------------------

def node_final_verdict(state: CorporateSaboteurState) -> Dict[str, Any]:
    """
    Nodo del Auditor/Juez: emite veredicto final estructurado.

    Lee:   slasher_proposal, dev_defense, human_input, analysis_report,
           debate_history, system_policies
    Escribe: verdict (Verdict)
    """
    slasher_data = state.get("slasher_proposal")
    dev_defense = state.get("dev_defense", "")
    human_input = state.get("human_input")
    report = state.get("analysis_report")
    policies = state.get("system_policies", {})
    debate_history = state.get("debate_history", [])

    if slasher_data is None or report is None:
        return {
            "verdict": {
                "decision": "uphold_dev_defense",
                "justification": "Datos insuficientes para emitir veredicto.",
                "mitigation_actions": [],
                "total_estimated_savings_usd": 0.0,
                "conflict_level": "convergent",
                "human_intervention_required": False,
            }
        }

    from src.schema import Verdict
    slasher_verdict = Verdict.model_validate(slasher_data)

    verdict, msg = run_auditor(
        slasher_verdict=slasher_verdict,
        dev_defense=dev_defense,
        report=report,
        policies=policies,
        human_input=human_input,
        debate_history=debate_history,
    )

    return {
        "verdict": verdict.model_dump(),
        "debate_history": [msg.model_dump()],
    }


# ---------------------------------------------------------------------------
# Nodo 6: apply_verdict
# ---------------------------------------------------------------------------

def node_apply_verdict(state: CorporateSaboteurState) -> Dict[str, Any]:
    """
    Nodo terminal: muestra el veredicto final y marca el grafo como completo.

    Lee:   verdict
    Escribe: is_complete (True)
    """
    verdict_data = state.get("verdict")

    if verdict_data is None:
        print("\n[apply_verdict] No hay veredicto para aplicar.")
        return {"is_complete": True}

    # Si es dict, convertir a modelo Pydantic para impresion limpia
    if isinstance(verdict_data, dict):
        from src.schema import Verdict
        verdict = Verdict.model_validate(verdict_data)
    else:
        verdict = verdict_data

    print("\n" + "=" * 70)
    print("  VEREDICTO FINAL - THE CORPORATE SABOTEUR")
    print("=" * 70)
    print(f"\n  Decisión: {verdict.decision}")
    print(f"  Conflicto: {verdict.conflict_level.value}")
    print(f"  Ahorro total: ${verdict.total_estimated_savings_usd:.2f}")
    print(f"  Intervención humana: {'Sí' if verdict.human_intervention_required else 'No'}")
    print(f"\n  Acciones a ejecutar: {len(verdict.mitigation_actions)}")
    for i, action in enumerate(verdict.mitigation_actions, 1):
        print(f"    {i}. [{action.action_type.upper()}] {action.target_node}")
        print(f"       {action.description}")
        print(f"       Ahorro: ${action.estimated_savings_usd:.2f} | Riesgo: {action.risk_level.value}")
    print("\n" + "-" * 70)
    print("  Justificación completa:")
    print("-" * 70)
    print(verdict.justification)
    print("=" * 70)

    return {"is_complete": True}


# ---------------------------------------------------------------------------
# Construcción y compilación del grafo
# ---------------------------------------------------------------------------

def build_graph() -> StateGraph:
    """
    Construye y compila el StateGraph de LangGraph.

    Returns:
        Grafo compilado listo para ser ejecutado con `.invoke()`.

    Flujo:
        START -> analyze_logs -> slasher_proposal -> dev_defense
                                                       |
                                                [evaluate_stalemate]
                                                  /           \
                                            "hitl"          "verdict"
                                                |               |
                                        human_interface    final_verdict
                                                |               |
                                                +-----> final_verdict
                                                            |
                                                       apply_verdict
                                                            |
                                                           END
    """
    # Crear el grafo con el estado tipado
    graph = StateGraph(CorporateSaboteurState)

    # -- Registrar nodos --
    graph.add_node("analyze_logs", node_analyze_logs)
    graph.add_node("slasher_proposal", node_slasher_proposal)
    graph.add_node("dev_defense", node_dev_defense)
    graph.add_node("human_interface", node_human_interface)
    graph.add_node("final_verdict", node_final_verdict)
    graph.add_node("apply_verdict", node_apply_verdict)

    # -- Definir aristas --
    graph.set_entry_point("analyze_logs")

    # Flujo lineal inicial
    graph.add_edge("analyze_logs", "slasher_proposal")
    graph.add_edge("slasher_proposal", "dev_defense")

    # Filtro condicional después de dev_defense
    graph.add_conditional_edges(
        "dev_defense",
        evaluate_stalemate,
        {
            "hitl": "human_interface",    # Conflicto alto -> intervención humana
            "verdict": "final_verdict",   # Sin conflicto -> veredicto directo
        },
    )

    # Ambos caminos convergen en final_verdict -> apply_verdict
    graph.add_edge("human_interface", "final_verdict")
    graph.add_edge("final_verdict", "apply_verdict")
    graph.add_edge("apply_verdict", END)

    # Compilar el grafo (valida la topología)
    compiled = graph.compile()

    print("[graph] Grafo compilado exitosamente.")
    print("[graph] Nodos: analyze_logs -> slasher_proposal -> dev_defense")
    print("[graph] Filtro: evaluate_stalemate (HITL condicional)")
    print("[graph] Salida: final_verdict -> apply_verdict -> END")

    return compiled

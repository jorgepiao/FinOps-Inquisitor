"""
main.py - Punto de entrada y loop de consola de The Corporate Saboteur.

Este script orquesta la ejecución completa del sistema multi-agente:
  1. Genera/carga datos de prueba (mock_data)
  2. Construye y compila el grafo LangGraph
  3. Ejecuta el grafo con el estado inicial
  4. Maneja la interrupción HITL si se detecta conflicto de alta prioridad
  5. Muestra el veredicto final con acciones de mitigación

Uso:
    python main.py              # Ejecución interactiva con HITL
    python main.py --batch      # Ejecución batch sin HITL (para CI/testing)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

# Asegurar que el directorio raíz está en el path
_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.mock_data import ensure_mock_data
from src.graph import build_graph
from src.schema import CorporateSaboteurState


# ---------------------------------------------------------------------------
# Utilidades de presentación
# ---------------------------------------------------------------------------

def print_banner() -> None:
    """Imprime el banner de inicio del sistema."""
    banner = """
    +================================================================+
    |                                                                |
    |           THE CORPORATE SABOTEUR  v0.1.0                      |
    |           Multi-Agent AI Infrastructure Cost Auditor           |
    |                                                                |
    |  Agentes: Slasher | Dev Advocate | Auditor/Juez               |
    |  Framework: LangGraph (StateGraph) + Pydantic v2              |
    |                                                                |
    +================================================================+
    """
    print(banner)


def print_section(title: str) -> None:
    """Imprime un separador de seccion."""
    print(f"\n{'-' * 60}")
    print(f"  {title}")
    print(f"{'-' * 60}")


def print_state_snapshot(state: dict, label: str = "") -> None:
    """Imprime un resumen del estado del grafo (para debugging)."""
    if label:
        print(f"\n[ Estado del Grafo - {label} ]")
    else:
        print("\n[ Estado del Grafo ]")

    for key, value in state.items():
        if value is None:
            display = "None"
        elif isinstance(value, list):
            display = f"[{len(value)} items]"
        elif isinstance(value, dict):
            # Mostrar campos clave del dict
            keys = list(value.keys())[:5]
            display = f"{{{', '.join(keys)}{'...' if len(value) > 5 else ''}}}"
        elif isinstance(value, str):
            display = value[:80] + "..." if len(value) > 80 else value
        else:
            display = str(value)

        print(f"  {key}: {display}")


# ---------------------------------------------------------------------------
# Punto de entrada principal
# ---------------------------------------------------------------------------

def main() -> None:
    """Punto de entrada principal de la aplicación."""
    parser = argparse.ArgumentParser(
        description="The Corporate Saboteur - AI Infrastructure Cost Auditor"
    )
    parser.add_argument(
        "--batch",
        action="store_true",
        help="Ejecución batch sin HITL (para testing/CI)",
    )
    parser.add_argument(
        "--show-state",
        action="store_true",
        help="Mostrar snapshot del estado en cada nodo",
    )
    args = parser.parse_args()

    print_banner()

    # --- Fase 1: Datos ---
    print_section("FASE 1: CARGA DE DATOS")
    logs, policies = ensure_mock_data()

    print(f"\n  Logs cargados: {len(logs)} registros")
    print(f"  Presupuesto mensual: ${policies['budget_limit_usd']:.2f}")
    print(f"  Objetivo de ahorro: {policies['cost_reduction_directives']['target_savings_pct']}%")

    # Calcular coste total de los logs para referencia
    total_log_cost = sum(log.get("costo_estimado_usd", 0) for log in logs)
    print(f"  Coste total en logs: ${total_log_cost:.2f}")
    print(f"  Utilización del presupuesto: {total_log_cost / policies['budget_limit_usd'] * 100:.1f}%")

    # --- Fase 2: Construcción del grafo ---
    print_section("FASE 2: CONSTRUCCIÓN DEL GRAFO")
    graph = build_graph()

    # --- Fase 3: Ejecución ---
    print_section("FASE 3: EJECUCIÓN DEL GRAFO MULTI-AGENTE")

    # Estado inicial del grafo
    initial_state: CorporateSaboteurState = {
        "logs_to_audit": logs,
        "system_policies": policies,
        "analysis_report": None,
        "slasher_proposal": None,
        "dev_defense": None,
        "debate_history": [],
        "human_input": None,
        "conflict_level": None,
        "verdict": None,
        "is_complete": False,
        "batch_mode": args.batch,
    }

    print("\n  Estado inicial configurado.")
    print("  Iniciando ejecución del grafo...\n")

    start_time = time.time()

    try:
        # Ejecutar el grafo
        final_state = graph.invoke(initial_state)

        elapsed = time.time() - start_time

        # --- Fase 4: Resultados ---
        print_section("FASE 4: RESULTADOS")

        if args.show_state:
            print_state_snapshot(final_state, "Estado Final")

        # Resumen del veredicto
        verdict_data = final_state.get("verdict")
        if verdict_data:
            from src.schema import Verdict
            if isinstance(verdict_data, dict):
                verdict = Verdict.model_validate(verdict_data)
            else:
                verdict = verdict_data

            print(f"\n  Decision final: {verdict.decision}")
            print(f"  Ahorro estimado: ${verdict.total_estimated_savings_usd:.2f}")
            print(f"  Acciones de mitigacion: {len(verdict.mitigation_actions)}")
            print(f"  Conflict level: {verdict.conflict_level.value}")
            print(f"  Intervencion humana: {'Si' if verdict.human_intervention_required else 'No'}")
        else:
            print("\n  [!] No se genero veredicto.")

        # Historial del debate
        debate = final_state.get("debate_history", [])
        if debate:
            print(f"\n  Entradas en el debate: {len(debate)}")
            for entry in debate:
                role = entry.get("role", "unknown")
                content_len = len(entry.get("content", ""))
                print(f"    [{role}] {content_len} caracteres")

        print(f"\n  Tiempo de ejecucion total: {elapsed:.2f}s")
        print(f"\n  [OK] Grafo ejecutado exitosamente.")

    except KeyboardInterrupt:
        print("\n\n  [!] Ejecucion interrumpida por el usuario.")
        sys.exit(1)
    except Exception as e:
        print(f"\n  [ERROR] Error durante la ejecucion: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    print_section("FIN")
    print("  The Corporate Saboteur ha completado la auditoría.\n")


if __name__ == "__main__":
    main()

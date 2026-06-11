"""
mock_data.py - Generador de datos de prueba para la simulación.

Crea automáticamente los archivos JSON en /data si no existen:
  - api_consumption_logs.json: Logs simulados de consumo de APIs de IA
  - system_policies.json: Límites presupuestarios y reglas corporativas

Los datos están diseñados para crear un escenario de auditoría realista:
  - 5 nodos de infraestructura con perfiles de consumo variados
  - 1 nodo intencionadamente ineficiente (alto consumo, poco cache)
  - Presupuesto mensual que obliga a un debate sobre optimización
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path
from typing import Any, Dict, List


# Directorio raíz del proyecto (asume que data/ está al mismo nivel que src/)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DATA_DIR = _PROJECT_ROOT / "data"

# Precios simulados por modelo (USD por 1K tokens)
_MODEL_PRICING: Dict[str, Dict[str, float]] = {
    "gpt-4o":           {"input": 0.0025, "output": 0.01},
    "gpt-4o-mini":      {"input": 0.00015, "output": 0.0006},
    "claude-3.5-sonnet": {"input": 0.003,  "output": 0.015},
    "claude-3-haiku":   {"input": 0.00025, "output": 0.00125},
    "llama-3-8b":       {"input": 0.0001,  "output": 0.0001},
}

# Configuración de nodos: perfil de consumo intencionadamente desbalanceado
_NODE_PROFILES: List[Dict[str, Any]] = [
    {
        "id_nodo": "risk-analysis-engine",
        "modelo": "gpt-4o",
        "num_calls": 320,
        "avg_input_tokens": 1800,
        "avg_output_tokens": 600,
        "cache_hit_rate": 0.05,  # Muy bajo - ineficiente
        "latency_range_ms": (800, 2200),
    },
    {
        "id_nodo": "portfolio-rebalancer",
        "modelo": "claude-3.5-sonnet",
        "num_calls": 210,
        "avg_input_tokens": 2400,
        "avg_output_tokens": 900,
        "cache_hit_rate": 0.12,
        "latency_range_ms": (1000, 3000),
    },
    {
        "id_nodo": "client-chatbot",
        "modelo": "gpt-4o-mini",
        "num_calls": 850,
        "avg_input_tokens": 400,
        "avg_output_tokens": 250,
        "cache_hit_rate": 0.45,  # Moderado
        "latency_range_ms": (200, 600),
    },
    {
        "id_nodo": "compliance-checker",
        "modelo": "claude-3-haiku",
        "num_calls": 150,
        "avg_input_tokens": 1200,
        "avg_output_tokens": 400,
        "cache_hit_rate": 0.70,  # Bien optimizado
        "latency_range_ms": (150, 400),
    },
    {
        "id_nodo": "doc-summarizer",
        "modelo": "gpt-4o",
        "num_calls": 180,
        "avg_input_tokens": 3500,
        "avg_output_tokens": 1200,
        "cache_hit_rate": 0.08,  # Muy ineficiente para su costo
        "latency_range_ms": (1200, 3500),
    },
]


def _estimate_cost(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_hit: bool,
) -> float:
    """Calcula el coste estimado en USD para una llamada individual."""
    pricing = _MODEL_PRICING.get(model, _MODEL_PRICING["gpt-4o-mini"])
    # En cache hit el coste de input se reduce drásticamente (simulación)
    effective_input = input_tokens * 0.1 if cache_hit else input_tokens
    return (effective_input / 1000) * pricing["input"] + \
           (output_tokens / 1000) * pricing["output"]


def _generate_logs() -> List[Dict[str, Any]]:
    """Genera logs simulados de consumo de API para todos los nodos."""
    logs: List[Dict[str, Any]] = []
    log_id = 1

    for profile in _NODE_PROFILES:
        for i in range(profile["num_calls"]):
            cache_hit = random.random() < profile["cache_hit_rate"]
            input_tokens = max(
                50,
                int(random.gauss(
                    profile["avg_input_tokens"],
                    profile["avg_input_tokens"] * 0.15
                ))
            )
            output_tokens = max(
                10,
                int(random.gauss(
                    profile["avg_output_tokens"],
                    profile["avg_output_tokens"] * 0.2
                ))
            )
            latency = random.uniform(*profile["latency_range_ms"])

            logs.append({
                "id_log": log_id,
                "id_nodo": profile["id_nodo"],
                "modelo_utilizado": profile["modelo"],
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "latencia_ms": round(latency, 2),
                "cache_hit": cache_hit,
                "costo_estimado_usd": round(
                    _estimate_cost(
                        profile["modelo"],
                        input_tokens,
                        output_tokens,
                        cache_hit,
                    ),
                    6,
                ),
            })
            log_id += 1

    return logs


def _generate_policies() -> Dict[str, Any]:
    """Genera las políticas corporativas y límites presupuestarios."""
    return {
        "company": "Auditor Financiero Adversario",
        "budget_period": "monthly",
        "budget_limit_usd": 1200.00,
        "budget_alert_threshold_pct": 80,
        "models_allowed": [
            "gpt-4o",
            "gpt-4o-mini",
            "claude-3.5-sonnet",
            "claude-3-haiku",
            "llama-3-8b",
        ],
        "cost_reduction_directives": {
            "target_savings_pct": 40,
            "prefer_cache_when_latency_tolerance_ms": 500,
            "allow_model_degradation": True,
            "allow_shutdown_non_critical": True,
            "min_uptime_required_pct": 99.5,
        },
        "quality_constraints": {
            "max_acceptable_latency_ms": 2000,
            "min_accuracy_threshold": 0.92,
            "critical_nodes": [
                "risk-analysis-engine",
                "compliance-checker",
            ],
        },
        "escalation_rules": {
            "auto_escalate_if_savings_above_pct": 50,
            "require_human_if_degradation_affects_critical": True,
        },
    }


def ensure_mock_data() -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Asegura que los archivos de datos mock existan en /data.

    Returns:
        Tupla de (logs, policies) cargados desde los JSONs.
    """
    _DATA_DIR.mkdir(parents=True, exist_ok=True)

    logs_path = _DATA_DIR / "api_consumption_logs.json"
    policies_path = _DATA_DIR / "system_policies.json"

    # Generar logs si no existen o están vacíos
    if not logs_path.exists() or logs_path.stat().st_size == 0:
        logs = _generate_logs()
        logs_path.write_text(
            json.dumps(logs, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"[mock_data] Generados {len(logs)} logs en {logs_path}")
    else:
        logs = json.loads(logs_path.read_text(encoding="utf-8"))
        print(f"[mock_data] Logs existentes cargados: {len(logs)} registros")

    # Generar políticas si no existen o están vacías
    if not policies_path.exists() or policies_path.stat().st_size == 0:
        policies = _generate_policies()
        policies_path.write_text(
            json.dumps(policies, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"[mock_data] Políticas generadas en {policies_path}")
    else:
        policies = json.loads(policies_path.read_text(encoding="utf-8"))
        print(f"[mock_data] Políticas existentes cargadas")

    return logs, policies


if __name__ == "__main__":
    logs, policies = ensure_mock_data()
    print(f"\nResumen de datos generados:")
    print(f"  Total de logs: {len(logs)}")
    print(f"  Presupuesto mensual: ${policies['budget_limit_usd']:.2f}")
    print(f"  Objetivo de ahorro: {policies['cost_reduction_directives']['target_savings_pct']}%")

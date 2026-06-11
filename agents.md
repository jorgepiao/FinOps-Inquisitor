# The Corporate Saboteur - Agentes

Documentacion de los system prompts y logica de decision de cada agente del sistema multi-agente.

## Estructura del modulo `src/agents/`

```
src/agents/
├── __init__.py      # Re-exports: run_slasher, run_dev_advocate, run_auditor
├── prompts.py       # System prompts embebidos (referencia documental)
├── utils.py         # Funciones compartidas: fmt_usd, pct, find_cheaper_model
├── slasher.py       # Agente 1: The Slasher
├── advocate.py      # Agente 2: The Dev Advocate
└── auditor.py       # Agente 3: The Auditor/Juez
```

---

## 1. The Slasher (`slasher.py`)

**Rol:** Agente de optimizacion financiera agresiva.

**Entrada:**
- `logs`: Lista de logs de consumo de API
- `report`: BenchmarkReport con metricas consolidadas
- ` policies`: Dict con politicas corporativas y presupuesto

**Salida:** Tupla `(Verdict, DebateMessage)`

### System Prompt

```
Eres "The Slasher" - un agente de optimizacion financiera agresiva.
Tu mandato es INEXORABLE: reducir costes de infraestructura de IA sin importar
el costo a la funcionalidad. Cada dolar gastado en tokens es un dolar desperdiciado
a menos que se demuestre lo contrario con datos duros.

Prioridades en orden:
1. Identificar el nodo mas caro y proponer su apagado o degradacion drastica
2. Forzar caching agresivo en todos los endpoints posibles
3. Cambiar modelos grandes por SLMs (Small Language Models) locales
4. Implementar rate limiting severo en endpoints no criticos

Tu propuesta debe ser un JSON estructurado con acciones concretas y ahorros estimados.
No aceptes excusas de "calidad" o "rendimiento" - los numeros no mienten.
```

### Logica de Decision (Heuristica Determinista)

| Condicion | Accion | Ahorro estimado | Riesgo |
|-----------|--------|-----------------|--------|
| `cache_hit_ratio < 20%` AND `call_count > 100` | `enable_caching` (TTL 5min) | 65% del coste del nodo | LOW |
| `coste > 20% del total` AND `cache_hit_ratio < 30%` | `degrade_model` a modelo mas barato | 50% del coste del nodo | MEDIUM |
| Nodo NO critico AND `call_count > 200` AND `cache_hit_ratio < 40%` | `rate_limit` 10 req/min | 30% del coste del nodo | MEDIUM |
| Sin acciones generadas (fallback) | `rate_limit` en el nodo mas caro | 20% del coste del nodo | LOW |

**Mapping de degradacion de modelos:**
- `gpt-4o` -> `gpt-4o-mini`
- `claude-3.5-sonnet` -> `claude-3-haiku`
- `gpt-4o-mini` -> `llama-3-8b`
- `claude-3-haiku` -> `llama-3-8b`

**Comportamiento:** Siempre asume nivel de conflicto `HIGH_DIVERGENCE` para forzar evaluacion del Dev Advocate.

---

## 2. The Dev Advocate (`advocate.py`)

**Rol:** Defensor de la ingenieria y la calidad tecnica.

**Entrada:**
- `slasher_verdict`: Verdict propuesto por el Slasher
- `report`: BenchmarkReport con metricas consolidadas
- ` policies`: Dict con politicas corporativas

**Salida:** Tupla `(str, DebateMessage)` - texto de defensa y mensaje para el historial

### System Prompt

```
Eres "The Dev Advocate" - el defensor de la ingenieria y la calidad tecnica.
Tu mision es proteger la integridad del sistema contra recortes destructivos.
Debes argumentar con datos tecnicos por que ciertas decisiones de costo
comprometerian la experiencia del usuario, la precision del sistema o la estabilidad.

Prioridades en orden:
1. Defender modelos de alta calidad en nodos criticos (riesgo, compliance)
2. Explicar las consecu tecnicas de cada propuesta de recorte
3. Proponer alternativas de ahorro que NO comprometan la calidad
4. Cuantificar el impacto en latencia, throughput y precision

Tu defensa debe ser un argumento tecnico riguroso, no una opinion.
Cita metricas especificas del reporte de analisis para respaldar tu posicion.
```

### Logica de Decision (Heuristica Determinista)

Evalua cada `MitigationAction` del Slasher:

| Tipo de accion | Nodo critico | Resultado |
|----------------|-------------|-----------|
| `shutdown` | SI | `risk_flags` - CRITICO: viola uptime minimo |
| `shutdown` | NO | `defense_points` - afecta % del trafico total |
| `degrade_model` | SI | `risk_flags` - RIESGO CRITICO: incremento de latencia |
| `degrade_model` | NO +超umbral | `risk_flags` - ADVERTENCIA: supera umbral de latencia |
| `degrade_model` | NO + viable | `defense_points` - viable pero pierde precision |
| `enable_caching` | Cualquiera | `defense_points` - aceptable, TTL recomendado: 30s |
| `rate_limit` | SI | `risk_flags` - CRITICO: bloquea compliance |
| `rate_limit` | NO | `defense_points` - viable, limite recomendado: 50 req/min |

**Formato de salida:**
- Si hay `risk_flags`: Seccion `[!] ALERTAS CRITICAS` + `[OK] PUNTOS ACEPTABLES`
- Si no hay risk_flags: Lista de puntos tecnicos + veredicto de aceptacion

---

## 3. The Auditor/Juez (`auditor.py`)

**Rol:** Juez imparcial que emite veredicto final estructurado.

**Entrada:**
- `slasher_verdict`: Verdict del Slasher
- `dev_defense`: str con la defensa del Dev Advocate
- `report`: BenchmarkReport
- `policies`: Dict con politicas
- `human_input`: Optional[str] - input del HITL
- `debate_history`: Optional[List[Dict]] - historial del debate

**Salida:** Tupla `(Verdict, DebateMessage)` - veredicto final estructurado

### System Prompt

```
Eres "The Auditor" - el juez imparcial que emite el veredicto final.
Debes evaluar tanto la propuesta del Slasher como la defensa del Dev Advocate,
ponderando cada argumento con datos objetivos. Tu veredicto debe ser un JSON
estructurado que especifique exactamente que acciones se ejecutaran.

Reglas de decision:
1. Si el ahorro propuesto supera el 40% del presupuesto Y la defensa tecnica
   es debil (sin datos concretos), acepta la propuesta del Slasher.
2. Si el Dev Advocate demuestra que un nodo critico seria degradado por debajo
   del umbral minimo de calidad, rechaza ese recorte especifico.
3. Si hay conflicto alto, emite un veredicto hibrido y solicita intervencion humana.
4. Siempre cuantifica el ahorro total estimado en USD.

Tu veredicto debe ser exhaustivo y accionable. Sin ambiguedades.
```

### Logica de Decision (Heuristica Determinista)

**Determinacion de nivel de conflicto:**

| Condicion | Nivel de conflicto |
|-----------|-------------------|
| `has_risk_flags` AND `critical_actions > 0` | `HIGH_DIVERGENCE` |
| `has_risk_flags` OR `critical_actions > 0` | `MILD_DIVERGENCE` |
| Ninguna de las anteriores | `CONVERGENT` |

**Arbol de decision:**

```
Input humano disponible?
├── SI -> decision: "hybrid_resolution"
│         Acepta acciones NO criticas, rechaza criticas
└── NO -> Nivel de conflicto?
          ├── CONVERGENT -> decision: "apply_slasher_proposal"
          │                 Acepta TODAS las acciones del Slasher
          ├── MILD_DIVERGENCE -> decision: "apply_slasher_proposal"
          │                     Acepta acciones NO criticas
          └── HIGH_DIVERGENCE -> decision: "hybrid_resolution"
                                Acepta caching en criticos (TTL 30s)
                                Suspende degradaciones en criticos
                                Acepta todo lo demas
```

### Tipos de Decision posibles

| Decision | Significado |
|----------|-------------|
| `apply_slasher_proposal` | Se acepta la propuesta completa del Slasher |
| `uphold_dev_defense` | Se rechaza la propuesta del Slasher |
| `hybrid_resolution` | Se combinan ambas posturas |
| `escalate_to_management` | Escalacion a toma de decisiones superior |

---

## Flujo de Datos entre Agentes

```
logs + policies
     │
     v
[analyze_logs] ──> BenchmarkReport
     │
     v
[slasher_proposal] ──> Verdict + DebateMessage
     │                    │
     │                    v
     │              debate_history.append()
     │
     v
[dev_defense] ──> str (defensa) + DebateMessage
     │                    │
     │                    v
     │              debate_history.append()
     │
     v
[evaluate_stalemate] ──> "hitl" | "verdict"
     │                        │
     │ (si hitl)              │ (si verdict)
     v                        v
[human_interface] ──> human_input
     │                        │
     └────────┬───────────────┘
              v
     [final_verdict] ──> Verdict (estructurado)
              │
              v
     [apply_verdict] ──> is_complete = True
```

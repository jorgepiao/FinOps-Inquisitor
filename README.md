# FinOps Inquisitor (El Inquisidor de FinOps)

> **Nota:** Este es un prototipo funcional construido con LangGraph y Pydantic v2. Utiliza LLMs (OpenAI o Anthropic) via LangChain para la toma de decisiones de cada agente. Los datos de entrada se generan localmente via `mock_data.py` para pruebas. Para entornos de produccion se requiere conectar fuentes de datos reales (dashboards de APIs, bases de datos de consumo) y configurar las API keys en `.env`.

## Que es esto?

Un sistema multi-agente que audita de forma autonoma el consumo de APIs de IA en una organizacion y fuerza un debate estructurado entre agentes con posturas opuestas para optimizar costes sin destruir la calidad tecnica.

El sistema simula un escenario corporativo real: un equipo de IA gasta miles de dolares al mes en tokens de modelos como GPT-4o y Claude. El sistema analiza esos gastos, identifica ineficiencias, y genera un debate donde:

1. **El Slasher** (agente agresivo) propone recortes drasticos: apagar servicios, cambiar modelos caros por alternativas baratas, forzar caching, aplicar rate limits.
2. **El Dev Advocate** (agente defensor) analiza cada propuesta con metricas tecnicas y argumenta por que ciertos recortes destruirian la calidad, la latencia o la estabilidad del sistema.
3. **El Auditor** (juez) evalua ambas posturas y emite un veredicto JSON estructurado con las acciones concretas a ejecutar.

Si el conflicto es alto (el Slasher quiere tocar un nodo critico y el Dev Advocate demuestra riesgo real), el sistema se pausa y solicita **intervencion humana** antes de decidir.

### Como toma decisiones cada agente

Cada agente es un LLM (GPT-4o-mini por defecto) con un system prompt especializado y una estructura de salida JSON forzada via `with_structured_output()`:

```
SystemMessage (prompt del agente)
     +
HumanMessage (metricas del sistema + datos del debate)
     |
     v
  LLM (OpenAI / Anthropic)
     |
     v
JSON estructurado (Pydantic validated)
     |
     v
Verdict / DebateMessage
```

- **Slasher**: Recibe el reporte de metricas y genera un JSON con acciones de mitigacion (tipo, nodo, ahorro estimado, riesgo).
- **Dev Advocate**: Recibe la propuesta del Slasher + metricas reales y genera un JSON con risk_flags y defense_points.
- **Auditor**: Recibe ambas posturas + input humano (si existe) y genera el veredicto final con acciones.

## Como funciona

El sistema esta construido como un grafo de estados (StateGraph) donde cada nodo es un paso del proceso:

```
[analyze_logs] -> [slasher_proposal] -> [dev_defense] -> [evaluate_stalemate]
                                                              |        \
                                                         "hitl"    "verdict"
                                                              |        \
                                                    human_interface   final_verdict
                                                              |        /
                                                              +------> final_verdict -> [apply_verdict] -> END
```

1. **analyze_logs** - Lee los logs de consumo, calcula metricas por nodo (tokens, latencia, cache ratio, coste) e identifica el nodo mas ineficiente.
2. **slasher_proposal** - El Slasher (LLM) genera acciones de mitigacion agresivas con ahorros estimados en USD.
3. **dev_defense** - El Dev Advocate (LLM) evalua cada accion y genera alertas criticas o puntos aceptables.
4. **evaluate_stalemate** - Filtro condicional: si hay conflicto alto, activa HITL; si no, va directo a veredicto.
5. **human_interface** - Pausa el grafo, muestra el debate, y captura la decision del humano.
6. **final_verdict** - El Auditor (LLM) emite el veredicto final con acciones y ahorros.
7. **apply_verdict** - Muestra el resultado y marca el grafo como completo.

## Agentes

| Agente | Rol | Archivo | LLM |
|--------|-----|---------|-----|
| **The Slasher** | Recorte drastico de costes | `src/agents/slasher.py` | gpt-4o-mini |
| **The Dev Advocate** | Defensor de la calidad tecnica | `src/agents/advocate.py` | gpt-4o-mini |
| **The Auditor/Juez** | Emite veredicto final estructurado | `src/agents/auditor.py` | gpt-4o-mini |

Cada agente tiene un system prompt documentado en `agents.md` y genera respuestas JSON validadas por Pydantic v2.

## Instalacion

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Configurar API keys
cp .env.example .env
# Editar .env con tu API key
```

## Configuracion

El archivo `.env` controla el provider y las API keys:

```env
# Provider: "openai" o "anthropic"
LLM_PROVIDER=openai

# OpenAI
OPENAI_API_KEY=sk-...

# Anthropic (alternativa)
# ANTHROPIC_API_KEY=sk-ant-...
```

Tambien puedes cambiar el modelo en `src/llm.py` (por defecto `gpt-4o-mini`).

## Uso

```bash
# Modo batch (sin HITL, para testing)
python main.py --batch

# Modo interactivo (con HITL)
python main.py

# Con estado detallado
python main.py --batch --show-state
```

En modo interactivo, cuando el sistema detecta un conflicto de alta prioridad, pausa la ejecucion y muestra el debate completo en la terminal. Puedes escribir tu justificacion o presionar Enter para aceptar la respuesta por defecto.

## Estructura del proyecto

```
.
├── data/                           # Generado por mock_data.py (no commitear)
│   ├── api_consumption_logs.json
│   └── system_policies.json
├── src/
│   ├── __init__.py
│   ├── schema.py                   # Estado global + Pydantic v2 models
│   ├── mock_data.py                # Generador de datos de prueba
│   ├── llm.py                      # Factoria de LLMs (OpenAI / Anthropic)
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── prompts.py              # System prompts de cada agente
│   │   ├── utils.py                # Funciones compartidas
│   │   ├── slasher.py              # The Slasher (LLM)
│   │   ├── advocate.py             # The Dev Advocate (LLM)
│   │   └── auditor.py              # The Auditor/Juez (LLM)
│   └── graph.py                    # StateGraph LangGraph + HITL
├── main.py                         # Entry point
├── agents.md                       # Documentacion de prompts y logica
├── .env                            # API keys (no commitear)
├── .gitignore
├── requirements.txt
└── README.md
```

## Dependencias

- `langgraph` >= 0.2.0
- `langchain-core` >= 0.3.0
- `langchain-openai` >= 0.2.0
- `langchain-anthropic` >= 0.3.0
- `pydantic` >= 2.0.0
- `python-dotenv` >= 1.0.0

## License

MIT

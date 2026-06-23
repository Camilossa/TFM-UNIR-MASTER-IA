# Agente Recepcionista de IA — Comparativa API nativa vs. LangChain

Código de demostración del Trabajo Fin de Estudios *«Democratizando la creación
de agentes cognitivos de IA: una alternativa ligera, sostenible y low-cost»*.

Implementa un **agente recepcionista** que gestiona citas en un calendario, en
**dos variantes** que comparten el mismo módulo de herramientas:

1. **Nativa** — bucle ReAct construido directamente sobre la API de OpenAI
   (Tool Calling + salidas estructuradas), sin frameworks de orquestación.
2. **LangChain** — la misma funcionalidad usando `AgentExecutor` como línea base
   comparativa.

El proyecto **funciona sin credenciales** gracias a un *modo simulación* que
sustituye OpenAI, Google Calendar y DynamoDB por adaptadores en memoria. Así se
puede ejecutar la demostración completa, las pruebas y el análisis estadístico
en cualquier máquina con Python 3.10+.

> **Nota sobre el idioma.** Todo el código (funciones, variables, comentarios y
> documentación) está en español. La única excepción son los *nombres de las
> herramientas* expuestas al modelo (`create_event`, `list_events`, …), que se
> mantienen en inglés a propósito para coincidir con la **Tabla 5.1** de la
> memoria y con la convención de la API de Google Calendar. El puente entre esos
> identificadores y las funciones en español está en
> `HerramientasCalendario.despachar`.

---

## Arquitectura

```
                ┌──────────────────────┐
   Usuario ───► │   API Gateway (HTTP)  │
                └───────────┬───────────┘
                            ▼
                ┌──────────────────────┐      ┌─────────────────────┐
                │  AWS Lambda (handler) │ ───► │  Agente (ReAct)      │
                │  manejador_lambda.py  │      │  agente_nativo.py    │
                └──────────────────────┘      └─────────┬───────────┘
                                                         │
                        ┌────────────────────────────────┼────────────────────┐
                        ▼                                ▼                     ▼
              ┌───────────────────┐         ┌──────────────────────┐  ┌────────────────┐
              │ Modelo LLM         │         │ Herramientas         │  │ Memoria sesión  │
              │ (OpenAI / simulado)│         │ calendario           │  │ (DynamoDB / mem)│
              └───────────────────┘         │ (Google / simulado)  │  └────────────────┘
                                            └──────────────────────┘
```

---

## Estructura del proyecto

```
agente-recepcionista-ia/
├── README.md
├── requirements.txt              # dependencias nativas + evaluación
├── requirements-langchain.txt    # dependencias de la variante LangChain
├── demo.py                       # demostración integral (ejecútame)
├── src/
│   ├── configuracion.py          # parámetros centrales del sistema
│   ├── esquemas_herramientas.py  # definición JSON Schema de las herramientas
│   ├── herramientas_calendario.py# 5 operaciones + adaptadores Google/simulado
│   ├── memoria_sesion.py         # memoria DynamoDB / en memoria (ventana, TTL)
│   ├── cliente_llm_simulado.py   # LLM simulado (ejecución sin credenciales)
│   ├── agente_nativo.py          # NÚCLEO: bucle ReAct sobre la API de OpenAI
│   ├── agente_langchain.py       # variante de comparación con LangChain
│   └── manejador_lambda.py       # handler de AWS Lambda (API Gateway)
├── evaluacion/
│   ├── escenarios_funcionales.py # 20 escenarios (5 × 4 operaciones)
│   ├── evaluador_funcional.py    # ejecuta escenarios y calcula tasas de éxito
│   ├── analisis_estadistico.py   # Shapiro-Wilk + t de Welch / Mann-Whitney + d
│   └── medir_eficiencia.py       # medición de latencia
└── tests/
    └── test_agente.py            # pruebas unitarias (unittest)
```

---

## Instalación

Requiere **Python 3.10 o superior**.

```bash
# (opcional) entorno virtual
python -m venv .venv && source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate                            # Windows

# Para la demostración y el análisis estadístico basta con numpy y scipy:
pip install numpy scipy

# Para reproducir la instalación completa de producción (variante nativa):
pip install -r requirements.txt
```

---

## Uso

### 1. Demostración integral (sin credenciales)

```bash
python demo.py
```

Ejecuta, en orden: (1) una conversación real con el agente —crear, listar,
modificar y cancelar una cita, con confirmación previa al borrado—; (2) la
evaluación funcional de los 20 escenarios con sus tasas de éxito; (3) la
medición de latencia; y (4) el análisis estadístico que **selecciona
automáticamente** la prueba (t de Welch o Mann-Whitney U) según la normalidad de
los datos, tal como se justifica en la Sección 6.2.2 de la memoria.

### 2. Pruebas unitarias

```bash
python -m unittest discover -s tests -v
```

### 3. Uso programático

```python
from src.configuracion import Configuracion
from src.cliente_llm_simulado import ClienteLLMSimulado
from src.herramientas_calendario import AdaptadorCalendarioSimulado, HerramientasCalendario
from src.memoria_sesion import MemoriaSesionEnMemoria
from src.agente_nativo import AgenteNativo

config = Configuracion(modo_simulacion=True)
herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
memoria = MemoriaSesionEnMemoria(config)
agente = AgenteNativo(ClienteLLMSimulado(), herramientas, memoria, config)

print(agente.procesar_mensaje("sesion-1", "Agéndame una cita el viernes a las 16:00."))
```

---

## Ejecución con servicios reales (producción)

Define las variables de entorno y desactiva el modo simulación:

```bash
export AGENTE_MODO_SIMULACION=false
export OPENAI_API_KEY="sk-..."
export GOOGLE_CREDENCIALES="/ruta/credenciales-cuenta-servicio.json"
export GOOGLE_ID_CALENDARIO="primary"
export AWS_REGION="us-east-1"
export AGENTE_TABLA_MEMORIA="memoria_sesiones_agente"
```

Si `OPENAI_API_KEY` no está definida, el sistema activa el modo simulación
automáticamente, de modo que «funciona de fábrica».

### Variante LangChain

```bash
pip install -r requirements-langchain.txt
```

```python
from src.agente_langchain import AgenteLangChain
agente_lc = AgenteLangChain(herramientas, config)
```

### Despliegue en AWS Lambda

El punto de entrada es `src.manejador_lambda.manejador`. Empaquetado de la
variante nativa (`.zip`):

```bash
pip install -r requirements.txt -t paquete/
cp -r src paquete/
cd paquete && zip -r ../agente.zip . && cd ..
# Subir agente.zip a AWS Lambda con handler = src.manejador_lambda.manejador
```

La tabla DynamoDB debe tener clave de partición `id_sesion` (cadena) y el TTL
activado sobre el atributo `ttl`.

---

## Correspondencia con la memoria del TFM

| Componente del código              | Sección de la memoria              |
|------------------------------------|------------------------------------|
| `agente_nativo.py` (bucle ReAct)   | 5.2.1 — Bucle ReAct nativo         |
| `esquemas_herramientas.py`         | 5.2.2 — Definición declarativa     |
| `memoria_sesion.py`                | 5.2.3 — Memoria de sesión          |
| `manejador_lambda.py`              | 5.2.4 / Cap. 5 — Arquitectura      |
| `herramientas_calendario.py`       | 5.4 / Tabla 5.1 — Herramientas     |
| `agente_langchain.py`              | 5.3 — Implementación LangChain     |
| `escenarios_funcionales.py`        | 6.3 — Evaluación funcional (20)    |
| `analisis_estadistico.py`          | 6.2.2 — Procedimiento estadístico  |
| `medir_eficiencia.py`              | 6.2.3 — Medición de latencia       |


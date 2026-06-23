"""
Agente con LangChain: línea base comparativa.
=============================================

Este módulo implementa el MISMO agente recepcionista, pero usando LangChain
como capa de orquestación. Representa la línea base frente a la que se compara
la implementación nativa (OE2). Es deliberadamente equivalente en funcionalidad
y comparte EXACTAMENTE el mismo módulo de herramientas de calendario, de modo
que cualquier diferencia de rendimiento o complejidad sea atribuible únicamente
a la capa de orquestación.

Las importaciones de LangChain se realizan de forma diferida (dentro del
constructor) para que el proyecto se pueda importar y ejecutar en modo
simulación aunque LangChain NO esté instalado. Para usar esta variante:

    pip install -r requirements-langchain.txt
    export OPENAI_API_KEY=...

Obsérvese el contraste con ``agente_nativo.py``: aquí el ciclo ReAct queda
oculto dentro de ``AgentExecutor`` y no es directamente legible en el código,
lo que ilustra las diferencias de mantenibilidad (MAN_03) discutidas en la
memoria.
"""

from __future__ import annotations

from typing import Any

from .configuracion import Configuracion
from .herramientas_calendario import HerramientasCalendario
from .agente_nativo import INSTRUCCION_SISTEMA


class AgenteLangChain:
    """Agente recepcionista implementado con LangChain (AgentExecutor)."""

    def __init__(
        self,
        herramientas: HerramientasCalendario,
        configuracion: Configuracion,
    ) -> None:
        # Importación diferida de LangChain y sus dependencias.
        try:
            from langchain.agents import AgentExecutor, create_tool_calling_agent  # type: ignore
            from langchain_core.prompts import ChatPromptTemplate  # type: ignore
            from langchain_core.tools import StructuredTool  # type: ignore
            from langchain_openai import ChatOpenAI  # type: ignore
        except ImportError as exc:  # pragma: no cover - depende del entorno
            raise RuntimeError(
                "La variante LangChain requiere dependencias adicionales. "
                "Instálelas con: pip install -r requirements-langchain.txt"
            ) from exc

        self._config = configuracion
        self._herramientas = herramientas

        # El modelo se configura igual que en la variante nativa (mismo modelo,
        # misma temperatura) para que la comparación sea justa.
        modelo = ChatOpenAI(
            model=configuracion.modelo_llm, temperature=configuracion.temperatura
        )

        # Cada operación de calendario se "envuelve" como herramienta de
        # LangChain. Esta envoltura es parte del sobrecoste que el framework
        # introduce frente a la definición declarativa de la variante nativa.
        herramientas_lc = [
            StructuredTool.from_function(
                func=lambda title, start_datetime, duration_minutes=30, description=None, attendee_email=None: herramientas.crear_evento(
                    titulo=title,
                    inicio=start_datetime,
                    duracion_min=duration_minutes,
                    descripcion=description,
                    asistente=attendee_email,
                ),
                name="create_event",
                description="Crea una cita en el calendario.",
            ),
            StructuredTool.from_function(
                func=lambda time_min=None, time_max=None, query=None: herramientas.listar_eventos(
                    inicio=time_min, fin=time_max, texto=query
                ),
                name="list_events",
                description="Lista citas del calendario.",
            ),
            StructuredTool.from_function(
                func=lambda event_id=None, start_datetime=None, duration_minutes=None, description=None: herramientas.actualizar_evento(
                    id_evento=event_id,
                    inicio=start_datetime,
                    duracion_min=duration_minutes,
                    descripcion=description,
                ),
                name="update_event",
                description="Modifica una cita existente.",
            ),
            StructuredTool.from_function(
                func=lambda event_id=None: herramientas.eliminar_evento(id_evento=event_id),
                name="delete_event",
                description="Cancela una cita.",
            ),
            StructuredTool.from_function(
                func=lambda start_datetime, duration_minutes=30: herramientas.consultar_disponibilidad(
                    inicio=start_datetime, duracion_min=duration_minutes
                ),
                name="get_availability",
                description="Comprueba disponibilidad de una franja.",
            ),
        ]

        plantilla = ChatPromptTemplate.from_messages(
            [
                ("system", INSTRUCCION_SISTEMA),
                ("placeholder", "{chat_history}"),
                ("human", "{input}"),
                ("placeholder", "{agent_scratchpad}"),
            ]
        )

        agente = create_tool_calling_agent(modelo, herramientas_lc, plantilla)
        # AgentExecutor encapsula internamente el bucle ReAct.
        self._ejecutor = AgentExecutor(agent=agente, tools=herramientas_lc, verbose=False)
        # Historial de conversación en memoria por sesión (en producción se
        # usaría DynamoDBChatMessageHistory).
        self._historiales: dict[str, list] = {}

    def procesar_mensaje(self, id_sesion: str, mensaje_usuario: str) -> str:  # pragma: no cover
        """Procesa un mensaje del usuario usando AgentExecutor de LangChain."""
        from langchain_core.messages import AIMessage, HumanMessage  # type: ignore

        historial = self._historiales.setdefault(id_sesion, [])
        resultado = self._ejecutor.invoke(
            {"input": mensaje_usuario, "chat_history": historial}
        )
        salida = resultado.get("output", "")
        # Se actualiza el historial respetando la ventana deslizante.
        historial.append(HumanMessage(content=mensaje_usuario))
        historial.append(AIMessage(content=salida))
        del historial[: -self._config.ventana_mensajes]
        return salida

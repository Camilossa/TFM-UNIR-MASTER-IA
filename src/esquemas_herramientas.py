"""
Definición declarativa de herramientas (Tool Calling).
======================================================

Este módulo contiene el esquema JSON de las herramientas que se expone al
modelo de lenguaje a través del parámetro ``tools`` de la API de OpenAI. Es la
materialización del concepto descrito en la Sección 5.2.2 de la memoria: la
única configuración necesaria para que el modelo sepa qué funciones puede
invocar y con qué argumentos.

NOTA SOBRE EL IDIOMA DE LOS IDENTIFICADORES
-------------------------------------------
Todo el código de implementación está escrito en español (funciones, variables,
comentarios). Sin embargo, los *nombres de las herramientas* expuestas al modelo
(``create_event``, ``list_events``, ...) se mantienen en inglés a propósito por
dos motivos:

1. Coinciden literalmente con la Tabla 5.1 de la memoria del TFM, de modo que el
   código y el documento sean consistentes ante el tribunal.
2. Son identificadores técnicos que siguen la convención verbo-sustantivo de la
   API de Google Calendar.

El "puente" entre estos identificadores en inglés y las funciones en español se
realiza en ``herramientas_calendario.HerramientasCalendario.despachar``.
"""

from __future__ import annotations

from typing import Any

# Lista de herramientas en formato JSON Schema. Esta misma estructura se pasa
# directamente al parámetro ``tools`` de la API de OpenAI y es compartida por
# las dos variantes del agente (nativa y LangChain).
HERRAMIENTAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_event",
            "description": (
                "Crea un nuevo evento (cita) en el calendario a partir de una "
                "petición en lenguaje natural."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Título o motivo de la cita.",
                    },
                    "start_datetime": {
                        "type": "string",
                        "description": "Fecha y hora de inicio en formato ISO 8601.",
                    },
                    "duration_minutes": {
                        "type": "integer",
                        "description": "Duración de la cita en minutos.",
                    },
                    "description": {
                        "type": "string",
                        "description": "Descripción o notas adicionales.",
                    },
                    "attendee_email": {
                        "type": "string",
                        "description": "Correo del asistente, si se conoce.",
                    },
                },
                # El modelo SOLO está obligado a aportar título y hora de inicio;
                # el resto es opcional. Si faltan datos críticos, el agente debe
                # pedir aclaración (requisito FUNC_07).
                "required": ["title", "start_datetime"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_events",
            "description": (
                "Lista los eventos del calendario por rango de fechas, día "
                "específico o palabra clave."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "time_min": {
                        "type": "string",
                        "description": "Inicio del rango de búsqueda (ISO 8601).",
                    },
                    "time_max": {
                        "type": "string",
                        "description": "Fin del rango de búsqueda (ISO 8601).",
                    },
                    "query": {
                        "type": "string",
                        "description": "Término de búsqueda libre (opcional).",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_event",
            "description": (
                "Modifica parcialmente un evento existente (fecha, hora, "
                "duración o descripción)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {
                        "type": "string",
                        "description": (
                            "Identificador del evento a modificar. Si se omite, "
                            "se asume el evento más reciente de la sesión."
                        ),
                    },
                    "start_datetime": {
                        "type": "string",
                        "description": "Nueva fecha/hora de inicio (ISO 8601).",
                    },
                    "duration_minutes": {
                        "type": "integer",
                        "description": "Nueva duración en minutos.",
                    },
                    "description": {
                        "type": "string",
                        "description": "Nueva descripción.",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_event",
            "description": (
                "Cancela un evento del calendario. Debe solicitarse confirmación "
                "explícita antes de cancelar."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "event_id": {
                        "type": "string",
                        "description": (
                            "Identificador del evento a cancelar. Si se omite, "
                            "se asume el evento más reciente de la sesión."
                        ),
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_availability",
            "description": (
                "Comprueba la disponibilidad de una franja horaria antes de "
                "crear una cita que pueda solaparse."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "start_datetime": {
                        "type": "string",
                        "description": "Inicio de la franja a comprobar (ISO 8601).",
                    },
                    "duration_minutes": {
                        "type": "integer",
                        "description": "Duración de la franja en minutos.",
                    },
                },
                "required": ["start_datetime"],
            },
        },
    },
]

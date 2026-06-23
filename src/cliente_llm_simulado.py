"""
Cliente LLM simulado (para ejecución sin credenciales).
=======================================================

La implementación nativa del agente (``agente_nativo.py``) está escrita contra
la interfaz de la API de OpenAI: ``cliente.chat.completions.create(...)``. En
producción ese cliente es el de la librería ``openai``. Sin embargo, para poder
DEMOSTRAR y PROBAR el bucle ReAct completo sin clave de API ni red, este módulo
ofrece un cliente simulado que reproduce exactamente esa interfaz y la forma de
los objetos de respuesta (``respuesta.choices[0].message`` con ``content`` y
``tool_calls``).

El "modelo" simulado es un planificador basado en reglas que examina el último
mensaje del usuario y decide, de forma determinista:

* qué herramienta invocar (mapeando palabras clave a ``create_event``,
  ``list_events``, etc.), o
* pedir confirmación antes de cancelar (requisito FUNC_04), o
* pedir aclaración si faltan datos para crear (requisito FUNC_07), o
* redactar la respuesta final una vez recibido el resultado de la herramienta.

No pretende igualar la calidad de GPT-4o-mini; su único objetivo es que el
sistema sea ejecutable y comprobable de extremo a extremo de forma reproducible.
"""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Objetos que imitan la forma de la respuesta de la API de OpenAI
# ---------------------------------------------------------------------------
@dataclass
class _FuncionSimulada:
    name: str
    arguments: str  # JSON serializado, igual que en la API real


@dataclass
class _LlamadaHerramientaSimulada:
    id: str
    function: _FuncionSimulada
    type: str = "function"


@dataclass
class _MensajeSimulado:
    role: str = "assistant"
    content: Optional[str] = None
    tool_calls: Optional[list[_LlamadaHerramientaSimulada]] = None


@dataclass
class _EleccionSimulada:
    message: _MensajeSimulado


@dataclass
class _RespuestaSimulada:
    choices: list[_EleccionSimulada] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Utilidades de texto
# ---------------------------------------------------------------------------
def _normalizar(texto: str) -> str:
    """Pasa a minúsculas y elimina tildes para comparar palabras clave."""
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )
    return sin_tildes.lower()


def _contiene(texto: str, palabras: tuple[str, ...]) -> bool:
    """Indica si el texto contiene alguna de las palabras clave dadas."""
    norm = _normalizar(texto)
    return any(p in norm for p in palabras)


def _proxima_fecha_iso(hora: int = 10) -> str:
    """Genera una fecha ISO de ejemplo (mañana a la hora indicada)."""
    manana = datetime.now().replace(
        hour=hora, minute=0, second=0, microsecond=0
    ) + timedelta(days=1)
    return manana.isoformat()


# ---------------------------------------------------------------------------
# Cliente simulado
# ---------------------------------------------------------------------------
class _CompletadorSimulado:
    """Implementa el método ``create`` que invoca el agente nativo."""

    _contador = 0

    def create(self, **kwargs: Any) -> _RespuestaSimulada:  # noqa: A003 (nombre de la API)
        """Genera una respuesta determinista a partir del historial de mensajes.

        Reproduce la firma de ``openai.OpenAI().chat.completions.create``: recibe
        ``model``, ``messages``, ``tools``, ``temperature``... y devuelve un
        objeto con la misma estructura que la API real.
        """
        mensajes: list[dict[str, Any]] = kwargs.get("messages", [])
        ultimo = mensajes[-1] if mensajes else {"role": "user", "content": ""}

        # CASO 1: el último mensaje es el RESULTADO de una herramienta.
        # Entonces el modelo redacta la respuesta final en lenguaje natural.
        if ultimo.get("role") == "tool":
            return self._respuesta_final(mensajes, ultimo)

        # CASO 2: el último mensaje es del usuario. Decidimos la acción.
        texto_usuario = ultimo.get("content", "") or ""

        # 2a. Confirmación de una cancelación previamente solicitada.
        if self._hay_cancelacion_pendiente(mensajes) and _contiene(
            texto_usuario, ("si", "confirmo", "correcto", "adelante", "hazlo")
        ):
            return self._llamar_herramienta("delete_event", {})

        # 2b. Petición de cancelación -> pedir confirmación explícita (FUNC_04).
        if _contiene(texto_usuario, ("cancela", "elimina", "borra", "anula")):
            if _contiene(texto_usuario, ("confirmo", "definitivamente")):
                return self._llamar_herramienta("delete_event", {})
            return self._mensaje_texto(
                "Para confirmar: ¿deseas que cancele esa cita? Indícame que sí "
                "y procedo con la cancelación."
            )

        # 2c. Consulta de disponibilidad.
        if _contiene(texto_usuario, ("disponib", "libre", "hueco", "se solapa")):
            return self._llamar_herramienta(
                "get_availability",
                {"start_datetime": _proxima_fecha_iso(), "duration_minutes": 30},
            )

        # 2d. Modificación de una cita existente.
        if _contiene(
            texto_usuario, ("mueve", "muevela", "cambia", "modifica", "reprograma", "reagenda")
        ):
            return self._llamar_herramienta(
                "update_event", {"start_datetime": _proxima_fecha_iso(hora=11)}
            )

        # 2e. Consulta de la agenda (se evalúa ANTES que la creación para que
        # frases como "¿qué citas tengo programadas?" no se confundan con
        # "programa una cita").
        if _contiene(
            texto_usuario,
            (
                "que tengo", "citas tengo", "tengo programad", "programad",
                "mi agenda", "agenda de", "muestra", "muestrame", "lista",
                "tengo algo", "que citas",
            ),
        ):
            return self._llamar_herramienta("list_events", {})

        # 2f. Creación de una cita.
        if _contiene(
            texto_usuario,
            (
                "crea", "agendame", "agenda una", "reserva", "programa una",
                "programa la", "necesito una cita", "quiero una cita", "cita con",
            ),
        ):
            # Si la petición no aporta ninguna referencia temporal, se pide
            # aclaración en lugar de inventar la fecha (FUNC_07).
            if not self._tiene_referencia_temporal(texto_usuario):
                return self._mensaje_texto(
                    "Con gusto agendo la cita. ¿Para qué día y hora la deseas?"
                )
            return self._llamar_herramienta(
                "create_event",
                {
                    "title": self._extraer_titulo(texto_usuario),
                    "start_datetime": _proxima_fecha_iso(),
                    "duration_minutes": 30,
                },
            )

        # 2g. Sin intención reconocida: saludo o ayuda.
        return self._mensaje_texto(
            "Soy tu asistente de citas. Puedo crear, consultar, modificar o "
            "cancelar citas en tu calendario. ¿Qué necesitas?"
        )

    # --- Constructores de respuestas ---------------------------------------
    def _llamar_herramienta(self, nombre: str, argumentos: dict[str, Any]) -> _RespuestaSimulada:
        """Construye una respuesta con una llamada a herramienta (acción)."""
        _CompletadorSimulado._contador += 1
        llamada = _LlamadaHerramientaSimulada(
            id=f"call_{_CompletadorSimulado._contador}",
            function=_FuncionSimulada(name=nombre, arguments=json.dumps(argumentos)),
        )
        mensaje = _MensajeSimulado(content=None, tool_calls=[llamada])
        return _RespuestaSimulada(choices=[_EleccionSimulada(message=mensaje)])

    def _mensaje_texto(self, texto: str) -> _RespuestaSimulada:
        """Construye una respuesta de solo texto (pensamiento/respuesta final)."""
        mensaje = _MensajeSimulado(content=texto, tool_calls=None)
        return _RespuestaSimulada(choices=[_EleccionSimulada(message=mensaje)])

    def _respuesta_final(
        self, mensajes: list[dict[str, Any]], mensaje_tool: dict[str, Any]
    ) -> _RespuestaSimulada:
        """Redacta la respuesta final a partir del resultado de la herramienta."""
        try:
            resultado = json.loads(mensaje_tool.get("content", "{}"))
        except json.JSONDecodeError:
            resultado = {}
        estado = resultado.get("estado")

        if estado == "creado":
            return self._mensaje_texto(
                f"Listo, he agendado «{resultado.get('titulo')}». "
                "¿Necesitas algo más?"
            )
        if estado == "actualizado":
            return self._mensaje_texto("He actualizado la cita correctamente.")
        if estado == "cancelado":
            return self._mensaje_texto("La cita ha sido cancelada. ¿Algo más?")
        if estado == "ok" and "total" in resultado:
            total = resultado.get("total", 0)
            return self._mensaje_texto(
                f"Tienes {total} cita(s) en ese periodo."
                if total
                else "No encontré citas en ese periodo."
            )
        if estado == "ok" and "disponible" in resultado:
            return self._mensaje_texto(
                "Esa franja está disponible."
                if resultado.get("disponible")
                else "Esa franja tiene conflictos con otra cita."
            )
        return self._mensaje_texto("Operación realizada.")

    # --- Heurísticas auxiliares --------------------------------------------
    @staticmethod
    def _hay_cancelacion_pendiente(mensajes: list[dict[str, Any]]) -> bool:
        """Detecta si el asistente pidió hace poco confirmar una cancelación."""
        for mensaje in reversed(mensajes):
            if mensaje.get("role") == "assistant" and mensaje.get("content"):
                return _contiene(mensaje["content"], ("cancele", "cancelacion", "cancele esa cita"))
        return False

    @staticmethod
    def _tiene_referencia_temporal(texto: str) -> bool:
        """Comprueba si el texto incluye alguna pista de fecha/hora."""
        dias = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo", "manana", "hoy")
        norm = _normalizar(texto)
        return any(d in norm for d in dias) or any(ch.isdigit() for ch in norm)

    @staticmethod
    def _extraer_titulo(texto: str) -> str:
        """Extrae un título sencillo de la petición (o usa uno por defecto)."""
        norm = _normalizar(texto)
        if "dr" in norm or "doctor" in norm or "medic" in norm:
            return "Cita médica"
        return "Cita"


class _ChatSimulado:
    """Espacio de nombres ``chat`` que contiene ``completions``."""

    def __init__(self) -> None:
        self.completions = _CompletadorSimulado()


class ClienteLLMSimulado:
    """Cliente que imita ``openai.OpenAI()`` para ejecución sin credenciales.

    Uso idéntico al cliente real:

        cliente = ClienteLLMSimulado()
        cliente.chat.completions.create(model=..., messages=..., tools=...)
    """

    def __init__(self) -> None:
        self.chat = _ChatSimulado()

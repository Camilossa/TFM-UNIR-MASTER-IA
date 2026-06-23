"""
Agente nativo: bucle ReAct sobre la API de OpenAI.
==================================================

Este es el NÚCLEO del Trabajo Fin de Estudios. Implementa un agente cognitivo
completo utilizando exclusivamente las capacidades nativas de la API de OpenAI
(Tool Calling + salidas estructuradas), SIN frameworks de orquestación de
terceros, demostrando la tesis del OE1: las capacidades nativas del LLM bastan
para orquestar un agente funcional.

El método ``procesar_mensaje`` materializa el paradigma ReAct (Yao et al., 2023):
el modelo alterna entre razonar (texto en ``content``) y actuar (llamadas en
``tool_calls``), incorporando el resultado de cada acción al contexto para el
siguiente paso. El bucle es directamente legible en el código fuente, sin
herramientas externas (requisito MAN_03).

El cliente LLM se recibe por inyección de dependencias: en producción es
``openai.OpenAI()``; en simulación/pruebas, ``ClienteLLMSimulado``. Ambos
exponen la misma interfaz ``chat.completions.create``.
"""

from __future__ import annotations

import json
from typing import Any

from .configuracion import Configuracion
from .esquemas_herramientas import HERRAMIENTAS
from .herramientas_calendario import HerramientasCalendario
from .memoria_sesion import MemoriaSesionBase


# Instrucción de sistema que define el rol y las normas del agente. Concentra
# aquí el comportamiento deseado: español, petición de confirmación antes de
# cancelar (FUNC_04) y petición de datos faltantes (FUNC_07).
INSTRUCCION_SISTEMA = (
    "Eres un asistente recepcionista que gestiona citas médicas en el "
    "calendario. Respondes siempre en español, de forma breve y cordial. "
    "Antes de cancelar una cita, solicita confirmación explícita al usuario. "
    "Si la petición está incompleta (por ejemplo, falta la fecha o la hora), "
    "pide la información que falte en lugar de inventarla. Usa las herramientas "
    "disponibles para crear, listar, modificar, cancelar y comprobar la "
    "disponibilidad de citas."
)


class AgenteNativo:
    """Agente recepcionista implementado sobre la API nativa de OpenAI."""

    def __init__(
        self,
        cliente_llm: Any,
        herramientas: HerramientasCalendario,
        memoria: MemoriaSesionBase,
        configuracion: Configuracion,
    ) -> None:
        # Inyección de dependencias: el agente no construye sus colaboradores,
        # los recibe. Esto permite intercambiar backends reales por simulados.
        self._llm = cliente_llm
        self._herramientas = herramientas
        self._memoria = memoria
        self._config = configuracion

    def procesar_mensaje(self, id_sesion: str, mensaje_usuario: str) -> str:
        """Procesa un mensaje del usuario y devuelve la respuesta del agente.

        Pasos:
          1. Cargar el historial de la sesión desde memoria.
          2. Garantizar que el primer mensaje sea la instrucción de sistema.
          3. Añadir el mensaje del usuario.
          4. Ejecutar el bucle ReAct hasta obtener una respuesta sin acciones.
          5. Guardar el historial actualizado en memoria.
        """
        # 1 y 2. Recuperar contexto y asegurar la instrucción de sistema.
        mensajes = self._memoria.cargar(id_sesion)
        if not mensajes or mensajes[0].get("role") != "system":
            mensajes = [{"role": "system", "content": INSTRUCCION_SISTEMA}] + mensajes

        # 3. Añadir el turno del usuario.
        mensajes.append({"role": "user", "content": mensaje_usuario})

        # 4. ====================== BUCLE ReAct ===============================
        # Cada iteración es un paso de razonamiento del modelo. Si el modelo
        # decide actuar (devuelve tool_calls), se ejecutan las herramientas y
        # sus resultados se reinyectan en el contexto. Si responde solo con
        # texto, esa es la respuesta final y el bucle termina.
        respuesta_final = ""
        for _ in range(self._config.max_iteraciones_react):
            respuesta = self._llm.chat.completions.create(
                model=self._config.modelo_llm,
                messages=mensajes,
                tools=HERRAMIENTAS,
                temperature=self._config.temperatura,
            )
            mensaje = respuesta.choices[0].message
            # Se añade la decisión del modelo al historial (razonamiento o acción).
            mensajes.append(self._mensaje_asistente_a_dict(mensaje))

            # Si NO hay llamadas a herramientas, el modelo ha "pensado" y
            # producido la respuesta final: salimos del bucle.
            if not getattr(mensaje, "tool_calls", None):
                respuesta_final = mensaje.content or ""
                break

            # Si hay llamadas a herramientas, se ejecuta cada una y se añade su
            # resultado al contexto como un mensaje de rol "tool".
            for llamada in mensaje.tool_calls:
                nombre = llamada.function.name
                try:
                    argumentos = json.loads(llamada.function.arguments or "{}")
                except json.JSONDecodeError:
                    argumentos = {}
                resultado = self._herramientas.despachar(nombre, argumentos)
                mensajes.append(
                    {
                        "role": "tool",
                        "tool_call_id": llamada.id,
                        "content": json.dumps(resultado, ensure_ascii=False),
                    }
                )
        else:
            # Si se agota el número máximo de iteraciones sin respuesta final,
            # se informa de forma controlada (evita bucles infinitos).
            respuesta_final = (
                "No he podido completar la solicitud. ¿Puedes reformularla?"
            )
        # ====================================================================

        # 5. Persistir el historial actualizado.
        self._memoria.guardar(id_sesion, mensajes)
        return respuesta_final

    @staticmethod
    def _mensaje_asistente_a_dict(mensaje: Any) -> dict[str, Any]:
        """Convierte el objeto-mensaje del modelo a un diccionario serializable.

        Funciona tanto con los objetos reales de la librería ``openai`` como con
        los del cliente simulado, porque ambos exponen ``content``,
        ``tool_calls`` y, en cada llamada, ``id`` y ``function.name/arguments``.
        """
        dato: dict[str, Any] = {"role": "assistant", "content": mensaje.content}
        llamadas = getattr(mensaje, "tool_calls", None)
        if llamadas:
            dato["tool_calls"] = [
                {
                    "id": llamada.id,
                    "type": "function",
                    "function": {
                        "name": llamada.function.name,
                        "arguments": llamada.function.arguments,
                    },
                }
                for llamada in llamadas
            ]
        return dato

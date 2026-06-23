"""
Manejador (handler) de AWS Lambda.
==================================

Punto de entrada del agente cuando se despliega como función serverless detrás
de API Gateway, según la arquitectura del Capítulo 5 de la memoria.

CLAVE DE RENDIMIENTO (cold start): los objetos costosos de inicializar —cliente
LLM, herramientas y memoria— se construyen UNA SOLA VEZ al cargar el módulo, NO
en cada invocación. AWS reutiliza el entorno de ejecución entre invocaciones
"calientes" (warm), de modo que este patrón minimiza la latencia. El bajo número
de dependencias de la variante nativa es justamente lo que hace que esta
inicialización sea muy rápida (cold start ~307 ms en la memoria del TFM).
"""

from __future__ import annotations

import json
from typing import Any

from .configuracion import Configuracion
from .agente_nativo import AgenteNativo
from .herramientas_calendario import (
    AdaptadorCalendarioSimulado,
    AdaptadorGoogleCalendar,
    HerramientasCalendario,
)
from .memoria_sesion import crear_memoria


def _construir_agente() -> AgenteNativo:
    """Construye el agente nativo eligiendo backends reales o simulados."""
    config = Configuracion.desde_entorno()

    if config.modo_simulacion:
        # Modo simulación: todo en memoria, sin servicios externos.
        from .cliente_llm_simulado import ClienteLLMSimulado

        cliente_llm: Any = ClienteLLMSimulado()
        adaptador: Any = AdaptadorCalendarioSimulado()
    else:  # pragma: no cover - requiere credenciales reales
        # Producción: cliente real de OpenAI y calendario real de Google.
        import os

        from openai import OpenAI  # type: ignore

        cliente_llm = OpenAI()
        adaptador = AdaptadorGoogleCalendar(
            ruta_credenciales=os.environ["GOOGLE_CREDENCIALES"],
            id_calendario=os.environ.get("GOOGLE_ID_CALENDARIO", "primary"),
        )

    herramientas = HerramientasCalendario(adaptador)
    memoria = crear_memoria(config)
    return AgenteNativo(cliente_llm, herramientas, memoria, config)


# Se inicializa el agente al cargar el módulo (fuera del manejador) para
# aprovechar la reutilización de entornos "calientes" de Lambda.
_AGENTE = _construir_agente()


def manejador(evento: dict[str, Any], contexto: Any) -> dict[str, Any]:
    """Función de entrada que invoca AWS Lambda en cada petición HTTP.

    Espera un cuerpo JSON con ``id_sesion`` y ``mensaje``. Devuelve la respuesta
    del agente en formato compatible con API Gateway (proxy integration).
    """
    try:
        cuerpo = evento.get("body")
        datos = json.loads(cuerpo) if isinstance(cuerpo, str) else (cuerpo or {})
        id_sesion = datos.get("id_sesion", "anonima")
        mensaje = datos.get("mensaje", "")

        respuesta = _AGENTE.procesar_mensaje(id_sesion, mensaje)

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps({"respuesta": respuesta}, ensure_ascii=False),
        }
    except Exception as error:  # noqa: BLE001 - se captura todo para no caer (RES_01)
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps({"error": str(error)}, ensure_ascii=False),
        }

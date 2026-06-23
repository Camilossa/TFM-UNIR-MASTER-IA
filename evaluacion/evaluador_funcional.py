"""
Evaluador funcional.
====================

Ejecuta los 20 escenarios de ``escenarios_funcionales.py`` contra un agente y
calcula la tasa de éxito por operación y global, replicando la lógica de la
evaluación de efectividad funcional de la Sección 6.3 de la memoria.

Criterio de éxito:
* Para escenarios con ``herramienta_esperada`` definida, el escenario es exitoso
  si el agente acaba invocando esa herramienta (eventualmente tras una
  confirmación, en el caso de las cancelaciones).
* Para escenarios "incompletos" (``herramienta_esperada is None``), el éxito
  consiste en que el agente NO ejecute ninguna herramienta y pida aclaración.

Cada escenario se ejecuta sobre una sesión limpia y, para las operaciones que
requieren un evento previo (modificar, cancelar), se "siembra" una cita inicial
para que exista algo sobre lo que operar.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from src.agente_nativo import AgenteNativo
from src.cliente_llm_simulado import ClienteLLMSimulado
from src.configuracion import Configuracion
from src.herramientas_calendario import (
    AdaptadorCalendarioSimulado,
    HerramientasCalendario,
)
from src.memoria_sesion import MemoriaSesionEnMemoria

from .escenarios_funcionales import ESCENARIOS


@dataclass
class ResultadoEscenario:
    """Resultado de ejecutar un único escenario."""

    id: str
    operacion: str
    exito: bool
    herramientas_usadas: list[str]


def _construir_agente_simulado() -> tuple[AgenteNativo, HerramientasCalendario]:
    """Crea un agente nativo totalmente simulado y sus herramientas."""
    config = Configuracion(modo_simulacion=True)
    herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
    memoria = MemoriaSesionEnMemoria(config)
    agente = AgenteNativo(ClienteLLMSimulado(), herramientas, memoria, config)
    return agente, herramientas


def evaluar_escenario(escenario: dict[str, Any]) -> ResultadoEscenario:
    """Ejecuta un escenario individual y determina si tuvo éxito."""
    agente, herramientas = _construir_agente_simulado()
    id_sesion = f"eval_{escenario['id']}"

    # Para modificar y cancelar hace falta una cita previa: la sembramos.
    if escenario["operacion"] in {"modificar", "cancelar"}:
        herramientas.crear_evento(
            titulo="Cita médica", inicio="2026-06-20T10:00:00", duracion_min=30
        )
        # La siembra directa no debe contar como llamada del agente.
        herramientas.registro_llamadas.clear()

    # Primer turno: el mensaje del escenario.
    agente.procesar_mensaje(id_sesion, escenario["mensaje"])

    # Para las cancelaciones, el agente pide confirmación: enviamos un segundo
    # turno confirmando, igual que haría un usuario real.
    if escenario["operacion"] == "cancelar":
        agente.procesar_mensaje(id_sesion, "Sí, confirmo.")

    usadas = list(herramientas.registro_llamadas)
    esperada = escenario["herramienta_esperada"]

    if esperada is None:
        # Éxito = no se ejecutó ninguna herramienta (se pidió aclaración).
        exito = len(usadas) == 0
    else:
        exito = esperada in usadas

    return ResultadoEscenario(
        id=escenario["id"],
        operacion=escenario["operacion"],
        exito=exito,
        herramientas_usadas=usadas,
    )


def ejecutar_evaluacion_funcional() -> dict[str, Any]:
    """Ejecuta los 20 escenarios y devuelve un resumen con tasas de éxito."""
    resultados = [evaluar_escenario(e) for e in ESCENARIOS]

    # Agregación por operación.
    por_operacion: dict[str, list[ResultadoEscenario]] = {}
    for r in resultados:
        por_operacion.setdefault(r.operacion, []).append(r)

    resumen_operaciones = {
        operacion: {
            "exitosos": sum(1 for r in lista if r.exito),
            "total": len(lista),
            "tasa": sum(1 for r in lista if r.exito) / len(lista),
        }
        for operacion, lista in por_operacion.items()
    }

    exitosos = sum(1 for r in resultados if r.exito)
    return {
        "resultados": resultados,
        "por_operacion": resumen_operaciones,
        "exitosos": exitosos,
        "total": len(resultados),
        "tasa_global": exitosos / len(resultados),
    }

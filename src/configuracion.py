"""
Configuración central del agente recepcionista de IA.
=====================================================

Este módulo concentra todos los parámetros configurables del sistema, de modo
que el resto del código no contenga "números mágicos" ni nombres de recursos
dispersos. Los valores se leen de variables de entorno (para producción en AWS
Lambda) y, si no existen, se aplican valores por defecto razonables.

La clase `Configuracion` es deliberadamente simple: un contenedor de ajustes
inmutable que se pasa por inyección de dependencias a los agentes. Esto facilita
las pruebas (se puede crear una configuración a medida) y mantiene la
trazabilidad que exige el requisito MAN_03 del Capítulo 3 de la memoria.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _leer_booleano(nombre: str, por_defecto: bool) -> bool:
    """Lee una variable de entorno y la interpreta como booleano.

    Se consideran verdaderos los valores "1", "true", "si", "sí" y "yes"
    (sin distinguir mayúsculas). Cualquier otro valor se considera falso.
    """
    valor = os.environ.get(nombre)
    if valor is None:
        return por_defecto
    return valor.strip().lower() in {"1", "true", "si", "sí", "yes"}


@dataclass(frozen=True)
class Configuracion:
    """Conjunto inmutable de parámetros de ejecución del agente."""

    # --- Modelo de lenguaje -------------------------------------------------
    # Modelo único usado en AMBAS implementaciones (nativa y LangChain) para
    # eliminar el modelo como variable de confusión (restricción del Cap. 3).
    modelo_llm: str = "gpt-4o-mini"
    # Temperatura baja para reducir la variabilidad estocástica de las respuestas.
    temperatura: float = 0.2

    # --- Memoria de sesión --------------------------------------------------
    # Tabla de DynamoDB donde se persiste el historial conversacional.
    tabla_memoria: str = "memoria_sesiones_agente"
    # Tiempo de vida (TTL) de cada sesión en segundos: 24 horas.
    ttl_segundos: int = 24 * 60 * 60
    # Ventana deslizante: número máximo de mensajes que se conservan en contexto
    # para no exceder el límite de tokens en conversaciones largas.
    ventana_mensajes: int = 20

    # --- Infraestructura AWS ------------------------------------------------
    region_aws: str = "us-east-1"

    # --- Control del bucle ReAct -------------------------------------------
    # Tope de iteraciones del ciclo razonamiento-acción para evitar bucles
    # infinitos si el modelo nunca dejara de pedir herramientas.
    max_iteraciones_react: int = 6

    # --- Modo de ejecución --------------------------------------------------
    # Cuando es True se usan adaptadores en memoria (sin OpenAI, sin Google,
    # sin AWS), lo que permite ejecutar la demostración y las pruebas sin
    # credenciales. En producción se pone a False.
    modo_simulacion: bool = True

    @classmethod
    def desde_entorno(cls) -> "Configuracion":
        """Construye la configuración leyendo variables de entorno.

        Si la variable AGENTE_MODO_SIMULACION no está definida, se activa el
        modo simulación automáticamente cuando NO hay clave de OpenAI, de modo
        que el proyecto "funciona de fábrica" sin configuración adicional.
        """
        hay_clave_openai = bool(os.environ.get("OPENAI_API_KEY"))
        return cls(
            modelo_llm=os.environ.get("AGENTE_MODELO_LLM", "gpt-4o-mini"),
            temperatura=float(os.environ.get("AGENTE_TEMPERATURA", "0.2")),
            tabla_memoria=os.environ.get("AGENTE_TABLA_MEMORIA", "memoria_sesiones_agente"),
            ttl_segundos=int(os.environ.get("AGENTE_TTL_SEGUNDOS", str(24 * 60 * 60))),
            ventana_mensajes=int(os.environ.get("AGENTE_VENTANA_MENSAJES", "20")),
            region_aws=os.environ.get("AWS_REGION", "us-east-1"),
            max_iteraciones_react=int(os.environ.get("AGENTE_MAX_ITERACIONES", "6")),
            modo_simulacion=_leer_booleano("AGENTE_MODO_SIMULACION", not hay_clave_openai),
        )

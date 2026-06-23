"""
Medición de eficiencia operacional.
====================================

Utilidades para medir la latencia de respuesta del agente, conforme a la
Sección 6.2.3 de la memoria. La medición real del cold start requiere un
despliegue en AWS Lambda (no reproducible offline), por lo que aquí se mide la
latencia de procesamiento local, que sirve para comparar variantes en igualdad
de condiciones y para ilustrar la metodología.
"""

from __future__ import annotations

import time
from typing import Any


def medir_latencia(agente: Any, mensaje: str, repeticiones: int = 50) -> list[float]:
    """Mide la latencia (en milisegundos) de ``procesar_mensaje``.

    Realiza ``repeticiones`` invocaciones consecutivas con el mismo mensaje
    estandarizado (estado "warm") y devuelve la lista de latencias medidas. Se
    usa una sesión distinta por repetición para no acumular historial.
    """
    latencias_ms: list[float] = []
    for i in range(repeticiones):
        inicio = time.perf_counter()
        agente.procesar_mensaje(f"latencia_{i}", mensaje)
        fin = time.perf_counter()
        latencias_ms.append((fin - inicio) * 1000.0)
    return latencias_ms

"""
Demostración integral del agente recepcionista de IA.
=====================================================

Este script ejecuta, de principio a fin y SIN necesidad de credenciales, todo
lo descrito en la memoria del TFM:

  1. Una conversación real con el agente nativo (crear, listar, modificar y
     cancelar una cita), mostrando el comportamiento de confirmación.
  2. La evaluación funcional sobre los 20 escenarios, con tasas de éxito.
  3. La medición de latencia del agente.
  4. El análisis estadístico (Shapiro-Wilk + t de Welch / Mann-Whitney U +
     d de Cohen) aplicado a datos de ejemplo que reproducen el orden de magnitud
     de las mediciones de la memoria.

Ejecución:
    python demo.py
"""

from __future__ import annotations

from src.agente_nativo import AgenteNativo
from src.cliente_llm_simulado import ClienteLLMSimulado
from src.configuracion import Configuracion
from src.herramientas_calendario import (
    AdaptadorCalendarioSimulado,
    HerramientasCalendario,
)
from src.memoria_sesion import MemoriaSesionEnMemoria

from evaluacion.analisis_estadistico import comparar_muestras, resumen_descriptivo
from evaluacion.evaluador_funcional import ejecutar_evaluacion_funcional
from evaluacion.medir_eficiencia import medir_latencia


def _titulo(texto: str) -> None:
    """Imprime un título de sección destacado."""
    print("\n" + "=" * 70)
    print(texto)
    print("=" * 70)


def demostrar_conversacion() -> None:
    """Sección 1: conversación de extremo a extremo con el agente nativo."""
    _titulo("1) CONVERSACIÓN CON EL AGENTE NATIVO (modo simulación)")

    config = Configuracion(modo_simulacion=True)
    herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
    memoria = MemoriaSesionEnMemoria(config)
    agente = AgenteNativo(ClienteLLMSimulado(), herramientas, memoria, config)

    id_sesion = "demo-juan"
    guion = [
        "Hola, necesito una cita con el Dr. García mañana a las 10 de la mañana.",
        "¿Qué citas tengo programadas?",
        "Muévela a las 11 en vez de las 10.",
        "Cancela esa cita.",
        "Sí, confirmo.",
    ]

    for mensaje in guion:
        respuesta = agente.procesar_mensaje(id_sesion, mensaje)
        print(f"\n  Usuario : {mensaje}")
        print(f"  Agente  : {respuesta}")

    print(f"\n  Herramientas invocadas: {herramientas.registro_llamadas}")
    print(f"  Eventos finales en el calendario: {len(herramientas._adaptador.eventos)}")


def demostrar_evaluacion_funcional() -> None:
    """Sección 2: evaluación funcional sobre los 20 escenarios."""
    _titulo("2) EVALUACIÓN FUNCIONAL (20 escenarios)")

    resumen = ejecutar_evaluacion_funcional()

    print(f"\n  {'Operación':<12}{'Éxitos':>8}{'Total':>8}{'Tasa':>10}")
    print("  " + "-" * 38)
    for operacion, datos in resumen["por_operacion"].items():
        print(
            f"  {operacion:<12}{datos['exitosos']:>8}{datos['total']:>8}"
            f"{datos['tasa'] * 100:>9.1f}%"
        )
    print("  " + "-" * 38)
    print(
        f"  {'GLOBAL':<12}{resumen['exitosos']:>8}{resumen['total']:>8}"
        f"{resumen['tasa_global'] * 100:>9.1f}%"
    )


def demostrar_latencia() -> None:
    """Sección 3: medición de latencia del agente nativo."""
    _titulo("3) MEDICIÓN DE LATENCIA (agente nativo, modo simulación)")

    config = Configuracion(modo_simulacion=True)
    herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
    memoria = MemoriaSesionEnMemoria(config)
    agente = AgenteNativo(ClienteLLMSimulado(), herramientas, memoria, config)

    latencias = medir_latencia(agente, "¿Qué citas tengo para mañana?", repeticiones=50)
    desc = resumen_descriptivo(latencias)
    print(
        f"\n  n = {int(desc['n'])} | media = {desc['media']:.3f} ms | "
        f"mediana = {desc['mediana']:.3f} ms | P95 = {desc['p95']:.3f} ms"
    )
    print(
        "  (Nota: la latencia local es muy baja porque no hay llamadas reales "
        "al LLM; en producción domina la latencia de la API del modelo.)"
    )


def demostrar_analisis_estadistico() -> None:
    """Sección 4: análisis estadístico que reproduce la metodología de la memoria."""
    _titulo("4) ANÁLISIS ESTADÍSTICO (selección automática de prueba)")

    import numpy as np

    generador = np.random.default_rng(42)  # semilla fija -> resultados reproducibles

    # --- Cold start: datos aproximadamente normales -> t de Welch ----------
    # Reproducen el orden de magnitud de la memoria (307 ms vs. 3315 ms).
    cold_nativo = generador.normal(307, 8, 10).tolist()
    cold_langchain = generador.normal(3315, 60, 10).tolist()
    res_cold = comparar_muestras(cold_nativo, cold_langchain)

    print("\n  Cold start (n = 10 por implementación):")
    print(f"    Normalidad: nativo={res_cold.normal_a}, langchain={res_cold.normal_b}")
    print(f"    Prueba seleccionada: {res_cold.prueba}")
    print(
        f"    estadístico = {res_cold.estadistico:.2f}, p = {res_cold.p_valor:.2e}, "
        f"significativa = {res_cold.significativa}"
    )
    if res_cold.d_cohen is not None:
        print(
            f"    Tamaño del efecto (d de Cohen) = {res_cold.d_cohen:.2f} "
            "(muy por encima del umbral 0,8 = 'grande')"
        )

    # --- Latencia warm: distribución asimétrica -> Mann-Whitney U ----------
    # Distribución log-normal (cola a la derecha), típica de latencias E2E.
    lat_nativo = (903 + generador.lognormal(3.0, 0.6, 50)).tolist()
    lat_langchain = (1556 + generador.lognormal(3.5, 0.7, 50)).tolist()
    res_lat = comparar_muestras(lat_nativo, lat_langchain)

    print("\n  Latencia warm (n = 50 por implementación):")
    print(f"    Normalidad: nativo={res_lat.normal_a}, langchain={res_lat.normal_b}")
    print(f"    Prueba seleccionada: {res_lat.prueba}")
    print(
        f"    estadístico = {res_lat.estadistico:.2f}, p = {res_lat.p_valor:.2e}, "
        f"significativa = {res_lat.significativa}"
    )

    print(
        "\n  -> Obsérvese cómo el criterio de normalidad (Shapiro-Wilk) lleva a "
        "elegir\n     la t de Welch para el cold start y Mann-Whitney U para la "
        "latencia warm,\n     exactamente como se justifica en la Sección 6.2.2 "
        "de la memoria."
    )


def main() -> None:
    """Punto de entrada de la demostración."""
    print("DEMOSTRACIÓN DEL AGENTE RECEPCIONISTA DE IA")
    print("Comparativa: API nativa de OpenAI vs. LangChain (modo simulación)")
    demostrar_conversacion()
    demostrar_evaluacion_funcional()
    demostrar_latencia()
    demostrar_analisis_estadistico()
    print("\n" + "=" * 70)
    print("Demostración completada con éxito.")
    print("=" * 70)


if __name__ == "__main__":
    main()

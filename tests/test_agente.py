"""
Pruebas unitarias del agente recepcionista.
===========================================

Pruebas con el módulo estándar ``unittest`` (no requiere dependencias extra).
Verifican el comportamiento esencial del sistema en modo simulación:

* despacho de herramientas por nombre;
* ciclo crear -> listar;
* la cancelación exige confirmación previa (FUNC_04);
* la ventana deslizante de la memoria limita el número de mensajes.

Ejecución:
    python -m unittest discover -s tests
"""

from __future__ import annotations

import unittest

from src.agente_nativo import AgenteNativo
from src.cliente_llm_simulado import ClienteLLMSimulado
from src.configuracion import Configuracion
from src.herramientas_calendario import (
    AdaptadorCalendarioSimulado,
    HerramientasCalendario,
)
from src.memoria_sesion import MemoriaSesionEnMemoria


def _crear_agente() -> tuple[AgenteNativo, HerramientasCalendario]:
    config = Configuracion(modo_simulacion=True)
    herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
    memoria = MemoriaSesionEnMemoria(config)
    agente = AgenteNativo(ClienteLLMSimulado(), herramientas, memoria, config)
    return agente, herramientas


class PruebasHerramientas(unittest.TestCase):
    """Pruebas de la capa de herramientas de calendario."""

    def test_crear_y_listar(self) -> None:
        herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
        creado = herramientas.crear_evento("Cita médica", "2026-06-20T10:00:00")
        self.assertEqual(creado["estado"], "creado")
        listado = herramientas.listar_eventos()
        self.assertEqual(listado["total"], 1)

    def test_despachar_create_event(self) -> None:
        herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
        resultado = herramientas.despachar(
            "create_event", {"title": "Revisión", "start_datetime": "2026-06-21T09:00:00"}
        )
        self.assertEqual(resultado["estado"], "creado")
        self.assertIn("create_event", herramientas.registro_llamadas)

    def test_eliminar_sin_eventos(self) -> None:
        herramientas = HerramientasCalendario(AdaptadorCalendarioSimulado())
        resultado = herramientas.eliminar_evento()
        self.assertEqual(resultado["estado"], "error")


class PruebasAgente(unittest.TestCase):
    """Pruebas del agente nativo completo."""

    def test_crear_cita_via_agente(self) -> None:
        agente, herramientas = _crear_agente()
        agente.procesar_mensaje("s1", "Crea una cita con el Dr. García mañana a las 10.")
        self.assertIn("create_event", herramientas.registro_llamadas)

    def test_cancelacion_requiere_confirmacion(self) -> None:
        agente, herramientas = _crear_agente()
        # Sembramos una cita y limpiamos el registro de la siembra.
        herramientas.crear_evento("Cita médica", "2026-06-20T10:00:00")
        herramientas.registro_llamadas.clear()

        # Primer turno: pedir cancelar -> NO debe borrar todavía.
        agente.procesar_mensaje("s2", "Cancela la cita del martes.")
        self.assertNotIn("delete_event", herramientas.registro_llamadas)

        # Segundo turno: confirmar -> ahora sí debe borrar.
        agente.procesar_mensaje("s2", "Sí, confirmo.")
        self.assertIn("delete_event", herramientas.registro_llamadas)

    def test_peticion_incompleta_pide_aclaracion(self) -> None:
        agente, herramientas = _crear_agente()
        respuesta = agente.procesar_mensaje("s3", "Quiero una cita con el médico.")
        # No debe ejecutar ninguna herramienta; debe pedir datos.
        self.assertEqual(herramientas.registro_llamadas, [])
        self.assertTrue(len(respuesta) > 0)


class PruebasMemoria(unittest.TestCase):
    """Pruebas de la ventana deslizante de la memoria."""

    def test_ventana_deslizante(self) -> None:
        config = Configuracion(modo_simulacion=True, ventana_mensajes=4)
        memoria = MemoriaSesionEnMemoria(config)
        mensajes = [{"role": "system", "content": "sistema"}]
        mensajes += [{"role": "user", "content": f"m{i}"} for i in range(10)]
        memoria.guardar("s", mensajes)
        guardados = memoria.cargar("s")
        # Debe conservar el sistema + los últimos 4 mensajes = 5 en total.
        self.assertEqual(len(guardados), 5)
        self.assertEqual(guardados[0]["role"], "system")


if __name__ == "__main__":
    unittest.main()

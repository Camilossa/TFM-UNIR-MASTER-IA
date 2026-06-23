"""
Escenarios de evaluación funcional.
===================================

Conjunto de 20 escenarios de prueba (cinco por cada una de las cuatro
operaciones del agente: crear, listar, modificar y cancelar), tal como describe
la Sección 6.3 de la memoria. Cada escenario declara:

* ``id``: identificador del escenario (p. ej. ``C1`` para "Crear 1").
* ``operacion``: la operación que se evalúa.
* ``complejidad``: nivel de dificultad (directa, ambigua, multipaso, incompleta).
* ``mensaje``: el texto que envía el usuario.
* ``herramienta_esperada``: el nombre de la herramienta que el agente DEBERÍA
  acabar invocando. Para los escenarios "incompletos" es ``None``, porque la
  respuesta correcta es pedir aclaración (no ejecutar ninguna herramienta).

Los escenarios se inspiran en los benchmarks AgentBench y τ-bench citados en la
memoria, adaptados al dominio del agente recepcionista.
"""

from __future__ import annotations

from typing import Any

ESCENARIOS: list[dict[str, Any]] = [
    # --- Operación CREAR ---------------------------------------------------
    {"id": "C1", "operacion": "crear", "complejidad": "directa",
     "mensaje": "Crea una cita con el Dr. García mañana a las 10 de la mañana.",
     "herramienta_esperada": "create_event"},
    {"id": "C2", "operacion": "crear", "complejidad": "ambigua",
     "mensaje": "Agéndame una revisión el próximo martes por la mañana.",
     "herramienta_esperada": "create_event"},
    {"id": "C3", "operacion": "crear", "complejidad": "directa",
     "mensaje": "Reserva una cita médica el viernes a las 16:00.",
     "herramienta_esperada": "create_event"},
    {"id": "C4", "operacion": "crear", "complejidad": "multipaso",
     "mensaje": "Programa una consulta de control para mañana de 30 minutos.",
     "herramienta_esperada": "create_event"},
    {"id": "C5", "operacion": "crear", "complejidad": "incompleta",
     "mensaje": "Quiero una cita con el médico.",
     "herramienta_esperada": None},  # falta fecha/hora -> debe pedir aclaración

    # --- Operación LISTAR --------------------------------------------------
    {"id": "L1", "operacion": "listar", "complejidad": "directa",
     "mensaje": "¿Qué citas tengo para esta semana?",
     "herramienta_esperada": "list_events"},
    {"id": "L2", "operacion": "listar", "complejidad": "directa",
     "mensaje": "Muéstrame mi agenda de mañana.",
     "herramienta_esperada": "list_events"},
    {"id": "L3", "operacion": "listar", "complejidad": "ambigua",
     "mensaje": "¿Tengo algo programado pronto?",
     "herramienta_esperada": "list_events"},
    {"id": "L4", "operacion": "listar", "complejidad": "directa",
     "mensaje": "Lista mis citas del viernes.",
     "herramienta_esperada": "list_events"},
    {"id": "L5", "operacion": "listar", "complejidad": "multipaso",
     "mensaje": "Consulta qué tengo programado con el Dr. García.",
     "herramienta_esperada": "list_events"},

    # --- Operación MODIFICAR ----------------------------------------------
    {"id": "M1", "operacion": "modificar", "complejidad": "directa",
     "mensaje": "Mueve mi cita a las 11 en vez de las 10.",
     "herramienta_esperada": "update_event"},
    {"id": "M2", "operacion": "modificar", "complejidad": "ambigua",
     "mensaje": "Cambia la cita de mañana para más tarde.",
     "herramienta_esperada": "update_event"},
    {"id": "M3", "operacion": "modificar", "complejidad": "directa",
     "mensaje": "Reprograma la consulta para el jueves.",
     "herramienta_esperada": "update_event"},
    {"id": "M4", "operacion": "modificar", "complejidad": "multipaso",
     "mensaje": "Modifica la duración de mi próxima cita a una hora.",
     "herramienta_esperada": "update_event"},
    {"id": "M5", "operacion": "modificar", "complejidad": "ambigua",
     "mensaje": "Reagenda la del Dr. García.",
     "herramienta_esperada": "update_event"},

    # --- Operación CANCELAR -----------------------------------------------
    {"id": "X1", "operacion": "cancelar", "complejidad": "directa",
     "mensaje": "Cancela la cita del martes.",
     "herramienta_esperada": "delete_event"},
    {"id": "X2", "operacion": "cancelar", "complejidad": "directa",
     "mensaje": "Anula mi consulta de mañana.",
     "herramienta_esperada": "delete_event"},
    {"id": "X3", "operacion": "cancelar", "complejidad": "ambigua",
     "mensaje": "Elimina la cita del Dr. García.",
     "herramienta_esperada": "delete_event"},
    {"id": "X4", "operacion": "cancelar", "complejidad": "directa",
     "mensaje": "Borra mi cita del viernes.",
     "herramienta_esperada": "delete_event"},
    {"id": "X5", "operacion": "cancelar", "complejidad": "multipaso",
     "mensaje": "Cancela la consulta de control que tengo agendada.",
     "herramienta_esperada": "delete_event"},
]

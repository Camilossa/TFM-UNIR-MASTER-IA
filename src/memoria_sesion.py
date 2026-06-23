"""
Gestión de la memoria de sesión.
=================================

El agente recepcionista necesita recordar el contexto de la conversación (por
ejemplo, a qué cita se refiere el usuario cuando dice "muévela a las 11"). Esta
memoria se gestiona, en producción, directamente sobre DynamoDB sin
intermediarios, tal y como describe la Sección 5.2.3 de la memoria del TFM:

* el historial completo se serializa en JSON bajo una clave de sesión única;
* se aplica un TTL automático de 24 horas para que DynamoDB elimine sesiones
  antiguas sin intervención del código;
* se conserva una ventana deslizante de los últimos N mensajes para no exceder
  el límite de tokens del modelo.

Se ofrecen dos implementaciones con la misma interfaz (``cargar`` y
``guardar``):

* ``MemoriaSesionEnMemoria``: diccionario en memoria, para simulación y pruebas.
* ``MemoriaSesionDynamoDB``: persistencia real en DynamoDB (importa boto3 de
  forma diferida).
"""

from __future__ import annotations

import json
import time
from typing import Any

from .configuracion import Configuracion


class MemoriaSesionBase:
    """Interfaz común de la memoria de sesión.

    Las subclases deben implementar ``_leer`` y ``_escribir``; la lógica de la
    ventana deslizante se centraliza aquí para evitar duplicación.
    """

    def __init__(self, configuracion: Configuracion) -> None:
        self._config = configuracion

    def cargar(self, id_sesion: str) -> list[dict[str, Any]]:
        """Devuelve el historial de mensajes de una sesión (lista vacía si no existe)."""
        return self._leer(id_sesion)

    def guardar(self, id_sesion: str, mensajes: list[dict[str, Any]]) -> None:
        """Persiste el historial aplicando la ventana deslizante de mensajes."""
        recortados = self._aplicar_ventana(mensajes)
        self._escribir(id_sesion, recortados)

    def _aplicar_ventana(self, mensajes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Conserva el mensaje de sistema (si lo hay) más los últimos N mensajes.

        El mensaje de sistema se preserva siempre porque define el rol del
        agente; recortarlo cambiaría su comportamiento.
        """
        if not mensajes:
            return mensajes
        if mensajes[0].get("role") == "system":
            sistema = mensajes[:1]
            resto = mensajes[1:][-self._config.ventana_mensajes :]
            return sistema + resto
        return mensajes[-self._config.ventana_mensajes :]

    # Métodos a implementar por cada backend concreto.
    def _leer(self, id_sesion: str) -> list[dict[str, Any]]:  # pragma: no cover
        raise NotImplementedError

    def _escribir(self, id_sesion: str, mensajes: list[dict[str, Any]]) -> None:  # pragma: no cover
        raise NotImplementedError


class MemoriaSesionEnMemoria(MemoriaSesionBase):
    """Memoria de sesión en un diccionario en memoria (modo simulación)."""

    def __init__(self, configuracion: Configuracion) -> None:
        super().__init__(configuracion)
        self._almacen: dict[str, list[dict[str, Any]]] = {}

    def _leer(self, id_sesion: str) -> list[dict[str, Any]]:
        # Se devuelve una copia para que el llamante no mute el almacén por error.
        return list(self._almacen.get(id_sesion, []))

    def _escribir(self, id_sesion: str, mensajes: list[dict[str, Any]]) -> None:
        self._almacen[id_sesion] = list(mensajes)


class MemoriaSesionDynamoDB(MemoriaSesionBase):
    """Memoria de sesión persistida en DynamoDB (producción).

    Interactúa con la tabla mediante DOS operaciones por turno (una lectura al
    inicio y una escritura al final), sin capas adicionales de abstracción, lo
    que produce una latencia predecible y un costo controlado.
    """

    def __init__(self, configuracion: Configuracion) -> None:
        super().__init__(configuracion)
        try:
            import boto3  # type: ignore
        except ImportError as exc:  # pragma: no cover - depende del entorno
            raise RuntimeError("Para usar DynamoDB instale: pip install boto3") from exc
        recurso = boto3.resource("dynamodb", region_name=configuracion.region_aws)
        self._tabla = recurso.Table(configuracion.tabla_memoria)

    def _leer(self, id_sesion: str) -> list[dict[str, Any]]:  # pragma: no cover
        respuesta = self._tabla.get_item(Key={"id_sesion": id_sesion})
        elemento = respuesta.get("Item")
        if not elemento:
            return []
        return json.loads(elemento["mensajes"])

    def _escribir(self, id_sesion: str, mensajes: list[dict[str, Any]]) -> None:  # pragma: no cover
        # El campo ``ttl`` permite a DynamoDB borrar el elemento automáticamente
        # transcurridas 24 horas (debe activarse el TTL sobre este atributo en
        # la definición de la tabla).
        self._tabla.put_item(
            Item={
                "id_sesion": id_sesion,
                "mensajes": json.dumps(mensajes, ensure_ascii=False),
                "ttl": int(time.time()) + self._config.ttl_segundos,
            }
        )


def crear_memoria(configuracion: Configuracion) -> MemoriaSesionBase:
    """Fábrica que elige la implementación de memoria según la configuración."""
    if configuracion.modo_simulacion:
        return MemoriaSesionEnMemoria(configuracion)
    return MemoriaSesionDynamoDB(configuracion)

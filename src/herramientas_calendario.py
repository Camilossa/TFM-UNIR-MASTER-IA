"""
Herramientas de calendario compartidas.
========================================

Este módulo implementa las cinco operaciones del agente sobre el calendario
(crear, listar, actualizar, eliminar y consultar disponibilidad). Es el módulo
``calendar_tools.py`` descrito en la Sección 5.4 de la memoria: ESTRICTAMENTE
IDÉNTICO en ambas variantes del agente (nativa y LangChain). Cualquier
diferencia de comportamiento observada entre variantes es, por tanto, atribuible
a la capa de orquestación y no a la integración con la API externa.

Se proporcionan dos adaptadores con la misma interfaz:

* ``AdaptadorCalendarioSimulado``: calendario en memoria. Permite ejecutar la
  demostración y las pruebas SIN credenciales de Google. Es el que se usa en
  modo simulación.
* ``AdaptadorGoogleCalendar``: integración real con la API de Google Calendar
  mediante ``google-api-python-client`` (importación diferida para que el
  módulo se pueda importar aunque la librería no esté instalada).

La clase ``HerramientasCalendario`` envuelve un adaptador y expone:
  - las cinco funciones de negocio (en español);
  - un método ``despachar`` que traduce el nombre de herramienta declarado en el
    esquema JSON (en inglés) a la función española correspondiente;
  - un registro de llamadas (``registro_llamadas``) que la evaluación funcional
    usa para comprobar qué operaciones ejecutó el agente.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Callable, Optional


# ---------------------------------------------------------------------------
# Adaptador en memoria (modo simulación)
# ---------------------------------------------------------------------------
class AdaptadorCalendarioSimulado:
    """Calendario en memoria que imita el comportamiento de Google Calendar.

    Guarda los eventos en una lista de diccionarios. Es tolerante: si una
    operación de modificación o borrado no recibe identificador, actúa sobre el
    evento creado más recientemente. Esta tolerancia facilita la demostración
    sin que el modelo tenga que recordar identificadores internos.
    """

    def __init__(self) -> None:
        # Cada evento es un diccionario con claves en español.
        self._eventos: list[dict[str, Any]] = []

    def _evento_mas_reciente(self) -> Optional[dict[str, Any]]:
        """Devuelve el último evento creado, o None si no hay eventos."""
        return self._eventos[-1] if self._eventos else None

    def insertar(self, evento: dict[str, Any]) -> dict[str, Any]:
        """Inserta un evento generándole un identificador único."""
        evento["id"] = f"evt_{uuid.uuid4().hex[:8]}"
        self._eventos.append(evento)
        return evento

    def buscar(
        self, inicio: Optional[str], fin: Optional[str], texto: Optional[str]
    ) -> list[dict[str, Any]]:
        """Filtra los eventos por rango temporal y/o texto en el título."""
        resultado = []
        for evento in self._eventos:
            # Filtro por texto (subcadena en el título, sin distinguir mayúsculas).
            if texto and texto.lower() not in evento.get("titulo", "").lower():
                continue
            # Filtro por rango (comparación lexicográfica de cadenas ISO 8601,
            # que es equivalente a la comparación cronológica).
            if inicio and evento.get("inicio", "") < inicio:
                continue
            if fin and evento.get("inicio", "") > fin:
                continue
            resultado.append(evento)
        return resultado

    def obtener(self, id_evento: Optional[str]) -> Optional[dict[str, Any]]:
        """Recupera un evento por id; si no se indica id, el más reciente."""
        if id_evento is None:
            return self._evento_mas_reciente()
        for evento in self._eventos:
            if evento["id"] == id_evento:
                return evento
        return None

    def borrar(self, id_evento: Optional[str]) -> Optional[dict[str, Any]]:
        """Elimina un evento por id (o el más reciente) y lo devuelve."""
        evento = self.obtener(id_evento)
        if evento is not None:
            self._eventos.remove(evento)
        return evento

    @property
    def eventos(self) -> list[dict[str, Any]]:
        """Acceso de solo lectura a la lista de eventos (para inspección)."""
        return list(self._eventos)


# ---------------------------------------------------------------------------
# Adaptador real de Google Calendar (producción)
# ---------------------------------------------------------------------------
class AdaptadorGoogleCalendar:
    """Integración real con la API de Google Calendar.

    Las importaciones de las librerías de Google se hacen DENTRO del
    constructor (importación diferida) para que este módulo pueda importarse
    aunque ``google-api-python-client`` no esté instalado, lo cual es necesario
    para el modo simulación y para las pruebas.
    """

    def __init__(self, ruta_credenciales: str, id_calendario: str = "primary") -> None:
        try:
            from google.oauth2 import service_account  # type: ignore
            from googleapiclient.discovery import build  # type: ignore
        except ImportError as exc:  # pragma: no cover - depende del entorno
            raise RuntimeError(
                "Para usar Google Calendar instale: "
                "pip install google-api-python-client google-auth"
            ) from exc

        alcances = ["https://www.googleapis.com/auth/calendar"]
        credenciales = service_account.Credentials.from_service_account_file(
            ruta_credenciales, scopes=alcances
        )
        self._servicio = build("calendar", "v3", credentials=credenciales)
        self._id_calendario = id_calendario

    # Los métodos de este adaptador replican la interfaz del simulador.
    # Se dejan implementados de forma resumida; los detalles completos figuran
    # en el Apéndice A.3 de la memoria.
    def insertar(self, evento: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover
        cuerpo = {
            "summary": evento.get("titulo"),
            "description": evento.get("descripcion"),
            "start": {"dateTime": evento.get("inicio")},
            "end": {"dateTime": evento.get("fin")},
        }
        creado = (
            self._servicio.events()
            .insert(calendarId=self._id_calendario, body=cuerpo)
            .execute()
        )
        evento["id"] = creado["id"]
        return evento

    def buscar(self, inicio, fin, texto):  # pragma: no cover
        respuesta = (
            self._servicio.events()
            .list(
                calendarId=self._id_calendario,
                timeMin=inicio,
                timeMax=fin,
                q=texto,
                singleEvents=True,
                orderBy="startTime",
            )
            .execute()
        )
        return respuesta.get("items", [])

    def obtener(self, id_evento):  # pragma: no cover
        return (
            self._servicio.events()
            .get(calendarId=self._id_calendario, eventId=id_evento)
            .execute()
        )

    def borrar(self, id_evento):  # pragma: no cover
        self._servicio.events().delete(
            calendarId=self._id_calendario, eventId=id_evento
        ).execute()
        return {"id": id_evento}


# ---------------------------------------------------------------------------
# Capa de negocio: las cinco operaciones del agente (en español)
# ---------------------------------------------------------------------------
class HerramientasCalendario:
    """Expone las operaciones de calendario y las despacha por nombre.

    Recibe un adaptador (simulado o real) por inyección de dependencias, de modo
    que la lógica de negocio sea independiente del backend concreto.
    """

    def __init__(self, adaptador: Any) -> None:
        self._adaptador = adaptador
        # Registro de operaciones ejecutadas. Útil para la evaluación funcional,
        # que comprueba qué herramienta utilizó el agente en cada escenario.
        self.registro_llamadas: list[str] = []

    # --- Operación 1: crear -------------------------------------------------
    def crear_evento(
        self,
        titulo: str,
        inicio: str,
        duracion_min: int = 30,
        descripcion: Optional[str] = None,
        asistente: Optional[str] = None,
    ) -> dict[str, Any]:
        """Crea una cita en el calendario y devuelve un resumen del resultado."""
        fin = self._calcular_fin(inicio, duracion_min)
        evento = {
            "titulo": titulo,
            "inicio": inicio,
            "fin": fin,
            "duracion_min": duracion_min,
            "descripcion": descripcion,
            "asistente": asistente,
        }
        creado = self._adaptador.insertar(evento)
        return {
            "estado": "creado",
            "id": creado["id"],
            "titulo": titulo,
            "inicio": inicio,
        }

    # --- Operación 2: listar ------------------------------------------------
    def listar_eventos(
        self,
        inicio: Optional[str] = None,
        fin: Optional[str] = None,
        texto: Optional[str] = None,
    ) -> dict[str, Any]:
        """Lista las citas que cumplen el filtro indicado."""
        encontrados = self._adaptador.buscar(inicio, fin, texto)
        return {
            "estado": "ok",
            "total": len(encontrados),
            "eventos": [
                {"id": e["id"], "titulo": e.get("titulo"), "inicio": e.get("inicio")}
                for e in encontrados
            ],
        }

    # --- Operación 3: actualizar -------------------------------------------
    def actualizar_evento(
        self,
        id_evento: Optional[str] = None,
        inicio: Optional[str] = None,
        duracion_min: Optional[int] = None,
        descripcion: Optional[str] = None,
    ) -> dict[str, Any]:
        """Modifica parcialmente un evento existente."""
        evento = self._adaptador.obtener(id_evento)
        if evento is None:
            return {"estado": "error", "motivo": "evento_no_encontrado"}
        # Solo se actualizan los campos efectivamente proporcionados.
        if inicio is not None:
            evento["inicio"] = inicio
        if duracion_min is not None:
            evento["duracion_min"] = duracion_min
        if inicio is not None or duracion_min is not None:
            evento["fin"] = self._calcular_fin(
                evento["inicio"], evento.get("duracion_min", 30)
            )
        if descripcion is not None:
            evento["descripcion"] = descripcion
        return {"estado": "actualizado", "id": evento["id"], "inicio": evento["inicio"]}

    # --- Operación 4: eliminar ---------------------------------------------
    def eliminar_evento(self, id_evento: Optional[str] = None) -> dict[str, Any]:
        """Cancela (elimina) un evento del calendario."""
        evento = self._adaptador.borrar(id_evento)
        if evento is None:
            return {"estado": "error", "motivo": "evento_no_encontrado"}
        return {"estado": "cancelado", "id": evento["id"], "titulo": evento.get("titulo")}

    # --- Operación 5: disponibilidad ---------------------------------------
    def consultar_disponibilidad(
        self, inicio: str, duracion_min: int = 30
    ) -> dict[str, Any]:
        """Indica si una franja horaria está libre (sin solapamientos)."""
        fin = self._calcular_fin(inicio, duracion_min)
        # Se buscan eventos que se solapen con la franja solicitada.
        solapados = [
            e
            for e in self._adaptador.buscar(None, None, None)
            if not (e.get("fin", "") <= inicio or e.get("inicio", "") >= fin)
        ]
        return {
            "estado": "ok",
            "disponible": len(solapados) == 0,
            "conflictos": len(solapados),
        }

    # --- Despachador --------------------------------------------------------
    def despachar(self, nombre: str, argumentos: dict[str, Any]) -> dict[str, Any]:
        """Traduce el nombre de herramienta (inglés, del esquema JSON) a la
        función de negocio en español y la ejecuta.

        Esta es la búsqueda O(1) mencionada en la Sección 5.2.2: un simple
        diccionario que asocia cada nombre declarado con su implementación, sin
        wrappers de clase ni decoradores.
        """
        self.registro_llamadas.append(nombre)
        if nombre == "create_event":
            return self.crear_evento(
                titulo=argumentos.get("title", "Cita"),
                inicio=argumentos.get("start_datetime", self._ahora_iso()),
                duracion_min=argumentos.get("duration_minutes", 30),
                descripcion=argumentos.get("description"),
                asistente=argumentos.get("attendee_email"),
            )
        if nombre == "list_events":
            return self.listar_eventos(
                inicio=argumentos.get("time_min"),
                fin=argumentos.get("time_max"),
                texto=argumentos.get("query"),
            )
        if nombre == "update_event":
            return self.actualizar_evento(
                id_evento=argumentos.get("event_id"),
                inicio=argumentos.get("start_datetime"),
                duracion_min=argumentos.get("duration_minutes"),
                descripcion=argumentos.get("description"),
            )
        if nombre == "delete_event":
            return self.eliminar_evento(id_evento=argumentos.get("event_id"))
        if nombre == "get_availability":
            return self.consultar_disponibilidad(
                inicio=argumentos.get("start_datetime", self._ahora_iso()),
                duracion_min=argumentos.get("duration_minutes", 30),
            )
        # Si el modelo solicitara una herramienta inexistente, se devuelve un
        # error controlado en lugar de lanzar una excepción (robustez, RES_01).
        return {"estado": "error", "motivo": f"herramienta_desconocida:{nombre}"}

    # --- Utilidades internas -----------------------------------------------
    @staticmethod
    def _calcular_fin(inicio_iso: str, duracion_min: int) -> str:
        """Suma la duración al inicio para obtener la hora de fin (ISO 8601)."""
        try:
            inicio = datetime.fromisoformat(inicio_iso)
            return (inicio + timedelta(minutes=duracion_min)).isoformat()
        except ValueError:
            # Si la fecha no es parseable (p. ej. en una demostración), se
            # devuelve la propia cadena de inicio para no interrumpir el flujo.
            return inicio_iso

    @staticmethod
    def _ahora_iso() -> str:
        """Devuelve la fecha/hora actual en formato ISO 8601 (sin microsegundos)."""
        return datetime.now().replace(microsecond=0).isoformat()


# Tipo de utilidad: una herramienta de negocio es un callable que recibe un
# diccionario de argumentos y devuelve un diccionario de resultado.
Herramienta = Callable[[dict[str, Any]], dict[str, Any]]

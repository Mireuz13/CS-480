"""py0_11: Clases y Objetos (py0_11_classes_and_objects).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta:
    uv run pytest week_00_python_from_zero/py0_11_classes_and_objects/test_solution.py -v
"""
from __future__ import annotations

ROLES_VALIDOS = ("usuario", "asistente", "sistema")


class Mensaje:
    """Un mensaje de una conversación con un modelo.

    Ejemplo:
        >>> m = Mensaje("usuario", "Hola")
        >>> m.rol, m.texto
        ('usuario', 'Hola')
        >>> m.describir()
        '[usuario] Hola'
    """

    # Atributos que debes crear dentro de __init__ (aquí solo se anuncia su tipo):
    rol: str
    texto: str

    def __init__(self, rol: str, texto: str) -> None:
        """Guarda `rol` y `texto` como atributos.

        Raises:
            ValueError: con el mensaje "Rol inválido: <rol>" si el rol no está en ROLES_VALIDOS.
        """
        raise NotImplementedError("TODO: implementa Mensaje.__init__ en starter.py")

    def describir(self) -> str:
        """Devuelve el mensaje con el formato "[rol] texto"."""
        raise NotImplementedError("TODO: implementa Mensaje.describir en starter.py")


class Conversacion:
    """Historial ordenado de mensajes.

    Ejemplo:
        >>> chat = Conversacion()
        >>> _ = chat.agregar("usuario", "Hola")
        >>> _ = chat.agregar("asistente", "¡Hola! ¿En qué te ayudo?")
        >>> chat.cantidad()
        2
        >>> chat.ultimo().texto
        '¡Hola! ¿En qué te ayudo?'
    """

    # Atributo que debes crear dentro de __init__ (aquí solo se anuncia su tipo):
    mensajes: list[Mensaje]

    def __init__(self) -> None:
        """Crea la lista `self.mensajes` vacía (¡una lista nueva para cada conversación!)."""
        raise NotImplementedError("TODO: implementa Conversacion.__init__ en starter.py")

    def agregar(self, rol: str, texto: str) -> Mensaje:
        """Crea un Mensaje, lo agrega al final de la lista y lo devuelve."""
        raise NotImplementedError("TODO: implementa Conversacion.agregar en starter.py")

    def cantidad(self) -> int:
        """Devuelve cuántos mensajes hay."""
        raise NotImplementedError("TODO: implementa Conversacion.cantidad en starter.py")

    def ultimo(self) -> Mensaje | None:
        """Devuelve el último mensaje, o None si la conversación está vacía."""
        raise NotImplementedError("TODO: implementa Conversacion.ultimo en starter.py")

    def de_rol(self, rol: str) -> list[Mensaje]:
        """Devuelve una lista con los mensajes de ese rol, en el orden en que llegaron."""
        raise NotImplementedError("TODO: implementa Conversacion.de_rol en starter.py")

    def transcripcion(self) -> str:
        """Une la descripción de cada mensaje con saltos de línea ("\\n")."""
        raise NotImplementedError("TODO: implementa Conversacion.transcripcion en starter.py")

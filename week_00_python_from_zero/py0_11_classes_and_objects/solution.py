"""Solución de referencia para py0_11: Clases y Objetos."""
from __future__ import annotations

ROLES_VALIDOS = ("usuario", "asistente", "sistema")


class Mensaje:
    def __init__(self, rol: str, texto: str) -> None:
        if rol not in ROLES_VALIDOS:
            raise ValueError(f"Rol inválido: {rol}")
        self.rol = rol
        self.texto = texto

    def describir(self) -> str:
        return f"[{self.rol}] {self.texto}"


class Conversacion:
    def __init__(self) -> None:
        self.mensajes: list[Mensaje] = []

    def agregar(self, rol: str, texto: str) -> Mensaje:
        mensaje = Mensaje(rol, texto)
        self.mensajes.append(mensaje)
        return mensaje

    def cantidad(self) -> int:
        return len(self.mensajes)

    def ultimo(self) -> Mensaje | None:
        if len(self.mensajes) == 0:
            return None
        return self.mensajes[-1]

    def de_rol(self, rol: str) -> list[Mensaje]:
        return [mensaje for mensaje in self.mensajes if mensaje.rol == rol]

    def transcripcion(self) -> str:
        return "\n".join(mensaje.describir() for mensaje in self.mensajes)

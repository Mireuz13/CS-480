"""MP0: Tu Primer Bot de Reglas (mp00_rule_based_chatbot).

Semana: week_00_python_from_zero
Modo: implement | Stack: stdlib | Dificultad: intro

Ejecuta las pruebas:
    uv run pytest week_00_python_from_zero/mp00_rule_based_chatbot/test_solution.py -v
Conversa con tu bot (cuando las pruebas pasen):
    uv run python week_00_python_from_zero/mp00_rule_based_chatbot/starter.py
"""
from __future__ import annotations

from pathlib import Path

RESPUESTA_POR_DEFECTO = "No entiendo, ¿puedes reformular?"


class BotDeReglas:
    """Chatbot que responde según palabras clave.

    Ejemplo:
        >>> bot = BotDeReglas("Lola")
        >>> bot.agregar_regla("horario", "Abrimos de 9 a 18.")
        >>> bot.responder("¿Cuál es el HORARIO?")
        'Abrimos de 9 a 18.'
        >>> bot.responder("¿Venden pan?")
        'No entiendo, ¿puedes reformular?'
    """

    # Atributos que debes crear dentro de __init__ (aquí solo se anuncia su tipo):
    nombre: str
    reglas: dict[str, str]
    historial: list[tuple[str, str]]

    def __init__(self, nombre: str) -> None:
        """Guarda el nombre y crea `self.reglas` (dict) y `self.historial` (list) vacíos."""
        raise NotImplementedError("TODO: implementa BotDeReglas.__init__ en starter.py")

    def agregar_regla(self, palabra_clave: str, respuesta: str) -> None:
        """Guarda una regla. La clave se normaliza a minúsculas y sin espacios a los lados.

        Raises:
            ValueError: "La palabra clave no puede estar vacía" si la clave queda vacía.
        """
        raise NotImplementedError("TODO: implementa BotDeReglas.agregar_regla en starter.py")

    def responder(self, mensaje: str) -> str:
        """Responde al mensaje y registra ambos lados en el historial.

        Raises:
            ValueError: "El mensaje está vacío" si el mensaje es vacío o solo espacios.
        """
        raise NotImplementedError("TODO: implementa BotDeReglas.responder en starter.py")

    def estadisticas(self) -> dict[str, int]:
        """Devuelve {"usuario": n, "asistente": m, "sin_respuesta": k}."""
        raise NotImplementedError("TODO: implementa BotDeReglas.estadisticas en starter.py")

    def guardar_historial(self, ruta: Path) -> None:
        """Escribe el historial en `ruta`, una línea "rol: texto" por mensaje (utf-8)."""
        raise NotImplementedError("TODO: implementa BotDeReglas.guardar_historial en starter.py")

    def cargar_reglas(self, ruta: Path) -> int:
        """Carga reglas desde un archivo con líneas "palabra=respuesta" y devuelve cuántas cargó.

        Ignora líneas vacías, líneas que empiezan con "#", líneas sin "=" y claves vacías.
        Corta cada línea solo en el primer "=".
        """
        raise NotImplementedError("TODO: implementa BotDeReglas.cargar_reglas en starter.py")


def conversar() -> None:
    """Bucle interactivo para hablar con el bot desde la terminal. Escribe "salir" para terminar."""
    bot = BotDeReglas("Lola")
    bot.agregar_regla("hola", "¡Hola! Soy Lola. Escribe /ayuda para ver de qué sé hablar.")
    bot.agregar_regla("horario", "Abrimos de lunes a viernes, de 9 a 18.")
    bot.agregar_regla("precio", "El curso es gratis, solo trae ganas.")
    bot.agregar_regla("python", "Python es el lenguaje que estás aprendiendo ahora mismo.")
    while True:
        mensaje = input("tú> ")
        if mensaje.strip().lower() == "salir":
            print(f"{bot.nombre}> ¡Chao!")
            break
        try:
            print(f"{bot.nombre}> {bot.responder(mensaje)}")
        except ValueError as error:
            print(f"(error: {error})")


if __name__ == "__main__":
    conversar()

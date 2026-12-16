"""Solución de referencia para MP0: Tu Primer Bot de Reglas."""
from __future__ import annotations

from pathlib import Path

RESPUESTA_POR_DEFECTO = "No entiendo, ¿puedes reformular?"


class BotDeReglas:
    def __init__(self, nombre: str) -> None:
        self.nombre = nombre
        self.reglas: dict[str, str] = {}
        self.historial: list[tuple[str, str]] = []

    def agregar_regla(self, palabra_clave: str, respuesta: str) -> None:
        clave = palabra_clave.strip().lower()
        if clave == "":
            raise ValueError("La palabra clave no puede estar vacía")
        self.reglas[clave] = respuesta

    def responder(self, mensaje: str) -> str:
        if mensaje.strip() == "":
            raise ValueError("El mensaje está vacío")
        self.historial.append(("usuario", mensaje))

        normalizado = mensaje.strip().lower()
        if normalizado == "/ayuda":
            if len(self.reglas) == 0:
                respuesta = "Todavía no tengo reglas."
            else:
                respuesta = "Puedo hablar de: " + ", ".join(sorted(self.reglas))
        else:
            respuesta = RESPUESTA_POR_DEFECTO
            for clave, texto in self.reglas.items():
                if clave in normalizado:
                    respuesta = texto
                    break

        self.historial.append(("asistente", respuesta))
        return respuesta

    def estadisticas(self) -> dict[str, int]:
        conteo = {"usuario": 0, "asistente": 0, "sin_respuesta": 0}
        for rol, texto in self.historial:
            conteo[rol] += 1
            if rol == "asistente" and texto == RESPUESTA_POR_DEFECTO:
                conteo["sin_respuesta"] += 1
        return conteo

    def guardar_historial(self, ruta: Path) -> None:
        with open(ruta, "w", encoding="utf-8") as archivo:
            for rol, texto in self.historial:
                archivo.write(f"{rol}: {texto}\n")

    def cargar_reglas(self, ruta: Path) -> int:
        cargadas = 0
        with open(ruta, encoding="utf-8") as archivo:
            for linea in archivo:
                linea = linea.strip()
                if linea == "" or linea.startswith("#") or "=" not in linea:
                    continue
                clave, respuesta = linea.split("=", 1)
                try:
                    self.agregar_regla(clave, respuesta.strip())
                except ValueError:
                    continue
                cargadas += 1
        return cargadas


def conversar() -> None:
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

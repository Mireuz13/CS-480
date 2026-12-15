"""py_02: Contratos Estructurales con Protocol y Generic[T] (py_02_protocols_and_generics).

Semana: week_00a_python_mastery
Modo: implement | Stack: stdlib | Dificultad: warmup

Implementa `InMemoryRepository` y `AgentService` respetando los protocolos y type hints.
Ejecuta:
    uv run pytest week_00a_python_mastery/py_02_protocols_and_generics/test_solution.py -v
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar, runtime_checkable


@runtime_checkable
class Identifiable(Protocol):
    """Protocolo estructural para cualquier entidad con identificador de texto."""

    @property
    def id(self) -> str: ...


T = TypeVar("T", bound=Identifiable)


@runtime_checkable
class ModelClient(Protocol):
    """Protocolo estructural para clientes de generación de texto."""

    def generate(self, prompt: str, *, max_tokens: int = 256) -> str: ...


@runtime_checkable
class Repository(Protocol[T]):
    """Protocolo genérico para persistencia de entidades identificables."""

    def save(self, item: T) -> None: ...

    def get(self, item_id: str) -> T | None: ...

    def delete(self, item_id: str) -> bool: ...

    def list_all(self) -> list[T]: ...


@dataclass(frozen=True, slots=True)
class AgentRun:
    """Registro inmutable de una ejecución de agente (cumple `Identifiable` sin herencia)."""

    id: str
    prompt: str
    output: str


class InMemoryRepository(Generic[T]):
    """Repositorio genérico en memoria que satisface `Repository[T]` sin heredar de él."""

    def __init__(self) -> None:
        raise NotImplementedError("TODO: Implementa InMemoryRepository.__init__ en starter.py")

    def save(self, item: T) -> None:
        """Guarda o actualiza `item` indexado por `item.id` (lanza `ValueError` si `id` es vacío)."""
        raise NotImplementedError("TODO: Implementa InMemoryRepository.save en starter.py")

    def get(self, item_id: str) -> T | None:
        """Retorna el elemento asociado a `item_id` o `None` si no existe."""
        raise NotImplementedError("TODO: Implementa InMemoryRepository.get en starter.py")

    def delete(self, item_id: str) -> bool:
        """Elimina `item_id` si existe y retorna `True`; en caso contrario retorna `False`."""
        raise NotImplementedError("TODO: Implementa InMemoryRepository.delete en starter.py")

    def list_all(self) -> list[T]:
        """Retorna una copia en lista de todos los elementos almacenados en orden de inserción."""
        raise NotImplementedError("TODO: Implementa InMemoryRepository.list_all en starter.py")


class AgentService:
    """Servicio de agente desacoplado que depende únicamente de protocolos estructurales."""

    def __init__(self, client: ModelClient, repository: Repository[AgentRun]) -> None:
        """Valida los protocolos en tiempo de ejecución y almacena las dependencias.

        Raises:
            TypeError: Si `client` no cumple `ModelClient` o `repository` no cumple `Repository`.
        """
        raise NotImplementedError("TODO: Implementa AgentService.__init__ en starter.py")

    def run(self, run_id: str, prompt: str, *, max_tokens: int = 256) -> AgentRun:
        """Ejecuta una generación sobre `ModelClient`, la persiste y retorna `AgentRun`.

        Raises:
            ValueError: Si `run_id` o `prompt` están vacíos o si `max_tokens <= 0`.
        """
        raise NotImplementedError("TODO: Implementa AgentService.run en starter.py")

    def get_run(self, run_id: str) -> AgentRun | None:
        """Recupera un `AgentRun` previo por su identificador."""
        raise NotImplementedError("TODO: Implementa AgentService.get_run en starter.py")

    def list_runs(self) -> list[AgentRun]:
        """Lista todos los `AgentRun` almacenados en el repositorio."""
        raise NotImplementedError("TODO: Implementa AgentService.list_runs en starter.py")

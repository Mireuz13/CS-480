"""Solución de referencia para py_02: Contratos Estructurales con Protocol y Generic[T]."""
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
        self._items: dict[str, T] = {}

    def save(self, item: T) -> None:
        if not item.id.strip():
            raise ValueError("item.id must be a non-empty string.")
        self._items[item.id] = item

    def get(self, item_id: str) -> T | None:
        return self._items.get(item_id)

    def delete(self, item_id: str) -> bool:
        if item_id in self._items:
            del self._items[item_id]
            return True
        return False

    def list_all(self) -> list[T]:
        return list(self._items.values())


class AgentService:
    """Servicio de agente desacoplado que depende únicamente de protocolos estructurales."""

    def __init__(self, client: ModelClient, repository: Repository[AgentRun]) -> None:
        if not isinstance(client, ModelClient):
            raise TypeError(f"client must satisfy ModelClient protocol, got {type(client).__name__}.")
        if not isinstance(repository, Repository):
            raise TypeError(
                f"repository must satisfy Repository protocol, got {type(repository).__name__}."
            )
        self._client = client
        self._repository = repository

    def run(self, run_id: str, prompt: str, *, max_tokens: int = 256) -> AgentRun:
        if not run_id.strip():
            raise ValueError("run_id must be a non-empty string.")
        if not prompt.strip():
            raise ValueError("prompt must be a non-empty string.")
        if max_tokens <= 0:
            raise ValueError("max_tokens must be greater than zero.")

        output = self._client.generate(prompt, max_tokens=max_tokens)
        record = AgentRun(id=run_id, prompt=prompt, output=output)
        self._repository.save(record)
        return record

    def get_run(self, run_id: str) -> AgentRun | None:
        return self._repository.get(run_id)

    def list_runs(self) -> list[AgentRun]:
        return self._repository.list_all()

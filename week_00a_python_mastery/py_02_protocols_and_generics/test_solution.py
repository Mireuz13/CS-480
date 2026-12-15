"""Suite determinista pytest para py_02: Contratos Estructurales con Protocol y Generic[T].

Por defecto importa `starter.py` (para el estudiante).
Si `CS480_TEST_SOLUTION=1`, importa `solution.py` (para validación automática del curso).
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest


def _load_target_module() -> ModuleType:
    here = Path(__file__).resolve().parent
    target_file = "solution.py" if os.environ.get("CS480_TEST_SOLUTION") == "1" else "starter.py"
    module_name = f"{here.name}_{target_file[:-3]}"
    spec = importlib.util.spec_from_file_location(module_name, here / target_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_target_module()
Identifiable = mod.Identifiable
ModelClient = mod.ModelClient
Repository = mod.Repository
AgentRun = mod.AgentRun
InMemoryRepository = mod.InMemoryRepository
AgentService = mod.AgentService


class _DuckClient:
    """Cliente fake sin herencia de ModelClient."""

    def __init__(self, prefix: str = "echo") -> None:
        self.prefix = prefix
        self.calls: list[tuple[str, int]] = []

    def generate(self, prompt: str, *, max_tokens: int = 256) -> str:
        self.calls.append((prompt, max_tokens))
        return f"{self.prefix}:{prompt}:{max_tokens}"


class _CustomDuckRepo:
    """Repositorio alternativo totalmente independiente sin herencia."""

    def __init__(self) -> None:
        self.saved_ids: list[str] = []
        self._store: dict[str, Any] = {}

    def save(self, item: Any) -> None:
        item_id = str(item.id)
        self.saved_ids.append(item_id)
        self._store[item_id] = item

    def get(self, item_id: str) -> object | None:
        return self._store.get(item_id)

    def delete(self, item_id: str) -> bool:
        return self._store.pop(item_id, None) is not None

    def list_all(self) -> list[object]:
        return list(self._store.values())


def test_structural_typing_uses_no_explicit_inheritance() -> None:
    repo = InMemoryRepository()
    run = AgentRun(id="r1", prompt="hi", output="ok")
    client = _DuckClient()

    assert Repository not in InMemoryRepository.__mro__
    assert Identifiable not in AgentRun.__mro__
    assert ModelClient not in _DuckClient.__mro__

    assert isinstance(repo, Repository)
    assert isinstance(run, Identifiable)
    assert isinstance(client, ModelClient)


def test_in_memory_repository_crud_lifecycle() -> None:
    repo = InMemoryRepository()
    r1 = AgentRun(id="run-1", prompt="p1", output="o1")
    r2 = AgentRun(id="run-2", prompt="p2", output="o2")

    repo.save(r1)
    repo.save(r2)

    assert repo.get("run-1") == r1
    assert repo.get("unknown") is None
    assert repo.list_all() == [r1, r2]
    assert repo.delete("run-1") is True
    assert repo.delete("run-1") is False
    assert repo.get("run-1") is None
    assert repo.list_all() == [r2]


def test_in_memory_repository_upsert_and_defensive_list_copy() -> None:
    repo = InMemoryRepository()
    repo.save(AgentRun(id="r1", prompt="v1", output="o1"))
    updated = AgentRun(id="r1", prompt="v2", output="o2")
    repo.save(updated)

    items = repo.list_all()
    assert items == [updated]
    items.clear()
    assert repo.list_all() == [updated]


def test_in_memory_repository_rejects_blank_id() -> None:
    repo = InMemoryRepository()
    with pytest.raises(ValueError):
        repo.save(AgentRun(id="   ", prompt="hello", output="world"))


def test_agent_service_executes_and_persists_runs() -> None:
    client = _DuckClient(prefix="model")
    repo = InMemoryRepository()
    service = AgentService(client=client, repository=repo)

    res1 = service.run("req-01", "Resume el paper", max_tokens=128)
    res2 = service.run("req-02", "Lista pasos")

    assert res1 == AgentRun(id="req-01", prompt="Resume el paper", output="model:Resume el paper:128")
    assert res2 == AgentRun(id="req-02", prompt="Lista pasos", output="model:Lista pasos:256")
    assert client.calls == [("Resume el paper", 128), ("Lista pasos", 256)]
    assert service.get_run("req-01") == res1
    assert service.list_runs() == [res1, res2]


def test_agent_service_works_with_unrelated_duck_repository() -> None:
    client = _DuckClient()
    duck_repo = _CustomDuckRepo()
    service = AgentService(client=client, repository=duck_repo)

    created = service.run("custom-1", "test")
    assert duck_repo.saved_ids == ["custom-1"]
    assert service.get_run("custom-1") == created


def test_agent_service_rejects_non_protocol_dependencies() -> None:
    repo = InMemoryRepository()
    client = _DuckClient()

    with pytest.raises(TypeError):
        AgentService(client=object(), repository=repo)
    with pytest.raises(TypeError):
        AgentService(client=client, repository=object())


@pytest.mark.parametrize(
    ("run_id", "prompt", "max_tokens"),
    [
        ("", "valid prompt", 100),
        ("   ", "valid prompt", 100),
        ("id-1", "", 100),
        ("id-1", "  \t\n ", 100),
        ("id-1", "valid prompt", 0),
        ("id-1", "valid prompt", -10),
    ],
)
def test_agent_service_validates_run_inputs(run_id: str, prompt: str, max_tokens: int) -> None:
    service = AgentService(client=_DuckClient(), repository=InMemoryRepository())
    with pytest.raises(ValueError):
        service.run(run_id, prompt, max_tokens=max_tokens)

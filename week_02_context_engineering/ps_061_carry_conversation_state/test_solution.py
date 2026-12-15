"""Suite determinista pytest para #61: Carry the Conversation Yourself.

Por defecto importa `starter.py` (donde los tests `@pytest.mark.debug` reproducen
los bugs silenciosos inyectados). Con `CS480_TEST_SOLUTION=1`, valida `solution.py`.
"""
from __future__ import annotations

import copy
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
ModelReply = mod.ModelReply
TurnResult = mod.TurnResult
ChatSession = mod.ChatSession


class RecordingMockModel:
    """Mock determinista que registra exactamente qué mensajes recibió en cada llamada."""

    def __init__(
        self,
        replies: list[Any] | None = None,
        *,
        mutate_received: bool = False,
        fail_on_call: int | None = None,
    ) -> None:
        self._replies = list(replies or [])
        self._mutate_received = mutate_received
        self._fail_on_call = fail_on_call
        self.calls: list[list[dict[str, Any]]] = []

    def generate(self, messages: list[dict[str, Any]]) -> Any:
        call_idx = len(self.calls) + 1
        self.calls.append(copy.deepcopy(messages))
        if self._mutate_received and messages:
            messages[0]["content"] = "MUTATED_BY_TRANSPORT"
            messages.append({"role": "system", "content": "INJECTED_BY_TRANSPORT"})
        if self._fail_on_call == call_idx:
            raise RuntimeError("503 Service Unavailable")
        if self._replies:
            return self._replies.pop(0)
        last_user = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"),
            "",
        )
        return ModelReply(
            content=f"echo:{last_user}",
            input_tokens=len(messages) * 10,
            output_tokens=5,
        )


def test_single_turn_with_system_prompt_passes_messages_to_model() -> None:
    model = RecordingMockModel([ModelReply(content="Hola Ada", input_tokens=20, output_tokens=4)])
    session = ChatSession(model, system_prompt="Sé conciso.", history=[])

    result = session.send("Hola")
    assert isinstance(result, TurnResult)
    assert result.content == "Hola Ada"
    assert result.turn_number == 1
    assert result.input_tokens == 20
    assert result.output_tokens == 4
    assert model.calls[0] == [
        {"role": "system", "content": "Sé conciso."},
        {"role": "user", "content": "Hola"},
    ]


def test_single_turn_without_system_prompt_accepts_str_reply() -> None:
    model = RecordingMockModel(["respuesta plana"])
    session = ChatSession(model, history=[])

    result = session.send("Ping")
    assert result.content == "respuesta plana"
    assert model.calls[0] == [{"role": "user", "content": "Ping"}]


def test_preserves_seed_history_order_for_first_outgoing_turn() -> None:
    model = RecordingMockModel(["Todo listo."])
    seed = [
        {"role": "user", "content": "Paso 1"},
        {"role": "assistant", "content": "Hecho 1"},
    ]
    session = ChatSession(model, system_prompt="Sys", history=seed)
    result = session.send("Paso 2")

    assert result.content == "Todo listo."
    assert model.calls[0] == [
        {"role": "system", "content": "Sys"},
        {"role": "user", "content": "Paso 1"},
        {"role": "assistant", "content": "Hecho 1"},
        {"role": "user", "content": "Paso 2"},
    ]


def test_rejects_empty_or_whitespace_user_message() -> None:
    model = RecordingMockModel()
    session = ChatSession(model, history=[])

    with pytest.raises(ValueError):
        session.send("   ")
    assert model.calls == []


@pytest.mark.debug
def test_default_sessions_do_not_share_mutable_history() -> None:
    model_a = RecordingMockModel(["Entendido, secreto guardado."])
    model_b = RecordingMockModel(["Hola usuario B."])

    session_a = ChatSession(model_a, system_prompt="Tenant A")
    session_b = ChatSession(model_b, system_prompt="Tenant B")

    session_a.send("Mi API key secreta es sk-tenant-a-999")
    session_b.send("¿Cuál es el estado de mi cuenta?")

    assert len(session_b.get_history(include_system=False)) == 2
    assert all("sk-tenant-a-999" not in str(m) for m in model_b.calls[0])
    assert all("sk-tenant-a-999" not in str(m) for m in session_b.get_history())


@pytest.mark.debug
def test_caller_seed_and_exported_history_are_isolated_from_mutation() -> None:
    model = RecordingMockModel(["Confirmado."], mutate_received=True)
    seed: list[dict[str, Any]] = [
        {"role": "user", "content": "Turno inicial", "metadata": {"tags": ["v1"]}},
        {"role": "assistant", "content": "Respuesta inicial"},
    ]
    session = ChatSession(model, history=seed)

    # Mutar el seed original después de construir la sesión no debe afectarla.
    seed[0]["content"] = "CORRUPTO"
    seed[0]["metadata"]["tags"].append("contaminado")

    session.send("Segundo turno", metadata={"tags": ["prod"]})

    # La lista `seed` del llamador jamás debe crecer ni mutarse por la sesión.
    assert len(seed) == 2

    exported = session.get_history(include_system=False)
    assert exported[0]["content"] == "Turno inicial"
    assert exported[0]["metadata"] == {"tags": ["v1"]}

    # Mutar la lista exportada tampoco debe contaminar el estado interno.
    exported.append({"role": "user", "content": "Inyectado externamente"})
    exported[0]["content"] = "Hackeado"

    fresh = session.get_history(include_system=False)
    assert len(fresh) == 4
    assert fresh[0]["content"] == "Turno inicial"


@pytest.mark.debug
def test_multi_turn_records_assistant_reply_in_strict_chronological_order() -> None:
    model = RecordingMockModel(
        [
            ModelReply(content="Encantado, Ada."),
            ModelReply(content="Tu nombre es Ada."),
            ModelReply(content="Usamos Python 3.12."),
        ]
    )
    session = ChatSession(model, system_prompt="Eres un tutor.", history=[])

    r1 = session.send("Hola, me llamo Ada.")
    r2 = session.send("¿Cómo me llamo?")
    r3 = session.send("¿Qué lenguaje usamos?")

    assert r1.turn_number == 1
    assert r2.turn_number == 2
    assert r3.turn_number == 3

    assert model.calls[2] == [
        {"role": "system", "content": "Eres un tutor."},
        {"role": "user", "content": "Hola, me llamo Ada."},
        {"role": "assistant", "content": "Encantado, Ada."},
        {"role": "user", "content": "¿Cómo me llamo?"},
        {"role": "assistant", "content": "Tu nombre es Ada."},
        {"role": "user", "content": "¿Qué lenguaje usamos?"},
    ]
    assert [m["role"] for m in session.get_history(include_system=False)] == [
        "user",
        "assistant",
        "user",
        "assistant",
        "user",
        "assistant",
    ]


@pytest.mark.debug
def test_failed_model_call_does_not_leave_dangling_user_turn() -> None:
    model = RecordingMockModel(["Primer ok.", "Recuperado."], fail_on_call=2)
    session = ChatSession(model, system_prompt="Sys", history=[])

    session.send("Turno 1")
    history_before_error = session.get_history()

    with pytest.raises(RuntimeError, match="503"):
        session.send("Turno 2 fallido")

    # El historial debe seguir idéntico al estado previo al fallo.
    assert session.get_history() == history_before_error
    assert session.turns_completed == 1

    # Un nuevo envío posterior no debe arrastrar el turno fallido fantasma.
    session.send("Turno 2 reintento")
    assert model.calls[2] == [
        {"role": "system", "content": "Sys"},
        {"role": "user", "content": "Turno 1"},
        {"role": "assistant", "content": "Primer ok."},
        {"role": "user", "content": "Turno 2 reintento"},
    ]


@pytest.mark.debug
def test_fork_creates_independent_branch_without_parent_leakage() -> None:
    model = RecordingMockModel(["Base ok", "Rama A", "Principal B"])
    parent = ChatSession(model, system_prompt="Sys", history=[])
    parent.send("Inicio")

    branch = parent.fork()
    branch.send("Explorar opción A")
    parent.send("Seguir con opción B")

    parent_contents = [m["content"] for m in parent.get_history(include_system=False)]
    branch_contents = [m["content"] for m in branch.get_history(include_system=False)]

    assert parent_contents == ["Inicio", "Base ok", "Seguir con opción B", "Principal B"]
    assert branch_contents == ["Inicio", "Base ok", "Explorar opción A", "Rama A"]

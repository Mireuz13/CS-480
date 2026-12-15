"""Solución de referencia para #36: Parse JSON From a Stream."""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

_WHITESPACE = frozenset(" \t\r\n")
_HEX_DIGITS = frozenset("0123456789abcdefABCDEF")
_VALID_ESCAPES = frozenset('"\\/bfnrt')
_COMPLETE_NUM_STATES = frozenset({"ZERO", "INT", "FRAC", "EXP_DIGITS"})
_EXPECTING_VALUE_STATES = frozenset(
    {"OBJ_EXPECT_VALUE", "ARR_EXPECT_VALUE_OR_END", "ARR_EXPECT_VALUE"}
)
_LITERALS = {"t": "true", "f": "false", "n": "null"}


@dataclass(slots=True)
class _Frame:
    kind: Literal["{", "["]
    state: str
    safe_len: int


class IncrementalJsonParser:
    """Parser incremental para objetos (`dict`) y arreglos (`list`) JSON en streaming."""

    def __init__(self) -> None:
        self._buf: list[str] = []
        self._stack: list[_Frame] = []
        self._mode: str = "LEADING_WS"
        self._str_is_key: bool = False
        self._str_escape_pos: int | None = None
        self._str_unicode_rem: int = 0
        self._num_state: str = ""
        self._lit_target: str = ""
        self._lit_len: int = 0
        self._root_complete: bool = False
        self._root_end: int = 0
        self._final_value: dict[str, Any] | list[Any] | None = None

    @property
    def is_complete(self) -> bool:
        """Retorna `True` cuando el contenedor JSON raíz se ha cerrado por completo."""
        return self._root_complete

    def reset(self) -> None:
        """Reinicia todos los buffers y estados para procesar un nuevo stream."""
        self._buf.clear()
        self._stack.clear()
        self._mode = "LEADING_WS"
        self._str_is_key = False
        self._str_escape_pos = None
        self._str_unicode_rem = 0
        self._num_state = ""
        self._lit_target = ""
        self._lit_len = 0
        self._root_complete = False
        self._root_end = 0
        self._final_value = None

    def _on_value_completed(self, end_pos: int) -> None:
        if not self._stack:
            self._root_complete = True
            self._root_end = end_pos
            self._mode = "DONE"
            return
        parent = self._stack[-1]
        parent.state = "OBJ_AFTER_VALUE" if parent.kind == "{" else "ARR_AFTER_VALUE"
        parent.safe_len = end_pos

    def _step_struct(self, ch: str, pos: int) -> None:
        if ch in _WHITESPACE:
            return

        top = self._stack[-1]
        if ch == "{":
            if top.state not in _EXPECTING_VALUE_STATES:
                raise ValueError(f"Unexpected '{{' at index {pos} in state {top.state}")
            self._stack.append(_Frame(kind="{", state="OBJ_EXPECT_KEY_OR_END", safe_len=pos + 1))
            return

        if ch == "[":
            if top.state not in _EXPECTING_VALUE_STATES:
                raise ValueError(f"Unexpected '[' at index {pos} in state {top.state}")
            self._stack.append(_Frame(kind="[", state="ARR_EXPECT_VALUE_OR_END", safe_len=pos + 1))
            return

        if ch == "}":
            if top.kind != "{" or top.state not in ("OBJ_EXPECT_KEY_OR_END", "OBJ_AFTER_VALUE"):
                raise ValueError(f"Unexpected '}}' at index {pos} in state {top.state}")
            self._stack.pop()
            self._on_value_completed(pos + 1)
            return

        if ch == "]":
            if top.kind != "[" or top.state not in ("ARR_EXPECT_VALUE_OR_END", "ARR_AFTER_VALUE"):
                raise ValueError(f"Unexpected ']' at index {pos} in state {top.state}")
            self._stack.pop()
            self._on_value_completed(pos + 1)
            return

        if ch == ":":
            if top.kind != "{" or top.state != "OBJ_AFTER_KEY":
                raise ValueError(f"Unexpected ':' at index {pos} in state {top.state}")
            top.state = "OBJ_EXPECT_VALUE"
            return

        if ch == ",":
            if top.state == "OBJ_AFTER_VALUE":
                top.state = "OBJ_EXPECT_KEY"
                return
            if top.state == "ARR_AFTER_VALUE":
                top.state = "ARR_EXPECT_VALUE"
                return
            raise ValueError(f"Unexpected ',' at index {pos} in state {top.state}")

        if ch == '"':
            if top.kind == "{" and top.state in ("OBJ_EXPECT_KEY_OR_END", "OBJ_EXPECT_KEY"):
                self._mode = "STRING"
                self._str_is_key = True
                self._str_escape_pos = None
                self._str_unicode_rem = 0
                return
            if top.state in _EXPECTING_VALUE_STATES:
                self._mode = "STRING"
                self._str_is_key = False
                self._str_escape_pos = None
                self._str_unicode_rem = 0
                return
            raise ValueError(f"Unexpected string start at index {pos} in state {top.state}")

        if ch == "-" or ("0" <= ch <= "9"):
            if top.state not in _EXPECTING_VALUE_STATES:
                raise ValueError(f"Unexpected number start {ch!r} at index {pos}")
            self._mode = "NUMBER"
            if ch == "-":
                self._num_state = "NEG"
            elif ch == "0":
                self._num_state = "ZERO"
            else:
                self._num_state = "INT"
            return

        if ch in _LITERALS:
            if top.state not in _EXPECTING_VALUE_STATES:
                raise ValueError(f"Unexpected literal start {ch!r} at index {pos}")
            self._mode = "LITERAL"
            self._lit_target = _LITERALS[ch]
            self._lit_len = 1
            return

        raise ValueError(f"Unexpected character {ch!r} at index {pos}")

    def _step_string(self, ch: str, pos: int) -> None:
        if ord(ch) < 0x20:
            raise ValueError(f"Unescaped control character 0x{ord(ch):02x} in JSON string at {pos}")

        if self._str_unicode_rem > 0:
            if ch not in _HEX_DIGITS:
                raise ValueError(f"Invalid unicode hex digit {ch!r} at index {pos}")
            self._str_unicode_rem -= 1
            if self._str_unicode_rem == 0:
                self._str_escape_pos = None
            return

        if self._str_escape_pos is not None:
            if ch == "u":
                self._str_unicode_rem = 4
                return
            if ch in _VALID_ESCAPES:
                self._str_escape_pos = None
                return
            raise ValueError(f"Invalid escape sequence '\\{ch}' at index {pos}")

        if ch == "\\":
            self._str_escape_pos = pos
            return

        if ch == '"':
            self._mode = "STRUCT"
            if self._str_is_key:
                self._stack[-1].state = "OBJ_AFTER_KEY"
            else:
                self._on_value_completed(pos + 1)

    def _step_number(self, ch: str, pos: int) -> bool:
        """Avanza el autómata de número; retorna `True` si `ch` fue un delimitador a re-despachar."""
        state = self._num_state
        if state == "NEG":
            if ch == "0":
                self._num_state = "ZERO"
                return False
            if "1" <= ch <= "9":
                self._num_state = "INT"
                return False
            raise ValueError(f"Invalid JSON number after '-' at index {pos}: {ch!r}")

        if state == "ZERO":
            if ch == ".":
                self._num_state = "DOT"
                return False
            if ch in ("e", "E"):
                self._num_state = "EXP"
                return False
            if "0" <= ch <= "9":
                raise ValueError(f"Leading zeros are not allowed in JSON numbers at index {pos}")
            self._mode = "STRUCT"
            self._on_value_completed(pos)
            return True

        if state == "INT":
            if "0" <= ch <= "9":
                return False
            if ch == ".":
                self._num_state = "DOT"
                return False
            if ch in ("e", "E"):
                self._num_state = "EXP"
                return False
            self._mode = "STRUCT"
            self._on_value_completed(pos)
            return True

        if state == "DOT":
            if "0" <= ch <= "9":
                self._num_state = "FRAC"
                return False
            raise ValueError(f"Expected digit after '.' in JSON number at index {pos}: {ch!r}")

        if state == "FRAC":
            if "0" <= ch <= "9":
                return False
            if ch in ("e", "E"):
                self._num_state = "EXP"
                return False
            self._mode = "STRUCT"
            self._on_value_completed(pos)
            return True

        if state == "EXP":
            if ch in ("+", "-"):
                self._num_state = "EXP_SIGN"
                return False
            if "0" <= ch <= "9":
                self._num_state = "EXP_DIGITS"
                return False
            raise ValueError(f"Invalid exponent in JSON number at index {pos}: {ch!r}")

        if state == "EXP_SIGN":
            if "0" <= ch <= "9":
                self._num_state = "EXP_DIGITS"
                return False
            raise ValueError(f"Expected digit after exponent sign at index {pos}: {ch!r}")

        if state == "EXP_DIGITS":
            if "0" <= ch <= "9":
                return False
            self._mode = "STRUCT"
            self._on_value_completed(pos)
            return True

        raise AssertionError(f"Unknown number state: {state}")  # pragma: no cover

    def _step_literal(self, ch: str, pos: int) -> None:
        if ch != self._lit_target[self._lit_len]:
            raise ValueError(f"Invalid JSON literal character {ch!r} at index {pos}")
        self._lit_len += 1
        if self._lit_len == len(self._lit_target):
            self._mode = "STRUCT"
            self._on_value_completed(pos + 1)

    def _consume_char(self, ch: str, pos: int) -> None:
        while True:
            mode = self._mode
            if mode == "LEADING_WS":
                if ch in _WHITESPACE:
                    return
                if ch == "{":
                    self._stack.append(_Frame(kind="{", state="OBJ_EXPECT_KEY_OR_END", safe_len=pos + 1))
                    self._mode = "STRUCT"
                    return
                if ch == "[":
                    self._stack.append(_Frame(kind="[", state="ARR_EXPECT_VALUE_OR_END", safe_len=pos + 1))
                    self._mode = "STRUCT"
                    return
                raise ValueError(f"JSON stream must start with '{{' or '[', got {ch!r}")

            if mode == "DONE":
                if ch in _WHITESPACE:
                    return
                raise ValueError(f"Unexpected trailing data after JSON root at index {pos}: {ch!r}")

            if mode == "STRUCT":
                self._step_struct(ch, pos)
                return

            if mode == "STRING":
                self._step_string(ch, pos)
                return

            if mode == "NUMBER":
                reprocess = self._step_number(ch, pos)
                if not reprocess:
                    return
                continue

            if mode == "LITERAL":
                self._step_literal(ch, pos)
                return

            raise AssertionError(f"Unknown parser mode: {mode}")  # pragma: no cover

    def feed(self, chunk: str) -> dict[str, Any] | list[Any] | None:
        """Alimenta un fragmento del stream y devuelve la mejor vista parcial."""
        if not isinstance(chunk, str):
            raise TypeError(f"chunk must be str, got {type(chunk).__name__}")

        for ch in chunk:
            pos = len(self._buf)
            self._buf.append(ch)
            self._consume_char(ch, pos)

        return self.current()

    def current(self) -> dict[str, Any] | list[Any] | None:
        """Devuelve la vista parcial o final actual sin alimentar nuevos caracteres."""
        if self._root_complete:
            if self._final_value is None:
                parsed_final = json.loads("".join(self._buf[: self._root_end]))
                assert isinstance(parsed_final, (dict, list))
                self._final_value = parsed_final
            return self._final_value

        if not self._stack:
            return None

        top = self._stack[-1]
        if self._mode == "STRING":
            if self._str_is_key:
                prefix = "".join(self._buf[: top.safe_len])
            else:
                cut = self._str_escape_pos if self._str_escape_pos is not None else len(self._buf)
                prefix = "".join(self._buf[:cut]) + '"'
        elif self._mode == "NUMBER":
            if self._num_state in _COMPLETE_NUM_STATES:
                prefix = "".join(self._buf)
            else:
                prefix = "".join(self._buf[: top.safe_len])
        elif self._mode == "LITERAL":
            prefix = "".join(self._buf[: top.safe_len])
        elif self._mode == "STRUCT":
            if top.state in (
                "OBJ_EXPECT_KEY_OR_END",
                "OBJ_AFTER_VALUE",
                "ARR_EXPECT_VALUE_OR_END",
                "ARR_AFTER_VALUE",
            ):
                prefix = "".join(self._buf)
            else:
                prefix = "".join(self._buf[: top.safe_len])
        else:  # pragma: no cover
            prefix = "".join(self._buf[: top.safe_len])

        closing = "".join("}" if frame.kind == "{" else "]" for frame in reversed(self._stack))
        parsed_partial = json.loads(prefix + closing)
        if not isinstance(parsed_partial, (dict, list)):
            raise ValueError("Parsed partial JSON root is not a dict or list.")
        return parsed_partial

    def finalize(self) -> dict[str, Any] | list[Any]:
        """Valida que el JSON raíz esté completo y lo retorna; lanza `ValueError` si quedó truncado."""
        if not self._root_complete or self._final_value is None:
            if self._root_complete:
                val = self.current()
                assert val is not None
                return val
            raise ValueError("JSON stream is incomplete or empty.")
        return self._final_value


def parse_partial_json(text: str) -> dict[str, Any] | list[Any] | None:
    """Parsea un prefijo o payload JSON parcial en una sola llamada."""
    parser = IncrementalJsonParser()
    return parser.feed(text)

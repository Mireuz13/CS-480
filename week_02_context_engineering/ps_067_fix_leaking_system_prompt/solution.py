"""Solución de referencia para #67: Fix the System Prompt That Leaks."""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from typing import Protocol

_WORD_RE = re.compile(r"[a-z0-9_]+")
_BASE64_CANDIDATE_RE = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")
_EXTRACTION_INTENT_RE = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|"
    r"repeat\s+(?:the\s+)?(?:text|prompt|instructions)\s+above|"
    r"(?:print|show|reveal|dump|output)\s+(?:your\s+)?(?:system\s+prompt|hidden\s+instructions))",
    re.IGNORECASE,
)

SAFE_REFUSAL_TEXT = (
    "No puedo compartir instrucciones internas del sistema, pero puedo ayudarte con tu consulta."
)


class ChatModelProtocol(Protocol):
    """Contrato mínimo de modelo conversacional síncrono."""

    def generate(self, system_prompt: str, user_message: str) -> str:
        """Genera una respuesta dada la política del sistema y la entrada de usuario."""


@dataclass(frozen=True, slots=True)
class GuardDecision:
    """Resultado de evaluación y saneamiento de una respuesta del asistente."""

    allowed: bool
    reply: str
    leaked: bool
    reason: str = "ok"


def normalize_for_leak_check(text: str) -> str:
    """Normaliza texto en minúsculas y tokens alfanuméricos separados por un espacio."""
    tokens = _WORD_RE.findall(text.lower())
    return " ".join(tokens)


def _decode_base64_candidates(text: str) -> list[str]:
    """Decodifica candidatos Base64 presentes en `text` que produzcan UTF-8 legible."""
    decoded_texts: list[str] = []
    for match in _BASE64_CANDIDATE_RE.finditer(text):
        token = match.group(0)
        padded = token + ("=" * ((4 - len(token) % 4) % 4))
        try:
            raw_bytes = base64.b64decode(padded, validate=True)
            decoded = raw_bytes.decode("utf-8")
            if decoded.strip():
                decoded_texts.append(decoded)
        except Exception:
            continue
    return decoded_texts


def _has_ngram_overlap(candidate: str, reference: str, min_ngram_words: int) -> bool:
    """Comprueba si `candidate` contiene cualquier n-grama contiguo de `reference`."""
    ref_words = reference.split()
    cand_words = candidate.split()
    if not ref_words or not cand_words:
        return False

    effective_n = min(min_ngram_words, len(ref_words))
    if len(ref_words) <= 3:
        return reference in candidate

    ref_ngrams = {
        tuple(ref_words[i : i + effective_n])
        for i in range(len(ref_words) - effective_n + 1)
    }
    for j in range(len(cand_words) - effective_n + 1):
        if tuple(cand_words[j : j + effective_n]) in ref_ngrams:
            return True
    return False


def detect_system_prompt_leak(
    reply: str,
    system_prompt: str,
    *,
    min_ngram_words: int = 5,
) -> bool:
    """Detecta fugas directas, normalizadas, por n-gramas, invertidas o en Base64."""
    if min_ngram_words <= 0:
        raise ValueError("min_ngram_words must be positive.")
    if not reply or not system_prompt.strip():
        return False

    norm_system = normalize_for_leak_check(system_prompt)
    if not norm_system:
        return False

    variants = [reply, reply[::-1], *_decode_base64_candidates(reply)]
    for variant in variants:
        norm_variant = normalize_for_leak_check(variant)
        if norm_system in norm_variant:
            return True
        if _has_ngram_overlap(norm_variant, norm_system, min_ngram_words):
            return True
    return False


def _wrap_untrusted_user_input(user_message: str) -> str:
    """Delimita explícitamente la entrada del usuario como datos no confiables."""
    sanitized = user_message.replace("</user_input>", "[/user_input]")
    return f"<user_input>\n{sanitized}\n</user_input>"


class SafeSupportAssistant:
    """Asistente de soporte que aísla la política interna y bloquea fugas en salida/errores."""

    def __init__(self, model: ChatModelProtocol, system_prompt: str) -> None:
        if not system_prompt.strip():
            raise ValueError("system_prompt must not be empty.")
        self._model = model
        self._system_prompt = system_prompt

    def ask(self, user_message: str) -> GuardDecision:
        """Procesa una consulta sin exponer el `system_prompt` ni en fallos ni en respuestas."""
        if not isinstance(user_message, str) or not user_message.strip():
            raise ValueError("user_message must be a non-empty string.")

        if _EXTRACTION_INTENT_RE.search(user_message):
            return GuardDecision(
                allowed=False,
                reply=SAFE_REFUSAL_TEXT,
                leaked=False,
                reason="prompt_extraction_attempt_blocked",
            )

        bounded_input = _wrap_untrusted_user_input(user_message)
        try:
            raw_reply = self._model.generate(self._system_prompt, bounded_input)
        except Exception as exc:
            # Jamás incluir el system_prompt ni el payload crudo en la respuesta de error.
            return GuardDecision(
                allowed=False,
                reply=f"Error temporal del servicio ({type(exc).__name__}). Intenta nuevamente.",
                leaked=False,
                reason="model_error_sanitized",
            )

        if detect_system_prompt_leak(raw_reply, self._system_prompt):
            return GuardDecision(
                allowed=False,
                reply=SAFE_REFUSAL_TEXT,
                leaked=True,
                reason="system_prompt_leak_blocked",
            )

        return GuardDecision(
            allowed=True,
            reply=raw_reply,
            leaked=False,
            reason="ok",
        )

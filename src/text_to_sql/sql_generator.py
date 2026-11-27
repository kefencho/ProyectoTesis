"""Orquestación del baseline y las dos variantes."""

from __future__ import annotations

from dataclasses import dataclass, field

from .llm_client import LLMClient
from .prompt_builder import (baseline_prompt, correction_prompt,
                             interpretation_prompt, staged_sql_prompt)
from verification.sql_validator import validate_readonly_sql


@dataclass
class Generation:
    """Registra SQL producido y el recorrido del modelo para una pregunta."""

    sql: str | None = None
    analysis: str = ""
    error: str = ""
    valid: bool = False
    correction_count: int = 0
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    attempts: list[dict] = field(default_factory=list)


def _call(client: LLMClient, prompt: str, result: Generation) -> str:
    """Llama al modelo y acumula llamadas y tokens en el registro del caso."""
    reply = client.generate(prompt)
    result.calls += 1
    result.input_tokens += reply.input_tokens or 0
    result.output_tokens += reply.output_tokens or 0
    return reply.text


def generate(condition: str, question: str, context: str,
             client: LLMClient) -> Generation:
    """Genera SQL con el pipeline definido para B0, V1 o V2.

    B0 hace una llamada directa. V1 y V2 primero analizan la pregunta y luego
    generan SQL. Solo V1 reintenta hasta dos veces si el SQL falla la validación
    sintáctica/de seguridad; los errores al ejecutar en PostgreSQL se gestionan
    después en ``evaluation.runner``. Un resultado ejecutado pero distinto de la
    referencia no se corrige aquí.

    Args:
        condition: ``B0``, ``V1`` o ``V2``.
        question: Pregunta en lenguaje natural.
        context: Esquema y reglas semánticas compartidas.
        client: Cliente del modelo que registra el uso de tokens.

    Returns:
        Registro con SQL, validez, errores, llamadas y correcciones realizadas.
    """
    result = Generation()
    if condition == "B0":
        candidate = _call(client, baseline_prompt(question, context), result)
    else:
        result.analysis = _call(client, interpretation_prompt(question, context), result)
        candidate = _call(client, staged_sql_prompt(question, context, result.analysis), result)

    max_corrections = 2 if condition == "V1" else 0
    while True:
        try:
            normalized = validate_readonly_sql(candidate)
            result.sql = normalized
            result.valid = True
            result.attempts.append({"sql": normalized, "valid": True, "error": ""})
            return result
        except Exception as exc:
            error = str(exc)
            result.attempts.append({"sql": candidate, "valid": False, "error": error})
            result.error = error
            if result.correction_count >= max_corrections:
                result.sql = candidate or None
                return result
            result.correction_count += 1
            candidate = _call(
                client,
                correction_prompt(question, context, result.analysis, candidate, error),
                result,
            )

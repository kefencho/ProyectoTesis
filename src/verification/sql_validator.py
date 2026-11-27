"""Valida consultas PostgreSQL de solo lectura antes de ejecutarlas."""

from __future__ import annotations

import sqlglot
from sqlglot import exp


class SQLValidationError(ValueError):
    """La salida no es una única consulta de lectura permitida.

    Se usa para errores de sintaxis, instrucciones no permitidas o esquemas
    distintos de ``tesis_onpe``. No indica si la respuesta es semánticamente
    correcta para la pregunta.
    """


_FORBIDDEN_NAMES = {
    "Insert", "Update", "Delete", "Create", "Drop", "Alter", "Command",
    "Merge", "Transaction", "Copy", "Into",
}


def validate_readonly_sql(sql: str) -> str:
    """Valida una única consulta PostgreSQL de solo lectura.

    Comprueba que el SQL se pueda analizar, que sea un SELECT/CTE con SELECT y
    que no incluya operaciones de escritura ni referencias a otros esquemas.

    Args:
        sql: Texto SQL devuelto por el modelo.

    Returns:
        SQL normalizado para PostgreSQL.

    Raises:
        SQLValidationError: Si el SQL está mal formado o incumple las reglas.
    """
    if not sql or not sql.strip():
        raise SQLValidationError("El modelo no devolvió SQL.")
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise SQLValidationError(f"Error de sintaxis PostgreSQL: {exc}") from exc
    if len(statements) != 1 or statements[0] is None:
        raise SQLValidationError("Se permite exactamente una instrucción SQL.")
    statement = statements[0]
    if not isinstance(statement, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise SQLValidationError("Solo se permiten SELECT o WITH ... SELECT.")
    for node in statement.walk():
        if type(node).__name__ in _FORBIDDEN_NAMES:
            raise SQLValidationError(f"Operación no permitida: {type(node).__name__}.")
        if isinstance(node, exp.Table) and node.db and node.db.lower() != "tesis_onpe":
            raise SQLValidationError(f"No se permite consultar el esquema {node.db}.")
    return statement.sql(dialect="postgres")

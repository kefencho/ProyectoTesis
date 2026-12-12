"""Extrae y valida consultas PostgreSQL de solo lectura antes de ejecutarlas.

Los modelos abiertos suelen envolver la consulta en bloques Markdown, en etiquetas
``[SQL]...[/SQL]`` (formato de SQLCoder) o en texto explicativo. ``extract_sql``
recupera la sentencia y ``validate_readonly_sql`` aplica después las reglas de
seguridad, de modo que un problema de formato no se cuente como error de
razonamiento.
"""

from __future__ import annotations

import re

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


_RE_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_RE_BLOQUE = re.compile(r"```[ \t]*(?:sql|postgresql|postgres|pgsql)?[ \t]*\n?(.*?)```", re.S | re.I)
_RE_ETIQUETA = re.compile(r"\[SQL\](.*?)(?:\[/SQL\]|$)", re.S | re.I)


def _cortar_en_punto_y_coma(sql: str) -> str:
    """Devuelve el texto hasta el primer ';' que no esté dentro de una cadena."""
    en_cadena = False
    for posicion, caracter in enumerate(sql):
        if caracter == "'":
            en_cadena = not en_cadena
        elif caracter == ";" and not en_cadena:
            return sql[:posicion]
    return sql


def extract_sql(texto: str) -> str:
    """Extrae la primera sentencia SELECT/WITH de la respuesta del modelo.

    1. elimina bloques ``<think>...</think>``;
    2. toma el primer bloque Markdown o ``[SQL]``, si lo hay;
    3. empieza en la primera sentencia ``SELECT``/``WITH``;
    4. corta en el primer ``;`` que esté fuera de una cadena;
    5. descarta líneas finales de texto hasta que la consulta se pueda analizar.
    """
    if not texto:
        return ""
    t = _RE_THINK.sub("", texto)
    bloque = _RE_BLOQUE.search(t) or _RE_ETIQUETA.search(t)
    if bloque:
        t = bloque.group(1)
    inicio = (re.search(r"(?m)^\s*(WITH|SELECT)\b", t)
              or re.search(r"\b(WITH|SELECT)\b", t)
              or re.search(r"(?im)^\s*(with|select)\b", t)
              or re.search(r"(?i)\b(with|select)\b", t))
    if inicio:
        t = t[inicio.start(1):]
    t = _cortar_en_punto_y_coma(t).strip()
    lineas = t.splitlines()
    for fin in range(len(lineas), 0, -1):
        candidato = "\n".join(lineas[:fin]).strip()
        if not candidato:
            continue
        try:
            if sqlglot.parse_one(candidato, read="postgres") is not None:
                return candidato
        except Exception:
            continue
    return t


def validate_readonly_sql(sql: str) -> str:
    """Extrae el SQL de la respuesta y valida una única consulta de solo lectura.

    Primero aplica ``extract_sql`` y luego ``validate_readonly_statement``. Con
    SQL ya limpio (por ejemplo, las consultas de referencia) el resultado es el
    mismo que validar directamente.
    """
    return validate_readonly_statement(extract_sql(sql))


def validate_readonly_statement(sql: str) -> str:
    """Valida una única consulta PostgreSQL de solo lectura, sin extracción previa.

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

"""Ejecutor pareado B0/V1/V2 para el piloto y la evaluación final."""

from __future__ import annotations

import argparse
import hashlib
import csv
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import psycopg
from psycopg.conninfo import make_conninfo
from dotenv import load_dotenv
from sqlglot import exp, parse_one

from text_to_sql.llm_client import LLMClient
from text_to_sql.prompt_builder import shared_context
from text_to_sql.sql_generator import generate
from verification.sql_validator import validate_readonly_sql


def _schema_context(conn: psycopg.Connection) -> str:
    """Lee y presenta tablas, vistas y columnas accesibles en ``tesis_onpe``.

    El texto resultante se comparte con los prompts de las tres condiciones;
    no incluye los esquemas de staging ni de auditoría.
    """
    rows = conn.execute("""
        SELECT c.table_name, c.column_name, c.data_type
        FROM information_schema.columns c
        WHERE c.table_schema = 'tesis_onpe'
        ORDER BY c.table_name, c.ordinal_position
    """).fetchall()
    if not rows:
        raise RuntimeError("No se encontraron tablas o vistas en el esquema tesis_onpe.")
    grouped: dict[str, list[str]] = {}
    for table, column, data_type in rows:
        grouped.setdefault(table, []).append(f"{column} ({data_type})")
    return "\n".join(f"- {name}: {', '.join(columns)}" for name, columns in grouped.items())


def _json_value(value):
    """Convierte valores de PostgreSQL a tipos comparables y serializables.

    Normaliza decimales y fechas para que los resultados se puedan registrar
    como JSON sin alterar los valores que se comparan.
    """
    if isinstance(value, Decimal):
        return str(value.normalize())
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _execute(conn: psycopg.Connection, sql: str):
    """Ejecuta una consulta en una transacción de solo lectura y con timeout.

    Limita el ``search_path`` a ``tesis_onpe`` y transforma las filas a tuplas.
    La misma función ejecuta SQL generado y SQL de referencia.
    """
    with conn.transaction():
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '15s'")
        conn.execute("SET LOCAL search_path = tesis_onpe")
        cursor = conn.execute(sql)
        return [tuple(_json_value(v) for v in row) for row in cursor.fetchall()]


def _ordered(sql: str) -> bool:
    """Indica si el SQL de referencia exige comparar las filas en orden."""
    try:
        return any(True for _ in parse_one(sql, read="postgres").find_all(exp.Order))
    except Exception:
        return False


def _equivalent(actual, expected, expected_sql: str) -> bool:
    """Compara valores de filas, respetando el orden solo si la referencia lo pide.

    Compara como multiconjunto cuando no hay ``ORDER BY``; así permite que dos
    consultas con SQL distinto sean equivalentes si devuelven las mismas filas.
    """
    if _ordered(expected_sql):
        return actual == expected
    return Counter(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in actual) == \
        Counter(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in expected)


def _load_cases(path: Path, subset: str):
    """Carga preguntas del CSV y opcionalmente filtra desarrollo o prueba.

    Args:
        path: Ruta del archivo de preguntas y SQL de referencia.
        subset: ``all``, ``desarrollo`` o ``prueba``.

    Returns:
        Lista de casos con ID, dificultad, pregunta y consulta de referencia.
    """
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        cases = list(csv.DictReader(handle))
    if subset != "all":
        cases = [row for row in cases if row.get("conjunto", "").lower() == subset]
    if not cases:
        raise RuntimeError(f"No hay casos para subset={subset} en {path}.")
    required = {"caso_id", "conjunto", "dificultad", "pregunta", "sql_referencia"}
    missing = required - set(cases[0])
    if missing:
        raise RuntimeError(f"Faltan columnas en el CSV: {', '.join(sorted(missing))}")
    return cases


def _run_case(conn, client, context, case, condition):
    """Ejecuta una pregunta en una condición y prepara su fila de resultados.

    Primero ejecuta la referencia para obtener la salida esperada, sin enviarla
    al modelo. Después genera, valida y ejecuta el SQL. V1 corrige hasta dos
    errores de validación o ejecución; una salida ejecutable que no coincida con
    la referencia se registra como diferencia y no dispara corrección.
    """
    started = time.perf_counter()
    item = {
        "caso_id": case["caso_id"], "conjunto": case["conjunto"],
        "dificultad": case["dificultad"], "pregunta": case["pregunta"],
        "condicion": condition, "modelo": client.model,
        "version_prompt": "v1.0", "sql_generado": "", "sql_valido": False,
        "ejecucion_exitosa": False, "resultado_equivalente": False,
        "entidades_correctas": "", "tiempo_segundos": 0.0,
        "llamadas_modelo": 0, "correcciones": 0, "tokens_entrada": 0,
        "tokens_salida": 0, "error": "", "intentos_json": "[]",
        "analisis_vinculacion": "",
    }
    expected = None
    try:
        reference = validate_readonly_sql(case["sql_referencia"])
        expected = _execute(conn, reference)
    except Exception as exc:
        item["error"] = f"SQL de referencia: {exc}"
        item["tiempo_segundos"] = round(time.perf_counter() - started, 4)
        return item

    started = time.perf_counter()
    try:
        generated = generate(condition, case["pregunta"], context, client)
    except Exception as exc:
        item["error"] = f"Error de llamada al modelo: {exc}"
        item["tiempo_segundos"] = round(time.perf_counter() - started, 4)
        return item
    item.update({
        "sql_generado": generated.sql or "", "sql_valido": generated.valid,
        "analisis_vinculacion": generated.analysis,
        "llamadas_modelo": generated.calls, "correcciones": generated.correction_count,
        "tokens_entrada": generated.input_tokens, "tokens_salida": generated.output_tokens,
        "intentos_json": json.dumps(generated.attempts, ensure_ascii=False),
    })
    if generated.valid and generated.sql:
        try:
            actual = _execute(conn, generated.sql)
            item["ejecucion_exitosa"] = True
            item["resultado_equivalente"] = _equivalent(actual, expected, reference)
        except Exception as exc:
            item["error"] = str(exc)
            if generated.attempts:
                generated.attempts[-1]["execution_error"] = str(exc)
            # B0 y V2 terminan aquí. V1 corrige errores de ejecución hasta dos veces.
            while condition == "V1" and generated.correction_count < 2:
                from text_to_sql.prompt_builder import correction_prompt
                generated.correction_count += 1
                candidate = ""
                try:
                    reply = client.generate(correction_prompt(
                        case["pregunta"], context, generated.analysis, generated.sql, str(exc)
                    ))
                    generated.calls += 1
                    generated.input_tokens += reply.input_tokens or 0
                    generated.output_tokens += reply.output_tokens or 0
                    candidate = reply.text
                    try:
                        corrected = validate_readonly_sql(candidate)
                    except Exception as validation_error:
                        generated.attempts.append({"sql": candidate, "valid": False,
                                                  "error": str(validation_error)})
                        exc = validation_error
                        item["error"] = str(exc)
                        continue
                    attempt = {"sql": corrected, "valid": True, "error": ""}
                    generated.attempts.append(attempt)
                    generated.sql = corrected
                    item["sql_generado"] = corrected
                    actual = _execute(conn, corrected)
                    attempt["ejecucion_exitosa"] = True
                    item["ejecucion_exitosa"] = True
                    item["resultado_equivalente"] = _equivalent(actual, expected, reference)
                    item["error"] = ""
                    break
                except Exception as correction_error:
                    exc = correction_error
                    item["error"] = str(exc)
                    if generated.attempts and generated.attempts[-1].get("sql") == candidate:
                        generated.attempts[-1]["execution_error"] = str(exc)
            item.update({"llamadas_modelo": generated.calls,
                         "correcciones": generated.correction_count,
                         "tokens_entrada": generated.input_tokens,
                         "tokens_salida": generated.output_tokens,
                         "intentos_json": json.dumps(generated.attempts, ensure_ascii=False)})
    item["tiempo_segundos"] = round(time.perf_counter() - started, 4)
    return item


def _summaries(rows):
    """Calcula tasas de validez, ejecución y equivalencia por condición y nivel."""
    summaries = []
    for condition in sorted({row["condicion"] for row in rows}):
        condition_rows = [row for row in rows if row["condicion"] == condition]
        groups = [("general", condition_rows)]
        groups.extend((level, [r for r in condition_rows if r["dificultad"] == level])
                      for level in sorted({r["dificultad"] for r in condition_rows}))
        for level, selected in groups:
            count = len(selected)
            summaries.append({
                "condicion": condition, "dificultad": level, "casos": count,
                "sql_validos": sum(bool(r["sql_valido"]) for r in selected),
                "ejecuciones_exitosas": sum(bool(r["ejecucion_exitosa"]) for r in selected),
                "resultados_equivalentes": sum(bool(r["resultado_equivalente"]) for r in selected),
                "porcentaje_sql_validos": round(100 * sum(bool(r["sql_valido"]) for r in selected) / count, 2),
                "porcentaje_ejecucion": round(100 * sum(bool(r["ejecucion_exitosa"]) for r in selected) / count, 2),
                "exactitud_ejecucion": round(100 * sum(bool(r["resultado_equivalente"]) for r in selected) / count, 2),
                "llamadas_modelo": sum(int(r["llamadas_modelo"]) for r in selected),
                "tokens_entrada": sum(int(r["tokens_entrada"]) for r in selected),
                "tokens_salida": sum(int(r["tokens_salida"]) for r in selected),
                "tiempo_promedio_segundos": round(sum(float(r["tiempo_segundos"]) for r in selected) / count, 4),
            })
    return summaries


def _write_csv(path: Path, rows):
    """Guarda filas como CSV UTF-8 con BOM, creando la carpeta si hace falta."""
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    """Punto de entrada CLI: carga configuración, corre condiciones y guarda salidas.

    La corrida usa el modelo configurado en ``.env`` o ``--model`` y puede
    generar cargos de API. Escribe un CSV detallado, un resumen y metadatos por
    ejecución; no modifica el CSV de preguntas ni los datos de PostgreSQL.
    """
    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / ".env", override=True)
    parser = argparse.ArgumentParser(description="Corre el piloto Text-to-SQL B0/V1/V2.")
    parser.add_argument("--questions", type=Path,
                        default=root / "data/evaluation/preguntas_sql_referencia_borrador_v1.csv")
    parser.add_argument("--subset", choices=("all", "desarrollo", "prueba"), default="all")
    parser.add_argument("--conditions", nargs="+", choices=("B0", "V1", "V2"),
                        default=["B0", "V1", "V2"])
    parser.add_argument("--model", default=os.getenv("OPENAI_MODEL", "gpt-6.2-sol"))
    parser.add_argument("--output-dir", type=Path, default=root / "results/experimento")
    args = parser.parse_args(argv)
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("Falta OPENAI_API_KEY; completa el archivo .env antes de iniciar la corrida.")
    if not os.getenv("PGPASSWORD"):
        parser.error("Falta PGPASSWORD para el usuario postgres en .env.")
    cases = _load_cases(args.questions, args.subset)
    client = LLMClient(args.model)
    conninfo = make_conninfo(
        host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5434"),
        dbname=os.getenv("PGDATABASE", "tesis_onpe_2026"),
        user=os.getenv("PGUSER", "postgres"), password=os.getenv("PGPASSWORD"),
        connect_timeout=10,
    )
    rows = []
    with psycopg.connect(conninfo, autocommit=True) as conn:
        context = shared_context(_schema_context(conn))
        for condition in args.conditions:
            for index, case in enumerate(cases, start=1):
                print(f"[{condition}] {index}/{len(cases)} {case['caso_id']}", flush=True)
                rows.append(_run_case(conn, client, context, case, condition))
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    _write_csv(args.output_dir / f"corrida_{run_id}.csv", rows)
    _write_csv(args.output_dir / f"resumen_{run_id}.csv", _summaries(rows))
    metadata = {
        "corrida": run_id, "modelo": args.model, "proveedor": "OpenAI API",
        "modelos_reportados_por_api": sorted(client.response_models),
        "sha256_contexto_esquema": hashlib.sha256(context.encode("utf-8")).hexdigest(),
        "sha256_preguntas": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
        "sha256_prompts": hashlib.sha256(
            (root / "src/text_to_sql/prompt_builder.py").read_bytes()
        ).hexdigest(),
        "subset": args.subset, "condiciones": args.conditions,
        "cantidad_preguntas": len(cases), "temperatura": "valor predeterminado del modelo/API",
        "base": os.getenv("PGDATABASE", "tesis_onpe_2026"),
        "esquema": "tesis_onpe", "solo_lectura": True,
        "timeout_consulta_segundos": 15,
    }
    (args.output_dir / f"metadatos_{run_id}.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Resultados guardados en: {args.output_dir}")


if __name__ == "__main__":
    main()

"""Ejecutor pareado B0/V1/V2 con LangGraph para el piloto y la evaluación final.

Es la única versión del pipeline: el notebook 05, el notebook 04 y
``scripts/run_experiment.py`` llaman a estas funciones. Contiene:

- el grafo de LangGraph con las condiciones B0, V1 y V2;
- la selección de esquema de V1/V2 sobre el contexto DDL, que garantiza claves
  primarias, foráneas y columnas de unión compartidas;
- los ejemplos few-shot con exclusión de la propia pregunta, elegidos con el
  ``caso_id`` que viaja en el estado del grafo;
- las métricas EX estricta y normalizada y la clasificación de errores de
  infraestructura (``evaluation.metrics``);
- el recorrido completo de una corrida y sus metadatos.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import time
from collections import Counter
from datetime import datetime
from decimal import Decimal
from importlib.metadata import version as package_version
from pathlib import Path
from typing import TypedDict, Any

import psycopg
import sqlglot
from psycopg.conninfo import make_conninfo
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END

from evaluation.metrics import (
    PATRONES_ORDEN, clasificar_error_infraestructura, comparar_normalizado,
    entidades_identificadas, equivalente_estricto, resumir_corrida,
)
from text_to_sql.few_shot import N_EJEMPLOS, bloque_ejemplos, pool_desarrollo, seleccionar_ejemplos
from text_to_sql.llm_client import MOTIVOS_CORTE
from text_to_sql.prompt_builder import (
    baseline_prompt, correction_prompt, interpretation_prompt,
    staged_sql_prompt, semantic_review_prompt,
)
from text_to_sql.schema_context import (
    RE_COLUMNA_UNION, catalogo_lista, construir_contexto, filtrar_bloque,
    normalizar_objeto, parsear_ddl, unir_lineas_ddl,
)
from verification.sql_validator import validate_readonly_sql, validate_readonly_statement

VERSION_PROMPT = "v4.0"
VERSION_PIPELINE = "langgraph_v3.0"

# Máximo de correcciones (técnicas o semánticas) que V2 admite por pregunta.
# Es un hiperparámetro que calibra el notebook 04 (1 o 2); por omisión, 1.
MAX_CORRECCIONES_V2 = 1
# Límite de pasos del grafo LangGraph; holgado para hasta varias correcciones en V2.
RECURSION_LIMIT_GRAFO = 50

MODELOS_OLLAMA = [
    {"nombre": "Qwen3.8 27B", "modelo": "qwen3.8:27b", "think": False, "admite_think": True},
    {"nombre": "SQLCoder-7B-2 Q2_KS", "modelo": "pxlksr/defog_sqlcoder-7b-2:Q2_KS", "think": False,
     "admite_think": False},
]

DEFINICION_CONDICIONES = {
    "B0": "generacion directa con contexto DDL, reglas v4 y ejemplos few-shot",
    "V1": "B0 + seleccion de esquema (con PK/FK y columnas de union) y plan JSON",
    "V2": "V1 + revision semantica y hasta N correcciones tecnicas o semanticas (por defecto 1)",
}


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


def mismas_preguntas(corrida, casos):
    """Indica si una corrida guardada (DataFrame) respondió exactamente las preguntas de ``casos``.

    Compara el texto de la pregunta por ``caso_id``; si la corrida no guarda el
    texto, compara solo los identificadores.
    """
    if "pregunta" not in corrida:
        return set(corrida["caso_id"]) == {c["caso_id"] for c in casos}
    guardadas = {(i, str(p).strip()) for i, p in zip(corrida["caso_id"], corrida["pregunta"])}
    return guardadas == {(c["caso_id"], c["pregunta"].strip()) for c in casos}


class ExperimentState(TypedDict, total=False):
    """Estado que LangGraph comparte entre las etapas de cada caso experimental."""

    conn: Any
    client: Any
    context: str
    question: str
    case_id: str
    few_shot_pool: list[dict] | None
    n_examples: int
    few_shot_ids: list[str]
    condition: str
    reference: str
    expected: list
    sql: str
    analysis: str
    sql_valid: bool
    execution_success: bool
    result_equivalent: bool
    result_equivalent_strict: bool | None
    comparison_detail: str
    error: str
    fatal: bool
    correction_count: int
    max_corrections: int
    calls: int
    input_tokens: int
    output_tokens: int
    attempts: list[dict]
    stages: list[str]
    dictionary: str
    selected_context: str
    initial_result_equivalent: bool | None
    schema_selection_valid: bool | None
    schema_fallback: bool
    schema_fallback_reason: str
    schema_total_columns: int
    schema_selected_columns: int
    selected_tables: list[str]
    semantic_review_valid: bool
    semantic_review_approved: bool | None
    semantic_review_requires_correction: bool
    semantic_review_issues: str
    repair_feedback: str
    repair_type: str
    technical_corrections: int
    semantic_corrections: int


def _stage(state, name, **updates):
    """Devuelve actualizaciones de estado y agrega la etapa al recorrido del grafo."""
    stages = list(state.get("stages", []))
    stages.append(name)
    return {**updates, "stages": stages}


def _schema_catalog(context):
    """Objetos y columnas del contexto ({objeto: [columnas]}), leyendo el DDL.

    Si el contexto no es DDL (formato de lista anterior a v4.0) usa ese formato.
    """
    objetos = parsear_ddl(context)
    if objetos:
        return {nombre: obj["columnas"] for nombre, obj in objetos.items()}
    return catalogo_lista(context)


def _feature_dictionary(root, tables):
    """Carga granularidad y claves lógicas, sin ejemplos del diccionario JSON."""
    path=root/"results/feature_engineering/diccionario_datos.csv"
    if not path.exists(): return ""
    lines=[]
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            name=(row.get("tabla") or "").strip()
            if name in tables:
                lines.append(f"- {name}: granularidad={row.get('granularidad','')}; clave lógica={row.get('clave_logica','')}")
    return "\n".join(lines)


def _json_object(text):
    match = re.search(r"\{[\s\S]*\}", text or "")
    if not match: return None
    try:
        value=json.loads(match.group(0))
        return value if isinstance(value,dict) else None
    except (json.JSONDecodeError,TypeError): return None


def _select_schema_lista(context,analysis,dictionary):
    """Selección para contextos en formato de lista (anteriores a v4.0)."""
    catalog=_schema_catalog(context); payload=_json_object(analysis)
    selection=payload.get("seleccion_esquema") if payload else None
    if isinstance(selection,dict): selection=[{"tabla":k,"columnas":v} for k,v in selection.items()]
    selected={}
    if isinstance(selection,list):
        for item in selection:
            if not isinstance(item,dict): continue
            table,columns=item.get("tabla"),item.get("columnas",[])
            if table in catalog and isinstance(columns,list):
                valid=[c for c in columns if isinstance(c,str) and c in catalog[table]]
                if valid: selected[table]=list(dict.fromkeys(valid))
    valid=bool(selected)
    if not valid: selected=catalog
    body="\n".join(f"- {t}: {', '.join(cols)}" for t,cols in selected.items())
    parts=context.split("\n\nReglas de significado",1)
    semantics="\n\nReglas de significado"+parts[1] if len(parts)==2 else ""
    tables=list(selected)
    docs=[line for line in dictionary.splitlines() if line.startswith("- ") and line[2:].split(": ",1)[0] in tables]
    selected_context=("Esquema seleccionado" if valid else "Esquema completo (respaldo)") + " para esta pregunta:\n"+body+semantics
    if docs: selected_context+="\n\nDiccionario de granularidad y claves:\n"+"\n".join(docs)
    return selected_context,valid,not valid,sum(map(len,catalog.values())),sum(map(len,selected.values())),tables


def _select_schema(context, analysis, dictionary):
    """Subconjunto del esquema DDL elegido por el plan de V1/V2.

    1. acepta nombres de objeto con o sin ``tesis_onpe.`` y descarta columnas inexistentes;
    2. añade a cada objeto seleccionado sus columnas de clave primaria y foránea;
    3. añade las columnas de unión compartidas (``ubigeo_*``, ``codigo_*``, ``ambito``)
       que aparecen en dos o más objetos seleccionados (las vistas no declaran claves);
    4. muestra el subconjunto en DDL con las restricciones que siguen siendo válidas;
    5. si la selección no es válida, usa el esquema completo (respaldo).

    Returns:
        ``(contexto_seleccionado, valida, respaldo, columnas_totales,
        columnas_seleccionadas, tablas)``.
    """
    objetos = parsear_ddl(context)
    if not objetos:
        return _select_schema_lista(context, analysis, dictionary)
    catalogo = {n: o["columnas"] for n, o in objetos.items()}
    payload = _json_object(analysis)
    seleccion = payload.get("seleccion_esquema") if payload else None
    if isinstance(seleccion, dict):
        seleccion = [{"tabla": k, "columnas": v} for k, v in seleccion.items()]
    elegidos = {}
    if isinstance(seleccion, list):
        for item in seleccion:
            if not isinstance(item, dict):
                continue
            tabla = normalizar_objeto(item.get("tabla"))
            columnas = item.get("columnas", [])
            if tabla in catalogo and isinstance(columnas, list):
                validas = [c for c in columnas if isinstance(c, str) and c in catalogo[tabla]]
                if validas:
                    elegidos.setdefault(tabla, set()).update(validas)
    valida = bool(elegidos)
    total = sum(map(len, catalogo.values()))
    partes = context.split("\n\nReglas de significado", 1)
    semantica = "\n\nReglas de significado" + partes[1] if len(partes) == 2 else ""

    if valida:
        conteo_union = Counter(c for t in elegidos for c in catalogo[t] if RE_COLUMNA_UNION.match(c))
        for tabla in elegidos:
            obj = objetos[tabla]
            elegidos[tabla].update(obj["pk"])
            for columnas, _, _ in obj["fk"]:
                elegidos[tabla].update(columnas)
            elegidos[tabla].update(c for c in catalogo[tabla] if conteo_union[c] >= 2)
        bloques = []
        for tabla in catalogo:  # conservo el orden original de objetos y columnas
            if tabla in elegidos:
                obj = objetos[tabla]
                lineas = filtrar_bloque(obj, elegidos[tabla], set(elegidos))
                bloques.append("\n".join(obj["cabecera"] + [f"CREATE {obj['tipo']} {tabla} ("]
                                         + unir_lineas_ddl(lineas) + [");"]))
        cuerpo = "\n\n".join(bloques)
        seleccionadas = sum(len(v) for v in elegidos.values())
        tablas = [t for t in catalogo if t in elegidos]
        encabezado = "Esquema seleccionado para esta pregunta (solo tesis_onpe):\n"
    else:
        cuerpo = partes[0].split("\n", 1)[1] if "\n" in partes[0] else partes[0]
        seleccionadas = total
        tablas = list(catalogo)
        encabezado = "Esquema completo (respaldo) para esta pregunta (solo tesis_onpe):\n"
    docs = [l for l in (dictionary or "").splitlines()
            if l.startswith("- ") and l[2:].split(": ", 1)[0] in tablas]
    contexto_sel = encabezado + cuerpo + semantica
    if docs:
        contexto_sel += "\n\nDiccionario de granularidad y claves:\n" + "\n".join(docs)
    return contexto_sel, valida, not valida, total, seleccionadas, tablas


def _motivo_respaldo(context, analysis):
    """Motivo del respaldo al esquema completo ('' si el contexto no es DDL)."""
    if not parsear_ddl(context):
        return ""
    return "JSON ilegible" if _json_object(analysis) is None else "sin objetos válidos"


def _analyze_node(state: ExperimentState):
    """V1/V2: selecciona tablas/columnas y deja un plan estructurado."""
    try:
        reply=state["client"].generate(interpretation_prompt(
            state["question"],state["context"],state.get("dictionary","")))
        selected,valid,fallback,total,kept,tables=_select_schema(
            state["context"],reply.text,state.get("dictionary",""))
        return _stage(state,"seleccion_esquema_y_plan",analysis=reply.text,
            selected_context=selected,schema_selection_valid=valid,schema_fallback=fallback,
            schema_fallback_reason=_motivo_respaldo(state["context"],reply.text) if fallback else "",
            schema_total_columns=total,schema_selected_columns=kept,selected_tables=tables,
            calls=state.get("calls",0)+1,
            input_tokens=state.get("input_tokens",0)+(reply.input_tokens or 0),
            output_tokens=state.get("output_tokens",0)+(reply.output_tokens or 0),error="")
    except Exception as exc:
        return _stage(state,"seleccion_esquema_y_plan",fatal=True,error=f"Error de llamada al modelo: {exc}")


def _few_shot(state: ExperimentState):
    """Bloque de ejemplos e IDs para la pregunta en curso (leave-one-out por ``case_id``)."""
    pool = state.get("few_shot_pool")
    n = int(state.get("n_examples", 0) or 0)
    if pool is None or n <= 0:
        return "", []
    ejemplos = seleccionar_ejemplos(state["question"], pool, n, excluir_id=state.get("case_id"))
    return bloque_ejemplos(ejemplos), [e["caso_id"] for e in ejemplos]


def _generate_node(state: ExperimentState):
    """Genera SQL directamente en B0 o desde el análisis en V1/V2, con los mismos ejemplos."""
    examples, example_ids = _few_shot(state)
    try:
        if state["condition"] == "B0":
            prompt = baseline_prompt(state["question"], state["context"], examples)
        else:
            prompt = staged_sql_prompt(
                state["question"], state.get("selected_context", state["context"]),
                state.get("analysis", ""), examples,
            )
        reply = state["client"].generate(prompt)
        return _stage(
            state, "generacion_sql", sql=reply.text, few_shot_ids=example_ids,
            calls=state.get("calls", 0) + 1,
            input_tokens=state.get("input_tokens", 0) + (reply.input_tokens or 0),
            output_tokens=state.get("output_tokens", 0) + (reply.output_tokens or 0),
            error="", fatal=False,
        )
    except Exception as exc:
        return _stage(state, "generacion_sql", fatal=True, few_shot_ids=example_ids,
                      error=f"Error de llamada al modelo: {exc}")


def _puede_corregir(state):
    """True si V2 aún no agotó su máximo de correcciones (``max_corrections``)."""
    return (state.get("condition") == "V2"
            and state.get("correction_count", 0) < state.get("max_corrections", MAX_CORRECCIONES_V2))


def _technical_repair(state, error):
    """Actualización que programa una corrección técnica de V2, o {} si no corresponde.

    Los routers de LangGraph no pueden modificar el estado (sus cambios se pierden),
    así que el tipo de reparación y su diagnóstico se fijan aquí, en el nodo.
    """
    if _puede_corregir(state):
        return {"repair_type": "tecnica", "repair_feedback": error}
    return {}


def _validate_node(state: ExperimentState):
    """Valida una consulta de solo lectura antes de permitir su ejecución."""
    attempts = list(state.get("attempts", []))
    try:
        normalized = validate_readonly_sql(state.get("sql", ""))
        attempts.append({"sql": normalized, "valid": True, "error": ""})
        return _stage(state, "validacion_sql", sql=normalized, sql_valid=True,
                      attempts=attempts, error="")
    except Exception as exc:
        attempts.append({"sql": state.get("sql", ""), "valid": False, "error": str(exc)})
        return _stage(state, "validacion_sql", sql_valid=False,
                      attempts=attempts, error=str(exc), **_technical_repair(state, str(exc)))


def _execute_node(state: ExperimentState):
    """Ejecuta la consulta en PostgreSQL y calcula la EX normalizada y la estricta."""
    attempts = list(state.get("attempts", []))
    try:
        actual = _execute(state["conn"], state["sql"])
        strict = equivalente_estricto(actual, state["expected"], state["reference"])
        equivalent, detail = comparar_normalizado(actual, state["expected"], state["reference"],
                                                  state.get("question", ""))
        initial_equivalent = (equivalent if state.get("correction_count", 0) == 0
                              else state.get("initial_result_equivalent"))
        if attempts:
            attempts[-1] = {**attempts[-1], "ejecucion_exitosa": True}
        return _stage(state, "ejecucion_postgresql", execution_success=True,
                      result_equivalent=equivalent, result_equivalent_strict=strict,
                      comparison_detail=detail, initial_result_equivalent=initial_equivalent,
                      attempts=attempts, error="")
    except Exception as exc:
        if attempts:
            attempts[-1] = {**attempts[-1], "error_ejecucion": str(exc)}
        return _stage(state, "ejecucion_postgresql", execution_success=False,
                      result_equivalent=False,
                      initial_result_equivalent=(False if state.get("correction_count", 0) == 0
                                                 else state.get("initial_result_equivalent")),
                      attempts=attempts, error=str(exc), **_technical_repair(state, str(exc)))


def _repair_node(state: ExperimentState):
    """V2: solicita una reparación técnica limitada y conserva el error observado."""
    next_count = state.get("correction_count", 0) + 1
    try:
        kind = state.get("repair_type", "tecnica")
        feedback = state.get("repair_feedback") or state.get("error", "")
        reply = state["client"].generate(correction_prompt(
            state["question"], state.get("selected_context", state["context"]),
            state.get("analysis", ""), state.get("sql", ""), feedback,
        ))
        return _stage(
            state, "correccion_" + kind, sql=reply.text, correction_count=next_count,
            technical_corrections=state.get("technical_corrections", 0) + int(kind == "tecnica"),
            semantic_corrections=state.get("semantic_corrections", 0) + int(kind == "semantica"),
            calls=state.get("calls", 0) + 1,
            input_tokens=state.get("input_tokens", 0) + (reply.input_tokens or 0),
            output_tokens=state.get("output_tokens", 0) + (reply.output_tokens or 0),
            sql_valid=False, execution_success=False, error="", repair_feedback="", repair_type="", fatal=False,
        )
    except Exception as exc:
        return _stage(state, "correccion_sql", correction_count=next_count,
                      fatal=True, error=f"Error durante la corrección: {exc}")


def _semantic_review_node(state: ExperimentState):
    """V2 revisa pregunta, plan y SQL sin recibir la referencia ni el resultado esperado."""
    try:
        reply=state["client"].generate(semantic_review_prompt(
            state["question"],state.get("selected_context",state["context"]),
            state.get("analysis",""),state.get("sql","")))
        payload=_json_object(reply.text)
        verdict=str(payload.get("veredicto","")).strip().lower() if payload else ""
        issues=payload.get("hallazgos",[]) if payload else []
        valid=verdict in {"aprobada","corregir"}
        approved=(verdict=="aprobada") if valid else None
        needs=valid and not approved
        issue_text="; ".join(str(x) for x in issues) if isinstance(issues,list) else str(issues)
        if needs and not issue_text: issue_text="El revisor detectó una discrepancia semántica."
        return _stage(state,"revision_semantica",semantic_review_valid=valid,
            semantic_review_approved=approved,semantic_review_requires_correction=needs,
            semantic_review_issues=issue_text,repair_feedback=issue_text if needs else "",
            repair_type="semantica" if needs else "",
            calls=state.get("calls",0)+1,
            input_tokens=state.get("input_tokens",0)+(reply.input_tokens or 0),
            output_tokens=state.get("output_tokens",0)+(reply.output_tokens or 0),error="")
    except Exception as exc:
        return _stage(state,"revision_semantica",fatal=True,semantic_review_valid=False,
            semantic_review_approved=None,semantic_review_requires_correction=False,
            semantic_review_issues=str(exc),error=f"Error en revisión semántica: {exc}")


def _route_after_review(state):
    if state.get("fatal") or not state.get("semantic_review_valid"): return "end"
    return "repair" if state.get("semantic_review_requires_correction") and _puede_corregir(state) else "end"


def _route_after_analyze(state):
    return "end" if state.get("fatal") else "generate"


def _route_after_generate(state):
    return "end" if state.get("fatal") else "validate"


def _route_after_validation(state):
    if state.get("sql_valid"):
        return "execute"
    if _puede_corregir(state):
        return "repair"  # el nodo de validación ya fijó repair_type="tecnica"
    return "end"


def _route_after_execution(state):
    if not state.get("execution_success"):
        if _puede_corregir(state):
            return "repair"  # el nodo de ejecución ya fijó repair_type="tecnica"
        return "end"
    return "review" if state.get("condition")=="V2" else "end"


def _route_after_repair(state):
    return "end" if state.get("fatal") else "validate"


def _build_experiment_graph():
    """Construye el pipeline compartido con rutas distintas según la variante."""
    graph = StateGraph(ExperimentState)
    graph.add_node("analyze", _analyze_node)
    graph.add_node("generate", _generate_node)
    graph.add_node("validate", _validate_node)
    graph.add_node("execute", _execute_node)
    graph.add_node("repair", _repair_node)
    graph.add_node("review", _semantic_review_node)
    graph.add_conditional_edges(
        START, lambda state: "analyze" if state["condition"] in {"V1", "V2"} else "generate",
        {"analyze": "analyze", "generate": "generate"},
    )
    graph.add_conditional_edges("analyze", _route_after_analyze,
                                {"generate": "generate", "end": END})
    graph.add_conditional_edges("generate", _route_after_generate,
                                {"validate": "validate", "end": END})
    graph.add_conditional_edges("validate", _route_after_validation,
                                {"execute": "execute", "repair": "repair", "end": END})
    graph.add_conditional_edges("execute", _route_after_execution,
                                {"review": "review", "repair": "repair", "end": END})
    graph.add_conditional_edges("review", _route_after_review,
                                {"repair": "repair", "end": END})
    graph.add_conditional_edges("repair", _route_after_repair,
                                {"validate": "validate", "end": END})
    return graph.compile()


_EXPERIMENT_GRAPH = _build_experiment_graph()


class _ClienteConRegistro:
    """Envuelve el cliente del modelo y anota el motivo de fin de cada llamada.

    Delega todo lo demás al cliente original, así que el grafo no cambia.
    """

    def __init__(self, cliente, motivos):
        self._cliente = cliente
        self._motivos = motivos

    def generate(self, prompt):
        respuesta = self._cliente.generate(prompt)
        self._motivos.append(getattr(respuesta, "finish_reason", None))
        return respuesta

    def __getattr__(self, nombre):
        return getattr(self._cliente, nombre)


def _run_case(conn, client, context, case, condition, *, few_shot_pool=None,
              n_examples=N_EJEMPLOS, fallback_log=None, max_correcciones=MAX_CORRECCIONES_V2,
              version_prompt=VERSION_PROMPT, version_pipeline=VERSION_PIPELINE):
    """Corre B0/V1/V2 en LangGraph y devuelve métricas y trazabilidad del flujo.

    B0 conserva la generación directa. V1 selecciona esquema y planifica antes de generar.
    V2 añade revisión semántica y permite hasta ``max_correcciones`` correcciones
    técnicas o semánticas (por defecto 1).
    La referencia y el resultado esperado nunca se incluyen en los prompts.

    Args:
        few_shot_pool: Casos de desarrollo admitidos como ejemplos; ``None`` desactiva
            el few-shot. La propia pregunta se excluye por ``caso_id`` y por texto.
        n_examples: Número de ejemplos por prompt de generación.
        fallback_log: Lista opcional donde se registran los respaldos al esquema
            completo (``caso_id``, ``condicion``, ``motivo``).
        max_correcciones: Máximo de correcciones de V2 (1 o 2 en la tesis); no
            afecta a B0 ni a V1.

    Returns:
        Fila del CSV detallado. ``resultado_equivalente`` es la EX normalizada y
        ``resultado_equivalente_estricto`` la estricta; ambas cuentan solo si el SQL
        final se ejecutó. Un SQL inválido o no ejecutable queda como fallo (EX = 0).
    """
    started = time.perf_counter()
    root = Path(__file__).resolve().parents[2]
    catalog = _schema_catalog(context)
    dictionary = _feature_dictionary(root, set(catalog))
    total_columns = sum(len(cols) for cols in catalog.values())
    item = {
        "caso_id": case["caso_id"],
        "caso_id_original": case.get("caso_id_original", case["caso_id"]),
        "conjunto": case["conjunto"],
        "dificultad": case["dificultad"], "pregunta": case["pregunta"],
        "condicion": condition, "modelo": client.model,
        "proveedor": getattr(client, "provider", "OpenAI API"),
        "modo_pensamiento": getattr(client, "think", None),
        "version_prompt": version_prompt, "version_pipeline": version_pipeline,
        "sql_generado": "", "sql_valido": False,
        "ejecucion_exitosa": False, "resultado_equivalente": False,
        "resultado_equivalente_inicial": None,
        "columnas_esquema_total": total_columns,
        "columnas_esquema_seleccionadas": total_columns if condition == "B0" else 0,
        "seleccion_esquema_valida": None, "respaldo_esquema_completo": False,
        "revision_semantica_valida": False, "revision_semantica_aprobada": None,
        "revision_semantica_requiere_correccion": False,
        "correcciones_tecnicas": 0, "correcciones_semanticas": 0,
        "entidades_esperadas": case.get("entidades_esperadas") or "",
        "tiempo_segundos": 0.0,
        "llamadas_modelo": 0, "correcciones": 0, "tokens_entrada": 0,
        "tokens_salida": 0, "error": "", "intentos_json": "[]",
        "analisis_vinculacion": "", "etapas_pipeline": "[]",
        "motivos_fin": "[]", "respuesta_cortada": False,
    }
    state = {}
    motivos_fin = []
    try:
        reference = validate_readonly_sql(case["sql_referencia"])
        expected = _execute(conn, reference)
    except Exception as exc:
        item["error"] = f"SQL de referencia: {exc}"
        item["tiempo_segundos"] = round(time.perf_counter() - started, 4)
        return _complete_item(item, state, client, version_prompt, version_pipeline)

    started = time.perf_counter()
    initial_state: ExperimentState = {
        "conn": conn, "client": _ClienteConRegistro(client, motivos_fin),
        "context": context, "dictionary": dictionary,
        "selected_context": context, "question": case["pregunta"], "condition": condition,
        "case_id": case["caso_id"], "few_shot_pool": few_shot_pool, "n_examples": n_examples,
        "few_shot_ids": [],
        "reference": reference, "expected": expected,
        "sql": "", "analysis": "", "sql_valid": False,
        "execution_success": False, "result_equivalent": False,
        "result_equivalent_strict": None, "comparison_detail": "",
        "error": "", "fatal": False, "correction_count": 0,
        "max_corrections": int(max_correcciones),
        "repair_feedback": "", "repair_type": "",
        "technical_corrections": 0, "semantic_corrections": 0,
        "initial_result_equivalent": None,
        "schema_total_columns": total_columns,
        "schema_selected_columns": total_columns if condition == "B0" else 0,
        "schema_selection_valid": None, "schema_fallback": False, "schema_fallback_reason": "",
        "selected_tables": list(catalog) if condition == "B0" else [],
        "semantic_review_valid": False, "semantic_review_approved": None,
        "semantic_review_requires_correction": False, "semantic_review_issues": "",
        "calls": 0, "input_tokens": 0, "output_tokens": 0,
        "attempts": [], "stages": [],
    }
    try:
        state = _EXPERIMENT_GRAPH.invoke(initial_state,
                                         config={"recursion_limit": RECURSION_LIMIT_GRAFO})
        if fallback_log is not None and state.get("schema_fallback_reason"):
            fallback_log.append({"caso_id": case["caso_id"], "condicion": condition,
                                 "motivo": state["schema_fallback_reason"]})
        item.update({
            "sql_generado": state.get("sql", ""),
            "sql_valido": bool(state.get("sql_valid", False)),
            "ejecucion_exitosa": bool(state.get("execution_success", False)),
            "resultado_equivalente": bool(state.get("result_equivalent", False)),
            "resultado_equivalente_inicial": state.get("initial_result_equivalent"),
            "columnas_esquema_total": state.get("schema_total_columns", total_columns),
            "columnas_esquema_seleccionadas": state.get("schema_selected_columns", total_columns if condition == "B0" else 0),
            "seleccion_esquema_valida": state.get("schema_selection_valid"),
            "respaldo_esquema_completo": bool(state.get("schema_fallback", False)),
            "tablas_seleccionadas": json.dumps(state.get("selected_tables", []), ensure_ascii=False),
            "revision_semantica_valida": bool(state.get("semantic_review_valid", False)),
            "revision_semantica_aprobada": state.get("semantic_review_approved"),
            "revision_semantica_requiere_correccion": bool(state.get("semantic_review_requires_correction", False)),
            "correcciones_tecnicas": state.get("technical_corrections", 0),
            "correcciones_semanticas": state.get("semantic_corrections", 0),
            "analisis_vinculacion": state.get("analysis", ""),
            "llamadas_modelo": state.get("calls", 0),
            "correcciones": state.get("correction_count", 0),
            "tokens_entrada": state.get("input_tokens", 0),
            "tokens_salida": state.get("output_tokens", 0),
            "error": state.get("error", ""),
            "intentos_json": json.dumps(state.get("attempts", []), ensure_ascii=False),
            "etapas_pipeline": json.dumps(state.get("stages", []), ensure_ascii=False),
        })
    except Exception as exc:
        item["error"] = f"Error inesperado en el flujo LangGraph: {exc}"
    # Motivo de fin por llamada (orden de las llamadas) y si alguna se cortó por el límite de salida.
    item["motivos_fin"] = json.dumps(motivos_fin, ensure_ascii=False)
    item["respuesta_cortada"] = any(m in MOTIVOS_CORTE for m in motivos_fin)
    item["tiempo_segundos"] = round(time.perf_counter() - started, 4)
    return _complete_item(item, state, client, version_prompt, version_pipeline)


def _complete_item(item, state, client, version_prompt, version_pipeline):
    """Añade EX estricta, detalle de comparación, entidades, ejemplos y errores de infraestructura.

    Una equivalencia solo cuenta si el SQL final se ejecutó: en V2, si la corrección
    produce un SQL que no pasa la validación, el grafo conserva la equivalencia del
    intento anterior. El ajuste queda en ``ajuste_equivalencia_sin_ejecucion``.
    """
    ejecutado = bool(item.get("ejecucion_exitosa"))
    equivalente = bool(item.get("resultado_equivalente"))
    tipo = clasificar_error_infraestructura(item.get("error", ""))
    opciones = getattr(client, "options", None) or {}
    identificadas, detalle_entidades = entidades_identificadas(
        item.get("sql_generado", ""), item.get("entidades_esperadas", ""))
    item.update({
        "version_prompt": version_prompt,
        "version_pipeline": version_pipeline,
        "resultado_equivalente": equivalente and ejecutado,
        "resultado_equivalente_estricto": bool(state.get("result_equivalent_strict")) and ejecutado,
        "ajuste_equivalencia_sin_ejecucion": equivalente and not ejecutado,
        "detalle_comparacion": state.get("comparison_detail", "") if ejecutado else "",
        "entidades_identificadas": identificadas,
        "entidades_detalle": detalle_entidades,
        "ejemplos_few_shot": json.dumps(state.get("few_shot_ids", []), ensure_ascii=False),
        "error_infraestructura": bool(tipo),
        "tipo_error_infraestructura": tipo,
        "num_ctx": opciones.get("num_ctx"),
        "temperatura": opciones.get("temperature", getattr(client, "temperature", None)),
    })
    return item


def verificar_contexto(context, meta, casos):
    """Comprueba el contexto antes de una corrida.

    1. el analizador del DDL recupera exactamente los objetos y columnas de la base;
    2. ``actas_contabilizadas`` es entera y ``porcentaje_actas_contabilizadas`` numérica;
    3. las consultas de referencia validan igual con y sin la extracción de SQL.

    Returns:
        ``(catalogo, tipos_totales_distrito)``.
    """
    catalogo = _schema_catalog(context)
    esperado = {n: [c["nombre"] for c in o["columnas"]] for n, o in meta.items()}
    assert catalogo == esperado, "El analizador DDL no recupera el mismo catálogo que la base."
    tipos_totales = {c["nombre"]: c["tipo"] for c in meta["totales_distrito"]["columnas"]}
    assert "contabilizadas" not in tipos_totales, "La base tiene una columna 'contabilizadas'; revisar la regla."
    assert tipos_totales["actas_contabilizadas"] in ("bigint", "integer"), tipos_totales["actas_contabilizadas"]
    assert tipos_totales["porcentaje_actas_contabilizadas"].startswith("numeric"), tipos_totales["porcentaje_actas_contabilizadas"]
    for caso in casos:
        assert validate_readonly_sql(caso["sql_referencia"]) == validate_readonly_statement(caso["sql_referencia"]), caso["caso_id"]
    return catalogo, tipos_totales


def valor_por_modelo(valor, modelo):
    """Valor de un hiperparámetro para un modelo; admite un valor común o un diccionario por modelo."""
    return valor[modelo] if isinstance(valor, dict) else valor


def ejecutar_corrida(conninfo, modelos, clientes, condiciones, casos, context, *,
                     few_shot_pool=None, n_examples=N_EJEMPLOS, partial_path=None,
                     fallback_log=None, imprimir=print, max_correcciones=MAX_CORRECCIONES_V2):
    """Recorre modelo → condición → pregunta con el mismo grafo y la misma conexión.

    Ejecuta todas las preguntas de una condición antes de pasar a la siguiente y,
    si se indica ``partial_path``, guarda un CSV parcial al terminar cada condición.
    ``max_correcciones`` fija el máximo de correcciones de V2 (por defecto 1).
    ``n_examples`` y ``max_correcciones`` admiten un entero para todos los modelos
    o un diccionario ``{modelo: valor}``.

    Returns:
        Lista de filas (una por modelo × condición × pregunta).
    """
    import pandas as pd

    filas = []
    with psycopg.connect(conninfo, autocommit=True) as conn:
        for model_config in modelos:
            model_name = model_config["modelo"]
            client = clientes[model_name]
            ejemplos_modelo = valor_por_modelo(n_examples, model_name)
            correcciones_modelo = valor_por_modelo(max_correcciones, model_name)
            imprimir(f"\nModelo: {model_config['nombre']} ({model_name})")
            for condition in condiciones:
                for index, case in enumerate(casos, start=1):
                    fila = _run_case(conn, client, context, case, condition,
                                     few_shot_pool=few_shot_pool, n_examples=ejemplos_modelo,
                                     fallback_log=fallback_log, max_correcciones=correcciones_modelo)
                    filas.append(fila)
                    marca = "OK " if fila["resultado_equivalente"] else ("INF" if fila["error_infraestructura"] else "-- ")
                    imprimir(f"[{model_name} | {condition}] {index}/{len(casos)} {case['caso_id']} {marca} "
                             f"{fila['tiempo_segundos']:.1f}s")
                if partial_path is not None:
                    pd.DataFrame(filas).to_csv(partial_path, index=False, encoding="utf-8-sig")
    return filas


def opciones_generacion(cliente):
    """Opciones de generación de un cliente Ollama u OpenAI."""
    if getattr(cliente, "options", None) is not None:
        return dict(cliente.options)
    return {"temperature": getattr(cliente, "temperature", None), "top_p": getattr(cliente, "top_p", None),
            "reasoning_effort": getattr(cliente, "reasoning_effort", None),
            "max_output_tokens": getattr(cliente, "max_output_tokens", None)}


def construir_metadatos(*, run_id, inicio, proveedor, host, modelos, clientes, subset, condiciones,
                        casos, max_preguntas, few_shot_activo, n_ejemplos, num_ctx, timeout,
                        temperatura, respaldos, filas=None, max_correcciones_v2=MAX_CORRECCIONES_V2,
                        think=None):
    """Metadatos de una corrida, con los mismos campos en el notebook 05 y en el script.

    ``n_ejemplos``, ``max_correcciones_v2`` y ``think`` se guardan como se reciben:
    un valor común o un diccionario por modelo.
    """
    costo = "No aplica: modelos servidos con Ollama"
    if proveedor != "Ollama":
        partes = []
        for m in modelos:
            tarifa = _model_pricing(m["modelo"])
            sel = [f for f in (filas or []) if f.get("modelo") == m["modelo"]]
            if tarifa:
                usd = (sum(int(f["tokens_entrada"]) for f in sel) * tarifa[0]
                       + sum(int(f["tokens_salida"]) for f in sel) * tarifa[1]) / 1_000_000
                partes.append(f"{m['modelo']}: {usd:.6f} USD estimados ({tarifa[2]}; sin descuento de cache)")
            else:
                partes.append(f"{m['modelo']}: sin tarifa configurada")
        costo = "; ".join(partes)
    return {
        "corrida": run_id,
        "inicio": inicio.isoformat(timespec="seconds"),
        "proveedor": proveedor,
        "host_ollama": host,
        "modelos": modelos,
        "modelos_reportados_por_ollama": {m: sorted(c.response_models) for m, c in clientes.items()},
        "opciones_generacion": {m: opciones_generacion(c) for m, c in clientes.items()},
        "subset": subset,
        "condiciones": condiciones,
        "cantidad_preguntas": len(casos),
        "max_preguntas": max_preguntas,
        "casos": [c["caso_id"] for c in casos],
        "few_shot": {"activo": few_shot_activo, "n_ejemplos": n_ejemplos, "fuente": "solo desarrollo",
                     "criterio": "Jaccard de tokens, leave-one-out, desempate por caso_id"},
        "num_ctx": num_ctx, "timeout_llm_segundos": timeout, "temperatura": temperatura,
        "max_correcciones_v2": max_correcciones_v2,
        "think": think if think is not None else {m["modelo"]: m.get("think") for m in modelos},
        "version_prompt": VERSION_PROMPT,
        "version_pipeline": VERSION_PIPELINE,
        "framework_grafo": "LangGraph",
        "version_langgraph": package_version("langgraph"),
        "version_sqlglot": sqlglot.__version__,
        "definicion_condiciones": DEFINICION_CONDICIONES,
        "metrica_principal": "resultado_equivalente (comparador normalizado)",
        "metrica_secundaria": "resultado_equivalente_estricto (comparador original, evaluation/metrics.py)",
        "patrones_orden": PATRONES_ORDEN,
        "respaldos_esquema_completo": respaldos,
        "costo_api": costo,
        "base": os.getenv("PGDATABASE", "tesis_onpe_2026"),
        "esquema": "tesis_onpe",
        "solo_lectura": True,
        "timeout_consulta_segundos": 15,
    }


def conninfo_desde_entorno():
    """Cadena de conexión a PostgreSQL con las variables de ``.env``."""
    return make_conninfo(
        host=os.getenv("PGHOST", "localhost"),
        port=os.getenv("PGPORT", "5434"),
        dbname=os.getenv("PGDATABASE", "tesis_onpe_2026"),
        user=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD"),
        connect_timeout=10,
    )


def _model_pricing(model):
    """Devuelve tarifa USD por millón de tokens, si se conoce o se configura.

    Para gpt-6.2-sol se usan las tarifas estándar consultadas el 2026-12-02.
    El cálculo posterior no descuenta tokens de entrada en caché; es un estimado
    conservador, no el importe facturado exacto.
    """
    input_rate = os.getenv("OPENAI_INPUT_PRICE_USD_PER_1M")
    output_rate = os.getenv("OPENAI_OUTPUT_PRICE_USD_PER_1M")
    if input_rate and output_rate:
        return float(input_rate), float(output_rate), "configurada_en_env"
    if model == "gpt-6.2-sol":
        return 2.0, 10.0, "OpenAI Standard API pricing 2026-12-02"
    return None


def _bool_o_none(texto):
    return {"true": True, "false": False, "none": None}[texto.lower()]


def main(argv=None):
    """Punto de entrada CLI: la misma corrida que el notebook 05 (sin el gráfico).

    Escribe ``corrida_<id>.csv``, ``resumen_<id>.csv`` y ``metadatos_<id>.json`` con
    los mismos campos que el notebook. Con ``--provider openai`` la corrida puede
    generar cargos de API. No modifica el CSV de preguntas ni los datos de PostgreSQL.
    """
    import pandas as pd

    root = Path(__file__).resolve().parents[2]
    load_dotenv(root / ".env", override=True)
    questions_default = root / "data/evaluation/preguntas_sql_referencia_particion_V1.csv"
    parser = argparse.ArgumentParser(description="Corre el experimento Text-to-SQL B0/V1/V2.")
    parser.add_argument("--questions", type=Path, default=questions_default)
    parser.add_argument("--subset", choices=("all", "desarrollo", "prueba"), default="desarrollo")
    parser.add_argument("--conditions", nargs="+", choices=("B0", "V1", "V2"), default=["B0", "V1", "V2"])
    parser.add_argument("--provider", choices=("ollama", "openai"), default="ollama")
    parser.add_argument("--models", nargs="+", default=None,
                        help="Etiquetas de modelo. Por omisión: los dos modelos Ollama del notebook 05, "
                             "u OPENAI_MODEL con --provider openai.")
    parser.add_argument("--think", type=_bool_o_none, default=False,
                        help="Modo de pensamiento de Ollama: true, false o none (por omisión false). "
                             "Solo se aplica a modelos que lo admiten (no a SQLCoder).")
    parser.add_argument("--temperature", type=float, default=0.0, help="Temperatura de Ollama (por omisión 0).")
    parser.add_argument("--num-ctx", type=int, default=8192, help="Ventana de contexto de Ollama.")
    parser.add_argument("--timeout", type=float, default=600.0, help="Segundos por llamada al modelo.")
    parser.add_argument("--max-preguntas", type=int, default=None, help="Limita las preguntas (prueba rápida).")
    parser.add_argument("--few-shot-pool", type=Path, default=None,
                        help="CSV del que salen los ejemplos (solo filas de desarrollo). Por omisión, --questions.")
    parser.add_argument("--n-ejemplos", type=int, default=N_EJEMPLOS)
    parser.add_argument("--max-correcciones", type=int, choices=(1, 2), default=MAX_CORRECCIONES_V2,
                        help="Máximo de correcciones de V2 (por omisión 1).")
    parser.add_argument("--sin-few-shot", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=root / "results/experimento")
    args = parser.parse_args(argv)
    if not os.getenv("PGPASSWORD"):
        parser.error("Falta PGPASSWORD para el usuario postgres en .env.")

    todos = _load_cases(args.questions, "all")
    cases = _load_cases(args.questions, args.subset)
    if args.max_preguntas:
        cases = cases[:int(args.max_preguntas)]
    few_shot_activo = not args.sin_few_shot and args.n_ejemplos > 0
    pool = pool_desarrollo(_load_cases(args.few_shot_pool, "all") if args.few_shot_pool else todos)

    host = None
    if args.provider == "ollama":
        from ollama import Client
        from text_to_sql.ollama_client import OllamaLLMClient

        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        if args.models:
            conocidos = {m["modelo"]: m for m in MODELOS_OLLAMA}
            base = [conocidos.get(t, {"nombre": t, "modelo": t, "admite_think": True}) for t in args.models]
        else:
            base = MODELOS_OLLAMA
        modelos = [{**m, "think": args.think if m.get("admite_think", True) else False} for m in base]
        try:
            disponibles = Client(host=host, timeout=30.0).list()
        except Exception as exc:
            raise SystemExit(f"No pude conectar con Ollama (OLLAMA_HOST): {exc}")
        instalados = {getattr(m, "model", None) or getattr(m, "name", "") for m in disponibles.models}
        faltantes = {m["modelo"] for m in modelos} - instalados
        if faltantes:
            raise SystemExit("El servidor no tiene estas etiquetas: " + ", ".join(sorted(faltantes)))
        clientes = {m["modelo"]: OllamaLLMClient(m["modelo"], think=m["think"], temperature=args.temperature,
                                                 num_ctx=args.num_ctx, timeout=args.timeout)
                    for m in modelos}
        proveedor = "Ollama"
    else:
        from text_to_sql.llm_client import LLMClient

        if not os.getenv("OPENAI_API_KEY"):
            parser.error("Falta OPENAI_API_KEY; completa el archivo .env antes de iniciar la corrida.")
        etiquetas = args.models or [os.getenv("OPENAI_MODEL", "gpt-6.2-sol")]
        modelos = [{"nombre": t, "modelo": t, "think": None} for t in etiquetas]
        clientes = {t: LLMClient(t) for t in etiquetas}
        proveedor = "OpenAI API"

    conninfo = conninfo_desde_entorno()
    with psycopg.connect(conninfo, autocommit=True) as conn:
        datos = construir_contexto(conn, root)
    context = datos["context"]
    verificar_contexto(context, datos["meta"], todos)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    partial_path = args.output_dir / f"corrida_{run_id}_parcial.csv"
    respaldos = []
    inicio = datetime.now()
    opciones = {m: opciones_generacion(c) for m, c in clientes.items()}
    print(f"Corrida {run_id} | opciones de generación: {opciones}", flush=True)
    filas = ejecutar_corrida(conninfo, modelos, clientes, args.conditions, cases, context,
                             few_shot_pool=pool if few_shot_activo else None,
                             n_examples=args.n_ejemplos, partial_path=partial_path,
                             fallback_log=respaldos, imprimir=lambda t: print(t, flush=True),
                             max_correcciones=args.max_correcciones)
    results_df = pd.DataFrame(filas)
    summary_df = resumir_corrida(results_df)
    results_df.to_csv(args.output_dir / f"corrida_{run_id}.csv", index=False, encoding="utf-8-sig")
    summary_df.to_csv(args.output_dir / f"resumen_{run_id}.csv", index=False, encoding="utf-8-sig")
    metadata = construir_metadatos(
        run_id=run_id, inicio=inicio, proveedor=proveedor, host=host, modelos=modelos,
        clientes=clientes, subset=args.subset, condiciones=args.conditions, casos=cases,
        max_preguntas=args.max_preguntas, few_shot_activo=few_shot_activo,
        n_ejemplos=args.n_ejemplos, num_ctx=args.num_ctx if args.provider == "ollama" else None,
        timeout=args.timeout, temperatura=args.temperature if args.provider == "ollama" else None,
        respaldos=respaldos, filas=filas, max_correcciones_v2=args.max_correcciones,
    )
    (args.output_dir / f"metadatos_{run_id}.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    if partial_path.exists():
        partial_path.unlink()
    print(f"Resultados guardados en: {args.output_dir} (corrida {run_id})")


if __name__ == "__main__":
    main()

"""Contexto del esquema ``tesis_onpe`` en formato DDL y su análisis.

El esquema se presenta como sentencias ``CREATE TABLE`` / ``CREATE VIEW``
construidas desde el catálogo de PostgreSQL, con columnas, tipos, ``NOT NULL``,
claves primarias y foráneas, y un comentario con la granularidad y la clave
lógica de ``results/feature_engineering/diccionario_datos.csv``. Las mismas
funciones permiten leer ese DDL de vuelta (``parsear_ddl``) para contar columnas
y para reconstruir el subconjunto que selecciona V1/V2.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from text_to_sql.prompt_builder import shared_context

SQL_COLUMNAS = """
SELECT c.relname::text, c.relkind::text, a.attname::text,
       format_type(a.atttypid, a.atttypmod), a.attnotnull,
       col_description(c.oid, a.attnum), obj_description(c.oid, 'pg_class')
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE n.nspname = 'tesis_onpe' AND c.relkind IN ('r', 'p', 'v', 'm')
ORDER BY c.relname, a.attnum
"""

SQL_RESTRICCIONES = """
SELECT rel.relname::text, con.contype::text,
       ARRAY(SELECT a.attname::text
             FROM unnest(con.conkey) WITH ORDINALITY AS k(attnum, ord)
             JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = k.attnum
             ORDER BY k.ord) AS columnas,
       ref.relname::text AS tabla_referida,
       ARRAY(SELECT a.attname::text
             FROM unnest(con.confkey) WITH ORDINALITY AS k(attnum, ord)
             JOIN pg_attribute a ON a.attrelid = con.confrelid AND a.attnum = k.attnum
             ORDER BY k.ord) AS columnas_referidas
FROM pg_constraint con
JOIN pg_class rel ON rel.oid = con.conrelid
JOIN pg_namespace n ON n.oid = rel.relnamespace
LEFT JOIN pg_class ref ON ref.oid = con.confrelid
WHERE n.nspname = 'tesis_onpe' AND con.contype IN ('p', 'f')
ORDER BY rel.relname, con.contype DESC, con.conname
"""

ENCABEZADO_ESQUEMA = "Esquema visible de consulta (solo tesis_onpe):\n"


def leer_metadatos_esquema(conn):
    """Lee columnas, claves y valores de referencia de tesis_onpe en modo solo lectura."""
    with conn.transaction():
        conn.execute("SET TRANSACTION READ ONLY")
        filas_columnas = conn.execute(SQL_COLUMNAS).fetchall()
        filas_restricciones = conn.execute(SQL_RESTRICCIONES).fetchall()
        departamentos = [r[0] for r in conn.execute(
            "SELECT departamento_nombre FROM tesis_onpe.catalogo_departamento ORDER BY 1").fetchall()]
        organizaciones = [r[0] for r in conn.execute(
            "SELECT organizacion_politica FROM tesis_onpe.catalogo_organizacion ORDER BY 1").fetchall()]
    meta = {}
    for objeto, tipo, columna, tipo_dato, no_nulo, com_columna, com_objeto in filas_columnas:
        entrada = meta.setdefault(objeto, {
            "tipo": "VIEW" if tipo in ("v", "m") else "TABLE",
            "comentario": com_objeto or "", "columnas": [], "pk": [], "fk": [],
        })
        entrada["columnas"].append({"nombre": columna, "tipo": tipo_dato,
                                    "not_null": bool(no_nulo), "comentario": com_columna or ""})
    for objeto, tipo, columnas, referida, columnas_ref in filas_restricciones:
        if objeto not in meta:
            continue
        if tipo == "p":
            meta[objeto]["pk"] = list(columnas)
        else:
            meta[objeto]["fk"].append((list(columnas), referida, list(columnas_ref)))
    return meta, departamentos, organizaciones


def leer_diccionario(root):
    """Granularidad por objeto y, si existen, descripciones por columna."""
    ruta = Path(root) / "results/feature_engineering/diccionario_datos.csv"
    por_objeto, por_columna = {}, {}
    if not ruta.exists():
        return por_objeto, por_columna
    with ruta.open("r", encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            tabla = (fila.get("tabla") or "").strip()
            columna = (fila.get("columna") or "").strip()
            descripcion = (fila.get("descripcion") or fila.get("comentario") or "").strip()
            if tabla and columna and descripcion:
                por_columna[(tabla, columna)] = descripcion
            elif tabla:
                por_objeto[tabla] = {"granularidad": (fila.get("granularidad") or "").strip(),
                                     "clave_logica": (fila.get("clave_logica") or "").strip()}
    return por_objeto, por_columna


def unir_lineas_ddl(lineas):
    """Agrega comas entre definiciones y comentarios al final de cada línea."""
    salida = []
    for i, (definicion, comentario) in enumerate(lineas):
        coma = "," if i < len(lineas) - 1 else ""
        salida.append(definicion + coma + (f"  -- {comentario}" if comentario else ""))
    return salida


def renderizar_ddl(meta, dicc_objetos=None, dicc_columnas=None):
    """Convierte los metadatos en sentencias CREATE TABLE/VIEW legibles por el modelo."""
    dicc_objetos, dicc_columnas = dicc_objetos or {}, dicc_columnas or {}
    bloques = []
    for nombre, obj in meta.items():
        cabecera = []
        info = dicc_objetos.get(nombre)
        if info and info.get("granularidad"):
            cabecera.append(f"-- {info['granularidad']} (clave lógica: {info.get('clave_logica') or 'no indicada'})")
        if obj.get("comentario"):
            cabecera.append(f"-- {obj['comentario']}")
        lineas = []
        for col in obj["columnas"]:
            definicion = f"    {col['nombre']} {col['tipo']}" + (" NOT NULL" if col["not_null"] else "")
            lineas.append((definicion, dicc_columnas.get((nombre, col["nombre"])) or col.get("comentario", "")))
        if obj["pk"]:
            lineas.append((f"    PRIMARY KEY ({', '.join(obj['pk'])})", ""))
        for columnas, referida, columnas_ref in obj["fk"]:
            lineas.append((f"    FOREIGN KEY ({', '.join(columnas)}) REFERENCES {referida} ({', '.join(columnas_ref)})", ""))
        bloques.append("\n".join(cabecera + [f"CREATE {obj['tipo']} {nombre} ("]
                                 + unir_lineas_ddl(lineas) + [");"]))
    return "\n\n".join(bloques)


def valores_referencia(departamentos, organizaciones):
    """Nombres de departamento y organizaciones con la escritura exacta de la base."""
    return (
        "Valores de referencia (escritura exacta en la base):\n"
        f"- departamento_nombre ({len(departamentos)}): " + "; ".join(departamentos) + "\n"
        f"- organizacion_politica ({len(organizaciones)}): " + "; ".join(organizaciones)
    )


def construir_contexto(conn, root):
    """Contexto compartido por B0, V1 y V2: DDL + reglas semánticas + valores de referencia.

    Returns:
        Diccionario con ``context`` (texto para los prompts), ``meta`` (metadatos
        del catálogo), ``departamentos``, ``organizaciones`` y ``ddl``.
    """
    meta, departamentos, organizaciones = leer_metadatos_esquema(conn)
    dicc_objetos, dicc_columnas = leer_diccionario(root)
    ddl = renderizar_ddl(meta, dicc_objetos, dicc_columnas)
    context = shared_context(ddl, valores_referencia(departamentos, organizaciones))
    return {"context": context, "meta": meta, "ddl": ddl,
            "departamentos": departamentos, "organizaciones": organizaciones}


RE_CREATE = re.compile(r"^CREATE (TABLE|VIEW) (\w+) \($")
RE_FK = re.compile(r"^FOREIGN KEY \(([^)]*)\) REFERENCES (\w+) \(([^)]*)\)$")
RE_COLUMNA_UNION = re.compile(r"^(ubigeo_\w+|codigo_\w+|ambito)$")


def _separar_comentario(linea):
    definicion, _, comentario = linea.strip().partition("  -- ")
    return definicion.rstrip(",").strip(), comentario.strip()


def parsear_ddl(contexto):
    """Devuelve {objeto: {tipo, columnas, pk, fk, cabecera, lineas}} a partir del contexto DDL."""
    cuerpo = contexto.split("\n\nReglas de significado", 1)[0]
    objetos, actual, cabecera = {}, None, []
    for linea in cuerpo.splitlines():
        s = linea.strip()
        coincidencia = RE_CREATE.match(s)
        if coincidencia:
            actual = coincidencia.group(2)
            objetos[actual] = {"tipo": coincidencia.group(1), "columnas": [], "pk": [], "fk": [],
                               "cabecera": cabecera, "lineas": []}
            cabecera = []
            continue
        if actual is None:
            if s.startswith("-- "):
                cabecera.append(s)
            elif not s:
                cabecera = []
            continue
        if s.startswith(");"):
            actual = None
            continue
        definicion, comentario = _separar_comentario(s)
        if not definicion:
            continue
        objetos[actual]["lineas"].append((definicion, comentario))
        if definicion.startswith("PRIMARY KEY"):
            objetos[actual]["pk"] = [c.strip() for c in definicion[definicion.index("(") + 1:definicion.rindex(")")].split(",")]
        elif definicion.startswith("FOREIGN KEY"):
            fk = RE_FK.match(definicion)
            if fk:
                objetos[actual]["fk"].append(([c.strip() for c in fk.group(1).split(",")], fk.group(2),
                                              [c.strip() for c in fk.group(3).split(",")]))
        else:
            objetos[actual]["columnas"].append(definicion.split()[0])
    return objetos


def catalogo_lista(context):
    """Lee el formato de lista ``- tabla: columna (tipo), ...`` (contextos anteriores a v4.0)."""
    body = context.split("\n\nReglas de significado", 1)[0]
    result = {}
    for line in body.splitlines():
        if line.startswith("- ") and ": " in line:
            table, columns = line[2:].split(": ", 1)
            result[table] = [re.sub(r"\s+\([^()]*\)$", "", x.strip()) for x in columns.split(", ")]
    return result


def normalizar_objeto(nombre):
    """Quita comillas y el prefijo ``tesis_onpe.`` de un nombre de objeto."""
    nombre = str(nombre or "").strip().strip('"')
    return nombre.split(".", 1)[1] if nombre.lower().startswith("tesis_onpe.") else nombre


def filtrar_bloque(obj, conservar, seleccionados):
    """Reconstruye un bloque DDL con las columnas y restricciones conservadas."""
    lineas = []
    for definicion, comentario in obj["lineas"]:
        if definicion.startswith("PRIMARY KEY"):
            if set(obj["pk"]) <= conservar:
                lineas.append(("    " + definicion, comentario))
        elif definicion.startswith("FOREIGN KEY"):
            fk = RE_FK.match(definicion)
            if fk and {c.strip() for c in fk.group(1).split(",")} <= conservar and fk.group(2) in seleccionados:
                lineas.append(("    " + definicion, comentario))
        elif definicion.split()[0] in conservar:
            lineas.append(("    " + definicion, comentario))
    return lineas

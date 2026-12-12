"""Métricas del experimento: exactitud de ejecución estricta y normalizada,
clasificación de errores de infraestructura y resumen por modelo y condición.

**EX estricta** (``equivalente_estricto``): comparador original. Exige el orden de
las filas si la referencia tiene cualquier ``ORDER BY`` y compara los valores como
texto serializado. Se conserva para mantener la comparabilidad con v3.0.

**EX normalizada** (``comparar_normalizado``, métrica principal):

1. mismo número de filas;
2. números según su tipo: enteros con igualdad exacta, decimales exactos
   redondeados a los decimales de la referencia (por columna), flotantes con
   tolerancia relativa 1e-6;
3. orden exigido solo si la consulta externa de la referencia tiene ``ORDER BY``
   (no cuenta el de ``OVER``) y la pregunta lo pide (``PATRONES_ORDEN``);
4. columnas por emparejamiento: se toleran columnas adicionales y otro orden;
5. cadenas exactas (sin espacios en los extremos) y ``NULL`` solo igual a ``NULL``.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation

import sqlglot
from sqlglot import exp


def _ordered(sql: str) -> bool:
    """Indica si el SQL de referencia tiene algún ORDER BY (criterio de la EX estricta)."""
    try:
        return any(True for _ in sqlglot.parse_one(sql, read="postgres").find_all(exp.Order))
    except Exception:
        return False


def equivalente_estricto(actual, expected, expected_sql: str) -> bool:
    """EX estricta: compara filas serializadas y exige orden si la referencia tiene ORDER BY.

    Compara como multiconjunto cuando no hay ``ORDER BY``. Cualquier excepción
    cuenta como no equivalente.
    """
    try:
        if _ordered(expected_sql):
            return bool(actual == expected)
        return Counter(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in actual) == \
            Counter(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in expected)
    except Exception:
        return False


PATRONES_ORDEN = [
    r"\bordena", r"\bordenad[oa]s?\b", r"\bde mayor a menor\b", r"\bde menor a mayor\b",
    r"\bdesde (el|la|los|las)\b[^.;]*\b(mayor|menor)\b", r"\branking\b",
    r"\bascendente", r"\bdescendente",
]
_RE_NUMERO = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
MAX_EMPAREJAMIENTOS = 2000


def _sin_tildes(texto):
    t = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(ch for ch in t if not unicodedata.combining(ch))


def pregunta_pide_orden(pregunta):
    t = _sin_tildes(pregunta)
    return any(re.search(p, t) for p in PATRONES_ORDEN)


def orden_externo(sql):
    """True si la consulta externa tiene ORDER BY (ignora los ORDER BY de OVER y subconsultas)."""
    try:
        return sqlglot.parse_one(sql, read="postgres").args.get("order") is not None
    except Exception:
        return False


def _a_numero(valor):
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float, Decimal)):
        return float(valor)
    if isinstance(valor, str) and _RE_NUMERO.match(valor.strip()):
        return float(valor)
    return None


def _decimales(valor):
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        return 0
    try:
        exponente = Decimal(repr(valor) if isinstance(valor, float) else str(valor).strip()).as_tuple().exponent
    except (InvalidOperation, ValueError):
        return None
    return min(max(0, -exponente), 12) if isinstance(exponente, int) else None


def _decimales_columna(filas, j):
    ds = [d for d in (_decimales(f[j]) for f in filas if _a_numero(f[j]) is not None) if d is not None]
    return max(ds) if ds else None


def valores_iguales(obtenido, esperado, decimales=None):
    if obtenido is None or esperado is None:
        return obtenido is None and esperado is None
    na, ne = _a_numero(obtenido), _a_numero(esperado)
    if na is not None and ne is not None:
        if math.isnan(na) or math.isnan(ne):
            return math.isnan(na) and math.isnan(ne)
        es_entero = isinstance(esperado, int) or (
            not isinstance(esperado, float) and _decimales(esperado) == 0 and not decimales)
        if es_entero:  # conteos y votos: igualdad exacta, sin tolerancia
            return na == ne
        if isinstance(esperado, float):  # flotantes no enteros: tolerancia relativa
            return math.isclose(na, ne, rel_tol=1e-6, abs_tol=1e-12)
        # decimales exactos (Decimal/texto): redondeo a los decimales esperados
        d = decimales if decimales is not None else (_decimales(esperado) or 0)
        return abs(na - ne) <= 0.5 * 10 ** (-d) + 1e-12
    if isinstance(obtenido, bool) or isinstance(esperado, bool):
        logico = {"true": True, "t": True, "false": False, "f": False}
        return logico.get(str(obtenido).strip().lower()) is logico.get(str(esperado).strip().lower()) is not None
    return str(obtenido).strip() == str(esperado).strip()


def _clave_canonica(valor, decimales):
    numero = _a_numero(valor)
    if numero is not None:
        return ("n", round(numero, decimales if decimales is not None else 6))
    return ("t", None if valor is None else str(valor).strip())


def _columna_compatible(col_a, col_e, decimales, ordenado):
    if ordenado:
        return all(valores_iguales(a, e, decimales) for a, e in zip(col_a, col_e))
    if all(_a_numero(v) is not None or v is None for v in col_e) and \
            all(_a_numero(v) is not None or v is None for v in col_a):
        clave = lambda v: (v is not None, _a_numero(v) if v is not None else 0.0)
        return all(valores_iguales(a, e, decimales) for a, e in zip(sorted(col_a, key=clave), sorted(col_e, key=clave)))
    return Counter(_clave_canonica(v, decimales) for v in col_a) == Counter(_clave_canonica(v, decimales) for v in col_e)


def _filas_coinciden(obtenidas, esperadas, decs, ordenado):
    if ordenado:
        return all(all(valores_iguales(a, e, d) for a, e, d in zip(fa, fe, decs))
                   for fa, fe in zip(obtenidas, esperadas))
    clave = lambda fila: tuple(_clave_canonica(v, d) for v, d in zip(fila, decs))
    pendientes = defaultdict(list)
    for fila in esperadas:
        pendientes[clave(fila)].append(fila)
    sobrantes = []
    for fila in obtenidas:
        k = clave(fila)
        if pendientes.get(k):
            pendientes[k].pop()
        else:
            sobrantes.append(fila)
    restantes = [f for lista in pendientes.values() for f in lista]
    if len(sobrantes) != len(restantes) or len(sobrantes) > 3000:
        return False
    usados = [False] * len(restantes)
    for fila in sobrantes:
        for i, objetivo in enumerate(restantes):
            if not usados[i] and all(valores_iguales(a, e, d) for a, e, d in zip(fila, objetivo, decs)):
                usados[i] = True
                break
        else:
            return False
    return True


def comparar_normalizado(actual, expected, expected_sql, pregunta=""):
    """Devuelve (equivalente, detalle) con tolerancia numérica, orden condicional y columnas extra."""
    actual = [tuple(f) for f in (actual or [])]
    expected = [tuple(f) for f in (expected or [])]
    ordenado = orden_externo(expected_sql) and pregunta_pide_orden(pregunta)
    modo = "ordenado" if ordenado else "multiconjunto"
    if len(actual) != len(expected):
        return False, f"{modo}: filas {len(actual)} vs {len(expected)} esperadas"
    if not expected:
        return True, f"{modo}: ambos vacíos"
    m, k = len(expected[0]), len(actual[0])
    if k < m:
        return False, f"{modo}: {k} columnas vs {m} esperadas"
    decs = [_decimales_columna(expected, j) for j in range(m)]
    col_e = [[f[j] for f in expected] for j in range(m)]
    col_a = [[f[i] for f in actual] for i in range(k)]
    candidatos = []
    for j in range(m):
        opciones = [i for i in range(k) if _columna_compatible(col_a[i], col_e[j], decs[j], ordenado)]
        opciones.sort(key=lambda i: (i != j, i))
        if not opciones:
            return False, f"{modo}: la columna esperada {j + 1} no coincide con ninguna columna obtenida"
        candidatos.append(opciones)
    intentos = 0
    orden_busqueda = sorted(range(m), key=lambda j: len(candidatos[j]))
    asignacion = {}

    def buscar(p):
        nonlocal intentos
        if p == m:
            intentos += 1
            mapeo = [asignacion[j] for j in range(m)]
            proyectadas = [tuple(f[i] for i in mapeo) for f in actual]
            return _filas_coinciden(proyectadas, expected, decs, ordenado)
        j = orden_busqueda[p]
        for i in candidatos[j]:
            if i in asignacion.values() or intentos >= MAX_EMPAREJAMIENTOS:
                continue
            asignacion[j] = i
            if buscar(p + 1):
                return True
            del asignacion[j]
        return False

    if buscar(0):
        extra = f"; {k - m} columnas adicionales" if k > m else ""
        return True, f"{modo}: coincide{extra}"
    return False, f"{modo}: columnas compatibles pero las filas no coinciden"



# Errores de infraestructura: llm_timeout, llm_conexion, llm_otro, bd_conexion y
# sql_referencia. Un SQL generado que excede el statement_timeout no es de
# infraestructura: es un error del modelo.
_PREFIJOS_LLM = ("error de llamada al modelo", "error durante la corrección", "error en revisión semántica")


def clasificar_error_infraestructura(error):
    """Devuelve el tipo de error de infraestructura o '' si el error es atribuible al modelo."""
    e = (error or "").strip().lower()
    if not e or "statement timeout" in e:
        return ""
    if e.startswith("sql de referencia"):
        return "sql_referencia"
    if e.startswith(_PREFIJOS_LLM) or e.startswith("error inesperado en el flujo langgraph"):
        if re.search(r"timed? ?out|timeout", e):
            return "llm_timeout"
        if re.search(r"connect|connection|refused|reset|unreachable|server disconnected|50[234]", e):
            return "llm_conexion"
        return "llm_otro" if e.startswith(_PREFIJOS_LLM) else ""
    if re.search(r"server closed the connection|connection (refused|failed|reset)|could not connect|"
                 r"terminating connection|connection is closed", e):
        return "bd_conexion"
    return ""


def resumir_corrida(df):
    """Indicadores por modelo × condición, en total y por dificultad.

    Incluye validez, ejecución, EX estricta y normalizada (también sin los casos
    con error de infraestructura), errores de infraestructura, tiempo medio,
    llamadas, tokens y respaldos al esquema completo.
    """
    import pandas as pd

    filas = []
    for (modelo, condicion), grupo in df.groupby(["modelo", "condicion"], sort=True):
        niveles = [("general", grupo)] + [(nivel, g) for nivel, g in grupo.groupby("dificultad")]
        for nivel, s in niveles:
            n = len(s)
            sin_infra = s[~s["error_infraestructura"].astype(bool)]
            filas.append({
                "modelo": modelo, "condicion": condicion, "dificultad": nivel, "casos": n,
                "sql_validas_pct": round(100 * s["sql_valido"].astype(bool).mean(), 2),
                "ejecucion_pct": round(100 * s["ejecucion_exitosa"].astype(bool).mean(), 2),
                "ex_estricta_pct": round(100 * s["resultado_equivalente_estricto"].astype(bool).mean(), 2),
                "ex_normalizada_pct": round(100 * s["resultado_equivalente"].astype(bool).mean(), 2),
                "ex_normalizada_sin_infra_pct": (round(100 * sin_infra["resultado_equivalente"].astype(bool).mean(), 2)
                                                 if len(sin_infra) else float("nan")),
                "aciertos_normalizados": int(s["resultado_equivalente"].astype(bool).sum()),
                "aciertos_estrictos": int(s["resultado_equivalente_estricto"].astype(bool).sum()),
                "errores_infraestructura": int(s["error_infraestructura"].astype(bool).sum()),
                "tiempo_medio_s": round(s["tiempo_segundos"].astype(float).mean(), 2),
                "llamadas_modelo": int(s["llamadas_modelo"].sum()),
                "tokens_entrada": int(s["tokens_entrada"].sum()),
                "tokens_salida": int(s["tokens_salida"].sum()),
                "respaldos_esquema_completo": int(s["respaldo_esquema_completo"].astype(bool).sum()),
            })
    return pd.DataFrame(filas)

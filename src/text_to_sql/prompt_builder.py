"""Instrucciones y contexto compartido por las condiciones experimentales."""

from __future__ import annotations


SEMANTICS = """Reglas de significado para los datos electorales de la tesis:
- Responde al nivel geográfico pedido. Una fila debe representar exactamente
  el ámbito solicitado (Perú, departamento, provincia, distrito u organización).
- Devuelve solo las columnas y métricas solicitadas. No agregues UBIGEO, códigos,
  nombres auxiliares ni columnas de depuración si la pregunta no los pide. Puedes
  usar claves para filtrar o relacionar tablas sin mostrarlas en el resultado.
- Los UBIGEO se tratan como texto y se obtienen del catálogo geográfico de la
  tesis; no uses los identificadores geográficos repetidos que vienen de ONPE.
- Perú se consulta en tesis_onpe.totales_nacional con ambito = 'PERU'. Perú no
  tiene UBIGEO. Para votos nacionales usa la vista votos_nacional.
- Para resultados por departamento o provincia prefiere las vistas
  votos_departamento y votos_provincia; no vuelvas a sumar resultados que ya
  están agregados en esas vistas.
- votos_validos excluye votos blancos y nulos; votos emitidos los incluye.
  El porcentaje debe usar el denominador que indica la pregunta.
- En totales_distrito y totales_nacional, actas_contabilizadas es la cantidad de
  actas contabilizadas, total_actas es la cantidad total de actas y
  porcentaje_actas_contabilizadas es el porcentaje de avance. No intercambies
  estos campos.
- Usa catálogos para resolver nombres geográficos. Si un nombre se repite,
  identifica el lugar con su departamento o provincia cuando corresponda.
- Respeta el orden, límite y tratamiento de empates que pida la pregunta. No
  redondees porcentajes salvo que se solicite.
- Solo se permite una consulta de lectura sobre el esquema tesis_onpe.
"""


def shared_context(ddl: str, reference_values: str) -> str:
    """Contexto común de B0, V1 y V2: esquema DDL, reglas semánticas y valores de referencia.

    Args:
        ddl: Sentencias ``CREATE TABLE/VIEW`` de ``tesis_onpe`` (ver ``schema_context``).
        reference_values: Nombres de departamentos y organizaciones con la
            escritura exacta de la base.
    """
    return ("Esquema visible de consulta (solo tesis_onpe):\n" + ddl
            + "\n\n" + SEMANTICS + "\n" + reference_values)


def baseline_prompt(question: str, context: str, examples: str = "") -> str:
    """Construye B0, que traduce directamente la pregunta y el esquema a SQL.

    B0 resuelve la generación en una sola llamada, sin lista de pasos internos
    (la planificación es el factor que V1 introduce de forma explícita). Recibe
    los mismos ejemplos few-shot que V1/V2 para la misma pregunta.
    """
    return f"""Eres un asistente Text-to-SQL para una investigación sobre resultados
electorales de Perú. Convierte la pregunta en una consulta PostgreSQL de solo
lectura.

Usa exclusivamente las tablas, vistas y columnas del esquema proporcionado.
Selecciona la fuente adecuada al nivel geográfico y evita sumar de nuevo datos
que ya estén agregados. Usa las claves necesarias en filtros y relaciones, pero
no las muestres si no fueron solicitadas. No agregues columnas por iniciativa
propia. La consulta debe responder la pregunta original, sin suposiciones ni
datos inventados. Devuelve únicamente una sentencia SELECT (puede usar CTE),
sin Markdown, comentarios ni explicación.

{context}

{examples}Pregunta: {question}
SQL:"""


def interpretation_prompt(question: str, context: str, dictionary: str = "") -> str:
    """V1/V2: selecciona el esquema pertinente y formula un plan estructurado."""
    return f"""Prepara una consulta Text-to-SQL para resultados electorales peruanos.
Todavía no escribas SQL. La pregunta original es la autoridad. Elige tablas,
vistas y columnas necesarias, incluidas claves para relacionarlas.

Devuelve únicamente JSON válido, sin Markdown, con esta estructura:
{{
  "objetivo": "qué responde la consulta",
  "granularidad": "qué representa cada fila",
  "ambito_geografico": "nivel solicitado",
  "filtros": ["filtros"],
  "metricas": ["métricas y denominador"],
  "agrupacion": ["campos de agrupación"],
  "orden_y_limite": "orden, límite y empates",
  "seleccion_esquema": [
    {{"tabla": "nombre exacto", "columnas": ["columna exacta", "clave necesaria"]}}
  ]
}}
Usa nombres exactos del esquema. El diccionario informa granularidad y claves
lógicas; el esquema visible determina objetos disponibles. No inventes tablas ni
columnas. No copies ejemplos ni datos personales.

{context}

Diccionario de tablas del feature engineering:
{dictionary}

Pregunta: {question}
JSON:"""


def staged_sql_prompt(question: str, context: str, analysis: str, examples: str = "") -> str:
    """Genera SQL con el plan, el subconjunto validado del esquema y los ejemplos few-shot."""
    return f"""Genera una consulta PostgreSQL de solo lectura para responder la
pregunta original. Usa el plan como ayuda, pero corrígelo si contradice la
pregunta o las reglas semánticas. Usa solamente los objetos del esquema
seleccionado que aparece abajo. No inventes tablas ni columnas.

Verifica granularidad, filtros, cálculos, agrupación y columnas solicitadas.
Evita duplicar agregaciones o usar un denominador incorrecto. Respeta el orden,
límite y empates pedidos. Devuelve una sentencia SELECT (puede usar CTE), sin
Markdown, comentarios ni explicación.

{context}

{examples}Pregunta: {question}
Plan y selección: {analysis}
SQL:"""


def correction_prompt(question: str, context: str, analysis: str,
                      sql: str, error: str) -> str:
    """Corrige un error técnico o hallazgo semántico sin revelar la referencia."""
    return f"""Revisa y corrige esta consulta PostgreSQL usando el diagnóstico.
Si es técnico, corrige nombres, tipos, relaciones o sintaxis. Si es semántico,
ajústala a la pregunta, granularidad, filtros, métricas y agrupación. No cambies
la pregunta para hacer que el SQL parezca correcto.

No tienes SQL de referencia ni resultado esperado. No los supongas. Usa solo
objetos disponibles en el esquema y devuelve una consulta SELECT completa, sin
Markdown, comentarios ni explicación.

{context}
Pregunta: {question}
Plan: {analysis}
SQL que se debe revisar: {sql}
Diagnóstico: {error}
SQL corregido:"""


def semantic_review_prompt(question: str, context: str, analysis: str, sql: str) -> str:
    """Revisa si pregunta, plan y SQL ejecutado tienen el mismo sentido."""
    return f"""Actúas como revisor semántico de Text-to-SQL para resultados
electorales peruanos. No escribas SQL nuevo. Compara la pregunta original, el
plan y la consulta ya ejecutada. Revisa nivel geográfico, tablas y columnas,
filtros, métricas y denominadores, agrupación, orden, límite y columnas
proyectadas. Que el SQL ejecute no demuestra que responda la pregunta.

No recibes el SQL de referencia ni la respuesta esperada. No los infieras.
Devuelve únicamente JSON válido, sin Markdown:
{{"veredicto":"aprobada" o "corregir","hallazgos":["explicación breve"]}}

Pregunta original: {question}
Plan previo: {analysis}
Esquema disponible y reglas:
{context}
SQL revisado:
{sql}
JSON:"""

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
- En totales_distrito, contabilizadas es la cantidad de actas contabilizadas y
  actas_contabilizadas es el porcentaje. No intercambies estos campos.
- Usa catálogos para resolver nombres geográficos. Si un nombre se repite,
  identifica el lugar con su departamento o provincia cuando corresponda.
- Respeta el orden, límite y tratamiento de empates que pida la pregunta. No
  redondees porcentajes salvo que se solicite.
- Solo se permite una consulta de lectura sobre el esquema tesis_onpe.
"""


def shared_context(schema_text: str) -> str:
    """Añade reglas semánticas comunes al esquema que ve cada condición.

    Args:
        schema_text: Tablas, vistas y columnas visibles en ``tesis_onpe``.

    Returns:
        Contexto con el esquema y las reglas sobre UBIGEO, Perú y votos/actas.
    """
    return f"Esquema visible de consulta (solo tesis_onpe):\n{schema_text}\n\n{SEMANTICS}"


def baseline_prompt(question: str, context: str) -> str:
    """Construye B0, que traduce directamente la pregunta y el esquema a SQL.

    B0 resuelve la interpretación y la generación en una sola llamada al modelo;
    no recibe un análisis previo ni dispone de una etapa de reparación.
    """
    return f"""Eres un asistente Text-to-SQL para una investigación sobre resultados
electorales de Perú. Convierte la pregunta en una consulta PostgreSQL de solo
lectura. Antes de escribirla, identifica internamente: (1) qué representa cada
fila, (2) qué columnas pide la pregunta, (3) ámbito y filtros, (4) métricas y
denominador, y (5) agrupación, orden, límite y empates.

Usa exclusivamente las tablas, vistas y columnas del esquema proporcionado.
Selecciona la fuente adecuada al nivel geográfico y evita sumar de nuevo datos
que ya estén agregados. Usa las claves necesarias en filtros y relaciones, pero
no las muestres si no fueron solicitadas. No agregues columnas por iniciativa
propia. La consulta debe responder la pregunta original, sin suposiciones ni
datos inventados. Devuelve únicamente una sentencia SELECT (puede usar CTE),
sin Markdown, comentarios ni explicación.

{context}

Pregunta: {question}
SQL:"""


def interpretation_prompt(question: str, context: str) -> str:
    """Pide a V1/V2 interpretar la intención y vincular entidades al esquema.

    Esta llamada no debe producir SQL; su salida se entrega a la etapa siguiente.
    """
    return f"""Interpreta la pregunta para preparar una consulta Text-to-SQL sobre
resultados electorales peruanos. Todavía no escribas SQL. La pregunta original
es la autoridad: no agregues requisitos que no estén expresados o claramente
implicados.

Responde brevemente en español con estos puntos:
1. Objetivo de la consulta.
2. Granularidad: qué representa una fila del resultado.
3. Columnas que deben aparecer en el resultado, solo las solicitadas.
4. Ámbito geográfico y filtros; indica el departamento/provincia padre si hace
   falta distinguir lugares con el mismo nombre.
5. Métricas, cálculo y denominador del porcentaje, si corresponde.
6. Orden, límite y manejo de empates, si se solicitan.
7. Tablas/vistas y columnas pertinentes, con nombres exactos; menciona las
   claves de relación necesarias.

No inventes columnas ni incluyas identificadores solo como información extra.

{context}

Pregunta: {question}
Análisis y vinculación al esquema:"""


def staged_sql_prompt(question: str, context: str, analysis: str) -> str:
    """Construye el prompt que genera SQL después del análisis de V1/V2.

    Args:
        question: Pregunta original.
        context: Esquema y reglas semánticas comunes.
        analysis: Interpretación y campos/tablas vinculados por la etapa previa.
    """
    return f"""Genera una consulta PostgreSQL de solo lectura para responder la
pregunta original. Usa el análisis como ayuda, pero corrígelo si contradice la
pregunta o las reglas semánticas. Antes de responder, verifica que cada fila
tenga la granularidad solicitada, que los filtros y cálculos correspondan, y
que el SELECT contenga solo las columnas pedidas. Las claves pueden usarse para
relacionar o filtrar sin mostrarse en el resultado.

Usa solo objetos y nombres exactos del esquema tesis_onpe. Evita duplicar
agregaciones, usar un denominador incorrecto o añadir columnas auxiliares.
Respeta el orden, límite y empates pedidos. Devuelve una sola consulta SELECT
(puede usar CTE), sin Markdown, comentarios ni explicación.

{context}

Pregunta: {question}
Análisis y vinculación: {analysis}
SQL:"""


def correction_prompt(question: str, context: str, analysis: str,
                      sql: str, error: str) -> str:
    """Pide reparar SQL tras un error técnico, sin revelar la referencia.

    Solo V1 usa este prompt. El error puede venir de la validación o de PostgreSQL;
    una diferencia entre el resultado ejecutado y el esperado no activa esta etapa.
    """
    return f"""Repara el error técnico de esta consulta PostgreSQL. Conserva el
sentido de la pregunta, su granularidad y únicamente las columnas solicitadas.
Usa el mensaje de error para corregir nombres, tipos, relaciones o sintaxis;
comprueba que los objetos existan en el esquema. No inventes columnas ni cambies
la pregunta para hacer que el SQL ejecute.

Esta etapa solo corrige errores de validación o ejecución. Que una consulta se
ejecute correctamente no demuestra por sí solo que la respuesta sea correcta.
No tienes una respuesta esperada ni SQL de referencia: no los supongas. Devuelve
una sola consulta SELECT de lectura completa, sin Markdown ni explicación.

{context}
Pregunta: {question}
Análisis: {analysis}
SQL fallido: {sql}
Error de validación o ejecución: {error}
SQL corregido:"""

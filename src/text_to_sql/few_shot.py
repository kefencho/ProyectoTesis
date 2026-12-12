"""Selección de ejemplos few-shot con exclusión de la propia pregunta (leave-one-out).

- Los ejemplos salen exclusivamente del pool que se recibe (la partición de
  desarrollo); las preguntas de prueba nunca deben formar parte de él.
- La similitud es el índice de Jaccard entre conjuntos de palabras (minúsculas,
  sin tildes, sin palabras vacías y con al menos tres caracteres); los empates se
  resuelven por ``caso_id`` para que la selección sea determinista.
- Se excluye siempre la propia pregunta, comparando el ``caso_id`` y el texto.
"""

from __future__ import annotations

import re
import unicodedata

N_EJEMPLOS = 3

PALABRAS_VACIAS = {
    "que", "cual", "cuales", "como", "para", "por", "con", "los", "las", "del", "una", "uno",
    "sus", "son", "fue", "hay", "mas", "menos", "cada", "este", "esta", "entre", "muestra",
    "indica", "incluye", "calcula", "tambien", "sobre", "desde", "hasta", "segun", "cuanto",
    "cuantos", "cuantas", "donde", "quien", "sin", "solo", "ese", "esa", "esos", "esas",
}

ENCABEZADO_EJEMPLOS = (
    "Ejemplos resueltos de otras preguntas sobre la misma base (úsalos como guía "
    "de estilo y de uso del esquema; no copies filtros ni valores que no correspondan):"
)


def tokens(texto):
    """Palabras normalizadas de una pregunta para medir similitud."""
    t = unicodedata.normalize("NFKD", (texto or "").lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return {w for w in re.findall(r"[a-z0-9]+", t) if len(w) >= 3 and w not in PALABRAS_VACIAS}


def jaccard(a, b):
    return len(a & b) / len(a | b) if (a | b) else 0.0


def pool_desarrollo(casos):
    """Filtra los casos de la partición de desarrollo, únicos admitidos como ejemplos."""
    pool = [c for c in casos if c["conjunto"].strip().lower() == "desarrollo"]
    assert all(c["conjunto"].strip().lower() == "desarrollo" for c in pool)
    return pool


def seleccionar_ejemplos(pregunta, pool, n=N_EJEMPLOS, excluir_id=None):
    """Top-n ejemplos del pool por Jaccard, excluyendo la propia pregunta."""
    tokens_pregunta = tokens(pregunta)
    candidatos = [c for c in pool
                  if c["pregunta"].strip() != (pregunta or "").strip() and c["caso_id"] != excluir_id]
    candidatos.sort(key=lambda c: (-jaccard(tokens_pregunta, tokens(c["pregunta"])), c["caso_id"]))
    return candidatos[:n]


def bloque_ejemplos(ejemplos):
    """Texto de los ejemplos para insertar en el prompt.

    Quien llama decide si el few-shot está activo; si está desactivado no debe
    llamar a esta función y el prompt queda sin bloque de ejemplos.
    """
    partes = [ENCABEZADO_EJEMPLOS]
    for e in ejemplos:
        partes.append(f"Pregunta: {e['pregunta'].strip()}\nSQL: {e['sql_referencia'].strip()}")
    return "\n\n".join(partes) + "\n\n"

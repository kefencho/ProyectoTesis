# Análisis de errores y slicing (sección 10)

Resumen generado por `notebooks/06_Analisis_Errores_Slicing_Text_to_SQL.ipynb` a partir de la corrida
`20261211_060819` del notebook 3 (subconjunto `prueba`, condición V2, `N_EJEMPLOS = 5`,
`THINK = True`, `RONDAS_CORRECCION_V2 = 1`). Métrica: Execution Accuracy normalizada.
Intervalos: bootstrap percentil del 95 % con 5000 remuestreos (semilla 2026).

## Slices

Los slices se definen con rasgos de la pregunta y de la SQL de referencia, sin mirar la respuesta del modelo.

| modelo | slice | casos | execution_accuracy_pct | ic95_inferior_pct | ic95_superior_pct | diferencia_vs_resto_pp |
|---|---|---|---|---|---|---|
| gpt-6.2-sol | Todas las preguntas | 26 | 88.46 | 73.08 | 100.0 |  |
| gpt-6.2-sol | Dificultad alta | 14 | 85.71 | 64.29 | 100.0 | -5.95 |
| gpt-6.2-sol | Pide un orden explícito | 10 | 100.0 | 100.0 | 100.0 | 18.75 |
| gpt-6.2-sol | 4 o más columnas esperadas | 13 | 84.62 | 61.54 | 100.0 | -7.69 |
| gpt-6.2-sol | 3 o más tablas en la referencia | 7 | 100.0 | 100.0 | 100.0 | 15.79 |
| gpt-6.2-sol | Usa funciones de ventana | 8 | 87.5 | 62.5 | 100.0 | -1.39 |
| qwen3.8:27b | Todas las preguntas | 26 | 88.46 | 73.08 | 100.0 |  |
| qwen3.8:27b | Dificultad alta | 14 | 85.71 | 64.29 | 100.0 | -5.95 |
| qwen3.8:27b | Pide un orden explícito | 10 | 100.0 | 100.0 | 100.0 | 18.75 |
| qwen3.8:27b | 4 o más columnas esperadas | 13 | 92.31 | 76.92 | 100.0 | 7.69 |
| qwen3.8:27b | 3 o más tablas en la referencia | 7 | 100.0 | 100.0 | 100.0 | 15.79 |
| qwen3.8:27b | Usa funciones de ventana | 8 | 100.0 | 100.0 | 100.0 | 16.67 |

## Causa de los fallos

| modelo | categoria_fallo | fallos | porcentaje_de_fallos |
|---|---|---|---|
| gpt-6.2-sol | valores de columna distintos | 3 | 100.0 |
| qwen3.8:27b | valores de columna distintos | 2 | 66.7 |
| qwen3.8:27b | número de filas distinto | 1 | 33.3 |

La categoría dominante es **valores de columna distintos**. Evidencia por pregunta:

- **T15** (qwen3.8:27b, alta): multiconjunto: la columna esperada 3 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: promedio_simple_distrital.
- **T24** (qwen3.8:27b, alta): multiconjunto: la columna esperada 6 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: margen_votos.
- **T04** (gpt-6.2-sol, media): multiconjunto: la columna esperada 1 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: ninguna.
- **T15** (gpt-6.2-sol, alta): multiconjunto: la columna esperada 3 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: participacion_nacional, promedio_simple_distrital.
- **T24** (gpt-6.2-sol, alta): multiconjunto: la columna esperada 2 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: margen_votos.

## Mitigación

Regla aplicada a `qwen3.8:27b` para la categoría **valores de columna distintos**:

> Regla adicional de cálculo: calcula cada porcentaje como 100.0 * parte / total, con el total de la misma base que nombra la pregunta (votos válidos o votos emitidos) y en la granularidad que pide la pregunta; agrega primero al nivel geográfico correcto y redondea solo el valor final.

La Execution Accuracy pasa de 88.5 % a 80.8 % (-7.7 puntos; intervalo bootstrap pareado del 95 %: -23.1 a +7.7). Los fallos de la categoría pasan de 2 a 2. McNemar: 1 preguntas mejoran, 3 empeoran, valor p 0.625.

| slice | casos | execution_accuracy_pct_antes | execution_accuracy_pct_despues | diferencia_pp |
|---|---|---|---|---|
| Todas las preguntas | 26 | 88.46 | 80.77 | -7.69 |
| Dificultad alta | 14 | 85.71 | 85.71 | 0.0 |
| Pide un orden explícito | 10 | 100.0 | 90.0 | -10.0 |
| 4 o más columnas esperadas | 13 | 92.31 | 92.31 | 0.0 |
| 3 o más tablas en la referencia | 7 | 100.0 | 71.43 | -28.57 |
| Usa funciones de ventana | 8 | 100.0 | 87.5 | -12.5 |

## Limitaciones

- Con 26 preguntas, una pregunta equivale a 3.8 puntos porcentuales y
  los intervalos son amplios; los slices con pocos casos solo indican tendencias.
- La regla de mitigación se eligió a partir de los fallos de prueba; su efecto debe confirmarse en desarrollo
  antes de incorporarla al pipeline.

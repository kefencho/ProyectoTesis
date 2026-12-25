# Análisis de errores y slicing (sección 10)

Resumen generado por `notebooks/07_Analisis_Errores_Slicing_Text_to_SQL.ipynb` a partir de la corrida
`20261224_115735` del notebook 5 (subconjunto `prueba`, condición V2).
Hiperparámetros por modelo: `qwen3.8:27b` con `N_EJEMPLOS = 8`, `THINK = True`, `RONDAS_CORRECCION_V2 = 1`; `gpt-6.2-sol` con `N_EJEMPLOS = 5`, `THINK = True`, `RONDAS_CORRECCION_V2 = 1`. Métrica: Execution Accuracy normalizada.
Intervalos: bootstrap percentil del 95 % con 5000 remuestreos (semilla 2026).

## Slices

Los slices se definen con rasgos de la pregunta y de la SQL de referencia, sin mirar la respuesta del modelo.

| modelo | slice | casos | execution_accuracy_pct | ic95_inferior_pct | ic95_superior_pct | diferencia_vs_resto_pp |
|---|---|---|---|---|---|---|
| gpt-6.2-sol | Todas las preguntas | 70 | 92.86 | 85.71 | 98.57 |  |
| gpt-6.2-sol | Dificultad alta | 32 | 96.88 | 90.62 | 100.0 | 7.4 |
| gpt-6.2-sol | Pide un orden explícito | 18 | 94.44 | 83.33 | 100.0 | 2.14 |
| gpt-6.2-sol | 4 o más columnas esperadas | 17 | 100.0 | 100.0 | 100.0 | 9.43 |
| gpt-6.2-sol | 3 o más tablas en la referencia | 29 | 89.66 | 75.86 | 100.0 | -5.47 |
| gpt-6.2-sol | Usa funciones de ventana | 15 | 100.0 | 100.0 | 100.0 | 9.09 |
| qwen3.8:27b | Todas las preguntas | 70 | 91.43 | 84.29 | 97.14 |  |
| qwen3.8:27b | Dificultad alta | 32 | 84.38 | 71.88 | 96.88 | -12.99 |
| qwen3.8:27b | Pide un orden explícito | 18 | 94.44 | 83.33 | 100.0 | 4.06 |
| qwen3.8:27b | 4 o más columnas esperadas | 17 | 100.0 | 100.0 | 100.0 | 11.32 |
| qwen3.8:27b | 3 o más tablas en la referencia | 29 | 89.66 | 79.22 | 100.0 | -3.03 |
| qwen3.8:27b | Usa funciones de ventana | 15 | 93.33 | 80.0 | 100.0 | 2.42 |

## Causa de los fallos

| modelo | categoria_fallo | fallos | porcentaje_de_fallos |
|---|---|---|---|
| gpt-6.2-sol | valores de columna distintos | 3 | 60.0 |
| gpt-6.2-sol | número de filas distinto | 2 | 40.0 |
| qwen3.8:27b | número de filas distinto | 3 | 50.0 |
| qwen3.8:27b | valores de columna distintos | 3 | 50.0 |

La categoría dominante es **valores de columna distintos**. Evidencia por pregunta:

- **T11** (qwen3.8:27b, alta): multiconjunto: la columna esperada 2 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: margen_promedio_porcentual.
- **T19** (qwen3.8:27b, alta): multiconjunto: la columna esperada 3 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: participacion_nacional, promedio_simple_distrital.
- **T56** (qwen3.8:27b, alta): multiconjunto: la columna esperada 1 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: ninguna.
- **T03** (gpt-6.2-sol, media): multiconjunto: la columna esperada 2 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: organizacion_politica.
- **T19** (gpt-6.2-sol, alta): multiconjunto: la columna esperada 3 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: participacion_nacional, promedio_simple_distrital.
- **T41** (gpt-6.2-sol, media): ordenado: la columna esperada 1 no coincide con ninguna columna obtenida. Columnas de la referencia sin alias equivalente: ninguna.

## Mitigación

Regla aplicada a `qwen3.8:27b` para la categoría **valores de columna distintos**:

> Regla adicional de cálculo: calcula cada porcentaje como 100.0 * parte / total, con el total de la misma base que nombra la pregunta (votos válidos o votos emitidos) y en la granularidad que pide la pregunta; agrega primero al nivel geográfico correcto y redondea solo el valor final.

La Execution Accuracy pasa de 91.4 % a 84.3 % (-7.1 puntos; intervalo bootstrap pareado del 95 %: -15.7 a +1.4). Los fallos de la categoría pasan de 3 a 7. McNemar: 3 preguntas mejoran, 8 empeoran, valor p 0.227.

| slice | casos | execution_accuracy_pct_antes | execution_accuracy_pct_despues | diferencia_pp |
|---|---|---|---|---|
| Todas las preguntas | 70 | 91.43 | 84.29 | -7.14 |
| Dificultad alta | 32 | 84.38 | 84.38 | 0.0 |
| Pide un orden explícito | 18 | 94.44 | 77.78 | -16.66 |
| 4 o más columnas esperadas | 17 | 100.0 | 88.24 | -11.76 |
| 3 o más tablas en la referencia | 29 | 89.66 | 75.86 | -13.8 |
| Usa funciones de ventana | 15 | 93.33 | 93.33 | 0.0 |

## Limitaciones

- Con 70 preguntas, una pregunta equivale a 1.4 puntos porcentuales y
  los intervalos son amplios; los slices con pocos casos solo indican tendencias.
- La regla de mitigación se eligió a partir de los fallos de prueba; su efecto debe confirmarse en desarrollo
  antes de incorporarla al pipeline.

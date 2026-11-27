# Conjunto de evaluación Text-to-SQL

`preguntas_sql_referencia_borrador_v1.csv` conserva 24 casos piloto (6 de desarrollo y 18 de prueba): 11 preguntas de dificultad media y 13 de dificultad alta. Las ocho preguntas que antes eran simples fueron reformuladas para requerir análisis de varios pasos y se actualizaron sus SQL de referencia. No es todavía el conjunto final del experimento.

El informe parcial de tesis establece 100 preguntas finales: 30 básicas, 40 intermedias y 30 complejas. El conjunto final debe incluir entidades esperadas y resultados de referencia, y mantenerse separado de las preguntas de desarrollo para evitar fuga de información.

`validar_preguntas_referencia.sql` y `database/postgresql/validar_preguntas.ps1` permiten volver a ejecutar las consultas del piloto en `tesis_onpe_2026`, en el puerto local 5434.

El notebook de ejecución visible es `notebooks/03_Experimento_Baseline_Variantes_Text_to_SQL.ipynb`. También se puede ejecutar el mismo proceso desde `scripts/run_experiment.py`. Para ambos, completar `.env` a partir de `.env.example` con `PGUSER=postgres`, instalar los paquetes de `requirements.txt` y verificar el acceso a la base. Los resultados del piloto se guardan en `results/experimento/`; no son todavía la evaluación final de 100 preguntas.

El archivo piloto no incluye entidades esperadas en una columna estructurada; por ello la métrica de identificación de entidades no está disponible en estas 24 consultas. Debe incorporarse al conjunto final antes de medir ese criterio.

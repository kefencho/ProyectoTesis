# Conjunto de evaluación Text-to-SQL

`preguntas_sql_referencia_borrador_v1.csv` contiene 50 preguntas de dificultad media y alta: 24 de desarrollo y 26 nuevas de prueba. Los IDs ahora coinciden con el conjunto: `D01`–`D24` para desarrollo y `T01`–`T26` para prueba. La columna `caso_id_original` conserva el identificador previo para relacionarlo con resultados históricos. El conjunto total tiene 23 preguntas medias y 27 altas.

El informe parcial de tesis establece 100 preguntas finales: 30 básicas, 40 intermedias y 30 complejas. El conjunto final debe incluir entidades esperadas y resultados de referencia, y mantenerse separado de las preguntas de desarrollo para evitar fuga de información.

`validar_preguntas_referencia.sql` y `database/postgresql/validar_preguntas.ps1` permiten volver a ejecutar las consultas del piloto en `tesis_onpe_2026`, en el puerto local 5434.

El notebook de ejecución visible es `notebooks/03_Experimento_Baseline_Variantes_Text_to_SQL.ipynb`. También se puede ejecutar el mismo proceso desde `scripts/run_experiment.py`. En el diseño actualizado, B0 conserva su generación directa; V1 incorpora selección del esquema y planificación; V2 añade revisión semántica y permite como máximo una corrección. Las corridas guardadas con el diseño anterior son históricas y hay que volver a ejecutar para medir las nuevas variantes. Para ambos, completar `.env` a partir de `.env.example` con `PGUSER=postgres`, instalar los paquetes de `requirements.txt` y verificar el acceso a la base. Los resultados del piloto se guardan en `results/experimento/`; no son todavía la evaluación final de 100 preguntas.

El notebook `notebooks/04_Busqueda_Hiperparametros_LLM_Text_to_SQL.ipynb` busca la temperatura del LLM usando solo el subconjunto de desarrollo y ofrece búsqueda aleatoria o TPE bayesiana. Para el piloto se recomienda la aleatoria por el tamaño pequeño del conjunto. Tras revisar y congelar la temperatura elegida, se puede registrarla en `.env` como `OPENAI_TEMPERATURE` y ejecutar las tres condiciones con el mismo valor.

El archivo piloto no incluye entidades esperadas en una columna estructurada; por ello la métrica de identificación de entidades no está disponible en estas 24 consultas. Debe incorporarse al conjunto final antes de medir ese criterio.

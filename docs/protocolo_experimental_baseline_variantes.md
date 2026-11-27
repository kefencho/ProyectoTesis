# Protocolo experimental de Baseline y variantes Text-to-SQL

## Propósito

Este protocolo define una comparación controlada para el sistema Text-to-SQL de la tesis: generar consultas sobre los resultados de la elección presidencial de las Elecciones Generales del Perú 2026. El informe parcial propone comparar una generación directa con una arquitectura que interpreta la pregunta, relaciona sus entidades con el esquema, genera SQL, valida la consulta y la corrige cuando sea necesario. La comparación medirá consultas válidas, respuestas correctas y reconocimiento de entidades.

## Diseño de condiciones

| Condición | Configuración | Diferencia que se evalúa |
|---|---|---|
| **B0 — Baseline directo** | Una llamada al modelo recibe la pregunta, el esquema PostgreSQL de `tesis_onpe` y reglas de salida. Devuelve una consulta SQL sin análisis separado ni corrección posterior. No recibe ejemplos. | Representa la generación directa descrita en el informe. |
| **V1 — Arquitectura propuesta** | Analiza la intención y las entidades; relaciona nombres con catálogos y UBIGEO; genera SQL; revisa sintaxis, tablas, columnas y ejecución en modo de solo lectura; corrige errores con un máximo de dos intentos; entrega respuesta y SQL. | Mide la arquitectura completa frente al Baseline. |
| **V2 — Arquitectura sin corrección** | Mantiene el análisis de la pregunta, la vinculación con el esquema y la validación de V1. Si la consulta falla, registra el error y termina sin volver a generarla. | Aísla el aporte de la corrección iterativa. Es opcional si el profesor pide solo una variante. |

La variante principal para contrastar la hipótesis es **V1**. V2 se conserva como ablación para identificar si la corrección aporta mejoras y justifica el costo de llamadas adicionales.

## Controles comunes

- Utilizar la misma versión del modelo, proveedor, base PostgreSQL, esquema, conjunto de preguntas y reglas de seguridad en las tres condiciones.
- Usar `gpt-6.2-sol` en B0, V1 y V2. Registrar el identificador solicitado y el modelo que reporte la API en cada corrida; congelar el identificador y la configuración antes de las 100 preguntas finales. El informe parcial no fijó un modelo; esta selección se adopta para el piloto y deberá quedar justificada en la metodología.
- Mantener constantes los parámetros del proveedor. El ejecutor actual omite temperatura y registra que se utilizó el valor predeterminado de la API; si se decide fijar otro parámetro, se debe aplicar igual a todas las condiciones y documentarlo antes de la evaluación final.
- Dar a las tres condiciones la descripción del mismo esquema y el mismo diccionario semántico necesario para interpretar las columnas. El Baseline lo recibe en una sola instrucción; V1 y V2 lo utilizan durante el análisis y la vinculación.
- No incluir ejemplos de preguntas con SQL en el Baseline ni en las preguntas finales de prueba. Las preguntas de desarrollo pueden usarse para depurar las instrucciones antes de congelar la evaluación.
- Permitir únicamente consultas de lectura sobre `tesis_onpe`. Aplicar usuario de base de datos de solo lectura y un límite de ejecución de 15 segundos.
- En V1, limitar la corrección a dos intentos. La corrección puede usar errores de análisis o ejecución, pero nunca la respuesta SQL de referencia ni el resultado esperado.

## Preguntas y particiones

El informe parcial establece **100 preguntas finales** distribuidas por complejidad: 30 básicas, 40 intermedias y 30 complejas. La tasa de ejecución se calculará sobre esas 100 preguntas. Las preguntas de desarrollo se mantendrán separadas y no se sumarán a la puntuación final.

El archivo conserva las **24 preguntas piloto** originales: 6 de desarrollo y 18 de prueba. Ahora contiene 11 preguntas de dificultad `media` y 13 de dificultad `alta`. Reformulé las 8 preguntas que antes eran simples para que requieran comparaciones, agregaciones o rankings de varios pasos; sus consultas SQL de referencia también se actualizaron. Este piloto no reemplaza las 100 preguntas exigidas por el plan de tesis. La versión final del conjunto debe contener para cada caso: ID, pregunta, complejidad, entidades esperadas, SQL de referencia, resultado esperado y una nota sobre la intención de la consulta.

La distribución por niveles debe cubrir, como mínimo:

- **Básicas:** búsqueda por organización o ámbito, consulta de totales, filtros por ubicación, ordenamientos y límites.
- **Intermedias:** uniones entre resultados y catálogos, agrupaciones, conteos, porcentajes, primeros puestos y agregaciones por provincia o departamento.
- **Complejas:** comparaciones entre niveles geográficos, subconsultas, empates, márgenes electorales, concentración y preguntas que requieran más de una operación analítica.

Una vez congeladas las 100 preguntas, no se modificarán para favorecer una condición. Si se corrige una pregunta o SQL de referencia, el cambio se documentará y se volverán a ejecutar las tres condiciones sobre la misma versión.

## Métricas y criterios de éxito

El informe parcial fija estos umbrales para el sistema propuesto:

- **Exactitud de ejecución general:** al menos 80 % de las 100 preguntas devuelve un resultado equivalente al esperado.
- **Consultas SQL válidas:** al menos 90 % puede analizarse y ejecutarse sin error en la base.
- **Identificación de entidades:** al menos 90 % de las entidades geográficas y organizaciones mencionadas se vincula con el registro correcto.
- **Exactitud en preguntas complejas:** al menos 70 % de las 30 preguntas complejas devuelve el resultado esperado.

Además se informarán, para B0, V1 y V2:

1. validez sintáctica de SQL;
2. tasa de ejecución exitosa;
3. exactitud de ejecución comparada con el resultado de referencia;
4. precisión de identificación de entidades;
5. tiempo de respuesta;
6. cantidad de llamadas y correcciones;
7. costo o tokens, si el proveedor entrega esos datos.

La coincidencia textual exacta de SQL será secundaria: consultas distintas pueden devolver el mismo resultado correcto. La comparación principal será el resultado ejecutado. Se documentará si se compara respetando el orden de filas cuando la pregunta solicita un orden; en los demás casos se compararán como conjuntos de filas.

## Registro de cada corrida

Guardar una fila por pregunta y condición con: ID, complejidad, condición (B0/V1/V2), versión del prompt, modelo y versión, parámetros, respuesta original, SQL generado, SQL válido, ejecución exitosa, equivalencia de resultado, entidades correctas, tiempo, número de llamadas, número de correcciones, tokens/costo y error cuando corresponda.

Las tres condiciones se ejecutarán sobre los mismos 100 casos. Se presentarán las tasas globales y desglosadas por complejidad. Las diferencias entre condiciones se analizarán de forma pareada por pregunta; no se presentarán las preguntas de desarrollo como si fueran parte del conjunto final.

## Plantilla de instrucciones del Baseline

> Eres un asistente que traduce preguntas en español peruano a consultas PostgreSQL. Usa únicamente el esquema `tesis_onpe` y las tablas, vistas y columnas descritas en el esquema proporcionado. Devuelve una sola consulta de lectura (`SELECT` o `WITH ... SELECT`), sin modificar datos. Respeta las relaciones del esquema, trata los UBIGEO como códigos de texto y no uses los identificadores UBIGEO reportados por ONPE como claves geográficas. Devuelve únicamente la consulta SQL. Pregunta: `{pregunta}`

Esta plantilla se congelará junto con el esquema visible antes de evaluar. El modelo recibirá el mismo contenido de esquema en las tres condiciones.

## Plantilla de análisis para V1 y V2

1. **Interpretar:** identificar qué resultado pide la pregunta, el nivel geográfico, las organizaciones, los filtros, el cálculo y el orden solicitado.
2. **Vincular:** asociar las entidades mencionadas con `catalogo_departamento`, `catalogo_provincia`, `catalogo_distrito` o `catalogo_organizacion`; seleccionar tablas y vistas pertinentes.
3. **Generar:** producir una consulta PostgreSQL de solo lectura y explicar internamente qué granularidad tendrá cada resultado.
4. **Validar:** comprobar tablas y columnas, relaciones, agregaciones y tipos de consulta. Ejecutar en modo de solo lectura con límite de tiempo.
5. **Corregir:** solo en V1, ante un error de sintaxis o ejecución, usar el mensaje para ajustar el SQL, hasta dos intentos. No consultar el SQL de referencia.
6. **Responder:** entregar la respuesta en español y el SQL utilizado. Registrar todas las etapas y tiempos.

## Estado y siguiente decisión

La base y el esquema están cargados. Mantengo las 24 preguntas del piloto, reformulo las 8 que eran simples y actualizo sus SQL de referencia. El conjunto activo queda con 13 preguntas altas y 11 medias. Se selecciona `gpt-6.2-sol` para el piloto de implementación; la decisión debe congelarse con la versión que reporte la API antes de ejecutar las 100 preguntas finales. Sigue pendiente completar esas 100 preguntas con sus entidades y resultados esperados. La evaluación final debe correr B0, V1 y V2 sobre exactamente los mismos casos y configuración.

## Ejecución del piloto

La interfaz de ejecución visible está en `notebooks/03_Experimento_Baseline_Variantes_Text_to_SQL.ipynb`. El notebook explica cada etapa y muestra las preguntas, el esquema, las respuestas y las métricas. Los módulos de `src/` contienen la lógica que el notebook reutiliza; `scripts/run_experiment.py` permite ejecutar el mismo piloto desde la terminal.

Por defecto, el notebook usa las 24 preguntas activas (media y alta). Guarda una fila por pregunta/condición en `results/experimento/`, junto con resumen y metadatos. La referencia SQL se ejecuta para formar el resultado esperado; el modelo no recibe esa referencia. La conexión usa el usuario `postgres`; las consultas se ejecutan en transacciones de solo lectura con timeout de 15 segundos. Ejecuta las celdas en orden; la celda que llama al modelo está claramente marcada y puede generar cargos API.

1. Instalar las dependencias actualizadas con `python -m pip install -r requirements.txt`.
2. Copiar `.env.example` a `.env` y completar `OPENAI_API_KEY` y `PGPASSWORD` para el usuario local `postgres`.
3. No se requiere crear un usuario PostgreSQL adicional.
4. Desde la raíz del repositorio, ejecutar `python scripts/run_experiment.py`.

Para correr solo preguntas de prueba del piloto: `python scripts/run_experiment.py --subset prueba`. `--subset desarrollo` corre únicamente los seis casos de desarrollo. No presentar el piloto como resultado final de tesis. Se ejecutan las condiciones en serie; V1 puede realizar como máximo dos correcciones por pregunta.

El archivo piloto de 24 preguntas no contiene una lista estructurada de entidades esperadas; por eso el ejecutor deja vacía esa métrica. Para las 100 preguntas finales se añadirá el campo de entidades esperadas y se calculará su precisión antes de reportar el umbral metodológico de identificación de entidades.

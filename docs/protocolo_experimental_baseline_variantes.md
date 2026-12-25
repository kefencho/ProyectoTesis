# Protocolo experimental de Baseline y variantes Text-to-SQL

## Propósito

Este protocolo define una comparación controlada para el sistema Text-to-SQL de la tesis: generar consultas sobre los resultados de la elección presidencial de las Elecciones Generales del Perú 2026. El informe parcial propone comparar una generación directa con una arquitectura que interpreta la pregunta, relaciona sus entidades con el esquema, genera SQL, valida la consulta y la corrige cuando sea necesario. La comparación medirá consultas válidas, respuestas correctas y reconocimiento de entidades.

## Diseño de condiciones

| Condición | Configuración | Diferencia que se evalúa |
|---|---|---|
| Condición | Recorrido | Diferencia que se evalúa |
|---|---|---|
| **B0 — Baseline directo** | Pregunta + esquema completo y reglas → SQL → validación de solo lectura → ejecución → comparación local | Control de generación directa; su prompt se mantiene sin cambios. |
| **V1 — Selección y planificación** | Pregunta + esquema + diccionario de granularidad/claves → selección de tablas y columnas → plan estructurado → generación con esquema seleccionado → validación y ejecución | Mide el efecto de reducir el contexto y planificar antes de generar. |
| **V2 — Revisión semántica** | Todo V1 → revisión semántica después de ejecutar → ante error técnico o hallazgo, una corrección como máximo → nueva validación y ejecución | Mide si la revisión semántica y una corrección condicional mejoran la equivalencia. |

El revisor semántico no recibe SQL de referencia ni resultado esperado. La equivalencia con la referencia se calcula localmente y solo se usa como métrica. El veredicto del modelo revisor se registra como diagnóstico, no como verdad de referencia.

## Controles comunes

- Utilizar la misma versión del modelo, proveedor, base PostgreSQL, esquema, conjunto de preguntas y reglas de seguridad en las tres condiciones.
- Usar `gpt-6.2-sol` en B0, V1 y V2. Registrar el identificador solicitado y el modelo que reporte la API en cada corrida; congelar el identificador y la configuración antes de correr las 70 preguntas de prueba. El informe parcial no fijó un modelo; esta selección se adopta para el piloto y deberá quedar justificada en la metodología.
- Mantener constantes entre B0, V1 y V2 los parámetros del proveedor seleccionados en el ajuste: `OPENAI_REASONING_EFFORT` y `OPENAI_MAX_OUTPUT_TOKENS`. El ejecutor registra ambos valores (o indica que se usó el predeterminado de la API) para que la comparación sea reproducible.
- Dar a las tres condiciones la descripción del mismo esquema y el mismo diccionario semántico necesario para interpretar las columnas. El Baseline lo recibe en una sola instrucción; V1 y V2 lo utilizan durante el análisis y la vinculación.
- No incluir ejemplos de preguntas con SQL en el Baseline ni en las preguntas finales de prueba. Las preguntas de desarrollo pueden usarse para depurar las instrucciones antes de congelar la evaluación.
- Permitir únicamente consultas de lectura sobre `tesis_onpe`. Aplicar usuario de base de datos de solo lectura y un límite de ejecución de 15 segundos.
- Mantener B0 sin análisis separado ni reparación. V1 no corrige; V2 permite una sola corrección técnica o semántica. Ningún prompt recibe la SQL de referencia ni el resultado esperado.

## Preguntas y particiones

El conjunto tiene **100 preguntas** en dos niveles de complejidad: 51 intermedias y 49 complejas. Las tasas finales se calculan sobre las 70 preguntas de prueba. Las 30 de desarrollo sirven para calibrar los hiperparámetros y como ejemplos *few-shot*, y no cuentan en la puntuación final.

El archivo activo, `data/evaluation/preguntas_sql_referencia_particion_V1.csv`, contiene **100 preguntas de referencia**: 30 de desarrollo y 70 de prueba. En la columna `dificultad`, `media` es el nivel intermedio y `alta` es el complejo. En prueba hay 38 intermedias y 32 complejas. Los IDs están alineados con el conjunto (`D01`–`D30` y `T01`–`T70`); `caso_id_original` guarda el ID de cada fila en `preguntas_sql_referencia_V1.csv`. En las corridas de 50 preguntas esos IDs corresponden a otras preguntas, por eso no se comparan con las de este archivo. La versión final debe incluir para cada caso: ID, pregunta, complejidad, entidades esperadas, SQL de referencia, resultado esperado y nota sobre la intención de la consulta.

Los niveles se definen así:

- **Intermedias:** filtros por ámbito geográfico u organización política, ordenamientos, uniones con catálogos, agrupaciones, conteos, porcentajes y primeros puestos.
- **Complejas:** subconsultas, comparaciones entre niveles geográficos, márgenes electorales, medidas de concentración o más de una operación analítica.

Una vez congeladas las 100 preguntas, no se modificarán para favorecer una condición. Si se corrige una pregunta o SQL de referencia, el cambio se documentará y se volverán a ejecutar las tres condiciones sobre la misma versión.

## Métricas y criterios de éxito

El informe parcial fija estos umbrales para el sistema propuesto:

- **Exactitud de ejecución general:** al menos 80 % de las 70 preguntas de prueba devuelve un resultado equivalente al esperado.
- **Consultas SQL válidas:** al menos 90 % puede analizarse y ejecutarse sin error en la base.
- **Identificación de entidades:** en al menos 90 % de las preguntas que nombran entidades, la SQL filtra todas las entidades esperadas (distritos, provincias, departamentos, organizaciones y candidatos).
- **Exactitud en preguntas complejas:** al menos 70 % de las 32 preguntas complejas de prueba devuelve el resultado esperado.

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

Las tres condiciones se ejecutarán sobre las mismas 70 preguntas de prueba. Se presentarán las tasas globales y desglosadas por complejidad. Las diferencias entre condiciones se analizarán de forma pareada por pregunta; no se presentarán las preguntas de desarrollo como si fueran parte del conjunto final.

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

La base y el esquema están cargados. El conjunto activo tiene 100 casos: 30 de desarrollo y 70 de prueba. El total contiene 49 preguntas altas y 51 medias. El modelo configurado es `gpt-6.2-sol`; antes de la evaluación final se debe congelar su identificador y configuración. Las entidades esperadas de cada pregunta están en la columna `entidades_esperadas`.

## Ejecución del piloto

La interfaz de ejecución visible está en `notebooks/05_Experimento_Baseline_Variantes_Text_to_SQL.ipynb`. En la versión actual B0 se conserva; V1 selecciona esquema y planifica; V2 añade revisión semántica y hasta una corrección condicional. Las tablas históricas del notebook corresponden a la configuración previa y no son resultados de esta nueva definición. Los módulos de `src/` contienen la lógica que el notebook reutiliza; `scripts/run_experiment.py` permite ejecutar el mismo piloto desde la terminal.

Por defecto, el notebook usa las 70 preguntas de prueba; con `SUBSET = "all"` usa las 100 (todas medias o altas). Guarda una fila por pregunta/condición en `results/experimento/`, junto con resumen y metadatos. La referencia SQL se ejecuta para formar el resultado esperado; el modelo no recibe esa referencia. La conexión usa el usuario `postgres`; las consultas se ejecutan en transacciones de solo lectura con timeout de 15 segundos. Ejecuta las celdas en orden; la celda que llama al modelo está claramente marcada y puede generar cargos API.

1. Instalar las dependencias actualizadas con `python -m pip install -r requirements.txt`.
2. Copiar `.env.example` a `.env` y completar `OPENAI_API_KEY` y `PGPASSWORD` para el usuario local `postgres`.
3. No se requiere crear un usuario PostgreSQL adicional.
4. Desde la raíz del repositorio, ejecutar `python scripts/run_experiment.py`.

Para correr solo preguntas de prueba del piloto: `python scripts/run_experiment.py --subset prueba`. `--subset desarrollo` corre los 30 casos de ajuste; `--subset prueba` corre las 70 preguntas reservadas. Se ejecutan las condiciones en serie. Con las 70 preguntas de prueba se esperan 420 llamadas base por modelo (B0: 70, V1: 140, V2: 210), más hasta 140 llamadas adicionales si todas las preguntas V2 requieren una corrección semántica y segunda revisión.

El ejecutor compara las entidades esperadas con los filtros de la SQL generada y guarda, por pregunta, cuántas identificó. El resumen informa el porcentaje de preguntas con todas sus entidades identificadas, calculado sobre las que nombran alguna.

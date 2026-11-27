# Modelo relacional propuesto para PostgreSQL

## Propósito y alcance

Este diseño organiza las tablas exportadas por Feature Engineering para construir después la base que usará el experimento Text-to-SQL. Define las entidades, relaciones, claves y separación entre datos de consulta y archivos de auditoría. **Este documento no crea la base ni ejecuta instrucciones SQL.**

Las tablas se basan en los archivos actualmente disponibles en `results/feature_engineering`. La ejecución reportó 25 departamentos, 196 provincias, 1,892 distritos, 68,112 filas de votos distritales, 1,892 totales distritales y 36 organizaciones en los resultados nacionales.

## Organización propuesta

Usar tres esquemas de PostgreSQL para que el sistema experimental consulte una estructura clara:

- `staging_fe`: copia fiel de las exportaciones CSV de Feature Engineering. Sirve para conservar trazabilidad y repetir las cargas.
- `tesis_onpe`: tablas relacionadas que se expondrán al modelo Text-to-SQL, además de vistas para consultas por provincia, departamento y geografía.
- `auditoria`: conciliaciones, validaciones, diccionario de datos y registros técnicos. No se incluirá en el contexto del modelo durante el experimento, salvo cuando una pregunta trate expresamente sobre calidad de datos.

## Tablas del núcleo de consulta

| Tabla | Granularidad | Clave primaria propuesta | Relaciones y uso |
|---|---|---|---|
| `catalogo_departamento` | Una fila por departamento | `ubigeo_departamento` | Referencia territorial de nivel superior. |
| `catalogo_provincia` | Una fila por provincia | `ubigeo_provincia` | `ubigeo_departamento` referencia a `catalogo_departamento`. |
| `catalogo_distrito` | Una fila por distrito | `ubigeo_distrito` | `ubigeo_provincia` referencia a `catalogo_provincia`. |
| `catalogo_organizacion` | Una fila por organización política | `codigo_organizacion` | Se deriva de los códigos, nombres y candidatos de `votos_nacional`; el archivo contiene 36 códigos y no mostró códigos con nombres o candidatos contradictorios. |
| `votos_distrito` | Una fila por distrito y organización | (`ubigeo_distrito`, `codigo_organizacion`) | Votos y variables derivadas; referencia al distrito y a la organización política. |
| `totales_distrito` | Una fila por distrito | `ubigeo_distrito` | Totales, actas y participación del distrito; referencia a `catalogo_distrito`. |
| `votos_nacional` | Una fila por organización en Perú | `codigo_organizacion` | Resultado nacional; referencia a `catalogo_organizacion`. No lleva UBIGEO. |
| `totales_nacional` | Una fila para el ámbito Perú | `ambito` con valor fijo `PERU` | Totales nacionales. No lleva UBIGEO ni se relaciona a un distrito. |

La clave compuesta de `votos_distrito` está respaldada por los datos revisados: no hay pares repetidos de distrito y organización, ni valores nulos en esas claves.

## Vistas derivadas

Estas salidas ya existen como CSV del Feature Engineering. En la base de consulta conviene ofrecerlas como vistas calculadas desde `votos_distrito`, para evitar almacenar una segunda copia de los mismos votos:

- `catalogo_geografia`: une los tres catálogos y presenta distrito, provincia y departamento en una sola fila por distrito.
- `votos_provincia`: suma los votos distritales por provincia y organización, y calcula puesto y organización más votada.
- `votos_departamento`: suma los votos distritales por departamento y organización, y calcula puesto y organización más votada.
- `distritos_ganados_por_departamento`: cuenta los distritos ganados por organización en cada departamento.

En las preguntas de evaluación se distinguirá entre votos publicados por ONPE y agregaciones calculadas desde los distritos. La conciliación permite comprobar que ambos coincidan.

## Diagrama de relaciones

```mermaid
erDiagram
    CATALOGO_DEPARTAMENTO ||--o{ CATALOGO_PROVINCIA : contiene
    CATALOGO_PROVINCIA ||--o{ CATALOGO_DISTRITO : contiene
    CATALOGO_DISTRITO ||--o{ VOTOS_DISTRITO : registra
    CATALOGO_ORGANIZACION ||--o{ VOTOS_DISTRITO : participa
    CATALOGO_DISTRITO ||--|| TOTALES_DISTRITO : resume
    CATALOGO_ORGANIZACION ||--o| VOTOS_NACIONAL : participa
    TOTALES_NACIONAL {
        text ambito PK
        bigint total_votos_validos
        bigint total_votos_emitidos
    }
```

`catalogo_geografia`, `votos_provincia`, `votos_departamento` y `distritos_ganados_por_departamento` serán vistas derivadas y por eso no aparecen como entidades independientes en el diagrama.

## Tipos y reglas de integridad

- **UBIGEO:** usar `VARCHAR(6)`, nunca un tipo numérico. Así se conservan códigos con cero inicial, como `010101`.
- **Jerarquía:** `catalogo_provincia.ubigeo_departamento` y `catalogo_distrito.ubigeo_provincia` tendrán claves foráneas. La relación distrito–departamento se obtiene por la provincia.
- **Organización:** `codigo_organizacion` será entero y clave primaria de `catalogo_organizacion`.
- **Votos y actas:** usar `BIGINT` para cantidades; porcentajes, por ejemplo `NUMERIC(7,3)`; indicadores de ganador, tipo `BOOLEAN`.
- **Actas:** conservar la definición ya acordada: `actasContabilizadas` representa el porcentaje y `contabilizadas` la cantidad absoluta.
- **Ámbito Perú:** representar el ámbito con la etiqueta `PERU`; sus columnas UBIGEO son nulas. Los valores de identificadores de ubicación devueltos por ONPE se conservan solo en staging/auditoría y no se usan como claves geográficas.
- **Fecha ONPE:** mantener el valor original en milisegundos en staging y convertirlo a `TIMESTAMPTZ` en la tabla de consulta.

## Exportaciones que se conservan para trazabilidad

Las exportaciones `votos_territorial_fuente.csv` y `totales_territoriales_fuente.csv` preservan registros de departamento, provincia y distrito junto con las rutas e identificadores reportados por ONPE. Se cargarán a `staging_fe` o `auditoria`; no se ofrecerán por defecto al Text-to-SQL para no mezclar niveles ni inducir el uso de UBIGEO fuente incorrectos.

También se conservarán allí `conciliacion_votos_x_niveles`, `validaciones`, `diccionario_datos` y `feature_engineering_metadata.json`.

## Correspondencia entre exportaciones y núcleo

- `catalogo_departamento.csv`, `catalogo_provincia.csv` y `catalogo_distrito.csv` alimentan los catálogos geográficos.
- `votos_nacional.csv` aporta tanto el catálogo de organizaciones como el resultado nacional.
- `votos_distrito.csv` alimenta `votos_distrito`; al cargarlo, nombres de distrito, provincia, departamento, organización y candidato se obtienen por relaciones a catálogos cuando corresponda.
- `totales_distrito.csv` alimenta `totales_distrito` después de separar los identificadores fuente de las claves derivadas de las carpetas.
- `totales_nacional.csv` alimenta `totales_nacional`, conservando nulos los UBIGEO modelados.
- Las exportaciones agregadas de provincia, departamento y conteo de distritos ganados se usarán para contrastar las vistas y validar resultados.

## Alcance del siguiente paso

El paso 3 será implementar este modelo en PostgreSQL: crear la base y los esquemas, cargar los CSV a staging, crear las tablas y vistas de `tesis_onpe`, y comprobar claves, relaciones y conciliaciones. La ejecución de ese paso se hará cuando se confirme el nombre de la base y el modo de conexión local que se usará.

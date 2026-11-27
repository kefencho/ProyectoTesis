\set ON_ERROR_STOP on
SELECT format('CREATE DATABASE %I WITH ENCODING ''UTF8'' TEMPLATE template0', 'tesis_onpe_2026')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'tesis_onpe_2026')
\gexec
\connect tesis_onpe_2026
DO $$ BEGIN IF EXISTS (SELECT 1 FROM information_schema.schemata WHERE schema_name = 'tesis_onpe') THEN RAISE EXCEPTION 'La base tesis_onpe_2026 ya fue inicializada; no se sobrescriben tablas existentes.'; END IF; END $$;
BEGIN;
SET LOCAL TIME ZONE 'America/Lima';
CREATE SCHEMA staging_fe;
CREATE SCHEMA tesis_onpe;
CREATE SCHEMA auditoria;
CREATE TABLE staging_fe."catalogo_departamento" ("ubigeo" TEXT, "departamento_nombre" TEXT, "ubigeo_departamento" TEXT);
\copy staging_fe."catalogo_departamento" ("ubigeo", "departamento_nombre", "ubigeo_departamento") FROM 'results/feature_engineering/catalogo_departamento.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."catalogo_distrito" ("ubigeo" TEXT, "distrito_nombre" TEXT, "ubigeo_distrito" TEXT, "ubigeo_provincia" TEXT, "ubigeo_departamento" TEXT);
\copy staging_fe."catalogo_distrito" ("ubigeo", "distrito_nombre", "ubigeo_distrito", "ubigeo_provincia", "ubigeo_departamento") FROM 'results/feature_engineering/catalogo_distrito.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."catalogo_geografia" ("ubigeo_distrito" TEXT, "distrito_nombre" TEXT, "ubigeo_provincia" TEXT, "ubigeo_departamento" TEXT, "provincia_nombre" TEXT, "departamento_nombre" TEXT);
\copy staging_fe."catalogo_geografia" ("ubigeo_distrito", "distrito_nombre", "ubigeo_provincia", "ubigeo_departamento", "provincia_nombre", "departamento_nombre") FROM 'results/feature_engineering/catalogo_geografia.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."catalogo_provincia" ("ubigeo" TEXT, "provincia_nombre" TEXT, "ubigeo_provincia" TEXT, "ubigeo_departamento" TEXT);
\copy staging_fe."catalogo_provincia" ("ubigeo", "provincia_nombre", "ubigeo_provincia", "ubigeo_departamento") FROM 'results/feature_engineering/catalogo_provincia.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."conciliacion_votos_x_niveles" ("ubigeo_distrito" TEXT, "total_votos_validos_onpe" TEXT, "suma_votos_desde_distritos" TEXT, "nivel_territorial" TEXT, "diferencia" TEXT, "coincide" TEXT, "ubigeo_provincia" TEXT, "ubigeo_departamento" TEXT);
\copy staging_fe."conciliacion_votos_x_niveles" ("ubigeo_distrito", "total_votos_validos_onpe", "suma_votos_desde_distritos", "nivel_territorial", "diferencia", "coincide", "ubigeo_provincia", "ubigeo_departamento") FROM 'results/feature_engineering/conciliacion_votos_x_niveles.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."diccionario_datos" ("tabla" TEXT, "granularidad" TEXT, "clave_logica" TEXT);
\copy staging_fe."diccionario_datos" ("tabla", "granularidad", "clave_logica") FROM 'results/feature_engineering/diccionario_datos.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."distritos_ganados_por_departamento" ("ubigeo_departamento" TEXT, "departamento_nombre" TEXT, "codigo_organizacion" TEXT, "organizacion_politica" TEXT, "distritos_ganados" TEXT);
\copy staging_fe."distritos_ganados_por_departamento" ("ubigeo_departamento", "departamento_nombre", "codigo_organizacion", "organizacion_politica", "distritos_ganados") FROM 'results/feature_engineering/distritos_ganados_por_departamento.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."totales_distrito" ("source_dir" TEXT, "ubigeo_distrito" TEXT, "ubigeo_provincia" TEXT, "ubigeo_departamento" TEXT, "total_votos_validos_distrito" TEXT, "total_votos_emitidos" TEXT, "ubigeo_distrito_fuente" TEXT, "ubigeo_provincia_fuente" TEXT, "ubigeo_departamento_fuente" TEXT, "ubigeo_distrito_fuente_coincide_ruta" TEXT, "porcentaje_actas_contabilizadas" TEXT, "actas_contabilizadas" TEXT, "total_actas" TEXT, "porcentaje_participacion_ciudadana" TEXT, "porcentaje_votos_validos_fuente" TEXT, "porcentaje_votos_emitidos_fuente" TEXT, "fecha_actualizacion_epoch_ms" TEXT, "distrito_nombre" TEXT, "provincia_nombre" TEXT, "departamento_nombre" TEXT, "hhi_concentracion_votos" TEXT, "cuota_votos_top2" TEXT, "organizaciones_con_votos" TEXT, "numero_efectivo_organizaciones" TEXT, "porcentaje_votos_validos_calculado" TEXT, "porcentaje_votos_no_validos_calculado" TEXT);
\copy staging_fe."totales_distrito" ("source_dir", "ubigeo_distrito", "ubigeo_provincia", "ubigeo_departamento", "total_votos_validos_distrito", "total_votos_emitidos", "ubigeo_distrito_fuente", "ubigeo_provincia_fuente", "ubigeo_departamento_fuente", "ubigeo_distrito_fuente_coincide_ruta", "porcentaje_actas_contabilizadas", "actas_contabilizadas", "total_actas", "porcentaje_participacion_ciudadana", "porcentaje_votos_validos_fuente", "porcentaje_votos_emitidos_fuente", "fecha_actualizacion_epoch_ms", "distrito_nombre", "provincia_nombre", "departamento_nombre", "hhi_concentracion_votos", "cuota_votos_top2", "organizaciones_con_votos", "numero_efectivo_organizaciones", "porcentaje_votos_validos_calculado", "porcentaje_votos_no_validos_calculado") FROM 'results/feature_engineering/totales_distrito.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."totales_nacional" ("nivel_territorial" TEXT, "ubigeo_departamento" TEXT, "ubigeo_provincia" TEXT, "ubigeo_distrito" TEXT, "id_ubigeo_departamento_reportado_fuente" TEXT, "id_ubigeo_provincia_reportado_fuente" TEXT, "id_ubigeo_distrito_reportado_fuente" TEXT, "id_ubigeo_distrito_electoral_reportado_fuente" TEXT, "total_votos_validos" TEXT, "total_votos_emitidos" TEXT, "porcentaje_actas_contabilizadas" TEXT, "actas_contabilizadas" TEXT, "total_actas" TEXT, "porcentaje_participacion_ciudadana" TEXT);
\copy staging_fe."totales_nacional" ("nivel_territorial", "ubigeo_departamento", "ubigeo_provincia", "ubigeo_distrito", "id_ubigeo_departamento_reportado_fuente", "id_ubigeo_provincia_reportado_fuente", "id_ubigeo_distrito_reportado_fuente", "id_ubigeo_distrito_electoral_reportado_fuente", "total_votos_validos", "total_votos_emitidos", "porcentaje_actas_contabilizadas", "actas_contabilizadas", "total_actas", "porcentaje_participacion_ciudadana") FROM 'results/feature_engineering/totales_nacional.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."totales_territoriales_fuente" ("source_dir" TEXT, "ubigeo_distrito_fuente" TEXT, "ubigeo_provincia_fuente" TEXT, "ubigeo_departamento_fuente" TEXT, "total_votos_validos_distrito" TEXT, "total_votos_emitidos" TEXT, "source_file" TEXT, "nivel_territorial" TEXT, "ubigeo_departamento" TEXT, "ubigeo_provincia" TEXT, "ubigeo_distrito" TEXT, "ubigeo_distrito_fuente_coincide_ruta" TEXT, "porcentaje_actas_contabilizadas" TEXT, "actas_contabilizadas" TEXT, "total_actas" TEXT, "porcentaje_participacion_ciudadana" TEXT, "porcentaje_votos_validos_fuente" TEXT, "porcentaje_votos_emitidos_fuente" TEXT, "fecha_actualizacion_epoch_ms" TEXT);
\copy staging_fe."totales_territoriales_fuente" ("source_dir", "ubigeo_distrito_fuente", "ubigeo_provincia_fuente", "ubigeo_departamento_fuente", "total_votos_validos_distrito", "total_votos_emitidos", "source_file", "nivel_territorial", "ubigeo_departamento", "ubigeo_provincia", "ubigeo_distrito", "ubigeo_distrito_fuente_coincide_ruta", "porcentaje_actas_contabilizadas", "actas_contabilizadas", "total_actas", "porcentaje_participacion_ciudadana", "porcentaje_votos_validos_fuente", "porcentaje_votos_emitidos_fuente", "fecha_actualizacion_epoch_ms") FROM 'results/feature_engineering/totales_territoriales_fuente.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."validaciones" ("validacion" TEXT, "resultado" TEXT, "detalle" TEXT);
\copy staging_fe."validaciones" ("validacion", "resultado", "detalle") FROM 'results/feature_engineering/validaciones.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."votos_departamento" ("ubigeo_departamento" TEXT, "departamento_nombre" TEXT, "codigo_organizacion" TEXT, "organizacion_politica" TEXT, "votos_validos" TEXT, "ranking_votos_nivel" TEXT, "es_ganador_nivel" TEXT);
\copy staging_fe."votos_departamento" ("ubigeo_departamento", "departamento_nombre", "codigo_organizacion", "organizacion_politica", "votos_validos", "ranking_votos_nivel", "es_ganador_nivel") FROM 'results/feature_engineering/votos_departamento.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."votos_distrito" ("source_dir" TEXT, "source_file" TEXT, "nivel_territorial" TEXT, "codigo_organizacion" TEXT, "organizacion_politica" TEXT, "candidato" TEXT, "votos_validos" TEXT, "ubigeo_distrito" TEXT, "ubigeo_provincia" TEXT, "ubigeo_departamento" TEXT, "total_votos_validos_distrito" TEXT, "total_votos_emitidos" TEXT, "distrito_nombre" TEXT, "provincia_nombre" TEXT, "departamento_nombre" TEXT, "porcentaje_votos_validos" TEXT, "ranking_votos" TEXT, "es_ganador_distrital" TEXT, "votos_primer_lugar" TEXT, "votos_segundo_lugar" TEXT, "margen_votos_primero_segundo" TEXT, "margen_porcentual_primero_segundo" TEXT, "cuota_votos" TEXT);
\copy staging_fe."votos_distrito" ("source_dir", "source_file", "nivel_territorial", "codigo_organizacion", "organizacion_politica", "candidato", "votos_validos", "ubigeo_distrito", "ubigeo_provincia", "ubigeo_departamento", "total_votos_validos_distrito", "total_votos_emitidos", "distrito_nombre", "provincia_nombre", "departamento_nombre", "porcentaje_votos_validos", "ranking_votos", "es_ganador_distrital", "votos_primer_lugar", "votos_segundo_lugar", "margen_votos_primero_segundo", "margen_porcentual_primero_segundo", "cuota_votos") FROM 'results/feature_engineering/votos_distrito.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."votos_nacional" ("codigo_organizacion" TEXT, "organizacion_politica" TEXT, "candidato" TEXT, "votos_validos" TEXT, "nivel_territorial" TEXT, "ubigeo_departamento" TEXT, "ubigeo_provincia" TEXT, "ubigeo_distrito" TEXT);
\copy staging_fe."votos_nacional" ("codigo_organizacion", "organizacion_politica", "candidato", "votos_validos", "nivel_territorial", "ubigeo_departamento", "ubigeo_provincia", "ubigeo_distrito") FROM 'results/feature_engineering/votos_nacional.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."votos_provincia" ("ubigeo_provincia" TEXT, "provincia_nombre" TEXT, "codigo_organizacion" TEXT, "organizacion_politica" TEXT, "votos_validos" TEXT, "ranking_votos_nivel" TEXT, "es_ganador_nivel" TEXT);
\copy staging_fe."votos_provincia" ("ubigeo_provincia", "provincia_nombre", "codigo_organizacion", "organizacion_politica", "votos_validos", "ranking_votos_nivel", "es_ganador_nivel") FROM 'results/feature_engineering/votos_provincia.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE staging_fe."votos_territorial_fuente" ("source_dir" TEXT, "source_file" TEXT, "nivel_territorial" TEXT, "ubigeo_departamento" TEXT, "ubigeo_provincia" TEXT, "ubigeo_distrito" TEXT, "codigo_organizacion" TEXT, "organizacion_politica" TEXT, "candidato" TEXT, "votos_validos" TEXT);
\copy staging_fe."votos_territorial_fuente" ("source_dir", "source_file", "nivel_territorial", "ubigeo_departamento", "ubigeo_provincia", "ubigeo_distrito", "codigo_organizacion", "organizacion_politica", "candidato", "votos_validos") FROM 'results/feature_engineering/votos_territorial_fuente.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

CREATE TABLE tesis_onpe.catalogo_departamento (
    ubigeo_departamento VARCHAR(6) PRIMARY KEY CHECK (ubigeo_departamento ~ '^[0-9]{6}$'),
    departamento_nombre TEXT NOT NULL
);
INSERT INTO tesis_onpe.catalogo_departamento
SELECT ubigeo_departamento, departamento_nombre
FROM staging_fe.catalogo_departamento;
CREATE TABLE tesis_onpe.catalogo_provincia (
    ubigeo_provincia VARCHAR(6) PRIMARY KEY CHECK (ubigeo_provincia ~ '^[0-9]{6}$'),
    ubigeo_departamento VARCHAR(6) NOT NULL REFERENCES tesis_onpe.catalogo_departamento,
    provincia_nombre TEXT NOT NULL
);
INSERT INTO tesis_onpe.catalogo_provincia
SELECT ubigeo_provincia, ubigeo_departamento, provincia_nombre
FROM staging_fe.catalogo_provincia;
CREATE TABLE tesis_onpe.catalogo_distrito (
    ubigeo_distrito VARCHAR(6) PRIMARY KEY CHECK (ubigeo_distrito ~ '^[0-9]{6}$'),
    ubigeo_provincia VARCHAR(6) NOT NULL REFERENCES tesis_onpe.catalogo_provincia,
    distrito_nombre TEXT NOT NULL
);
INSERT INTO tesis_onpe.catalogo_distrito
SELECT ubigeo_distrito, ubigeo_provincia, distrito_nombre
FROM staging_fe.catalogo_distrito;
CREATE TABLE tesis_onpe.catalogo_organizacion (
    codigo_organizacion INTEGER PRIMARY KEY,
    organizacion_politica TEXT NOT NULL,
    candidato TEXT NOT NULL
);
INSERT INTO tesis_onpe.catalogo_organizacion
SELECT DISTINCT codigo_organizacion::INTEGER, organizacion_politica, candidato
FROM staging_fe.votos_nacional;
CREATE TABLE tesis_onpe.votos_distrito (
    ubigeo_distrito VARCHAR(6) NOT NULL REFERENCES tesis_onpe.catalogo_distrito,
    codigo_organizacion INTEGER NOT NULL REFERENCES tesis_onpe.catalogo_organizacion,
    votos_validos BIGINT NOT NULL CHECK (votos_validos >= 0),
    porcentaje_votos_validos NUMERIC(10,6),
    ranking_votos INTEGER,
    es_ganador_distrital BOOLEAN NOT NULL,
    votos_primer_lugar BIGINT,
    votos_segundo_lugar BIGINT,
    margen_votos_primero_segundo BIGINT,
    margen_porcentual_primero_segundo NUMERIC(10,6),
    cuota_votos NUMERIC(14,12),
    PRIMARY KEY (ubigeo_distrito, codigo_organizacion)
);
INSERT INTO tesis_onpe.votos_distrito
SELECT ubigeo_distrito, codigo_organizacion::INTEGER, votos_validos::BIGINT,
       NULLIF(porcentaje_votos_validos, '')::NUMERIC,
       NULLIF(ranking_votos, '')::NUMERIC::INTEGER,
       es_ganador_distrital::BOOLEAN,
       NULLIF(votos_primer_lugar, '')::BIGINT,
       NULLIF(votos_segundo_lugar, '')::BIGINT,
       NULLIF(margen_votos_primero_segundo, '')::BIGINT,
       NULLIF(margen_porcentual_primero_segundo, '')::NUMERIC,
       NULLIF(cuota_votos, '')::NUMERIC
FROM staging_fe.votos_distrito;
CREATE TABLE tesis_onpe.totales_distrito (
    ubigeo_distrito VARCHAR(6) PRIMARY KEY REFERENCES tesis_onpe.catalogo_distrito,
    total_votos_validos_distrito BIGINT,
    total_votos_emitidos BIGINT,
    porcentaje_actas_contabilizadas NUMERIC(10,6),
    actas_contabilizadas BIGINT,
    total_actas BIGINT,
    porcentaje_participacion_ciudadana NUMERIC(10,6),
    porcentaje_votos_validos_fuente NUMERIC(10,6),
    porcentaje_votos_emitidos_fuente NUMERIC(10,6),
    fecha_actualizacion_epoch_ms BIGINT,
    hhi_concentracion_votos NUMERIC(14,12),
    cuota_votos_top2 NUMERIC(14,12),
    organizaciones_con_votos INTEGER,
    numero_efectivo_organizaciones NUMERIC(14,6),
    porcentaje_votos_validos_calculado NUMERIC(10,6),
    porcentaje_votos_no_validos_calculado NUMERIC(10,6)
);
INSERT INTO tesis_onpe.totales_distrito
SELECT ubigeo_distrito,
       NULLIF(total_votos_validos_distrito, '')::BIGINT,
       NULLIF(total_votos_emitidos, '')::BIGINT,
       NULLIF(porcentaje_actas_contabilizadas, '')::NUMERIC,
       NULLIF(actas_contabilizadas, '')::BIGINT,
       NULLIF(total_actas, '')::BIGINT,
       NULLIF(porcentaje_participacion_ciudadana, '')::NUMERIC,
       NULLIF(porcentaje_votos_validos_fuente, '')::NUMERIC,
       NULLIF(porcentaje_votos_emitidos_fuente, '')::NUMERIC,
       NULLIF(fecha_actualizacion_epoch_ms, '')::BIGINT,
       NULLIF(hhi_concentracion_votos, '')::NUMERIC,
       NULLIF(cuota_votos_top2, '')::NUMERIC,
       NULLIF(organizaciones_con_votos, '')::INTEGER,
       NULLIF(numero_efectivo_organizaciones, '')::NUMERIC,
       NULLIF(porcentaje_votos_validos_calculado, '')::NUMERIC,
       NULLIF(porcentaje_votos_no_validos_calculado, '')::NUMERIC
FROM staging_fe.totales_distrito;
CREATE TABLE tesis_onpe.votos_nacional (
    codigo_organizacion INTEGER PRIMARY KEY REFERENCES tesis_onpe.catalogo_organizacion,
    votos_validos BIGINT NOT NULL CHECK (votos_validos >= 0)
);
INSERT INTO tesis_onpe.votos_nacional
SELECT codigo_organizacion::INTEGER, votos_validos::BIGINT
FROM staging_fe.votos_nacional;
CREATE TABLE tesis_onpe.totales_nacional (
    ambito VARCHAR(10) PRIMARY KEY CHECK (ambito = 'PERU'),
    total_votos_validos BIGINT,
    total_votos_emitidos BIGINT,
    porcentaje_actas_contabilizadas NUMERIC(10,6),
    actas_contabilizadas BIGINT,
    total_actas BIGINT,
    porcentaje_participacion_ciudadana NUMERIC(10,6)
);
INSERT INTO tesis_onpe.totales_nacional
SELECT 'PERU', total_votos_validos::BIGINT, total_votos_emitidos::BIGINT,
       porcentaje_actas_contabilizadas::NUMERIC, actas_contabilizadas::BIGINT,
       total_actas::BIGINT, porcentaje_participacion_ciudadana::NUMERIC
FROM staging_fe.totales_nacional;
CREATE VIEW tesis_onpe.catalogo_geografia AS
SELECT d.ubigeo_distrito, d.distrito_nombre,
       p.ubigeo_provincia, p.provincia_nombre,
       dep.ubigeo_departamento, dep.departamento_nombre
FROM tesis_onpe.catalogo_distrito d
JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia)
JOIN tesis_onpe.catalogo_departamento dep USING (ubigeo_departamento);
CREATE VIEW tesis_onpe.votos_provincia AS
WITH sumas AS (
    SELECT p.ubigeo_provincia, p.provincia_nombre, v.codigo_organizacion,
           o.organizacion_politica, SUM(v.votos_validos)::BIGINT AS votos_validos
    FROM tesis_onpe.votos_distrito v
    JOIN tesis_onpe.catalogo_distrito d USING (ubigeo_distrito)
    JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia)
    JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion)
    GROUP BY p.ubigeo_provincia, p.provincia_nombre, v.codigo_organizacion, o.organizacion_politica
), clasificacion AS (
    SELECT *, DENSE_RANK() OVER (PARTITION BY ubigeo_provincia ORDER BY votos_validos DESC) AS ranking_votos_nivel,
           MAX(votos_validos) OVER (PARTITION BY ubigeo_provincia) AS max_votos
    FROM sumas
)
SELECT ubigeo_provincia, provincia_nombre, codigo_organizacion, organizacion_politica,
       votos_validos, ranking_votos_nivel, (votos_validos = max_votos) AS es_ganador_nivel
FROM clasificacion;
CREATE VIEW tesis_onpe.votos_departamento AS
WITH sumas AS (
    SELECT dep.ubigeo_departamento, dep.departamento_nombre, v.codigo_organizacion,
           o.organizacion_politica, SUM(v.votos_validos)::BIGINT AS votos_validos
    FROM tesis_onpe.votos_distrito v
    JOIN tesis_onpe.catalogo_distrito d USING (ubigeo_distrito)
    JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia)
    JOIN tesis_onpe.catalogo_departamento dep USING (ubigeo_departamento)
    JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion)
    GROUP BY dep.ubigeo_departamento, dep.departamento_nombre, v.codigo_organizacion, o.organizacion_politica
), clasificacion AS (
    SELECT *, DENSE_RANK() OVER (PARTITION BY ubigeo_departamento ORDER BY votos_validos DESC) AS ranking_votos_nivel,
           MAX(votos_validos) OVER (PARTITION BY ubigeo_departamento) AS max_votos
    FROM sumas
)
SELECT ubigeo_departamento, departamento_nombre, codigo_organizacion, organizacion_politica,
       votos_validos, ranking_votos_nivel, (votos_validos = max_votos) AS es_ganador_nivel
FROM clasificacion;
CREATE VIEW tesis_onpe.distritos_ganados_por_departamento AS
SELECT g.ubigeo_departamento, g.departamento_nombre, v.codigo_organizacion,
       o.organizacion_politica, COUNT(DISTINCT v.ubigeo_distrito)::INTEGER AS distritos_ganados
FROM tesis_onpe.votos_distrito v
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion)
WHERE v.es_ganador_distrital
GROUP BY g.ubigeo_departamento, g.departamento_nombre, v.codigo_organizacion, o.organizacion_politica;
CREATE INDEX idx_votos_distrito_organizacion
    ON tesis_onpe.votos_distrito (codigo_organizacion);
CREATE INDEX idx_catalogo_provincia_departamento
    ON tesis_onpe.catalogo_provincia (ubigeo_departamento);

CREATE VIEW auditoria.conciliacion_votos_x_niveles AS SELECT * FROM staging_fe.conciliacion_votos_x_niveles;
CREATE VIEW auditoria.validaciones AS SELECT * FROM staging_fe.validaciones;
CREATE VIEW auditoria.diccionario_datos AS SELECT * FROM staging_fe.diccionario_datos;
CREATE VIEW auditoria.votos_territorial_fuente AS SELECT * FROM staging_fe.votos_territorial_fuente;
CREATE VIEW auditoria.totales_territoriales_fuente AS SELECT * FROM staging_fe.totales_territoriales_fuente;

DO $$
DECLARE
    tabla TEXT;
    filas_cargadas BIGINT;
    filas_fuente BIGINT;
BEGIN
    FOR tabla IN SELECT unnest(ARRAY[
        'catalogo_departamento', 'catalogo_provincia', 'catalogo_distrito',
        'votos_distrito', 'totales_distrito', 'votos_nacional', 'totales_nacional'
    ]) LOOP
        EXECUTE format('SELECT count(*) FROM tesis_onpe.%I', tabla) INTO filas_cargadas;
        EXECUTE format('SELECT count(*) FROM staging_fe.%I', tabla) INTO filas_fuente;
        IF filas_cargadas <> filas_fuente THEN
            RAISE EXCEPTION 'Conteo no coincide en %: cargadas %, fuente %', tabla, filas_cargadas, filas_fuente;
        END IF;
    END LOOP;
    IF EXISTS (
        SELECT 1 FROM staging_fe.conciliacion_votos_x_niveles
        WHERE lower(coalesce(coincide, '')) NOT IN ('true', 't', '1')
    ) THEN
        RAISE EXCEPTION 'La conciliación de Feature Engineering tiene diferencias; revisar auditoria.conciliacion_votos_x_niveles.';
    END IF;
    IF EXISTS (
        SELECT 1 FROM staging_fe.validaciones
        WHERE lower(coalesce(resultado, '')) <> 'ok'
    ) THEN
        RAISE EXCEPTION 'Hay validaciones de Feature Engineering que requieren revisión.';
    END IF;
END $$;

SELECT 'catalogo_departamento' AS tabla, count(*) AS filas FROM tesis_onpe.catalogo_departamento
UNION ALL SELECT 'catalogo_provincia', count(*) FROM tesis_onpe.catalogo_provincia
UNION ALL SELECT 'catalogo_distrito', count(*) FROM tesis_onpe.catalogo_distrito
UNION ALL SELECT 'catalogo_organizacion', count(*) FROM tesis_onpe.catalogo_organizacion
UNION ALL SELECT 'votos_distrito', count(*) FROM tesis_onpe.votos_distrito
UNION ALL SELECT 'totales_distrito', count(*) FROM tesis_onpe.totales_distrito
UNION ALL SELECT 'votos_nacional', count(*) FROM tesis_onpe.votos_nacional
UNION ALL SELECT 'totales_nacional', count(*) FROM tesis_onpe.totales_nacional
UNION ALL SELECT 'votos_provincia (vista)', count(*) FROM tesis_onpe.votos_provincia
UNION ALL SELECT 'votos_departamento (vista)', count(*) FROM tesis_onpe.votos_departamento;

COMMIT;


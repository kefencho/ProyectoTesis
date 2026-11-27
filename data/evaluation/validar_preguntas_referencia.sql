\set ON_ERROR_STOP on

\pset pager off

SET statement_timeout = '15s';

\echo D01

WITH distritos_departamento AS (
    SELECT departamento_nombre,
           COUNT(DISTINCT ubigeo_distrito)::INTEGER AS cantidad_distritos
    FROM tesis_onpe.catalogo_geografia
    GROUP BY departamento_nombre
)
SELECT departamento_nombre,
       cantidad_distritos,
       ROUND(100.0 * cantidad_distritos / NULLIF(SUM(cantidad_distritos) OVER (), 0), 2)
           AS porcentaje_del_total
FROM distritos_departamento
ORDER BY porcentaje_del_total DESC, departamento_nombre;

\echo D02

WITH votos_chachapoyas AS (
    SELECT v.codigo_organizacion,
           SUM(v.votos_validos)::BIGINT AS votos_validos_distrito
    FROM tesis_onpe.votos_distrito v
    JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    WHERE upper(g.distrito_nombre) = 'CHACHAPOYAS'
      AND upper(g.departamento_nombre) = 'AMAZONAS'
    GROUP BY v.codigo_organizacion
)
SELECT o.organizacion_politica,
       c.votos_validos_distrito,
       d.votos_validos AS votos_validos_amazonas,
       d.votos_validos - c.votos_validos_distrito AS votos_en_resto_de_amazonas,
       ROUND(100.0 * c.votos_validos_distrito / NULLIF(d.votos_validos, 0), 2)
           AS porcentaje_departamental_desde_chachapoyas
FROM votos_chachapoyas c
JOIN tesis_onpe.votos_departamento d USING (codigo_organizacion)
JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion)
WHERE upper(d.departamento_nombre) = 'AMAZONAS'
ORDER BY porcentaje_departamental_desde_chachapoyas DESC, o.organizacion_politica;

\echo D03

WITH sumas_distritales AS (
    SELECT SUM(total_votos_validos_distrito)::BIGINT AS votos_validos_distritos,
           SUM(total_votos_emitidos)::BIGINT AS votos_emitidos_distritos
    FROM tesis_onpe.totales_distrito
)
SELECT n.total_votos_validos AS votos_validos_nacional,
       s.votos_validos_distritos,
       s.votos_validos_distritos - n.total_votos_validos AS diferencia_votos_validos,
       ROUND(100.0 * (s.votos_validos_distritos - n.total_votos_validos)
             / NULLIF(n.total_votos_validos, 0), 2) AS diferencia_porcentual_votos_validos,
       n.total_votos_emitidos AS votos_emitidos_nacional,
       s.votos_emitidos_distritos,
       s.votos_emitidos_distritos - n.total_votos_emitidos AS diferencia_votos_emitidos,
       ROUND(100.0 * (s.votos_emitidos_distritos - n.total_votos_emitidos)
             / NULLIF(n.total_votos_emitidos, 0), 2) AS diferencia_porcentual_votos_emitidos
FROM tesis_onpe.totales_nacional n
CROSS JOIN sumas_distritales s
WHERE n.ambito = 'PERU';

\echo D04

WITH orden AS (SELECT o.organizacion_politica, v.votos_validos, RANK() OVER (ORDER BY v.votos_validos DESC) AS puesto FROM tesis_onpe.votos_nacional v JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion)) SELECT organizacion_politica, votos_validos FROM orden WHERE puesto = 1;

\echo D05

SELECT departamento_nombre, SUM(votos_validos) AS votos_validos_totales FROM tesis_onpe.votos_departamento GROUP BY departamento_nombre ORDER BY votos_validos_totales DESC, departamento_nombre;

\echo D06

WITH participacion_distrital AS (
    SELECT g.ubigeo_distrito,
           g.distrito_nombre,
           g.departamento_nombre,
           t.porcentaje_participacion_ciudadana,
           AVG(t.porcentaje_participacion_ciudadana) OVER (
               PARTITION BY g.ubigeo_departamento
           ) AS promedio_departamental,
           RANK() OVER (
               PARTITION BY g.ubigeo_departamento
               ORDER BY t.porcentaje_participacion_ciudadana DESC
           ) AS puesto_departamental
    FROM tesis_onpe.totales_distrito t
    JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    WHERE t.porcentaje_participacion_ciudadana IS NOT NULL
)
SELECT distrito_nombre,
       departamento_nombre,
       porcentaje_participacion_ciudadana,
       ROUND(promedio_departamental, 3) AS promedio_departamental,
       ROUND(porcentaje_participacion_ciudadana - promedio_departamental, 3)
           AS diferencia_puntos_porcentuales,
       puesto_departamental
FROM participacion_distrital
WHERE upper(distrito_nombre) = 'CHACHAPOYAS'
  AND upper(departamento_nombre) = 'AMAZONAS';

\echo T01

WITH conteos AS (
    SELECT departamento_nombre,
           COUNT(DISTINCT ubigeo_distrito)::INTEGER AS cantidad_distritos
    FROM tesis_onpe.catalogo_geografia
    GROUP BY departamento_nombre
), comparacion AS (
    SELECT departamento_nombre,
           cantidad_distritos,
           AVG(cantidad_distritos) OVER () AS promedio_nacional
    FROM conteos
)
SELECT departamento_nombre,
       cantidad_distritos,
       ROUND(promedio_nacional, 2) AS promedio_nacional,
       ROUND(cantidad_distritos - promedio_nacional, 2) AS diferencia_distritos,
       ROUND(100.0 * (cantidad_distritos - promedio_nacional)
             / NULLIF(promedio_nacional, 0), 2) AS diferencia_porcentual
FROM comparacion
ORDER BY ABS(cantidad_distritos - promedio_nacional) DESC, departamento_nombre;

\echo T02

SELECT organizacion_politica, votos_validos FROM tesis_onpe.votos_departamento WHERE upper(departamento_nombre) = 'AMAZONAS' AND es_ganador_nivel;

\echo T03

SELECT departamento_nombre, organizacion_politica, votos_validos FROM tesis_onpe.votos_departamento WHERE ranking_votos_nivel = 1 ORDER BY departamento_nombre, organizacion_politica;

\echo T04

SELECT organizacion_politica, votos_validos FROM tesis_onpe.votos_departamento WHERE upper(departamento_nombre) = 'AMAZONAS' ORDER BY votos_validos DESC, organizacion_politica;

\echo T05

SELECT g.distrito_nombre, o.organizacion_politica, v.votos_validos FROM tesis_onpe.votos_distrito v JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion) JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) WHERE v.es_ganador_distrital AND upper(g.departamento_nombre) = 'AMAZONAS' ORDER BY g.distrito_nombre, o.organizacion_politica;

\echo T06

WITH avance_actas AS (
    SELECT g.ubigeo_distrito,
           g.distrito_nombre,
           g.departamento_nombre,
           g.ubigeo_departamento,
           t.actas_contabilizadas,
           t.total_actas,
           t.porcentaje_actas_contabilizadas,
           AVG(t.porcentaje_actas_contabilizadas) OVER (
               PARTITION BY g.ubigeo_departamento
           ) AS promedio_departamental,
           RANK() OVER (
               PARTITION BY g.ubigeo_departamento
               ORDER BY t.porcentaje_actas_contabilizadas DESC
           ) AS puesto_departamental
    FROM tesis_onpe.totales_distrito t
    JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    WHERE t.porcentaje_actas_contabilizadas IS NOT NULL
)
SELECT distrito_nombre,
       departamento_nombre,
       actas_contabilizadas,
       total_actas,
       porcentaje_actas_contabilizadas,
       ROUND(promedio_departamental, 3) AS promedio_departamental,
       ROUND(porcentaje_actas_contabilizadas - promedio_departamental, 3)
           AS diferencia_puntos_porcentuales,
       puesto_departamental
FROM avance_actas
WHERE upper(distrito_nombre) = 'CHACHAPOYAS'
  AND upper(departamento_nombre) = 'AMAZONAS';

\echo T07

SELECT g.departamento_nombre, g.provincia_nombre, g.distrito_nombre, t.porcentaje_participacion_ciudadana FROM tesis_onpe.totales_distrito t JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) ORDER BY t.porcentaje_participacion_ciudadana DESC, g.ubigeo_distrito LIMIT 10;

\echo T08

SELECT g.departamento_nombre, g.provincia_nombre, g.distrito_nombre, t.porcentaje_participacion_ciudadana FROM tesis_onpe.totales_distrito t JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) ORDER BY t.porcentaje_participacion_ciudadana ASC NULLS LAST, g.ubigeo_distrito LIMIT 5;

\echo T09

SELECT COUNT(*) AS distritos_con_empate FROM (SELECT ubigeo_distrito FROM tesis_onpe.votos_distrito WHERE es_ganador_distrital GROUP BY ubigeo_distrito HAVING COUNT(*) > 1) AS empates;

\echo T10

SELECT organizacion_politica, distritos_ganados FROM tesis_onpe.distritos_ganados_por_departamento WHERE upper(departamento_nombre) = 'AMAZONAS' ORDER BY distritos_ganados DESC, organizacion_politica;

\echo T11

SELECT vp.provincia_nombre, vp.organizacion_politica, vp.votos_validos FROM tesis_onpe.votos_provincia vp JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia) JOIN tesis_onpe.catalogo_departamento d USING (ubigeo_departamento) WHERE upper(d.departamento_nombre) = 'AMAZONAS' AND vp.ranking_votos_nivel = 1 ORDER BY vp.provincia_nombre, vp.organizacion_politica;

\echo T12

SELECT o.organizacion_politica, v.porcentaje_votos_validos FROM tesis_onpe.votos_distrito v JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion) JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) WHERE upper(g.distrito_nombre) = 'CHACHAPOYAS' AND upper(g.departamento_nombre) = 'AMAZONAS' ORDER BY v.porcentaje_votos_validos DESC, o.organizacion_politica;

\echo T13

SELECT g.departamento_nombre, SUM(t.total_votos_emitidos) AS votos_emitidos, SUM(t.total_actas) AS total_actas FROM tesis_onpe.totales_distrito t JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) GROUP BY g.departamento_nombre ORDER BY g.departamento_nombre;

\echo T14

WITH cobertura AS (
    SELECT o.codigo_organizacion,
           o.organizacion_politica,
           COUNT(DISTINCT CASE WHEN v.votos_validos > 0
                               THEN g.ubigeo_departamento END)::INTEGER
               AS departamentos_con_votos
    FROM tesis_onpe.catalogo_organizacion o
    LEFT JOIN tesis_onpe.votos_distrito v USING (codigo_organizacion)
    LEFT JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    GROUP BY o.codigo_organizacion, o.organizacion_politica
), comparacion AS (
    SELECT *, AVG(departamentos_con_votos) OVER () AS promedio_departamentos
    FROM cobertura
)
SELECT organizacion_politica,
       departamentos_con_votos,
       ROUND(promedio_departamentos, 2) AS promedio_departamentos,
       ROUND(departamentos_con_votos - promedio_departamentos, 2)
           AS departamentos_sobre_promedio
FROM comparacion
WHERE departamentos_con_votos > promedio_departamentos
ORDER BY departamentos_con_votos DESC, organizacion_politica;

\echo T15

SELECT o.candidato, o.organizacion_politica, v.votos_validos FROM tesis_onpe.votos_nacional v JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion) ORDER BY v.votos_validos DESC, o.candidato LIMIT 10;

\echo T16

SELECT n.total_votos_validos AS total_nacional_onpe, SUM(v.votos_validos) AS suma_votos_distritales, SUM(v.votos_validos) - n.total_votos_validos AS diferencia FROM tesis_onpe.totales_nacional n CROSS JOIN tesis_onpe.votos_distrito v WHERE n.ambito = 'PERU' GROUP BY n.total_votos_validos;

\echo T17

SELECT departamento_nombre, ROUND(AVG(margen_pct)::NUMERIC, 3) AS margen_promedio_porcentual FROM (SELECT DISTINCT v.ubigeo_distrito, g.departamento_nombre, v.margen_porcentual_primero_segundo AS margen_pct FROM tesis_onpe.votos_distrito v JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)) AS margen_distrital GROUP BY departamento_nombre ORDER BY departamento_nombre;

\echo T18

WITH ganadores_departamentales AS (
    SELECT ubigeo_departamento,
           departamento_nombre,
           codigo_organizacion,
           organizacion_politica,
           votos_validos,
           RANK() OVER (
               PARTITION BY ubigeo_departamento
               ORDER BY votos_validos DESC
           ) AS puesto_departamental
    FROM tesis_onpe.votos_departamento
)
SELECT g.departamento_nombre,
       g.organizacion_politica,
       g.votos_validos AS votos_validos_departamento,
       n.votos_validos AS votos_validos_nacional,
       ROUND(100.0 * g.votos_validos / NULLIF(n.votos_validos, 0), 2)
           AS porcentaje_votos_nacionales_obtenido_en_departamento
FROM ganadores_departamentales g
JOIN tesis_onpe.votos_nacional n USING (codigo_organizacion)
WHERE g.puesto_departamental = 1
ORDER BY porcentaje_votos_nacionales_obtenido_en_departamento DESC,
         g.departamento_nombre,
         g.organizacion_politica;

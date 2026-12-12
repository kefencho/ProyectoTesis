\set ON_ERROR_STOP on
\pset pager off
SET statement_timeout = '15s';
SET default_transaction_read_only = on;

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

\echo D07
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

\echo D08
SELECT organizacion_politica, votos_validos FROM tesis_onpe.votos_departamento WHERE upper(departamento_nombre) = 'AMAZONAS' AND es_ganador_nivel;

\echo D09
SELECT departamento_nombre, organizacion_politica, votos_validos FROM tesis_onpe.votos_departamento WHERE ranking_votos_nivel = 1 ORDER BY departamento_nombre, organizacion_politica;

\echo D10
SELECT organizacion_politica, votos_validos FROM tesis_onpe.votos_departamento WHERE upper(departamento_nombre) = 'AMAZONAS' ORDER BY votos_validos DESC, organizacion_politica;

\echo D11
SELECT g.distrito_nombre, o.organizacion_politica, v.votos_validos FROM tesis_onpe.votos_distrito v JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion) JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) WHERE v.es_ganador_distrital AND upper(g.departamento_nombre) = 'AMAZONAS' ORDER BY g.distrito_nombre, o.organizacion_politica;

\echo D12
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

\echo D13
SELECT g.departamento_nombre, g.provincia_nombre, g.distrito_nombre, t.porcentaje_participacion_ciudadana FROM tesis_onpe.totales_distrito t JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) ORDER BY t.porcentaje_participacion_ciudadana DESC, g.ubigeo_distrito LIMIT 10;

\echo D14
SELECT g.departamento_nombre, g.provincia_nombre, g.distrito_nombre, t.porcentaje_participacion_ciudadana FROM tesis_onpe.totales_distrito t JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) ORDER BY t.porcentaje_participacion_ciudadana ASC NULLS LAST, g.ubigeo_distrito LIMIT 5;

\echo D15
SELECT COUNT(*) AS distritos_con_empate FROM (SELECT ubigeo_distrito FROM tesis_onpe.votos_distrito WHERE es_ganador_distrital GROUP BY ubigeo_distrito HAVING COUNT(*) > 1) AS empates;

\echo D16
SELECT organizacion_politica, distritos_ganados FROM tesis_onpe.distritos_ganados_por_departamento WHERE upper(departamento_nombre) = 'AMAZONAS' ORDER BY distritos_ganados DESC, organizacion_politica;

\echo D17
SELECT vp.provincia_nombre, vp.organizacion_politica, vp.votos_validos FROM tesis_onpe.votos_provincia vp JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia) JOIN tesis_onpe.catalogo_departamento d USING (ubigeo_departamento) WHERE upper(d.departamento_nombre) = 'AMAZONAS' AND vp.ranking_votos_nivel = 1 ORDER BY vp.provincia_nombre, vp.organizacion_politica;

\echo D18
SELECT o.organizacion_politica, v.porcentaje_votos_validos FROM tesis_onpe.votos_distrito v JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion) JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) WHERE upper(g.distrito_nombre) = 'CHACHAPOYAS' AND upper(g.departamento_nombre) = 'AMAZONAS' ORDER BY v.porcentaje_votos_validos DESC, o.organizacion_politica;

\echo D19
SELECT g.departamento_nombre, SUM(t.total_votos_emitidos) AS votos_emitidos, SUM(t.total_actas) AS total_actas FROM tesis_onpe.totales_distrito t JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito) GROUP BY g.departamento_nombre ORDER BY g.departamento_nombre;

\echo D20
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

\echo D21
SELECT o.candidato, o.organizacion_politica, v.votos_validos FROM tesis_onpe.votos_nacional v JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion) ORDER BY v.votos_validos DESC, o.candidato LIMIT 10;

\echo D22
SELECT n.total_votos_validos AS total_nacional_onpe, SUM(v.votos_validos) AS suma_votos_distritales, SUM(v.votos_validos) - n.total_votos_validos AS diferencia FROM tesis_onpe.totales_nacional n CROSS JOIN tesis_onpe.votos_distrito v WHERE n.ambito = 'PERU' GROUP BY n.total_votos_validos;

\echo D23
SELECT departamento_nombre, ROUND(AVG(margen_pct)::NUMERIC, 3) AS margen_promedio_porcentual FROM (SELECT DISTINCT v.ubigeo_distrito, g.departamento_nombre, v.margen_porcentual_primero_segundo AS margen_pct FROM tesis_onpe.votos_distrito v JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)) AS margen_distrital GROUP BY departamento_nombre ORDER BY departamento_nombre;

\echo D24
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

\echo T01
WITH provincias AS (
    SELECT ubigeo_departamento, departamento_nombre,
           COUNT(DISTINCT ubigeo_provincia)::INTEGER AS cantidad_provincias
    FROM tesis_onpe.catalogo_geografia
    GROUP BY ubigeo_departamento, departamento_nombre
)
SELECT departamento_nombre, cantidad_provincias,
       ROUND(100.0 * cantidad_provincias
             / NULLIF(SUM(cantidad_provincias) OVER (), 0), 2)
           AS porcentaje_provincias_nacionales
FROM provincias
ORDER BY cantidad_provincias DESC, departamento_nombre;

\echo T02
SELECT g.provincia_nombre,
       SUM(t.total_votos_validos_distrito)::BIGINT AS votos_validos,
       SUM(t.total_votos_emitidos)::BIGINT AS votos_emitidos,
       ROUND(100.0 * SUM(t.total_votos_validos_distrito)
             / NULLIF(SUM(t.total_votos_emitidos), 0), 2)
           AS porcentaje_validos_de_emitidos
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
WHERE upper(g.departamento_nombre) = 'PIURA'
GROUP BY g.ubigeo_provincia, g.provincia_nombre
ORDER BY g.provincia_nombre;

\echo T03
SELECT vp.provincia_nombre, vp.organizacion_politica, vp.votos_validos
FROM tesis_onpe.votos_provincia vp
JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia)
JOIN tesis_onpe.catalogo_departamento d USING (ubigeo_departamento)
WHERE upper(d.departamento_nombre) = 'PIURA'
  AND vp.es_ganador_nivel
ORDER BY vp.provincia_nombre, vp.organizacion_politica;

\echo T04
WITH participacion AS (
    SELECT g.ubigeo_departamento, g.departamento_nombre,
           g.ubigeo_provincia, g.provincia_nombre,
           g.ubigeo_distrito, g.distrito_nombre,
           t.porcentaje_participacion_ciudadana,
           AVG(t.porcentaje_participacion_ciudadana) OVER (
               PARTITION BY g.ubigeo_provincia
           ) AS promedio_provincial
    FROM tesis_onpe.totales_distrito t
    JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    WHERE t.porcentaje_participacion_ciudadana IS NOT NULL
)
SELECT provincia_nombre, distrito_nombre,
       porcentaje_participacion_ciudadana,
       ROUND(promedio_provincial, 3) AS promedio_provincial,
       ROUND(porcentaje_participacion_ciudadana - promedio_provincial, 3)
           AS diferencia_puntos_porcentuales
FROM participacion
WHERE upper(departamento_nombre) = 'PIURA'
  AND porcentaje_participacion_ciudadana > promedio_provincial
ORDER BY provincia_nombre, diferencia_puntos_porcentuales DESC, distrito_nombre;

\echo T05
SELECT g.departamento_nombre,
       ROUND(AVG(t.hhi_concentracion_votos), 6) AS hhi_promedio,
       COUNT(*) AS distritos_considerados
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
WHERE t.hhi_concentracion_votos IS NOT NULL
GROUP BY g.ubigeo_departamento, g.departamento_nombre
ORDER BY hhi_promedio DESC, g.departamento_nombre;

\echo T06
SELECT g.departamento_nombre,
       COUNT(*) FILTER (
           WHERE t.porcentaje_actas_contabilizadas IS NOT NULL
       ) AS distritos_con_dato,
       COUNT(*) FILTER (
           WHERE t.porcentaje_actas_contabilizadas IS NOT NULL
             AND t.porcentaje_actas_contabilizadas < 100
       ) AS distritos_con_avance_incompleto,
       ROUND(100.0 * COUNT(*) FILTER (
                 WHERE t.porcentaje_actas_contabilizadas IS NOT NULL
                   AND t.porcentaje_actas_contabilizadas < 100
             ) / NULLIF(COUNT(*) FILTER (
                 WHERE t.porcentaje_actas_contabilizadas IS NOT NULL
             ), 0), 2) AS porcentaje_con_avance_incompleto
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
GROUP BY g.ubigeo_departamento, g.departamento_nombre
ORDER BY porcentaje_con_avance_incompleto DESC NULLS LAST, g.departamento_nombre;

\echo T07
SELECT o.organizacion_politica,
       COUNT(DISTINCT v.ubigeo_departamento)::INTEGER AS departamentos_ganados
FROM tesis_onpe.catalogo_organizacion o
LEFT JOIN tesis_onpe.votos_departamento v
       ON v.codigo_organizacion = o.codigo_organizacion
      AND v.es_ganador_nivel
GROUP BY o.codigo_organizacion, o.organizacion_politica
ORDER BY departamentos_ganados DESC, o.organizacion_politica;

\echo T08
SELECT vp.organizacion_politica, vp.votos_validos,
       ROUND(100.0 * vp.votos_validos
             / NULLIF(SUM(vp.votos_validos) OVER (), 0), 2)
           AS porcentaje_votos_validos_provincia
FROM tesis_onpe.votos_provincia vp
JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia)
JOIN tesis_onpe.catalogo_departamento d USING (ubigeo_departamento)
WHERE upper(p.provincia_nombre) = 'PIURA'
  AND upper(d.departamento_nombre) = 'PIURA'
ORDER BY porcentaje_votos_validos_provincia DESC, vp.organizacion_politica;

\echo T09
SELECT o.organizacion_politica,
       COUNT(DISTINCT CASE WHEN v.votos_validos > 0
                           THEN v.ubigeo_departamento END)::INTEGER
           AS departamentos_con_votos,
       ROUND(AVG(NULLIF(v.votos_validos, 0)), 2)
           AS promedio_votos_en_departamentos_con_votos
FROM tesis_onpe.catalogo_organizacion o
LEFT JOIN tesis_onpe.votos_departamento v
       ON v.codigo_organizacion = o.codigo_organizacion
GROUP BY o.codigo_organizacion, o.organizacion_politica
ORDER BY departamentos_con_votos DESC, o.organizacion_politica;

\echo T10
SELECT g.provincia_nombre, g.distrito_nombre,
       t.porcentaje_participacion_ciudadana
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
WHERE upper(g.departamento_nombre) = 'PIURA'
  AND t.porcentaje_participacion_ciudadana IS NOT NULL
ORDER BY t.porcentaje_participacion_ciudadana ASC, g.ubigeo_distrito
LIMIT 5;

\echo T11
SELECT o.organizacion_politica, v.votos_validos,
       ROUND(100.0 * v.votos_validos
             / NULLIF(SUM(v.votos_validos) OVER (), 0), 2)
           AS porcentaje_votos_validos_nacional
FROM tesis_onpe.votos_nacional v
JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion)
ORDER BY v.votos_validos DESC, o.organizacion_politica;

\echo T12
SELECT g.provincia_nombre,
       COUNT(DISTINCT g.ubigeo_distrito)::INTEGER AS cantidad_distritos,
       SUM(t.total_votos_validos_distrito)::BIGINT AS votos_validos,
       SUM(t.total_votos_emitidos)::BIGINT AS votos_emitidos
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
WHERE upper(g.departamento_nombre) = 'PIURA'
GROUP BY g.ubigeo_provincia, g.provincia_nombre
ORDER BY votos_validos DESC, g.provincia_nombre;

\echo T13
WITH votos AS (
    SELECT d.*,
           SUM(d.votos_validos) OVER (
               PARTITION BY d.ubigeo_departamento
           ) AS total_votos_validos_departamento
    FROM tesis_onpe.votos_departamento d
)
SELECT v.departamento_nombre, v.organizacion_politica,
       v.votos_validos AS votos_validos_departamento,
       ROUND(100.0 * v.votos_validos
             / NULLIF(v.total_votos_validos_departamento, 0), 2)
           AS porcentaje_departamental,
       n.votos_validos AS votos_validos_nacional,
       ROUND(100.0 * v.votos_validos / NULLIF(n.votos_validos, 0), 2)
           AS porcentaje_de_votos_nacionales_obtenido_en_departamento
FROM votos v
JOIN tesis_onpe.votos_nacional n USING (codigo_organizacion)
WHERE v.es_ganador_nivel
ORDER BY porcentaje_de_votos_nacionales_obtenido_en_departamento DESC,
         v.departamento_nombre, v.organizacion_politica;

\echo T14
SELECT g.departamento_nombre,
       COUNT(*) AS distritos_considerados,
       ROUND(CORR(
           t.porcentaje_participacion_ciudadana::DOUBLE PRECISION,
           t.hhi_concentracion_votos::DOUBLE PRECISION
       )::NUMERIC, 4) AS correlacion_participacion_hhi
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
WHERE t.porcentaje_participacion_ciudadana IS NOT NULL
  AND t.hhi_concentracion_votos IS NOT NULL
GROUP BY g.ubigeo_departamento, g.departamento_nombre
HAVING COUNT(*) >= 2
ORDER BY correlacion_participacion_hhi DESC NULLS LAST, g.departamento_nombre;

\echo T15
WITH promedio_distrital AS (
    SELECT AVG(porcentaje_participacion_ciudadana)
               AS promedio_simple_distrital
    FROM tesis_onpe.totales_distrito
    WHERE porcentaje_participacion_ciudadana IS NOT NULL
)
SELECT n.porcentaje_participacion_ciudadana AS participacion_nacional,
       ROUND(p.promedio_simple_distrital, 3) AS promedio_simple_distrital,
       ROUND(p.promedio_simple_distrital
             - n.porcentaje_participacion_ciudadana, 3)
           AS diferencia_puntos_porcentuales
FROM tesis_onpe.totales_nacional n
CROSS JOIN promedio_distrital p
WHERE n.ambito = 'PERU';

\echo T16
WITH ganadores_departamento AS (
    SELECT ubigeo_departamento, departamento_nombre,
           codigo_organizacion, organizacion_politica
    FROM tesis_onpe.votos_departamento
    WHERE es_ganador_nivel
), ganadores_provincia AS (
    SELECT p.ubigeo_departamento, vp.ubigeo_provincia,
           vp.codigo_organizacion
    FROM tesis_onpe.votos_provincia vp
    JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia)
    WHERE vp.es_ganador_nivel
), total_provincias AS (
    SELECT ubigeo_departamento,
           COUNT(DISTINCT ubigeo_provincia)::INTEGER AS provincias_totales
    FROM tesis_onpe.catalogo_provincia
    GROUP BY ubigeo_departamento
)
SELECT gd.departamento_nombre, gd.organizacion_politica,
       COUNT(DISTINCT gp.ubigeo_provincia)::INTEGER AS provincias_ganadas,
       tp.provincias_totales,
       ROUND(100.0 * COUNT(DISTINCT gp.ubigeo_provincia)
             / NULLIF(tp.provincias_totales, 0), 2)
           AS porcentaje_provincias_ganadas
FROM ganadores_departamento gd
JOIN total_provincias tp USING (ubigeo_departamento)
LEFT JOIN ganadores_provincia gp
       ON gp.ubigeo_departamento = gd.ubigeo_departamento
      AND gp.codigo_organizacion = gd.codigo_organizacion
GROUP BY gd.ubigeo_departamento, gd.departamento_nombre,
         gd.codigo_organizacion, gd.organizacion_politica,
         tp.provincias_totales
ORDER BY gd.departamento_nombre, gd.organizacion_politica;

\echo T17
WITH margenes AS (
    SELECT DISTINCT g.ubigeo_departamento, g.departamento_nombre,
           v.ubigeo_distrito, g.distrito_nombre,
           v.codigo_organizacion, o.organizacion_politica,
           v.margen_porcentual_primero_segundo,
           RANK() OVER (
               PARTITION BY g.ubigeo_departamento
               ORDER BY v.margen_porcentual_primero_segundo DESC
           ) AS puesto_margen
    FROM tesis_onpe.votos_distrito v
    JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    JOIN tesis_onpe.catalogo_organizacion o USING (codigo_organizacion)
    WHERE v.es_ganador_distrital
      AND v.margen_porcentual_primero_segundo IS NOT NULL
)
SELECT departamento_nombre, distrito_nombre, organizacion_politica,
       margen_porcentual_primero_segundo
FROM margenes
WHERE puesto_margen = 1
ORDER BY departamento_nombre, distrito_nombre, organizacion_politica;

\echo T18
WITH margen_por_distrito AS (
    SELECT DISTINCT g.ubigeo_departamento, g.departamento_nombre,
           v.ubigeo_distrito, v.margen_votos_primero_segundo
    FROM tesis_onpe.votos_distrito v
    JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    WHERE v.es_ganador_distrital
      AND v.margen_votos_primero_segundo IS NOT NULL
)
SELECT departamento_nombre,
       COUNT(*) AS distritos_considerados,
       ROUND(AVG(margen_votos_primero_segundo), 2) AS margen_promedio_votos,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (
           ORDER BY margen_votos_primero_segundo
       )::NUMERIC, 2) AS margen_mediano_votos,
       COUNT(*) FILTER (WHERE margen_votos_primero_segundo = 0)
           AS distritos_con_empate
FROM margen_por_distrito
GROUP BY ubigeo_departamento, departamento_nombre
ORDER BY margen_promedio_votos, departamento_nombre;

\echo T19
WITH posiciones AS (
    SELECT ubigeo_departamento, codigo_organizacion,
           organizacion_politica,
           DENSE_RANK() OVER (
               PARTITION BY ubigeo_departamento
               ORDER BY votos_validos DESC
           ) AS puesto
    FROM tesis_onpe.votos_departamento
)
SELECT codigo_organizacion, organizacion_politica,
       COUNT(DISTINCT ubigeo_departamento)::INTEGER
           AS departamentos_entre_los_dos_primeros
FROM posiciones
WHERE puesto <= 2
GROUP BY codigo_organizacion, organizacion_politica
ORDER BY departamentos_entre_los_dos_primeros DESC, organizacion_politica;

\echo T20
SELECT g.departamento_nombre,
       COUNT(t.porcentaje_participacion_ciudadana) AS distritos_con_dato,
       ROUND(AVG(t.porcentaje_participacion_ciudadana), 3)
           AS participacion_promedio,
       ROUND(STDDEV_POP(t.porcentaje_participacion_ciudadana), 3)
           AS desviacion_estandar_poblacional,
       ROUND(MAX(t.porcentaje_participacion_ciudadana)
             - MIN(t.porcentaje_participacion_ciudadana), 3)
           AS rango_puntos_porcentuales
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
GROUP BY g.ubigeo_departamento, g.departamento_nombre
ORDER BY desviacion_estandar_poblacional DESC NULLS LAST,
         g.departamento_nombre;

\echo T21
WITH suma_provincias AS (
    SELECT p.ubigeo_departamento,
           SUM(vp.votos_validos)::BIGINT AS votos_validos_desde_provincias
    FROM tesis_onpe.votos_provincia vp
    JOIN tesis_onpe.catalogo_provincia p USING (ubigeo_provincia)
    GROUP BY p.ubigeo_departamento
), suma_departamentos AS (
    SELECT ubigeo_departamento, departamento_nombre,
           SUM(votos_validos)::BIGINT AS votos_validos_departamentales
    FROM tesis_onpe.votos_departamento
    GROUP BY ubigeo_departamento, departamento_nombre
)
SELECT d.departamento_nombre, p.votos_validos_desde_provincias,
       d.votos_validos_departamentales,
       p.votos_validos_desde_provincias - d.votos_validos_departamentales
           AS diferencia_votos
FROM suma_departamentos d
JOIN suma_provincias p USING (ubigeo_departamento)
ORDER BY d.departamento_nombre;

\echo T22
WITH total_distritos AS (
    SELECT ubigeo_departamento, departamento_nombre,
           COUNT(DISTINCT ubigeo_distrito)::INTEGER AS distritos_totales
    FROM tesis_onpe.catalogo_geografia
    GROUP BY ubigeo_departamento, departamento_nombre
)
SELECT w.departamento_nombre, w.organizacion_politica,
       w.distritos_ganados, t.distritos_totales,
       ROUND(100.0 * w.distritos_ganados
             / NULLIF(t.distritos_totales, 0), 2)
           AS porcentaje_distritos_con_victoria
FROM tesis_onpe.distritos_ganados_por_departamento w
JOIN total_distritos t USING (ubigeo_departamento)
ORDER BY w.departamento_nombre, w.distritos_ganados DESC,
         w.organizacion_politica;

\echo T23
WITH votos_departamentales AS (
    SELECT d.*,
           SUM(d.votos_validos) OVER (
               PARTITION BY d.ubigeo_departamento
           ) AS total_departamental
    FROM tesis_onpe.votos_departamento d
), votos_nacionales AS (
    SELECT v.*, SUM(v.votos_validos) OVER () AS total_nacional
    FROM tesis_onpe.votos_nacional v
)
SELECT d.departamento_nombre, d.organizacion_politica,
       ROUND(100.0 * d.votos_validos
             / NULLIF(d.total_departamental, 0), 2)
           AS porcentaje_en_departamento,
       ROUND(100.0 * n.votos_validos
             / NULLIF(n.total_nacional, 0), 2)
           AS porcentaje_nacional,
       ROUND(100.0 * d.votos_validos / NULLIF(d.total_departamental, 0)
             - 100.0 * n.votos_validos / NULLIF(n.total_nacional, 0), 2)
           AS diferencia_puntos_porcentuales
FROM votos_departamentales d
JOIN votos_nacionales n USING (codigo_organizacion)
WHERE 100.0 * d.votos_validos / NULLIF(d.total_departamental, 0)
    > 100.0 * n.votos_validos / NULLIF(n.total_nacional, 0)
ORDER BY diferencia_puntos_porcentuales DESC,
         d.departamento_nombre, d.organizacion_politica;

\echo T24
WITH primeros AS (
    SELECT ubigeo_departamento, departamento_nombre,
           MAX(votos_validos) AS votos_primer_puesto
    FROM tesis_onpe.votos_departamento
    GROUP BY ubigeo_departamento, departamento_nombre
), resumen AS (
    SELECT p.ubigeo_departamento, p.departamento_nombre,
           p.votos_primer_puesto,
           COUNT(*) FILTER (
               WHERE v.votos_validos = p.votos_primer_puesto
           ) AS cantidad_empatados,
           STRING_AGG(v.organizacion_politica, ', ' ORDER BY v.organizacion_politica)
               FILTER (WHERE v.votos_validos = p.votos_primer_puesto)
               AS organizaciones_primer_puesto,
           MAX(v.votos_validos) FILTER (
               WHERE v.votos_validos < p.votos_primer_puesto
           ) AS votos_siguiente_puesto
    FROM primeros p
    JOIN tesis_onpe.votos_departamento v USING (ubigeo_departamento)
    GROUP BY p.ubigeo_departamento, p.departamento_nombre,
             p.votos_primer_puesto
), brechas AS (
    SELECT *,
           CASE WHEN cantidad_empatados > 1 THEN votos_primer_puesto
                ELSE votos_siguiente_puesto END AS votos_segundo_puesto
    FROM resumen
)
SELECT departamento_nombre, organizaciones_primer_puesto,
       votos_primer_puesto,
       votos_segundo_puesto,
       votos_primer_puesto - COALESCE(votos_segundo_puesto, 0)
           AS margen_votos,
       ROUND(100.0 * (votos_primer_puesto - COALESCE(votos_segundo_puesto, 0))
             / NULLIF(votos_primer_puesto, 0), 2) AS margen_porcentual
FROM brechas
ORDER BY margen_porcentual, departamento_nombre;

\echo T25
SELECT g.departamento_nombre,
       SUM(t.total_votos_emitidos)::BIGINT AS votos_emitidos,
       SUM(t.total_votos_validos_distrito)::BIGINT AS votos_validos,
       SUM(t.total_votos_emitidos - t.total_votos_validos_distrito)::BIGINT
           AS votos_no_validos,
       ROUND(100.0 * SUM(t.total_votos_emitidos - t.total_votos_validos_distrito)
             / NULLIF(SUM(t.total_votos_emitidos), 0), 2)
           AS porcentaje_no_validos_sobre_emitidos
FROM tesis_onpe.totales_distrito t
JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
GROUP BY g.ubigeo_departamento, g.departamento_nombre
ORDER BY porcentaje_no_validos_sobre_emitidos DESC, g.departamento_nombre;

\echo T26
WITH total_distritos AS (
    SELECT ubigeo_departamento, departamento_nombre,
           COUNT(DISTINCT ubigeo_distrito)::INTEGER AS distritos_totales
    FROM tesis_onpe.catalogo_geografia
    GROUP BY ubigeo_departamento, departamento_nombre
), mayorias AS (
    SELECT g.ubigeo_departamento,
           COUNT(DISTINCT v.ubigeo_distrito)::INTEGER AS distritos_con_mayoria
    FROM tesis_onpe.votos_distrito v
    JOIN tesis_onpe.totales_distrito t USING (ubigeo_distrito)
    JOIN tesis_onpe.catalogo_geografia g USING (ubigeo_distrito)
    WHERE v.es_ganador_distrital
      AND v.votos_validos > 0.5 * t.total_votos_validos_distrito
    GROUP BY g.ubigeo_departamento
)
SELECT d.departamento_nombre,
       COALESCE(m.distritos_con_mayoria, 0) AS distritos_con_mayoria_absoluta,
       d.distritos_totales,
       ROUND(100.0 * COALESCE(m.distritos_con_mayoria, 0)
             / NULLIF(d.distritos_totales, 0), 2)
           AS porcentaje_distritos_con_mayoria
FROM total_distritos d
LEFT JOIN mayorias m USING (ubigeo_departamento)
ORDER BY porcentaje_distritos_con_mayoria DESC, d.departamento_nombre;

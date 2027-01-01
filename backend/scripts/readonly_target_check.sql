-- Viyora read-only target check. One SELECT: it changes nothing and reads no user content.
-- Run it in the Supabase SQL Editor AND with `python -m scripts.readonly_target_check`,
-- then compare the two results. "server started" must match to the microsecond.
-- ts_stat() is used only because it runs a SELECT on a table that may not exist in every project.
WITH facts(item, value) AS (
  SELECT '01 server started', (pg_postmaster_start_time() AT TIME ZONE 'UTC')::text || ' UTC'
  UNION ALL SELECT '02 server version', current_setting('server_version')
  UNION ALL SELECT '03 database', current_database()::text
  UNION ALL SELECT '04 connected as', current_user::text
  UNION ALL SELECT '05 search_path', current_setting('search_path')
  -- Every version table in every schema: a second one explains two different revisions.
  UNION ALL
  SELECT '06 revision in ' || n.nspname,
         coalesce(v.word, '(empty)')
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  LEFT JOIN LATERAL ts_stat(format('SELECT array_to_tsvector(ARRAY[version_num::text]) FROM %I.%I',
                                   n.nspname, c.relname)) v ON true
  WHERE c.relname = 'alembic_version' AND c.relkind = 'r'
  UNION ALL
  SELECT '07 vector extension', coalesce((SELECT 'version ' || e.extversion || ' in schema ' || n.nspname
    FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace WHERE e.extname = 'vector'), 'NOT INSTALLED')
  -- 0003 writes "vector(768)" without a schema, so the type must be reachable.
  UNION ALL SELECT '08 vector type on search_path', CASE WHEN to_regtype('vector') IS NULL THEN 'NO' ELSE 'yes' END
  UNION ALL
  SELECT '09 rows in public.' || c.relname,
         n.word
  FROM pg_class c
  CROSS JOIN LATERAL ts_stat(format('SELECT array_to_tsvector(ARRAY[count(*)::text]) FROM public.%I', c.relname)) n
  WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
  UNION ALL
  SELECT '10 RLS on public.' || c.relname, CASE WHEN c.relrowsecurity THEN 'on' ELSE 'OFF' END
  FROM pg_class c WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
  UNION ALL
  SELECT '11 policy on public.' || p.tablename || ': ' || p.policyname, p.cmd || ' to ' || array_to_string(p.roles, ',')
  FROM pg_policies p WHERE p.schemaname = 'public'
  UNION ALL
  SELECT '12 chunks.' || a.attname, format_type(a.atttypid, a.atttypmod)
  FROM pg_attribute a WHERE a.attrelid = to_regclass('public.chunks') AND a.attnum > 0 AND NOT a.attisdropped
  UNION ALL
  SELECT '13 chunks index ' || i.indexrelid::regclass::text,
         CASE WHEN i.indisvalid THEN 'valid: ' ELSE 'INVALID: ' END || pg_get_indexdef(i.indexrelid)
  FROM pg_index i WHERE i.indrelid = to_regclass('public.chunks')
  UNION ALL
  SELECT '14 same table name outside public', n.nspname || '.' || c.relname
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE c.relkind = 'r' AND n.nspname NOT IN ('public', 'pg_catalog', 'information_schema')
    AND c.relname IN ('profiles', 'assessment_runs', 'sources', 'chunks', 'alembic_version')
)
SELECT item, value FROM facts ORDER BY item;

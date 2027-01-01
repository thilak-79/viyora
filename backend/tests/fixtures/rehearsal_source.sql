-- SYNTHETIC rows for the CI migration rehearsal: a 0002 database shaped like a hosted one.
INSERT INTO profiles VALUES ('p1', 'owner', '{"sector": "SYNTHETIC bakery"}', now(), now());
INSERT INTO sources VALUES ('ln_x', 'https://example.org/x', 'SYNTHETIC', 'SYNTHETIC', 'abc', now(), NULL, 'verified', 'pdf');
INSERT INTO chunks (chunk_id, source_id, page, chunk_index, text)
  SELECT 'c' || i, 'ln_x', i, i, 'SYNTHETIC bakery text ' || i FROM generate_series(1, 20) i;
-- The migrations do not enable RLS; on the hosted database an operator did.
DO $$ DECLARE t text; BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
  END LOOP;
END $$;

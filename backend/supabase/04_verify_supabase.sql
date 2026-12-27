-- ==========================================================================
-- FirstGear Driving School — Supabase PostgreSQL Verification Queries
-- Run in Supabase SQL Editor after 01_schema.sql -> 02_rls_security.sql ->
-- 03_storage_buckets.sql (and optional 05_seed_reference.sql).
-- ==========================================================================

-- 1. Verify Alembic schema revision (expect: e7a1c4b9f205)
SELECT version_num AS alembic_revision FROM public.alembic_version;

-- 2. Verify all public tables count (expect: 32 = 31 ORM tables + alembic_version)
SELECT COUNT(*) AS total_public_tables
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE';

-- 3. Verify Row Level Security (RLS) is ENABLED on every table (expect: 0 rows disabled)
SELECT tablename, rowsecurity AS rls_enabled
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY rowsecurity ASC, tablename ASC;

-- 4. Verify foreign key constraints count (expect: 53)
SELECT COUNT(*) AS foreign_key_count
FROM information_schema.table_constraints
WHERE constraint_schema = 'public' AND constraint_type = 'FOREIGN KEY';

-- 5. Verify private storage bucket exists and is NOT public
SELECT id, name, public, file_size_limit, allowed_mime_types
FROM storage.buckets
WHERE id = 'firstgear-private-docs';

-- 6. Verify reference seed counts (after 05_seed_reference.sql)
SELECT 'roles' AS tbl, COUNT(*) AS rows FROM public.roles
UNION ALL SELECT 'courses', COUNT(*) FROM public.courses
UNION ALL SELECT 'mock_tests', COUNT(*) FROM public.mock_tests
UNION ALL SELECT 'questions', COUNT(*) FROM public.questions
UNION ALL SELECT 'system_settings', COUNT(*) FROM public.system_settings
ORDER BY tbl;

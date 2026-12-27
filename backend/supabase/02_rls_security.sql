-- ==========================================================================
-- FirstGear Driving School — Supabase Row Level Security (RLS) Hardening
-- Enables RLS on all 31 application tables + alembic_version and revokes
-- direct anon/authenticated PostgREST privileges.
-- All application access is enforced by FastAPI (JWT + RBAC + IDOR checks).
-- ==========================================================================

BEGIN;
ALTER TABLE public."alembic_version" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."alembic_version" FROM anon, authenticated;
ALTER TABLE public."audit_logs" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."audit_logs" FROM anon, authenticated;
ALTER TABLE public."courses" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."courses" FROM anon, authenticated;
ALTER TABLE public."documents" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."documents" FROM anon, authenticated;
ALTER TABLE public."enquiries" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."enquiries" FROM anon, authenticated;
ALTER TABLE public."enrollments" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."enrollments" FROM anon, authenticated;
ALTER TABLE public."expenses" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."expenses" FROM anon, authenticated;
ALTER TABLE public."fuel_expenses" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."fuel_expenses" FROM anon, authenticated;
ALTER TABLE public."instructor_leaves" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."instructor_leaves" FROM anon, authenticated;
ALTER TABLE public."instructor_payouts" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."instructor_payouts" FROM anon, authenticated;
ALTER TABLE public."instructors" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."instructors" FROM anon, authenticated;
ALTER TABLE public."invoices" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."invoices" FROM anon, authenticated;
ALTER TABLE public."learners" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."learners" FROM anon, authenticated;
ALTER TABLE public."lesson_bookings" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."lesson_bookings" FROM anon, authenticated;
ALTER TABLE public."lesson_progress" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."lesson_progress" FROM anon, authenticated;
ALTER TABLE public."lessons" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."lessons" FROM anon, authenticated;
ALTER TABLE public."licence_records" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."licence_records" FROM anon, authenticated;
ALTER TABLE public."mock_tests" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."mock_tests" FROM anon, authenticated;
ALTER TABLE public."notifications" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."notifications" FROM anon, authenticated;
ALTER TABLE public."parents" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."parents" FROM anon, authenticated;
ALTER TABLE public."password_reset_tokens" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."password_reset_tokens" FROM anon, authenticated;
ALTER TABLE public."payments" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."payments" FROM anon, authenticated;
ALTER TABLE public."questions" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."questions" FROM anon, authenticated;
ALTER TABLE public."revoked_tokens" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."revoked_tokens" FROM anon, authenticated;
ALTER TABLE public."roles" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."roles" FROM anon, authenticated;
ALTER TABLE public."rto_tests" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."rto_tests" FROM anon, authenticated;
ALTER TABLE public."system_settings" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."system_settings" FROM anon, authenticated;
ALTER TABLE public."test_results" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."test_results" FROM anon, authenticated;
ALTER TABLE public."traffic_fines" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."traffic_fines" FROM anon, authenticated;
ALTER TABLE public."users" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."users" FROM anon, authenticated;
ALTER TABLE public."vehicle_maintenance" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."vehicle_maintenance" FROM anon, authenticated;
ALTER TABLE public."vehicles" ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public."vehicles" FROM anon, authenticated;

COMMIT;

-- Non-owner API role so Row-Level Security applies to every API query.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'consulto_app') THEN
        CREATE ROLE consulto_app NOLOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
END $$;

DO $$
BEGIN
    EXECUTE format('GRANT consulto_app TO %I', current_user);
END $$;

GRANT USAGE ON SCHEMA public TO consulto_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO consulto_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO consulto_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO consulto_app;
GRANT USAGE ON SCHEMA auth TO consulto_app;
GRANT EXECUTE ON FUNCTION auth.uid() TO consulto_app;
GRANT SELECT ON auth.users TO consulto_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO consulto_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO consulto_app;

-- Removes the duplicate unique constraint created by the old migrations/006_integrations_unique.sql.
ALTER TABLE public.integrations DROP CONSTRAINT IF EXISTS integrations_user_provider_unique;
